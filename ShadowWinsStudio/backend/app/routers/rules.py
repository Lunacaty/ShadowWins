from __future__ import annotations

import json
from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.database import get_conn, utc_now_iso
from app.models import ArchetypeRuleIn
from app.services.classifier import load_rules, seed_default_season67_rules

router = APIRouter(prefix="/api/rules", tags=["rules"])


@router.get("")
def list_rules(
    season_id: Optional[str] = Query(default=None),
    leader: Optional[str] = Query(default=None),
):
    rules = load_rules(
        season_id=None if season_id in (None, "", "all") else season_id,
        leader=None if leader in (None, "", "all") else leader,
    )
    return {"rules": rules, "total": len(rules)}


@router.post("")
def create_rule(req: ArchetypeRuleIn):
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO archetype_rules (
                season_id, leader, archetype_name, priority,
                condition_groups_json, key_card_ids_json, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.season_id,
                req.leader,
                req.archetype_name.strip(),
                req.priority,
                json.dumps([g.model_dump() for g in req.condition_groups], ensure_ascii=False),
                json.dumps(req.key_card_ids, ensure_ascii=False),
                req.notes,
                now,
                now,
            ),
        )
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id}


@router.put("/{rule_id}")
def update_rule(rule_id: int, req: ArchetypeRuleIn):
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE archetype_rules
            SET season_id = ?, leader = ?, archetype_name = ?, priority = ?,
                condition_groups_json = ?, key_card_ids_json = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                req.season_id,
                req.leader,
                req.archetype_name.strip(),
                req.priority,
                json.dumps([g.model_dump() for g in req.condition_groups], ensure_ascii=False),
                json.dumps(req.key_card_ids, ensure_ascii=False),
                req.notes,
                now,
                rule_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="规则不存在")
    return {"ok": True, "id": rule_id}


@router.delete("/{rule_id}")
def delete_rule(rule_id: int):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM archetype_rules WHERE id = ?", (rule_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="规则不存在")
    return {"ok": True}


@router.post("/seed-season67")
def seed_season67():
    inserted = seed_default_season67_rules()
    return {"ok": True, "inserted": inserted}
