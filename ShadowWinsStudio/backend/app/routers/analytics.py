from __future__ import annotations

import csv
import io
import json
from typing import Optional
from fastapi import APIRouter, Query, Response

from app.database import get_conn
from app.models import PieExportRequest
from app.services.analytics import (
    get_overview_analytics,
    get_player_retention_analytics,
    render_pie_chart_png,
)
from app.services.seed_data import seed_starter_workspace

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
def overview(
    season_id: Optional[str] = Query(default=None),
    leader: Optional[str] = Query(default=None),
    group_name: Optional[str] = Query(default=None),
    job_id: Optional[str] = Query(default=None),
):
    return get_overview_analytics(season_id=season_id, leader=leader, group_name=group_name, job_id=job_id)


@router.get("/retention")
def retention(
    prev_season: str = Query("66"),
    curr_season: str = Query("67"),
):
    return get_player_retention_analytics(prev_season=prev_season, curr_season=curr_season)


@router.post("/export-pie")
def export_pie_png(req: PieExportRequest):
    png_bytes = render_pie_chart_png(req)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": 'attachment; filename="shadowwins_deck_pie.png"'},
    )


@router.get("/export-csv")
def export_csv(
    season_id: Optional[str] = Query(default=None),
    job_id: Optional[str] = Query(default=None),
):
    sql = "SELECT season_id, record_date, leader, group_name, mp, win_streak, author, archetype_name, confidence, recognized_cards_json FROM deck_records WHERE 1=1"
    params = []
    if season_id and season_id != "all":
        sql += " AND season_id = ?"
        params.append(season_id)
    if job_id and job_id != "all":
        sql += " AND job_id = ?"
        params.append(job_id)
    sql += " ORDER BY record_date DESC, id DESC"

    with get_conn() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["卡包ID", "日期", "职业", "分组", "段位", "连胜", "玩家", "卡组分类", "置信度", "识别卡牌"])
    for r in rows:
        cards = ", ".join(json.loads(r["recognized_cards_json"] or "[]"))
        writer.writerow([
            r["season_id"], r["record_date"], r["leader"], r["group_name"],
            r["mp"], r["win_streak"], r["author"], r["archetype_name"], r["confidence"], cards,
        ])

    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="shadowwins_records.csv"'},
    )


@router.post("/seed-demo")
def seed_demo():
    result = seed_starter_workspace()
    return {"ok": True, **result}


@router.delete("/clear-demo")
def clear_demo():
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM deck_records WHERE job_id = 'seed_demo'")
    return {"ok": True, "deleted": cur.rowcount}
