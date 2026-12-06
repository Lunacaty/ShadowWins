from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import CARD_CACHE_DIR, DEFAULT_USER_AGENT, LEADER_CODE_TO_ZH, normalize_leader_code
from app.database import get_conn, utc_now_iso
from app.models import CardItem

SVWB_BASE_URL = "https://svwbmeta.com"
SVWB_CARDS_URL = "https://svwbmeta.com/cards"
SVWB_TIER_URL = "https://svwbmeta.com/tier"
SVWB_CR_URL = "https://svwbmeta.com/cr"
SVWB_MANIFEST_URL = SVWB_BASE_URL + "/api/manifest"
SVWB_IMAGE_BASE = "https://shadowverse-wb.com/uploads/card_image"
SVA_BASE_URL = "https://sva.hypd.asia"

SVWB_LANG_MAP = {"ja": "jpn", "en": "eng", "zh-Hant": "cht", "zh-Hans": "chs", "ko": "kor"}
CLASS_ID_TO_LEADER = {0: "C", 1: "E", 2: "R", 3: "W", 4: "D", 5: "Nmr", 6: "B", 7: "Nm"}
CARD_TYPE_BY_CODE = {"1": "minion", "2": "spell", "3": "amulet", "4": "amulet"}

CANDIDATE_CARD_ENDPOINTS_BY_HOST = {
    "svwbmeta.com": ["https://svwbmeta.com/api/cards", "https://svwbmeta.com/data/cards.json"],
    "sva.hypd.asia": ["https://sva.hypd.asia/api/cards", "https://sva.hypd.asia/data/cards.json"],
}


# svwbmeta.com 由 Cloudflare 托管，httpx 的 TLS 指纹会被判定为机器人直接 403，
# 因此统一走系统 curl（真实浏览器 TLS/HTTP2 指纹）抓取。
def _curl_fetch_sync(url: str, headers: Optional[dict[str, str]] = None, proxy: Optional[str] = None, timeout: int = 30) -> tuple[int, bytes]:
    exe = shutil.which("curl") or "curl"
    fd, path = tempfile.mkstemp(prefix="svwb_")
    os.close(fd)
    headers = headers or {}
    cmd = [exe, "-sS", "-L", "--compressed", "--max-time", str(timeout), "-o", path, "-w", "%{http_code}"]
    ua = headers.get("User-Agent")
    if ua:
        cmd += ["-A", ua]
    for k, v in headers.items():
        if k.lower() == "user-agent":
            continue
        cmd += ["-H", f"{k}: {v}"]
    if proxy:
        cmd += ["-x", proxy]
    cmd.append(url)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 10)
        out = [x for x in (proc.stdout or "").strip().splitlines() if x.strip()]
        code = int(out[-1]) if out and out[-1].strip().isdigit() else 0
        with open(path, "rb") as f:
            body = f.read()
        return code, body
    except Exception:
        return 0, b""
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


async def _fetch(url: str, headers: Optional[dict[str, str]] = None, proxy: Optional[str] = None, timeout: int = 30) -> tuple[int, bytes]:
    return await asyncio.to_thread(_curl_fetch_sync, url, headers, proxy, timeout)


async def _fetch_json(url: str, headers: Optional[dict[str, str]] = None, proxy: Optional[str] = None) -> Any:
    code, body = await _fetch(url, headers or {"Accept": "application/json"}, proxy)
    if code != 200 or not body:
        return None
    try:
        return json.loads(body.decode("utf-8", "replace"))
    except Exception:
        return None


def _api_headers(accept: str = "application/json, text/plain, */*") -> dict[str, str]:
    return {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": accept,
        "Accept-Language": "zh-CN,zh;q=0.9,ja;q=0.8,en;q=0.7",
        "Referer": SVWB_BASE_URL + "/",
    }


async def _load_manifest(proxy: Optional[str] = None) -> Optional[dict[str, Any]]:
    data = await _fetch_json(SVWB_MANIFEST_URL, _api_headers(), proxy)
    return data if isinstance(data, dict) else None


async def _load_data_file(manifest: dict[str, Any], key: str, proxy: Optional[str] = None) -> Any:
    files = manifest.get("files") or {}
    name = files.get(key)
    if not name:
        return None
    return await _fetch_json(f"{SVWB_BASE_URL}/data/{name}", _api_headers(), proxy)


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


def _cards_from_svwb_payload(payload: Any, source: str = "svwbmeta") -> list[CardItem]:
    """解析官方 /data/cards-*.json（以 card_id 为键的对象字典）。"""
    if not isinstance(payload, dict):
        return []
    items: list[CardItem] = []
    for cid, row in payload.items():
        if not isinstance(row, dict):
            continue
        names = row.get("names") if isinstance(row.get("names"), dict) else {}
        name = str(names.get("zh-Hans") or names.get("zh-Hant") or names.get("en") or names.get("ja") or "").strip()
        if not name:
            continue
        hashes = row.get("imgHash") if isinstance(row.get("imgHash"), dict) else {}
        lang = "zh-Hans" if hashes.get("zh-Hans") else ("ja" if hashes.get("ja") else (next(iter(hashes), "") if hashes else ""))
        img_hash = hashes.get(lang) or next((v for v in hashes.values() if v), "")
        image_url = f"{SVWB_IMAGE_BASE}/{SVWB_LANG_MAP.get(lang, 'jpn')}/card/{img_hash}.png" if img_hash else ""
        try:
            class_id = int(row.get("classId") or 0)
        except Exception:
            class_id = 0
        try:
            cost = int(float(row.get("cost") or 0))
        except Exception:
            cost = 0
        tcode = str(row.get("type") or "").split(".")[0]
        items.append(
            CardItem(
                card_id=str(cid),
                name=name,
                name_en=str(names.get("en") or ""),
                name_jp=str(names.get("ja") or ""),
                leader=CLASS_ID_TO_LEADER.get(class_id, "C"),
                card_type=CARD_TYPE_BY_CODE.get(tcode, "minion"),
                cost=cost,
                rarity=_normalize_rarity(row.get("rarity")),
                expansion=(f"SET{row.get('setId')}" if row.get("setId") else ""),
                image_url=image_url,
                source=source,
            )
        )
    return items


async def sync_from_svwbmeta(
    url: str = SVWB_CARDS_URL,
    proxy: Optional[str] = None,
) -> dict[str, Any]:
    """同步 svwbmeta.com 官方卡牌：优先走 /api/manifest + /data/<cards> 官方数据文件。"""
    parsed_url = urlparse(url)
    host = (parsed_url.hostname or "svwbmeta.com").lower()
    source_tag = "sva.hypd.asia" if "hypd.asia" in host else "svwbmeta"
    errors: list[str] = []

    if "hypd.asia" not in host:
        manifest = await _load_manifest(proxy)
        if manifest:
            payload = await _load_data_file(manifest, "cards", proxy)
            items = _cards_from_svwb_payload(payload, source=source_tag) if payload else []
            if items:
                saved = upsert_cards(items, replace_existing=False, clear_starter=True)
                return {
                    "ok": True,
                    "count": saved,
                    "needs_browser_bridge": False,
                    "message": f"已从 svwbmeta 官方 manifest 同步 {saved} 张卡牌（中文卡名 + 官方卡图 URL）。",
                    "details": [],
                }
            errors.append("manifest 中 cards 数据为空或格式不符")
        else:
            errors.append("无法获取 https://svwbmeta.com/api/manifest")

    base_url = f"{parsed_url.scheme or 'https'}://{host}"
    code, body = await _fetch(url, _api_headers("text/html,application/json;q=0.9,*/*;q=0.8"), proxy)
    if code == 200 and body:
        text = body.decode("utf-8", "replace")
        try:
            data = json.loads(text)
            extracted = extract_cards_from_json_payload(data, base_url=base_url, source=source_tag)
        except Exception:
            extracted = _extract_cards_from_html(text, base_url=base_url, source=source_tag)
        if extracted:
            saved = upsert_cards(extracted, replace_existing=False, clear_starter=True)
            return {"ok": True, "count": saved, "needs_browser_bridge": False,
                    "message": f"已从 {host} 同步 {saved} 张卡牌。", "details": errors}
        errors.append(f"{url} 未解析到卡牌")
    else:
        errors.append(f"{url} 请求失败 HTTP {code}")

    return {
        "ok": False,
        "count": 0,
        "needs_browser_bridge": True,
        "message": f"未能从 {host} 拉取卡牌（{'; '.join(errors[-2:])}），可尝试 Electron 浏览器穿透同步。",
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


def _tier_items_from_tierlist(tierlist: Any, labels: Any, source_url: str) -> list[dict[str, Any]]:
    if not isinstance(tierlist, dict):
        return []
    tiers = tierlist.get("tiers")
    if not isinstance(tiers, dict):
        return []
    out: list[dict[str, Any]] = []
    for tkey, rows in tiers.items():
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            arch = str(row.get("archetype") or "").strip()
            if not arch:
                continue
            display = arch
            if isinstance(labels, dict):
                lab = labels.get(arch)
                if isinstance(lab, dict):
                    display = str(lab.get("zh-Hans") or lab.get("zh-Hant") or lab.get("en") or arch)
            out.append({
                "tier_rank": str(tkey).upper(),
                "deck_name": display,
                "leader": normalize_leader_code(row.get("class") or arch),
                "score": 0.0,
                "win_rate": 0.0,
                "share_percent": 0.0,
                "tags": [str(row["trend"])] if row.get("trend") else [],
                "source_url": source_url,
            })
    return out


async def sync_svwb_tier(url: str = SVWB_TIER_URL, proxy: Optional[str] = None) -> dict[str, Any]:
    manifest = await _load_manifest(proxy)
    if not manifest:
        return {"ok": False, "count": 0, "needs_browser_bridge": True,
                "message": "无法获取 svwbmeta /api/manifest，请检查网络或代理设置。"}
    fmt = "unlimited" if "unlimited" in url else "rotation"
    tierlist = await _load_data_file(manifest, f"tierlist.{fmt}", proxy)
    labels = await _fetch_json(SVWB_BASE_URL + "/api/meta/archetype-labels", _api_headers(), proxy)
    items = _tier_items_from_tierlist(tierlist, labels, url)
    if not items:
        return {"ok": False, "count": 0, "needs_browser_bridge": True,
                "message": "未能从 svwbmeta 官方 tierlist 解析出梯队卡组。"}
    saved = upsert_tier_decks(items, replace_all=True)
    return {"ok": True, "count": saved, "needs_browser_bridge": False,
            "message": f"已从 svwbmeta 官方 tierlist 同步 {saved} 个梯队卡组。"}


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


def _cr_items_from_rankings(rankings: Any) -> list[dict[str, Any]]:
    """按 svwbmeta /cr 页口径统计：以各职业榜单最低分中的最高者为基准线，
    统计各职业达到该基准线的玩家数（与站点 sv() 算法一致）。"""
    if not isinstance(rankings, dict):
        return []
    table = rankings.get("rankings")
    if not isinstance(table, dict):
        return []
    series: list[tuple[str, list[float]]] = []
    for _rid, entry in table.items():
        if not isinstance(entry, dict):
            continue
        dr = entry.get("display_ranking") or {}
        try:
            fmt = int(dr.get("battle_format"))
        except Exception:
            continue
        if fmt != 1:  # 仅 rotation
            continue
        class_id = None
        values: list[float] = []
        for row in entry.get("ranking") or []:
            if not isinstance(row, dict):
                continue
            cr = (row.get("user") or {}).get("class_rating") or {}
            if class_id is None and isinstance(cr, dict):
                class_id = cr.get("class_id")
            rating = cr.get("rating") if isinstance(cr, dict) else None
            if isinstance(rating, (int, float)):
                values.append(float(rating))
        if class_id is None or not values:
            continue
        leader = CLASS_ID_TO_LEADER.get(int(class_id), "C")
        if leader == "C":
            continue
        series.append((leader, values))
    if not series:
        return []
    baseline = max(min(v) for _l, v in series)
    out: list[dict[str, Any]] = []
    for leader, values in series:
        count = sum(1 for v in values if v >= baseline)
        if count <= 0:
            continue
        out.append({
            "label": LEADER_CODE_TO_ZH.get(leader, leader),
            "leader": leader,
            "value": float(count),
            "percent": 0.0,
            "baseline": baseline,
        })
    return out


async def sync_svwb_cr(url: str = SVWB_CR_URL, proxy: Optional[str] = None) -> dict[str, Any]:
    manifest = await _load_manifest(proxy)
    if not manifest:
        return {"ok": False, "count": 0, "needs_browser_bridge": True,
                "message": "无法获取 svwbmeta /api/manifest，请检查网络或代理设置。"}
    rankings = await _load_data_file(manifest, "rankings", proxy)
    items = _cr_items_from_rankings(rankings)
    if not items:
        return {"ok": False, "count": 0, "needs_browser_bridge": True,
                "message": "未能从 svwbmeta 官方 rankings 解析出 CR 数据。"}
    saved = upsert_cr_snapshots(items)
    return {"ok": True, "count": saved, "needs_browser_bridge": False,
            "message": f"已从 svwbmeta 官方榜单同步 {saved} 条职业 CR 分数据。"}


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
    code, content = await _fetch(image_url, headers, proxy)
    if code != 200 or not content:
        raise RuntimeError(f"拉取卡图失败 HTTP {code}")
    ct, ext = _guess_image_type(content)
    target = CARD_CACHE_DIR / f"{key}{ext}"
    target.write_bytes(content)
    return content, ct


def _guess_image_type(data: bytes) -> tuple[str, str]:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if data[:2] == b"\xff\xd8":
        return "image/jpeg", ".jpg"
    return "image/png", ".png"


def get_cached_image_path(image_url: str) -> Optional[Path]:
    key = hashlib.sha256(image_url.encode("utf-8")).hexdigest()[:24]
    for ext in (".png", ".webp", ".jpg"):
        p = CARD_CACHE_DIR / f"{key}{ext}"
        if p.exists() and p.stat().st_size > 0:
            return p
    return None
