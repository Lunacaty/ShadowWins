from __future__ import annotations

import io
import json
import math
from collections import Counter, defaultdict
from typing import Any, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from app.config import BASE_DIR, LEADER_CODE_TO_ZH
from app.database import get_conn
from app.models import PieExportRequest


def _configure_cjk_font() -> None:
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


def list_scrape_batches(season_id: Optional[str] = None) -> list[dict[str, Any]]:
    """列出各次连胜采集（scrape_jobs）作为可选批次；同一卡包可有多批次（不同查询日期）。"""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT job_id, status, params_json, total_records, diamond_records, created_at, updated_at
            FROM scrape_jobs
            WHERE total_records > 0 AND job_id != 'seed_demo'
            ORDER BY created_at DESC
            """
        ).fetchall()

    batches: list[dict[str, Any]] = []
    for r in rows:
        try:
            params = json.loads(r["params_json"] or "{}")
        except Exception:
            params = {}
        sid = str(params.get("season_id") or "")
        if season_id and season_id != "all" and sid != season_id:
            continue
        start = str(params.get("start_date") or "")
        end = str(params.get("end_date") or "")
        mp = str(params.get("mp") or "")
        group = str(params.get("group") or "")
        streak = str(params.get("more") or "")
        span = f"{start} ~ {end}" if start and end else (start or end)
        label = span or f"任务 {r['job_id'][:8]}"
        extra = " / ".join(x for x in (mp, group, f"连胜{streak}" if streak else "") if x)
        if extra:
            label += f" · {extra}"
        label += f" · {r['total_records']} 条 · {str(r['created_at'])[:16].replace('T', ' ')}"
        batches.append({
            "job_id": r["job_id"],
            "season_id": sid,
            "status": r["status"],
            "start_date": start,
            "end_date": end,
            "mp": mp,
            "group": group,
            "win_streak": streak,
            "total_records": r["total_records"],
            "diamond_records": r["diamond_records"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "label": label,
        })
    return batches


def get_overview_analytics(
    season_id: Optional[str] = None,
    leader: Optional[str] = None,
    group_name: Optional[str] = None,
    job_id: Optional[str] = None,
) -> dict[str, Any]:
    sql = "SELECT * FROM deck_records WHERE 1=1"
    params: list[Any] = []
    if season_id and season_id != "all":
        sql += " AND season_id = ?"
        params.append(season_id)
    if job_id and job_id != "all":
        sql += " AND job_id = ?"
        params.append(job_id)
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

    daily_trend = [{"date": d, "count": c} for d, c in sorted(date_counter.items())]
    top_players = [{"author": a, "count": c} for a, c in author_counter.most_common(12)]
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
        "available_batches": list_scrape_batches(season_id),
        "active_batch": job_id or "all",
        "leader_distribution": leader_distribution,
        "archetype_distribution": archetype_distribution,
        "daily_trend": daily_trend,
        "top_players": top_players,
    }


def get_player_retention_analytics(prev_season: str, curr_season: str) -> dict[str, Any]:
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
        u for u in returning_users if set(curr_users[u].keys()) & set(prev_users[u].keys())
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


def _relax_y_positions(items: list[dict[str, Any]], min_gap: float = 0.16, y_min: float = -1.25, y_max: float = 1.25) -> None:
    items.sort(key=lambda x: x["ty"])
    for i in range(1, len(items)):
        if items[i]["ty"] - items[i - 1]["ty"] < min_gap:
            items[i]["ty"] = items[i - 1]["ty"] + min_gap
    # 若超出顶部则整体回压
    if items and items[-1]["ty"] > y_max:
        shift = items[-1]["ty"] - y_max
        for it in items:
            it["ty"] -= shift
        for i in range(len(items) - 2, -1, -1):
            if items[i + 1]["ty"] - items[i]["ty"] < min_gap:
                items[i]["ty"] = items[i + 1]["ty"] - min_gap
    for it in items:
        it["ty"] = max(y_min, min(y_max, it["ty"]))


def render_pie_chart_png(req: PieExportRequest) -> bytes:
    """后端 300 DPI 高清饼图导出：采用饼周辐射引线标注，每块直接连线指向外周卡组名与占比。"""
    _configure_cjk_font()
    overview = get_overview_analytics(season_id=req.season_id, leader=req.leader, job_id=req.job_id)
    raw_items = (
        overview["leader_distribution"]
        if req.group_by == "leader"
        else overview["archetype_distribution"]
    )
    total = sum(x["count"] for x in raw_items)
    if total == 0:
        raw_items = [{"name": "暂无数据", "count": 1, "percent": 100.0}]
        total = 1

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

    fig = plt.figure(figsize=(req.width / 140.0, req.height / 140.0), dpi=200, facecolor=bg_color)
    ax = fig.add_axes([0.04, 0.04, 0.92, 0.82], facecolor=bg_color)
    ax.set_xlim(-2.35, 2.35)
    ax.set_ylim(-1.42, 1.42)
    ax.set_aspect("equal")
    ax.axis("off")

    values = [x["count"] for x in merged]
    wedges, _ = ax.pie(
        values,
        radius=0.88,
        colors=colors,
        startangle=140,
        counterclock=False,
        wedgeprops={"linewidth": 2.0, "edgecolor": bg_color, "width": 0.44},
    )

    ax.text(0, 0.07, f"{total}", ha="center", va="center", fontsize=22, fontweight="bold", color=fg_color)
    ax.text(0, -0.10, "总计样本", ha="center", va="center", fontsize=9.5, color=sub_color)

    left_labels: list[dict[str, Any]] = []
    right_labels: list[dict[str, Any]] = []
    for idx, (wedge, item) in enumerate(zip(wedges, merged)):
        ang = (wedge.theta1 + wedge.theta2) / 2.0
        rad = math.radians(ang)
        x0, y0 = 0.89 * math.cos(rad), 0.89 * math.sin(rad)
        xk, yk = 1.07 * math.cos(rad), 1.07 * math.sin(rad)
        side = "right" if math.cos(rad) >= 0 else "left"
        pct = item["count"] / total * 100.0
        entry = {
            "x0": x0, "y0": y0, "xk": xk, "yk": yk, "ty": yk,
            "side": side, "color": colors[idx],
            "label": f"{item['name']}  {item['count']} ({pct:.1f}%)",
        }
        (right_labels if side == "right" else left_labels).append(entry)

    _relax_y_positions(left_labels)
    _relax_y_positions(right_labels)

    for entry in left_labels + right_labels:
        is_right = entry["side"] == "right"
        tx = 1.32 if is_right else -1.32
        ha = "left" if is_right else "right"
        ax.plot(
            [entry["x0"], entry["xk"], tx],
            [entry["y0"], entry["ty"], entry["ty"]],
            color=entry["color"],
            linewidth=1.6,
            alpha=0.9,
        )
        ax.scatter([tx], [entry["ty"]], s=26, color=entry["color"], zorder=5)
        ax.text(
            tx + (0.06 if is_right else -0.06),
            entry["ty"],
            entry["label"],
            ha=ha,
            va="center",
            fontsize=10.0,
            fontweight="bold",
            color=fg_color,
        )

    title_text = req.title or (
        "ShadowWins 卡组环境占比饼图"
        + (f" · 卡包 {req.season_id}" if req.season_id and req.season_id != "all" else "")
    )
    fig.suptitle(title_text, x=0.5, y=0.95, ha="center", fontsize=16.5, fontweight="bold", color=fg_color)
    fig.text(0.5, 0.905, "Generated by ShadowWins Studio · Shadowverse: Worlds Beyond Meta Analytics", ha="center", fontsize=9, color=sub_color)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=bg_color)
    plt.close(fig)
    return buf.getvalue()
