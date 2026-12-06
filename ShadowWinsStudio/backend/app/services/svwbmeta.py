from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import CARD_CACHE_DIR, DEFAULT_USER_AGENT, normalize_leader_code
from app.database import get_conn, utc_now_iso
from app.models import CardItem

SVWB_BASE_URL = "https://svwbmeta.com"
SVWB_CARDS_URL = "https://svwbmeta.com/cards"
SVWB_TIER_URL = "https://svwbmeta.com/tier"
SVWB_CR_URL = "https://svwbmeta.com/cr"
SVA_BASE_URL = "https://sva.hypd.asia"

CANDIDATE_CARD_ENDPOINTS_BY_HOST = {
    "svwbmeta.com": [
        "https://svwbmeta.com/api/cards",
        "https://svwbmeta.com/data/cards.json",
        "https://svwbmeta.com/cards.json",
        "https://svwbmeta.com/api/v1/cards",
    ],
    "sva.hypd.asia": [
        "https://sva.hypd.asia/api/cards",
        "https://sva.hypd.asia/data/cards.json",
        "https://sva.hypd.asia/cards.json",
        "https://sva.hypd.asia/api/v1/cards",
    ],
}


def _normalize_card_type(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    if s in ("2", "spell", "法术", "法術", "スペル"):
        return "spell"
    if s in ("3", "4", "amulet", "护符", "護符", "アミュレット"):
        return "amulet"
    return "minion"


def _normalize_rarity(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    if s in ("4", "legend", "legendary", "虹", "传说", "傳說", "レジェンド"):
        return "Legendary"
    if s in ("3", "gold", "金", "黄金", "黃金", "ゴールド"):
        return "Gold"
    if s in ("2", "silver", "银", "白银", "白銀", "シルバー"):
        return "Silver"
    return "Bronze"


def extract_cards_from_json_payload(payload: Any, base_url: str = SVWB_BASE_URL, source: str = "svwbmeta") -> list[CardItem]:
    """容错解析 svwbmeta.com 与 sva.hypd.asia 多种 JSON 结构。"""
    raw_list: list[dict[str, Any]] = []
    if isinstance(payload, list):
        raw_list = [x for x in payload if isinstance(x, dict)]
    elif isinstance(payload, dict):
        for key in ("cards", "data", "items", "list", "results", "records"):
            val = payload.get(key)
            if isinstance(val, list) and val and isinstance(val[0], dict):
                raw_list = val
                break
        if not raw_list and "props" in payload:
            page_props = payload.get("props", {}).get("pageProps", {})
            if isinstance(page_props, dict):
                return extract_cards_from_json_payload(page_props, base_url=base_url, source=source)

    items: list[CardItem] = []
    seen: set[str] = set()
    for idx, row in enumerate(raw_list):
        name = (
            row.get("name_zh")
            or row.get("name_cn")
            or row.get("name_tw")
            or row.get("zh_name")
            or row.get("cn_name")
            or row.get("name")
            or row.get("card_name")
            or row.get("title")
            or ""
        )
        name = str(name).strip()
        if not name:
            continue

        cid = str(row.get("card_id") or row.get("id") or row.get("code") or f"{source}_{idx}_{hashlib.md5(name.encode()).hexdigest()[:8]}")
        if cid in seen:
            continue
        seen.add(cid)

        img = (
            row.get("image_url")
            or row.get("image")
            or row.get("img")
            or row.get("img_url")
            or row.get("card_image")
            or row.get("art_url")
            or row.get("thumbnail")
            or row.get("pic")
            or ""
        )
        if img and not str(img).startswith("http"):
            img = urljoin(base_url, str(img))

        leader_raw = row.get("leader") or row.get("class") or row.get("craft") or row.get("clan") or row.get("job") or row.get("class_id")
        cost_val = row.get("cost") if row.get("cost") is not None else (row.get("pp") or 0)
        try:
            cost_int = int(cost_val)
        except Exception:
            cost_int = 0

        items.append(
            CardItem(
                card_id=cid,
                name=name,
                name_en=str(row.get("name_en") or row.get("en_name") or ""),
                name_jp=str(row.get("name_jp") or row.get("jp_name") or ""),
                leader=normalize_leader_code(str(leader_raw) if leader_raw is not None else "C"),
                card_type=_normalize_card_type(row.get("card_type") or row.get("type") or row.get("kind")),
                cost=cost_int,
                rarity=_normalize_rarity(row.get("rarity")),
                expansion=str(row.get("expansion") or row.get("pack") or row.get("set_name") or row.get("card_set") or row.get("card_set_name") or ""),
                image_url=str(img),
                source=source,
            )
        )
    return items


def _extract_cards_from_html(html: str, base_url: str, source: str) -> list[CardItem]:
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script"):
        stype = (script.get("type") or "").lower()
        sid = script.get("id") or ""
        text = (script.string or "").strip()
        if not text:
            continue
        if sid in ("__NEXT_DATA__", "__NUXT_DATA__") or stype == "application/json":
            try:
                parsed = json.loads(text)
                cards = extract_cards_from_json_payload(parsed, base_url=base_url, source=source)
                if cards:
                    return cards
            except Exception:
                pass
        if "image" in text and ("card" in text.lower() or "cost" in text.lower()):
            for m in re.finditer(r"(\[\s*\{[^\]]{80,}\}\s*\])", text):
                try:
                    parsed = json.loads(m.group(1))
                    cards = extract_cards_from_json_payload(parsed, base_url=base_url, source=source)
                    if len(cards) >= 3:
                        return cards
                except Exception:
                    continue

    cards: list[CardItem] = []
    seen: set[str] = set()
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if not src or src.startswith("data:"):
            continue
        alt = (img.get("alt") or img.get("title") or "").strip()
        parent = img.parent
        parent_text = parent.get_text(" ", strip=True) if parent else ""
        name = alt or (parent_text[:30] if parent_text else "")
        if not name or any(skip in src.lower() for skip in ("logo", "icon", "avatar", "banner", "favicon")):
            continue
        full_src = urljoin(base_url, src)
        cid = f"dom_{hashlib.md5((name + full_src).encode()).hexdigest()[:12]}"
        if cid in seen:
            continue
        seen.add(cid)
        leader_attr = img.get("data-class") or img.get("data-leader") or (parent.get("data-class") if parent else "")
        cards.append(
            CardItem(
                card_id=cid,
                name=name,
                leader=normalize_leader_code(leader_attr),
                card_type="minion",
                cost=0,
                image_url=full_src,
                source=source,
            )
        )
    return cards


async def sync_from_svwbmeta(
    url: str = SVWB_CARDS_URL,
    proxy: Optional[str] = None,
) -> dict[str, Any]:
    """直连 svwbmeta.com/cards 或 sva.hypd.asia 收集官方卡牌与卡图 URL。"""
    parsed_url = urlparse(url)
    host = (parsed_url.hostname or "svwbmeta.com").lower()
    base_url = f"{parsed_url.scheme or 'https'}://{host}"
    source_tag = "sva.hypd.asia" if "hypd.asia" in host else "svwbmeta"

    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
        "Accept-Language": "zh-CN,zh;q=0.9,ja;q=0.8,en;q=0.7",
        "Referer": base_url + "/",
    }
    client_kwargs: dict[str, Any] = {"headers": headers, "timeout": 18.0, "follow_redirects": True}
    if proxy:
        client_kwargs["proxy"] = proxy

    errors: list[str] = []
    extracted: list[CardItem] = []

    async with httpx.AsyncClient(**client_kwargs) as client:
        try:
            resp = await client.get(url)
            if resp.status_code == 200:
                ct = resp.headers.get("content-type", "").lower()
                if "json" in ct:
                    extracted = extract_cards_from_json_payload(resp.json(), base_url=base_url, source=source_tag)
                else:
                    extracted = _extract_cards_from_html(resp.text, base_url=base_url, source=source_tag)
            else:
                errors.append(f"{url} 返回 HTTP {resp.status_code}")
        except Exception as e:
            errors.append(f"{url} 请求失败: {e}")

        if not extracted:
            for endpoint in CANDIDATE_CARD_ENDPOINTS_BY_HOST.get(host, []):
                try:
                    r = await client.get(endpoint)
                    if r.status_code == 200:
                        extracted = extract_cards_from_json_payload(r.json(), base_url=base_url, source=source_tag)
                        if extracted:
                            break
                    else:
                        errors.append(f"{endpoint} -> HTTP {r.status_code}")
                except Exception as e:
                    errors.append(f"{endpoint} -> {e}")

    if not extracted:
        needs_browser_bridge = True
        return {
            "ok": False,
            "count": 0,
            "needs_browser_bridge": needs_browser_bridge,
            "message": f"直连 {host} 未能直接拿到卡牌列表（可能是 Cloudflare 防护或前端 SPA 动态加载），请点击「Electron 浏览器穿透同步」自动拉取官方卡图！",
            "details": errors,
        }

    saved = upsert_cards(extracted, replace_existing=False, clear_starter=True)
    return {
        "ok": True,
        "count": saved,
        "needs_browser_bridge": False,
        "message": f"成功从 {host} 同步并入库 {saved} 张官方卡牌与卡图 URL！",
        "details": errors,
    }


def upsert_cards(cards: list[CardItem], replace_existing: bool = False, clear_starter: bool = True) -> int:
    now = utc_now_iso()
    with get_conn() as conn:
        if replace_existing:
            conn.execute("DELETE FROM cards")
        elif clear_starter:
            conn.execute("DELETE FROM cards WHERE source = 'starter'")
        for c in cards:
            conn.execute(
                """
                INSERT INTO cards (
                    card_id, name, name_en, name_jp, leader, card_type, cost,
                    rarity, expansion, image_url, local_image_path,
                    has_templates, template_count, source, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(card_id) DO UPDATE SET
                    name = excluded.name,
                    name_en = CASE WHEN excluded.name_en != '' THEN excluded.name_en ELSE cards.name_en END,
                    name_jp = CASE WHEN excluded.name_jp != '' THEN excluded.name_jp ELSE cards.name_jp END,
                    leader = excluded.leader,
                    card_type = excluded.card_type,
                    cost = excluded.cost,
                    rarity = excluded.rarity,
                    expansion = CASE WHEN excluded.expansion != '' THEN excluded.expansion ELSE cards.expansion END,
                    image_url = CASE WHEN excluded.image_url != '' THEN excluded.image_url ELSE cards.image_url END,
                    source = excluded.source,
                    updated_at = excluded.updated_at
                """,
                (
                    c.card_id, c.name, c.name_en, c.name_jp,
                    normalize_leader_code(c.leader), c.card_type, int(c.cost),
                    c.rarity, c.expansion, c.image_url, c.local_image_path,
                    1 if c.has_templates else 0, int(c.template_count), c.source, now,
                ),
            )
    return len(cards)


# -------------------- Tier 榜 (svwbmeta.com/tier) --------------------

def upsert_tier_decks(items: list[dict[str, Any]], replace_all: bool = True) -> int:
    now = utc_now_iso()
    with get_conn() as conn:
        if replace_all:
            conn.execute("DELETE FROM svwb_tiers")
        count = 0
        for row in items:
            name = str(row.get("deck_name") or row.get("name") or row.get("archetype") or "").strip()
            if not name:
                continue
            tier = str(row.get("tier_rank") or row.get("tier") or "T1").strip()
            leader = normalize_leader_code(row.get("leader") or row.get("class") or row.get("craft"))
            score = float(row.get("score") or 0.0)
            win_rate = float(row.get("win_rate") or row.get("winrate") or 0.0)
            share = float(row.get("share_percent") or row.get("share") or row.get("usage") or 0.0)
            tags = row.get("tags") if isinstance(row.get("tags"), list) else []
            src_url = str(row.get("source_url") or row.get("url") or SVWB_TIER_URL)
            conn.execute(
                """
                INSERT INTO svwb_tiers (tier_rank, deck_name, leader, score, win_rate, share_percent, tags_json, source_url, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (tier, name, leader, score, win_rate, share, json.dumps(tags, ensure_ascii=False), src_url, now),
            )
            count += 1
    return count


def list_tier_decks() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM svwb_tiers ORDER BY tier_rank ASC, share_percent DESC, id ASC").fetchall()
    return [
        {
            "id": r["id"],
            "tier_rank": r["tier_rank"],
            "deck_name": r["deck_name"],
            "leader": r["leader"],
            "score": r["score"],
            "win_rate": r["win_rate"],
            "share_percent": r["share_percent"],
            "tags": json.loads(r["tags_json"] or "[]"),
            "source_url": r["source_url"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


async def sync_svwb_tier(url: str = SVWB_TIER_URL, proxy: Optional[str] = None) -> dict[str, Any]:
    headers = {"User-Agent": DEFAULT_USER_AGENT, "Referer": SVWB_BASE_URL + "/"}
    kwargs: dict[str, Any] = {"headers": headers, "timeout": 15.0, "follow_redirects": True}
    if proxy:
        kwargs["proxy"] = proxy
    try:
        async with httpx.AsyncClient(**kwargs) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return {"ok": False, "count": 0, "needs_browser_bridge": True, "message": f"{url} 返回 HTTP {r.status_code}，请使用 Electron 浏览器同步 Tier 榜。"}
            # 尝试提取 JSON
            soup = BeautifulSoup(r.text, "html.parser")
            items: list[dict[str, Any]] = []
            for s in soup.find_all("script"):
                txt = (s.string or "").strip()
                if s.get("id") == "__NEXT_DATA__" and txt:
                    data = json.loads(txt)
                    props = data.get("props", {}).get("pageProps", {})
                    for key in ("tiers", "decks", "data", "items"):
                        if isinstance(props.get(key), list):
                            items = props[key]
                            break
            if not items:
                return {"ok": False, "count": 0, "needs_browser_bridge": True, "message": "页面为动态渲染，请点击「Electron 浏览器同步 Tier 榜」获取实时数据。"}
            saved = upsert_tier_decks(items, replace_all=True)
            return {"ok": True, "count": saved, "needs_browser_bridge": False, "message": f"已同步 {saved} 个 Tier 榜卡组"}
    except Exception as e:
        return {"ok": False, "count": 0, "needs_browser_bridge": True, "message": f"直连失败 ({e})，请使用 Electron 浏览器同步。"}


# -------------------- 每日 CR 分 (svwbmeta.com/cr) --------------------

def upsert_cr_snapshots(items: list[dict[str, Any]], snapshot_date: Optional[str] = None) -> int:
    snap_dt = snapshot_date or date.today().strftime("%Y-%m-%d")
    now = utc_now_iso()
    total_val = sum(float(x.get("value") or x.get("cr") or x.get("count") or 0.0) for x in items) or 1.0
    with get_conn() as conn:
        conn.execute("DELETE FROM svwb_cr_snapshots WHERE snapshot_date = ?", (snap_dt,))
        count = 0
        for row in items:
            label = str(row.get("label") or row.get("name") or row.get("deck_name") or row.get("class") or "").strip()
            if not label:
                continue
            val = float(row.get("value") or row.get("cr") or row.get("count") or 0.0)
            pct = float(row.get("percent") or round(val / total_val * 100.0, 2))
            leader = normalize_leader_code(row.get("leader") or row.get("class") or label)
            conn.execute(
                """
                INSERT INTO svwb_cr_snapshots (snapshot_date, label, leader, value, percent, raw_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (snap_dt, label, leader, val, pct, json.dumps(row, ensure_ascii=False), now),
            )
            count += 1
    return count


def list_cr_snapshots(snapshot_date: Optional[str] = None) -> dict[str, Any]:
    with get_conn() as conn:
        dates = [
            r["snapshot_date"]
            for r in conn.execute("SELECT DISTINCT snapshot_date FROM svwb_cr_snapshots ORDER BY snapshot_date DESC").fetchall()
        ]
        target_date = snapshot_date if (snapshot_date and snapshot_date in dates) else (dates[0] if dates else "")
        rows = (
            conn.execute("SELECT * FROM svwb_cr_snapshots WHERE snapshot_date = ? ORDER BY value DESC", (target_date,)).fetchall()
            if target_date
            else []
        )
    return {
        "dates": dates,
        "active_date": target_date,
        "items": [
            {
                "id": r["id"],
                "snapshot_date": r["snapshot_date"],
                "label": r["label"],
                "leader": r["leader"],
                "value": r["value"],
                "percent": r["percent"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ],
    }


async def sync_svwb_cr(url: str = SVWB_CR_URL, proxy: Optional[str] = None) -> dict[str, Any]:
    headers = {"User-Agent": DEFAULT_USER_AGENT, "Referer": SVWB_BASE_URL + "/"}
    kwargs: dict[str, Any] = {"headers": headers, "timeout": 15.0, "follow_redirects": True}
    if proxy:
        kwargs["proxy"] = proxy
    try:
        async with httpx.AsyncClient(**kwargs) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return {"ok": False, "count": 0, "needs_browser_bridge": True, "message": f"{url} 返回 HTTP {r.status_code}，请使用 Electron 浏览器同步 CR 分数据。"}
            return {"ok": False, "count": 0, "needs_browser_bridge": True, "message": "页面为动态渲染，请点击「Electron 浏览器同步每日 CR」抓取实时 CR 分数据。"}
    except Exception as e:
        return {"ok": False, "count": 0, "needs_browser_bridge": True, "message": f"直连失败 ({e})，请使用 Electron 浏览器同步。"}


# -------------------- 卡图本地代理缓存 --------------------

async def fetch_or_cache_card_image(image_url: str, proxy: Optional[str] = None) -> tuple[bytes, str]:
    key = hashlib.sha256(image_url.encode("utf-8")).hexdigest()[:24]
    for ext, ct in ((".png", "image/png"), (".webp", "image/webp"), (".jpg", "image/jpeg")):
        p = CARD_CACHE_DIR / f"{key}{ext}"
        if p.exists() and p.stat().st_size > 0:
            return p.read_bytes(), ct

    parsed = urlparse(image_url)
    referer = f"{parsed.scheme or 'https'}://{parsed.hostname or 'svwbmeta.com'}/"
    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*;q=0.8",
        "Referer": referer,
    }
    client_kwargs: dict[str, Any] = {"headers": headers, "timeout": 15.0, "follow_redirects": True}
    if proxy:
        client_kwargs["proxy"] = proxy

    async with httpx.AsyncClient(**client_kwargs) as client:
        resp = await client.get(image_url)
        resp.raise_for_status()
        ct = resp.headers.get("content-type", "image/png").split(";")[0].strip()
        ext = ".webp" if "webp" in ct else ".jpg" if "jpeg" in ct or "jpg" in ct else ".png"
        target = CARD_CACHE_DIR / f"{key}{ext}"
        target.write_bytes(resp.content)
        return resp.content, ct


def get_cached_image_path(image_url: str) -> Optional[Path]:
    key = hashlib.sha256(image_url.encode("utf-8")).hexdigest()[:24]
    for ext in (".png", ".webp", ".jpg"):
        p = CARD_CACHE_DIR / f"{key}{ext}"
        if p.exists() and p.stat().st_size > 0:
            return p
    return None
