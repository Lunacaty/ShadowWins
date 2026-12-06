from __future__ import annotations

import asyncio
import json
from fastapi import APIRouter, HTTPException

from app.database import get_conn, get_setting
from app.models import ScrapeJobCreate
from app.services.scraper import cancel_scrape_job, create_scrape_job, run_scrape_job

router = APIRouter(prefix="/api/scraper", tags=["scraper"])


@router.post("/jobs")
async def start_scrape_job(req: ScrapeJobCreate):
    if not req.proxy:
        saved_proxy = get_setting("proxy")
        if saved_proxy:
            req.proxy = saved_proxy
    try:
        meta = create_scrape_job(req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    asyncio.create_task(run_scrape_job(meta["job_id"], req))
    return {"ok": True, **meta}


@router.get("/jobs")
def list_scrape_jobs():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM scrape_jobs ORDER BY created_at DESC LIMIT 30").fetchall()
    jobs = []
    for r in rows:
        jobs.append(
            {
                "job_id": r["job_id"],
                "status": r["status"],
                "params": json.loads(r["params_json"] or "{}"),
                "progress": r["progress"],
                "total_records": r["total_records"],
                "diamond_records": r["diamond_records"],
                "logs": json.loads(r["logs_json"] or "[]"),
                "summary": json.loads(r["summary_json"] or "{}"),
                "error_message": r["error_message"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
        )
    return {"jobs": jobs}


@router.get("/jobs/{job_id}")
def get_scrape_job(job_id: str):
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM scrape_jobs WHERE job_id = ?", (job_id,)).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="采集任务不存在")
    return {
        "job_id": r["job_id"],
        "status": r["status"],
        "params": json.loads(r["params_json"] or "{}"),
        "progress": r["progress"],
        "total_records": r["total_records"],
        "diamond_records": r["diamond_records"],
        "logs": json.loads(r["logs_json"] or "[]"),
        "summary": json.loads(r["summary_json"] or "{}"),
        "error_message": r["error_message"],
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
    }


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    cancel_scrape_job(job_id)
    return {"ok": True}
