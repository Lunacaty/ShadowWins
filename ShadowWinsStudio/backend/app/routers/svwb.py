from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.database import get_setting
from app.services.svwbmeta import (
    SVWB_CR_URL,
    SVWB_TIER_URL,
    list_cr_snapshots,
    list_tier_decks,
    sync_svwb_cr,
    sync_svwb_tier,
    upsert_cr_snapshots,
    upsert_tier_decks,
)

router = APIRouter(prefix="/api/svwb", tags=["svwb"])


class TierImportRequest(BaseModel):
    items: list[dict[str, Any]] = Field(default_factory=list)
    replace_all: bool = True


class CrImportRequest(BaseModel):
    items: list[dict[str, Any]] = Field(default_factory=list)
    snapshot_date: Optional[str] = None


@router.get("/tier")
def get_tiers():
    items = list_tier_decks()
    return {"items": items, "total": len(items)}


@router.post("/tier/sync")
async def sync_tiers(url: str = Query(default=SVWB_TIER_URL)):
    return await sync_svwb_tier(url=url, proxy=get_setting("proxy"))


@router.post("/tier/import")
def import_tiers(req: TierImportRequest):
    saved = upsert_tier_decks(req.items, replace_all=req.replace_all)
    return {"ok": True, "imported": saved}


@router.get("/cr")
def get_cr(snapshot_date: Optional[str] = Query(default=None)):
    return list_cr_snapshots(snapshot_date=snapshot_date)


@router.post("/cr/sync")
async def sync_cr(url: str = Query(default=SVWB_CR_URL)):
    return await sync_svwb_cr(url=url, proxy=get_setting("proxy"))


@router.post("/cr/import")
def import_cr(req: CrImportRequest):
    saved = upsert_cr_snapshots(req.items, snapshot_date=req.snapshot_date)
    return {"ok": True, "imported": saved}
