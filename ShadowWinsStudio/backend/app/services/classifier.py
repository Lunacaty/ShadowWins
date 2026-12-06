from __future__ import annotations

import json
from typing import Any

from app.database import get_conn, utc_now_iso


def _normalize_condition_groups(raw_groups: Any) -> list[dict[str, list[str]]]:
    if not isinstance(raw_groups, list):
        return []
    normalized: list[dict[str, list[str]]] = []
    for g in raw_groups:
        if not isinstance(g, dict):
            continue
        req = g.get("require_all")
        exc = g.get("exclude_any")
        normalized.append(
            {
                "require_all": [str(x).strip() for x in (req if isinstance(req, list) else []) if str(x).strip()],
                "exclude_any": [str(x).strip() for x in (exc if isinstance(exc, list) else []) if str(x).strip()],
            }
        )
    return normalized


def load_rules(season_id: str | None = None, leader: str | None = None) -> list[dict[str, Any]]:
    query = "SELECT * FROM archetype_rules WHERE 1=1"
    params: list[Any] = []
    if season_id:
        query += " AND season_id = ?"
        params.append(season_id)
    if leader:
        query += " AND leader = ?"
        params.append(leader)
    query += " ORDER BY priority ASC, id ASC"

    with get_conn() as conn:
        rows = conn.execute(query, tuple(params)).fetchall()

    results = []
    for r in rows:
        try:
            raw_groups = json.loads(r["condition_groups_json"] or "[]")
        except Exception:
            raw_groups = []
        try:
            raw_ids = json.loads(r["key_card_ids_json"] or "[]")
        except Exception:
            raw_ids = []

        results.append(
            {
                "id": r["id"],
                "season_id": r["season_id"],
                "leader": r["leader"],
                "archetype_name": r["archetype_name"],
                "priority": r["priority"],
                "condition_groups": _normalize_condition_groups(raw_groups),
                "key_card_ids": raw_ids if isinstance(raw_ids, list) else [],
                "notes": r["notes"] or "",
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
        )
    return results


def classify_deck(recognized_cards: set[str] | list[str], leader: str, season_id: str) -> str:
    """
    基于数据库可视化规则引擎对卡组进行分类（取代原 classifier61~67.py 的硬编码）。
    规则按 priority 升序执行：
    - 每条规则包含多个 condition_groups（组间 OR）
    - 每个组包含 require_all（全部命中 AND）与 exclude_any（命中任一则排除）
    - 若某条规则 condition_groups 为空，则作为该职业默认兜底卡组。
    """
    card_set = {c.strip() for c in recognized_cards if c and c.strip()}
    if not card_set:
        return "无效图片"

    rules = load_rules(season_id=season_id, leader=leader)
    if not rules:
        rules = load_rules(leader=leader)

    fallback_name = "其他"
    for rule in rules:
        groups = rule.get("condition_groups", [])
        if not groups:
            fallback_name = rule["archetype_name"]
            continue

        matched_rule = False
        for grp in groups:
            req_all = [x.strip() for x in grp.get("require_all", []) if x and x.strip()]
            exc_any = [x.strip() for x in grp.get("exclude_any", []) if x and x.strip()]
            if not req_all and not exc_any:
                fallback_name = rule["archetype_name"]
                continue
            all_present = all(c in card_set for c in req_all)
            none_excluded = not any(c in card_set for c in exc_any)
            if all_present and none_excluded:
                matched_rule = True
                break

        if matched_rule:
            return rule["archetype_name"]

    return fallback_name


def seed_default_season67_rules() -> int:
    """将原 SVCardRecog/util/classify/season/classifier67.py 规则无损迁移（确保每个条件组均包含 exclude_any）。"""
    presets = [
        ("67", "E", "进化妖", 10, [{"require_all": ["圣德芬"], "exclude_any": []}, {"require_all": ["天枪", "歌迷姐"], "exclude_any": []}], "来自原 classifier67 妖精规则"),
        ("67", "W", "手法", 10, [{"require_all": ["脑控哥"], "exclude_any": []}, {"require_all": ["法小妹"], "exclude_any": []}], "来自原 classifier67 法师规则"),
        ("67", "W", "土法", 20, [{"require_all": ["地雷妹"], "exclude_any": []}], "来自原 classifier67 土法规则"),
        ("67", "R", "连协皇", 10, [{"require_all": ["雪豹"], "exclude_any": []}], "来自原 classifier67 皇家规则"),
        ("67", "D", "小风龙", 10, [{"require_all": ["小风"], "exclude_any": []}], "来自原 classifier67 龙族规则"),
        ("67", "D", "控龙", 20, [{"require_all": ["圣德芬", "男娘"], "exclude_any": []}], "修复原 classifier67 布尔表达式笔误"),
        ("67", "D", "跳费龙", 30, [{"require_all": ["蛇妹"], "exclude_any": []}], "来自原 classifier67 跳费龙规则"),
        ("67", "Nmr", "抉择梦", 10, [{"require_all": ["莎木"], "exclude_any": []}], ""),
        ("67", "Nmr", "验牌梦", 20, [{"require_all": ["验牌"], "exclude_any": []}], ""),
        ("67", "Nmr", "奥义梦", 30, [{"require_all": ["彼列"], "exclude_any": []}, {"require_all": ["圣德芬"], "exclude_any": []}], ""),
        ("67", "Nmr", "恋人梦", 40, [{"require_all": ["恋人"], "exclude_any": []}], ""),
        ("67", "Nmr", "快攻梦", 50, [{"require_all": ["艾瑟拉"], "exclude_any": []}], ""),
        ("67", "Nmr", "中速梦", 99, [], "梦魇默认兜底分类"),
        ("67", "Nm", "二妹鱼", 10, [{"require_all": ["魔丸"], "exclude_any": []}], ""),
        ("67", "Nm", "造物鱼", 20, [{"require_all": ["嘉欣"], "exclude_any": []}], ""),
        ("67", "Nm", "奥义鱼", 30, [{"require_all": ["圣德芬"], "exclude_any": []}], ""),
        ("67", "B", "纹章教", 10, [{"require_all": ["四哥"], "exclude_any": []}], ""),
        ("67", "B", "护符教", 20, [{"require_all": ["天书"], "exclude_any": []}, {"require_all": ["康蒂玛"], "exclude_any": []}], "修复原 classifier67 布尔表达式笔误"),
    ]
    now = utc_now_iso()
    inserted = 0
    with get_conn() as conn:
        for season_id, leader, name, prio, conds, notes in presets:
            exists = conn.execute(
                "SELECT id FROM archetype_rules WHERE season_id = ? AND leader = ? AND archetype_name = ?",
                (season_id, leader, name),
            ).fetchone()
            if exists:
                continue
            conn.execute(
                """
                INSERT INTO archetype_rules (
                    season_id, leader, archetype_name, priority,
                    condition_groups_json, key_card_ids_json, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, '[]', ?, ?, ?)
                """,
                (season_id, leader, name, prio, json.dumps(conds, ensure_ascii=False), notes, now, now),
            )
            inserted += 1
    return inserted
