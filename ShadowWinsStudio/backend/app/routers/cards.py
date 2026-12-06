from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Response

from app.database import get_conn, get_setting
from app.models import BuildTemplatesRequest, CardImportRequest, SyncSvwbRequest
from app.services.card_processor import build_templates_for_cards
from app.services.svwbmeta import fetch_or_cache_card_image, sync_from_svwbmeta, upsert_cards

router = APIRouter(prefix="/api/cards", tags=["cards"])


@router.get("")
def list_cards(
    leader: Optional[str] = Query(default=None, description="支持逗号分隔多选，如 E,C"),
    card_type: Optional[str] = Query(default=None, description="支持逗号分隔多选，如 minion,spell"),
    rarity: Optional[str] = Query(default=None, description="支持逗号分隔多选，如 Legendary,Gold"),
    expansion: Optional[str] = Query(default=None, description="卡包名"),
    costs: Optional[str] = Query(default=None, description="精确费用多选，逗号分隔，如 2,3,10+"),
    min_cost: Optional[int] = Query(default=None, ge=0),
    max_cost: Optional[int] = Query(default=None, ge=0),
    q: Optional[str] = Query(default=None),
    template_status: Optional[str] = Query(default=None, description="all | ready | missing"),
    only_with_image: bool = Query(default=False),
    only_with_templates: bool = Query(default=False),
    sort_by: str = Query(default="cost_asc", description="cost_asc | cost_desc | rarity_desc | name_asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=48, ge=12, le=200),
):
    sql = "SELECT * FROM cards WHERE 1=1"
    params: list = []

    if leader and leader != "all":
        vals = [v.strip() for v in leader.split(",") if v.strip()]
        if vals:
            sql += f" AND leader IN ({','.join('?' for _ in vals)})"
            params.extend(vals)

    if card_type and card_type != "all":
        vals = [v.strip() for v in card_type.split(",") if v.strip()]
        if vals:
            sql += f" AND card_type IN ({','.join('?' for _ in vals)})"
            params.extend(vals)

    if rarity and rarity != "all":
        vals = [v.strip() for v in rarity.split(",") if v.strip()]
        if vals:
            sql += f" AND rarity IN ({','.join('?' for _ in vals)})"
            params.extend(vals)

    if expansion and expansion != "all":
        sql += " AND expansion = ?"
        params.append(expansion)

    if costs:
        cost_clauses = []
        for token in [t.strip() for t in costs.split(",") if t.strip()]:
            if token.endswith("+"):
                try:
                    n = int(token[:-1])
                    cost_clauses.append("cost >= ?")
                    params.append(n)
                except ValueError:
                    pass
            else:
                try:
                    n = int(token)
                    cost_clauses.append("cost = ?")
                    params.append(n)
                except ValueError:
                    pass
        if cost_clauses:
            sql += f" AND ({' OR '.join(cost_clauses)})"

    if min_cost is not None:
        sql += " AND cost >= ?"
        params.append(min_cost)
    if max_cost is not None:
        sql += " AND cost <= ?"
        params.append(max_cost)

    if only_with_templates or template_status == "ready":
        sql += " AND has_templates = 1"
    elif template_status == "missing":
        sql += " AND has_templates = 0"

    if only_with_image:
        sql += " AND image_url != ''"

    if q:
        like = f"%{q.strip()}%"
        sql += " AND (name LIKE ? OR name_en LIKE ? OR name_jp LIKE ? OR card_id LIKE ? OR expansion LIKE ?)"
        params.extend([like, like, like, like, like])

    order_map = {
        "cost_asc": "cost ASC, name ASC",
        "cost_desc": "cost DESC, name ASC",
        "rarity_desc": "CASE rarity WHEN 'Legendary' THEN 4 WHEN 'Gold' THEN 3 WHEN 'Silver' THEN 2 ELSE 1 END DESC, cost ASC, name ASC",
        "name_asc": "name ASC, cost ASC",
    }
    where_sql = sql
    sql += f" ORDER BY {order_map.get(sort_by, 'cost ASC, name ASC')} LIMIT ? OFFSET ?"
    params_page = list(params) + [page_size, max(0, page - 1) * page_size]

    with get_conn() as conn:
        total = conn.execute(
            where_sql.replace("SELECT * FROM cards", "SELECT COUNT(*) AS c FROM cards", 1),
            tuple(params),
        ).fetchone()["c"]
        rows = conn.execute(sql, tuple(params_page)).fetchall()
        expansions = [
            r["expansion"]
            for r in conn.execute("SELECT DISTINCT expansion FROM cards WHERE expansion != '' ORDER BY expansion DESC").fetchall()
        ]
        rarities = [
            r["rarity"]
            for r in conn.execute("SELECT DISTINCT rarity FROM cards WHERE rarity != '' ORDER BY rarity ASC").fetchall()
        ]

    items = [
        {
            "card_id": r["card_id"],
            "name": r["name"],
            "name_en": r["name_en"],
            "name_jp": r["name_jp"],
            "leader": r["leader"],
            "card_type": r["card_type"],
            "cost": r["cost"],
            "rarity": r["rarity"],
            "expansion": r["expansion"],
            "image_url": r["image_url"],
            "local_image_path": r["local_image_path"],
            "has_templates": bool(r["has_templates"]),
            "template_count": r["template_count"],
            "source": r["source"],
        }
        for r in rows
    ]
    return {
        "cards": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "expansions": expansions,
        "rarities": rarities,
    }


@router.post("/sync")
async def sync_cards(req: SyncSvwbRequest):
    proxy = req.proxy or get_setting("proxy")
    return await sync_from_svwbmeta(url=req.url, proxy=proxy)


@router.post("/import")
def import_cards(req: CardImportRequest):
    saved = upsert_cards(req.cards, replace_existing=req.replace_existing, clear_starter=True)
    return {"ok": True, "imported": saved}


@router.delete("/clear")
def clear_cards(only_starter: bool = Query(default=False)):
    with get_conn() as conn:
        if only_starter:
            cur = conn.execute("DELETE FROM cards WHERE source = 'starter'")
        else:
            cur = conn.execute("DELETE FROM cards")
    return {"ok": True, "deleted": cur.rowcount}


@router.post("/build-templates")
async def build_templates(req: BuildTemplatesRequest):
    proxy = req.proxy or get_setting("proxy")
    result = await build_templates_for_cards(
        card_ids=req.card_ids,
        proxy=proxy,
        force_rebuild=req.force_rebuild,
    )
    return {"ok": True, **result}


@router.get("/image-proxy")
async def proxy_card_image(url: str = Query(..., min_length=8)):
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="无效的图片 URL")
    proxy = get_setting("proxy")
    try:
        content, content_type = await fetch_or_cache_card_image(url, proxy=proxy)
        return Response(
            content=content,
            media_type=content_type,
            headers={"Cache-Control": "public, max-age=86400"},
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"拉取卡图失败: {e}")
