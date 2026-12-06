from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.config import CARD_CACHE_DIR, DEFAULT_USER_AGENT, normalize_leader_code
from app.database import get_conn, utc_now_iso
from app.models import CardItem

SVWB_BASE_URL = "https://svwbmeta.com"
SVWB_CARDS_URL = "https://svwbmeta.com/cards"
CANDIDATE_JSON_ENDPOINTS = [
    "https://svwbmeta.com/api/cards",
    "https://svwbmeta.com/data/cards.json",
    "https://svwbmeta.com/cards.json",
    "https://svwbmeta.com/api/v1/cards",
]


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


def _extract_cards_from_json_payload(payload: Any) -> list[CardItem]:
    """容错解析 svwbmeta.com 多种可能的 JSON 结构（数组、{data:[...]}、{cards:[...]}、Next.js props）。"""
    raw_list: list[dict[str, Any]] = []
    if isinstance(payload, list):
        raw_list = [x for x in payload if isinstance(x, dict)]
    elif isinstance(payload, dict):
        for key in ("cards", "data", "items", "list", "results"):
            val = payload.get(key)
            if isinstance(val, list) and val and isinstance(val[0], dict):
                raw_list = val
                break
        if not raw_list and "props" in payload:
            page_props = payload.get("props", {}).get("pageProps", {})
            if isinstance(page_props, dict):
                return _extract_cards_from_json_payload(page_props)

    items: list[CardItem] = []
    seen: set[str] = set()
    for idx, row in enumerate(raw_list):
        name = (
            row.get("name_zh")
            or row.get("name_cn")
            or row.get("name_tw")
            or row.get("name")
            or row.get("card_name")
            or row.get("title")
            or ""
        )
        name = str(name).strip()
        if not name:
            continue

        cid = str(row.get("card_id") or row.get("id") or row.get("code") or f"svwb_{idx}_{hashlib.md5(name.encode()).hexdigest()[:8]}")
        if cid in seen:
            continue
        seen.add(cid)

        img = (
            row.get("image_url")
            or row.get("image")
            or row.get("img")
            or row.get("card_image")
            or row.get("art_url")
            or row.get("thumbnail")
            or ""
        )
        if img and not str(img).startswith("http"):
            img = urljoin(SVWB_BASE_URL, str(img))

        leader_raw = row.get("leader") or row.get("class") or row.get("craft") or row.get("clan") or row.get("job")
        cost_val = row.get("cost") or row.get("pp") or 0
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
                expansion=str(row.get("expansion") or row.get("pack") or row.get("set_name") or row.get("card_set") or ""),
                image_url=str(img),
                source="svwbmeta",
            )
        )
    return items


def _extract_cards_from_html(html: str, base_url: str = SVWB_CARDS_URL) -> list[CardItem]:
    """从 svwbmeta.com/cards HTML 页面提取 __NEXT_DATA__、内联 JSON 或卡片 DOM 节点。"""
    soup = BeautifulSoup(html, "html.parser")

    # 1. __NEXT_DATA__ 或其他 application/json script
    for script in soup.find_all("script"):
        stype = (script.get("type") or "").lower()
        sid = script.get("id") or ""
        text = (script.string or "").strip()
        if not text:
            continue
        if sid == "__NEXT_DATA__" or stype == "application/json":
            try:
                parsed = json.loads(text)
                cards = _extract_cards_from_json_payload(parsed)
                if cards:
                    return cards
            except Exception:
                pass
        # 匹配 window.__INITIAL_STATE__ / cards = [...]
        if "image" in text and ("card" in text.lower() or "cost" in text.lower()):
            for m in re.finditer(r"(\[\s*\{[^\]]{80,}\}\s*\])", text):
                try:
                    parsed = json.loads(m.group(1))
                    cards = _extract_cards_from_json_payload(parsed)
                    if len(cards) >= 3:
                        return cards
                except Exception:
                    continue

    # 2. DOM 卡片元素回退解析
    cards: list[CardItem] = []
    seen: set[str] = set()
    for idx, img in enumerate(soup.find_all("img")):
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
                source="svwbmeta",
            )
        )
    return cards


async def sync_from_svwbmeta(
    url: str = SVWB_CARDS_URL,
    proxy: Optional[str] = None,
) -> dict[str, Any]:
    """
    直连 svwbmeta.com/cards 收集卡牌和卡图 URL。
    若遇到 Cloudflare 防护（403/503），返回明确状态码，前端 Electron 内置浏览器桥接会自动接管抓取。
    """
    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
        "Accept-Language": "zh-CN,zh;q=0.9,ja;q=0.8,en;q=0.7",
        "Referer": SVWB_BASE_URL + "/",
    }
    client_kwargs: dict[str, Any] = {"headers": headers, "timeout": 18.0, "follow_redirects": True}
    if proxy:
        client_kwargs["proxy"] = proxy

    errors: list[str] = []
    extracted: list[CardItem] = []

    async with httpx.AsyncClient(**client_kwargs) as client:
        # 策略 1: 尝试主页面
        try:
            resp = await client.get(url)
            if resp.status_code == 200:
                ct = resp.headers.get("content-type", "").lower()
                if "json" in ct:
                    extracted = _extract_cards_from_json_payload(resp.json())
                else:
                    extracted = _extract_cards_from_html(resp.text, url)
            else:
                errors.append(f"{url} 返回 HTTP {resp.status_code}")
        except Exception as e:
            errors.append(f"{url} 请求失败: {e}")

        # 策略 2: 尝试候选 JSON 端点
        if not extracted:
            for endpoint in CANDIDATE_JSON_ENDPOINTS:
                try:
                    r = await client.get(endpoint)
                    if r.status_code == 200:
                        data = r.json()
                        extracted = _extract_cards_from_json_payload(data)
                        if extracted:
                            break
                    else:
                        errors.append(f"{endpoint} -> HTTP {r.status_code}")
                except Exception as e:
                    errors.append(f"{endpoint} -> {e}")

    if not extracted:
        needs_browser_bridge = any("403" in err or "503" in err for err in errors)
        return {
            "ok": False,
            "count": 0,
            "needs_browser_bridge": needs_browser_bridge,
            "message": (
                "svwbmeta.com 启用了站点防护（HTTP 403/503），请使用「Electron 内置浏览器同步」按钮完成免手动抓取。"
                if needs_browser_bridge
                else "未能从直连响应中解析出卡牌数据，可尝试配置代理或使用 Electron 内置浏览器同步。"
            ),
            "details": errors,
        }

    saved = upsert_cards(extracted, replace_existing=False)
    return {
        "ok": True,
        "count": saved,
        "needs_browser_bridge": False,
        "message": f"成功从 svwbmeta.com 同步并入库 {saved} 张卡牌数据。",
        "details": errors,
    }


def upsert_cards(cards: list[CardItem], replace_existing: bool = False) -> int:
    now = utc_now_iso()
    with get_conn() as conn:
        if replace_existing:
            conn.execute("DELETE FROM cards")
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


async def fetch_or_cache_card_image(image_url: str, proxy: Optional[str] = None) -> tuple[bytes, str]:
    """代理并本地缓存 svwbmeta 卡图，解决前端跨域/防盗链并为 OpenCV 模板生成提供本地文件。"""
    key = hashlib.sha256(image_url.encode("utf-8")).hexdigest()[:24]
    cached_png = CARD_CACHE_DIR / f"{key}.png"
    cached_webp = CARD_CACHE_DIR / f"{key}.webp"
    cached_jpg = CARD_CACHE_DIR / f"{key}.jpg"

    for p, ct in ((cached_png, "image/png"), (cached_webp, "image/webp"), (cached_jpg, "image/jpeg")):
        if p.exists() and p.stat().st_size > 0:
            return p.read_bytes(), ct

    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*;q=0.8",
        "Referer": SVWB_CARDS_URL,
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
