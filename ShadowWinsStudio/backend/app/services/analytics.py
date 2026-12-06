from __future__ import annotations

import io
from collections import Counter, defaultdict
from typing import Any, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from app.config import LEADER_CODE_TO_ZH
from app.database import get_conn
from app.models import PieExportRequest


def _configure_cjk_font() -> None:
    from app.config import BASE_DIR
    bundled_font = BASE_DIR / "assets" / "SimHei.ttf"
    if bundled_font.exists():
        font_manager.fontManager.addfont(str(bundled_font))
    preferred = [
        "SimHei", "Noto Sans CJK SC", "Noto Serif CJK SC", "PingFang SC",
        "Microsoft YaHei", "WenQuanYi Micro Hei", "DejaVu Sans",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    chosen = [name for name in preferred if name in available]
    if chosen:
        plt.rcParams["font.sans-serif"] = chosen + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def get_overview_analytics(
    season_id: Optional[str] = None,
    leader: Optional[str] = None,
    group_name: Optional[str] = None,
) -> dict[str, Any]:
    sql = "SELECT * FROM deck_records WHERE 1=1"
    params: list[Any] = []
    if season_id and season_id != "all":
        sql += " AND season_id = ?"
        params.append(season_id)
    if leader and leader != "all":
        sql += " AND leader = ?"
        params.append(leader)
    if group_name and group_name != "all":
        sql += " AND group_name = ?"
        params.append(group_name)

    with get_conn() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
        seasons = [r["season_id"] for r in conn.execute("SELECT DISTINCT season_id FROM deck_records ORDER BY season_id DESC").fetchall()]
        card_count = conn.execute("SELECT COUNT(*) AS c FROM cards").fetchone()["c"]
        template_ready = conn.execute("SELECT COUNT(*) AS c FROM cards WHERE has_templates = 1").fetchone()["c"]
        rule_count = conn.execute("SELECT COUNT(*) AS c FROM archetype_rules").fetchone()["c"]

    total = len(rows)
    leader_counter: Counter[str] = Counter()
    archetype_counter: Counter[str] = Counter()
    date_counter: Counter[str] = Counter()
    author_counter: Counter[str] = Counter()
    archetype_leader_map: dict[str, str] = {}

    for r in rows:
        ld = r["leader"]
        arch = r["archetype_name"] or "未分类"
        leader_counter[ld] += 1
        archetype_counter[arch] += 1
        archetype_leader_map.setdefault(arch, ld)
        date_counter[r["record_date"]] += 1
        if r["author"]:
            author_counter[r["author"]] += 1

    leader_distribution = [
        {
            "leader": ld,
            "name": LEADER_CODE_TO_ZH.get(ld, ld),
            "count": cnt,
            "percent": round(cnt / total * 100, 2) if total else 0.0,
        }
        for ld, cnt in leader_counter.most_common()
    ]

    archetype_distribution = [
        {
            "name": arch,
            "leader": archetype_leader_map.get(arch, "C"),
            "leader_zh": LEADER_CODE_TO_ZH.get(archetype_leader_map.get(arch, "C"), "其他"),
            "count": cnt,
            "percent": round(cnt / total * 100, 2) if total else 0.0,
        }
        for arch, cnt in archetype_counter.most_common()
    ]

    daily_trend = [
        {"date": d, "count": c}
        for d, c in sorted(date_counter.items())
    ]

    top_players = [
        {"author": a, "count": c}
        for a, c in author_counter.most_common(12)
    ]

    classified_count = sum(cnt for arch, cnt in archetype_counter.items() if arch not in ("未分类", "无效图片"))

    return {
        "kpis": {
            "total_records": total,
            "classified_records": classified_count,
            "classified_rate": round(classified_count / total * 100, 2) if total else 0.0,
            "unique_players": len(author_counter),
            "unique_archetypes": len([a for a in archetype_counter if a not in ("未分类", "无效图片")]),
            "card_library_count": card_count,
            "template_ready_count": template_ready,
            "rule_count": rule_count,
        },
        "available_seasons": seasons,
        "leader_distribution": leader_distribution,
        "archetype_distribution": archetype_distribution,
        "daily_trend": daily_trend,
        "top_players": top_players,
    }


def get_player_retention_analytics(
    prev_season: str,
    curr_season: str,
) -> dict[str, Any]:
    """
    原 SVCardRecog/util/processResult.py + analysis.py 的完整 SQL 化升级版：
    统计跨弹活跃玩家、连续活跃占比、多次上传玩家、同弹重复上传相同卡组玩家、专精玩家榜。
    """
    with get_conn() as conn:
        prev_rows = conn.execute(
            "SELECT author, archetype_name FROM deck_records WHERE season_id = ? AND author != ''",
            (prev_season,),
        ).fetchall()
        curr_rows = conn.execute(
            "SELECT author, archetype_name, leader FROM deck_records WHERE season_id = ? AND author != ''",
            (curr_season,),
        ).fetchall()

    prev_users: dict[str, Counter[str]] = defaultdict(Counter)
    for r in prev_rows:
        prev_users[r["author"]][r["archetype_name"] or "未分类"] += 1

    curr_users: dict[str, Counter[str]] = defaultdict(Counter)
    curr_leaders: dict[str, Counter[str]] = defaultdict(Counter)
    for r in curr_rows:
        curr_users[r["author"]][r["archetype_name"] or "未分类"] += 1
        curr_leaders[r["author"]][r["leader"]] += 1

    total_curr_users = len(curr_users)
    returning_users = [u for u in curr_users if u in prev_users]
    hyperactive_users = [u for u, decks in curr_users.items() if sum(decks.values()) > 1]
    same_deck_repeat_users = [u for u, decks in curr_users.items() if any(v > 1 for v in decks.values())]
    cross_season_same_deck_users = [
        u for u in returning_users
        if set(curr_users[u].keys()) & set(prev_users[u].keys())
    ]

    leaderboard = []
    for author, decks in sorted(curr_users.items(), key=lambda kv: sum(kv[1].values()), reverse=True)[:30]:
        total_uploads = sum(decks.values())
        fav_deck, fav_cnt = decks.most_common(1)[0]
        fav_leader = curr_leaders[author].most_common(1)[0][0]
        leaderboard.append(
            {
                "author": author,
                "uploads": total_uploads,
                "returning": author in prev_users,
                "prev_uploads": sum(prev_users[author].values()) if author in prev_users else 0,
                "favorite_deck": fav_deck,
                "favorite_deck_count": fav_cnt,
                "favorite_leader": LEADER_CODE_TO_ZH.get(fav_leader, fav_leader),
                "deck_breakdown": dict(decks),
            }
        )

    def pct(n: int, d: int) -> float:
        return round(n / d * 100, 2) if d else 0.0

    return {
        "prev_season": prev_season,
        "curr_season": curr_season,
        "prev_total_users": len(prev_users),
        "curr_total_users": total_curr_users,
        "returning_user_count": len(returning_users),
        "returning_user_rate": pct(len(returning_users), total_curr_users),
        "hyperactive_user_count": len(hyperactive_users),
        "hyperactive_user_rate": pct(len(hyperactive_users), total_curr_users),
        "same_deck_repeat_count": len(same_deck_repeat_users),
        "same_deck_repeat_rate": pct(len(same_deck_repeat_users), total_curr_users),
        "cross_season_same_deck_count": len(cross_season_same_deck_users),
        "cross_season_same_deck_rate": pct(len(cross_season_same_deck_users), max(1, len(returning_users))),
        "leaderboard": leaderboard,
    }


def render_pie_chart_png(req: PieExportRequest) -> bytes:
    """后端高清卡组饼图导出（Matplotlib 300 DPI PNG，支持主题色板与小占比自动合并）。"""
    _configure_cjk_font()
    overview = get_overview_analytics(season_id=req.season_id, leader=req.leader)
    raw_items = (
        overview["leader_distribution"]
        if req.group_by == "leader"
        else overview["archetype_distribution"]
    )
    total = sum(x["count"] for x in raw_items)
    if total == 0:
        raw_items = [{"name": "暂无数据", "count": 1, "percent": 100.0}]
        total = 1

    # 合并低于阈值的长尾卡组为「其他」
    merged: list[dict[str, Any]] = []
    other_cnt = 0
    for item in raw_items:
        p = item["count"] / total * 100.0
        if p < req.min_percent_merge and len(raw_items) > 6:
            other_cnt += item["count"]
        else:
            merged.append(item)
    if other_cnt > 0:
        merged.append({"name": "其他小众卡组", "count": other_cnt, "percent": round(other_cnt / total * 100.0, 2)})

    palette = req.theme_palette or [
        "#237a57", "#2b6cb0", "#c95e20", "#6e3cc9", "#d44874",
        "#9e3328", "#0ea5a4", "#d4a24c", "#4f46e5", "#57685b",
    ]
    colors = [palette[i % len(palette)] for i in range(len(merged))]

    bg_color = "#101422" if req.dark_mode else "#faf8f4"
    fg_color = "#e8eefc" if req.dark_mode else "#1f2937"
    sub_color = "#9bb0d3" if req.dark_mode else "#5b6575"

    fig = plt.figure(figsize=(req.width / 150.0, req.height / 150.0), dpi=180, facecolor=bg_color)
    ax = fig.add_axes([0.05, 0.08, 0.56, 0.78], facecolor=bg_color)

    values = [x["count"] for x in merged]
    wedges, _ = ax.pie(
        values,
        colors=colors,
        startangle=140,
        counterclock=False,
        wedgeprops={"linewidth": 2.0, "edgecolor": bg_color, "width": 0.52},
    )

    ax.text(0, 0.07, f"{total}", ha="center", va="center", fontsize=24, fontweight="bold", color=fg_color)
    ax.text(0, -0.11, "总计卡组样本", ha="center", va="center", fontsize=10, color=sub_color)

    legend_labels = [
        f"{x['name']}   {x['count']} ({x['count'] / total * 100:.1f}%)"
        for x in merged
    ]
    leg = fig.legend(
        wedges,
        legend_labels,
        loc="center left",
        bbox_to_anchor=(0.63, 0.47),
        frameon=False,
        fontsize=10.5,
        labelspacing=0.95,
    )
    for txt in leg.get_texts():
        txt.set_color(fg_color)

    title_text = req.title or (
        f"ShadowWins 卡组环境占比饼图"
        + (f" · 卡包 {req.season_id}" if req.season_id and req.season_id != "all" else "")
    )
    fig.suptitle(title_text, x=0.05, y=0.94, ha="left", fontsize=17, fontweight="bold", color=fg_color)
    fig.text(0.05, 0.895, "Generated by ShadowWins Studio · Shadowverse: Worlds Beyond Meta Analytics", fontsize=9.5, color=sub_color)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=bg_color)
    plt.close(fig)
    return buf.getvalue()
