from __future__ import annotations

import json
from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile

from app.database import get_conn
from app.models import DeckCorrectionRequest, RecognitionRunRequest
from app.services.recognizer import batch_recognize_records, recognize_single_image_bytes

router = APIRouter(prefix="/api/recognition", tags=["recognition"])


@router.post("/run")
def run_batch_recognition(req: RecognitionRunRequest):
    result = batch_recognize_records(
        job_id=req.job_id,
        season_id=req.season_id,
        threshold=req.threshold,
        only_unclassified=req.only_unclassified,
    )
    return {"ok": True, **result}


@router.post("/test-image")
async def test_single_image(
    file: UploadFile = File(...),
    leader: str = Form("W"),
    season_id: str = Form("67"),
    threshold: float = Form(0.75),
):
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="上传文件为空")
    return recognize_single_image_bytes(raw, leader=leader, season_id=season_id, threshold=threshold)


@router.get("/records")
def list_deck_records(
    season_id: Optional[str] = Query(default=None),
    leader: Optional[str] = Query(default=None),
    archetype: Optional[str] = Query(default=None),
    limit: int = Query(default=60, ge=1, le=300),
):
    sql = "SELECT * FROM deck_records WHERE 1=1"
    params = []
    if season_id and season_id != "all":
        sql += " AND season_id = ?"
        params.append(season_id)
    if leader and leader != "all":
        sql += " AND leader = ?"
        params.append(leader)
    if archetype and archetype != "all":
        sql += " AND archetype_name = ?"
        params.append(archetype)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)

    with get_conn() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()

    items = [
        {
            "id": r["id"],
            "job_id": r["job_id"],
            "season_id": r["season_id"],
            "leader": r["leader"],
            "group_name": r["group_name"],
            "mp": r["mp"],
            "win_streak": r["win_streak"],
            "record_date": r["record_date"],
            "author": r["author"],
            "image_urls": json.loads(r["image_urls_json"] or "[]"),
            "local_image_paths": json.loads(r["local_image_paths_json"] or "[]"),
            "recognized_cards": json.loads(r["recognized_cards_json"] or "[]"),
            "archetype_name": r["archetype_name"],
            "confidence": r["confidence"],
            "verified": bool(r["verified"]),
        }
        for r in rows
    ]
    return {"records": items, "total": len(items)}


@router.patch("/records/{record_id}")
def correct_deck_record(record_id: int, req: DeckCorrectionRequest):
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE deck_records SET archetype_name = ?, verified = ? WHERE id = ?",
            (req.archetype_name.strip(), 1 if req.verified else 0, record_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="卡组记录不存在")
    return {"ok": True}


@router.post("/reset")
def reset_classifications(season_id: str = Query("67")):
    """对应原 SVCardRecog/util/return_deck.py：一键重置指定卡包的识别结果以重新分类。"""
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE deck_records SET archetype_name = '未分类', recognized_cards_json = '[]', confidence = 0.0, verified = 0 WHERE season_id = ?",
            (season_id,),
        )
    return {"ok": True, "reset_count": cur.rowcount}
