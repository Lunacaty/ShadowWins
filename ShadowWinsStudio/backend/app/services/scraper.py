from __future__ import annotations

import asyncio
import json
import re
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from app.config import DECK_IMAGE_DIR, DEFAULT_USER_AGENT, LEADER_CODE_TO_ZH
from app.database import get_conn, utc_now_iso
from app.models import ScrapeJobCreate

SHADOWVERSE_WINS_BASE = "https://shadowverse-wins.com/"
_CANCEL_FLAGS: dict[str, bool] = {}


def _parse_date(raw: str) -> Optional[date]:
    s = (raw or "").strip().replace("-", "/")
    m = re.match(r"^(\d{4})/(\d{1,2})/(\d{1,2})$", s)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _date_diff_days(a: date, b: date) -> int:
    return (a - b).days


def _append_job_log(job_id: str, msg: str, progress: Optional[int] = None) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    with get_conn() as conn:
        row = conn.execute("SELECT logs_json, progress FROM scrape_jobs WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            return
        logs = json.loads(row["logs_json"] or "[]")
        logs.append(entry)
        if len(logs) > 250:
            logs = logs[-250:]
        new_prog = row["progress"] if progress is None else max(0, min(100, int(progress)))
        conn.execute(
            "UPDATE scrape_jobs SET logs_json = ?, progress = ?, updated_at = ? WHERE job_id = ?",
            (json.dumps(logs, ensure_ascii=False), new_prog, utc_now_iso(), job_id),
        )


def _update_job_status(
    job_id: str,
    status: str,
    progress: Optional[int] = None,
    total_records: Optional[int] = None,
    diamond_records: Optional[int] = None,
    summary: Optional[dict[str, Any]] = None,
    error_message: Optional[str] = None,
) -> None:
    fields = ["status = ?", "updated_at = ?"]
    vals: list[Any] = [status, utc_now_iso()]
    if progress is not None:
        fields.append("progress = ?")
        vals.append(progress)
    if total_records is not None:
        fields.append("total_records = ?")
        vals.append(total_records)
    if diamond_records is not None:
        fields.append("diamond_records = ?")
        vals.append(diamond_records)
    if summary is not None:
        fields.append("summary_json = ?")
        vals.append(json.dumps(summary, ensure_ascii=False))
    if error_message is not None:
        fields.append("error_message = ?")
        vals.append(error_message)
    vals.append(job_id)
    with get_conn() as conn:
        conn.execute(f"UPDATE scrape_jobs SET {', '.join(fields)} WHERE job_id = ?", tuple(vals))


async def _fetch_page_sections(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    params: dict[str, Any],
) -> list[dict[str, Any]]:
    """请求 shadowverse-wins.com 指定分页并解析 section 列表（原 Java Main.java 核心解析逻辑）。"""
    async with sem:
        for attempt in range(4):
            try:
                resp = await client.get(SHADOWVERSE_WINS_BASE, params=params)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    sections = soup.select("section")
                    items: list[dict[str, Any]] = []
                    for idx, sec in enumerate(sections):
                        ts_links = sec.select(".timestamp a")
                        record_dt: Optional[date] = None
                        for a in ts_links:
                            txt = a.get_text(strip=True)
                            if txt:
                                record_dt = _parse_date(txt.split(" ")[0])
                        if record_dt is None:
                            continue

                        author = ""
                        sn = sec.select_one(".screenName a")
                        if sn:
                            raw_user = sn.get_text(strip=True)
                            m = re.search(r"(?<=@).+", raw_user)
                            author = m.group(0).strip() if m else raw_user

                        img_urls: list[str] = []
                        img_box = sec.select_one(".image")
                        if img_box:
                            for img in img_box.select("img"):
                                src = img.get("src")
                                if src:
                                    img_urls.append(src)

                        items.append(
                            {
                                "section_index": idx,
                                "date": record_dt,
                                "author": author,
                                "image_urls": img_urls,
                            }
                        )
                    return items
            except Exception:
                if attempt == 3:
                    return []
                await asyncio.sleep(0.5 * (attempt + 1))
    return []


async def _estimate_start_page(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    base_params: dict[str, Any],
    start_dt: date,
    end_dt: date,
    max_pages: int,
) -> Optional[int]:
    """
    原 Java Main.estimatePage 的 Python 优化重写：
    通过首条日期与目标结束日期的差值自适应跳页，避免从第 1 页线性扫描。
    """
    first_items = await _fetch_page_sections(client, sem, {**base_params, "page": 1})
    if not first_items:
        return None

    diff = _date_diff_days(first_items[0]["date"], end_dt)
    if diff <= 0:
        return 1

    base = 0.5
    page = max(1, min(max_pages, int(diff * base) + 1))
    visited: set[int] = set()

    for _ in range(25):
        if page < 1:
            return 1
        if page > max_pages:
            return None

        items = await _fetch_page_sections(client, sem, {**base_params, "page": page})
        if not items:
            page = max(1, page - 1)
            base = max(0.25, base - 0.08)
            continue

        newest = items[0]["date"]
        oldest = items[-1]["date"]

        # 该页包含目标区间
        if newest >= start_dt and oldest <= end_dt:
            # 向前确认上一页是否已超出 end_dt
            while page > 1:
                prev_items = await _fetch_page_sections(client, sem, {**base_params, "page": page - 1})
                if not prev_items or prev_items[-1]["date"] > end_dt:
                    break
                page -= 1
            return page

        if page in visited:
            return page
        visited.add(page)

        if oldest > end_dt:
            # 当前页仍然太新，需要往后翻页
            step = max(1, int(_date_diff_days(oldest, end_dt) * base))
            page = min(max_pages, page + step)
        elif newest < start_dt:
            # 翻过头了（太旧），往前翻
            step = max(1, int(_date_diff_days(start_dt, newest) * base))
            page = max(1, page - step)
        else:
            return page
        base = max(0.25, base - 0.05)

    return page


async def _download_deck_image(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    url: str,
    save_dir: Path,
    idx: int,
) -> Optional[str]:
    save_dir.mkdir(parents=True, exist_ok=True)
    ext = ".png" if ".png" in url.lower() else ".jpg"
    fname = re.sub(r"[^a-zA-Z0-9._-]", "_", url.split("/")[-1].split("?")[0]) or f"img_{idx}{ext}"
    if not fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        fname += ext
    target = save_dir / fname
    async with sem:
        for attempt in range(3):
            try:
                r = await client.get(url)
                if r.status_code == 200 and r.content:
                    target.write_bytes(r.content)
                    return str(target)
            except Exception:
                if attempt == 2:
                    return None
                await asyncio.sleep(0.4)
    return None


def create_scrape_job(req: ScrapeJobCreate) -> dict[str, Any]:
    start_dt = _parse_date(req.start_date)
    end_dt = _parse_date(req.end_date)
    if not start_dt or not end_dt:
        raise ValueError("日期格式无效，请使用 yyyy/MM/dd 或 yyyy-MM-dd")
    if end_dt < start_dt:
        raise ValueError("结束日期不能早于起始日期")

    job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO scrape_jobs (
                job_id, status, params_json, progress, total_records, diamond_records,
                logs_json, summary_json, error_message, created_at, updated_at
            ) VALUES (?, 'queued', ?, 0, 0, 0, '[]', '{}', '', ?, ?)
            """,
            (job_id, req.model_dump_json(), now, now),
        )
    _CANCEL_FLAGS[job_id] = False
    return {"job_id": job_id, "status": "queued"}


def cancel_scrape_job(job_id: str) -> None:
    _CANCEL_FLAGS[job_id] = True
    _append_job_log(job_id, "收到用户取消指令，正在停止任务...")


async def run_scrape_job(job_id: str, req: ScrapeJobCreate) -> None:
    start_dt = _parse_date(req.start_date)
    end_dt = _parse_date(req.end_date)
    assert start_dt and end_dt

    _update_job_status(job_id, "running", progress=2)
    _append_job_log(
        job_id,
        f"开始采集 shadowverse-wins.com | 区间 {start_dt} ~ {end_dt} | {req.mp} | {req.group} | {req.more}连胜+ | 卡包 {req.season_id}",
    )

    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    client_kwargs: dict[str, Any] = {"headers": headers, "timeout": 12.0, "follow_redirects": True}
    if req.proxy:
        client_kwargs["proxy"] = req.proxy
        _append_job_log(job_id, f"已启用代理: {req.proxy}")

    sem = asyncio.Semaphore(12)
    leader_counts: dict[str, int] = {LEADER_CODE_TO_ZH.get(ld, ld): 0 for ld in req.leaders}
    diamond_counts: dict[str, int] = {LEADER_CODE_TO_ZH.get(ld, ld): 0 for ld in req.leaders}
    total_saved = 0
    diamond_saved = 0

    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            tasks_to_run: list[tuple[str, str]] = [(ld, req.group) for ld in req.leaders]
            if req.include_diamond_split and req.group != "diamond" and req.mp != "GrandMaster":
                tasks_to_run.extend((ld, "diamond") for ld in req.leaders)

            total_units = max(1, len(tasks_to_run))
            done_units = 0

            async def scrape_one(leader_code: str, grp: str) -> None:
                nonlocal done_units, total_saved, diamond_saved
                if _CANCEL_FLAGS.get(job_id):
                    return
                zh = LEADER_CODE_TO_ZH.get(leader_code, leader_code)
                base_params = {
                    "group": grp,
                    "leader": leader_code,
                    "format": req.format,
                    "mp": req.mp,
                    "seasonId": req.season_id,
                    "more": req.more,
                }
                start_page = await _estimate_start_page(client, sem, base_params, start_dt, end_dt, req.max_pages_per_leader)
                if start_page is None:
                    _append_job_log(job_id, f"[{zh}/{grp}] 目标区间无数据")
                    done_units += 1
                    _update_job_status(job_id, "running", progress=int(done_units / total_units * 95))
                    return

                _append_job_log(job_id, f"[{zh}/{grp}] 估算起始页: 第 {start_page} 页，开始抓取...")
                page = start_page
                unit_count = 0

                while page <= req.max_pages_per_leader and not _CANCEL_FLAGS.get(job_id):
                    sections = await _fetch_page_sections(client, sem, {**base_params, "page": page})
                    if not sections:
                        break
                    hit_in_page = False
                    all_older = True

                    for sec in sections:
                        dt = sec["date"]
                        if dt >= start_dt:
                            all_older = False
                        if start_dt <= dt <= end_dt:
                            hit_in_page = True
                            unit_count += 1
                            local_paths: list[str] = []
                            if req.save_images and sec["image_urls"]:
                                folder = DECK_IMAGE_DIR / job_id / f"{leader_code}_p{page}_s{sec['section_index']}"
                                for img_idx, img_url in enumerate(sec["image_urls"]):
                                    saved = await _download_deck_image(client, sem, img_url, folder, img_idx)
                                    if saved:
                                        local_paths.append(saved)

                            with get_conn() as conn:
                                conn.execute(
                                    """
                                    INSERT INTO deck_records (
                                        job_id, season_id, leader, group_name, mp, win_streak,
                                        record_date, author, image_urls_json, local_image_paths_json,
                                        recognized_cards_json, archetype_name, confidence, verified, created_at
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', '未分类', 0.0, 0, ?)
                                    """,
                                    (
                                        job_id, req.season_id, leader_code, grp, req.mp, int(req.more),
                                        dt.strftime("%Y-%m-%d"), sec["author"],
                                        json.dumps(sec["image_urls"], ensure_ascii=False),
                                        json.dumps(local_paths, ensure_ascii=False),
                                        utc_now_iso(),
                                    ),
                                )
                            if grp == "diamond" and req.group != "diamond":
                                diamond_counts[zh] = diamond_counts.get(zh, 0) + 1
                                diamond_saved += 1
                            else:
                                leader_counts[zh] = leader_counts.get(zh, 0) + 1
                                total_saved += 1

                    if all_older and not hit_in_page:
                        break
                    page += 1

                done_units += 1
                _append_job_log(
                    job_id,
                    f"[{zh}/{grp}] 采集完成，共获取 {unit_count} 条连胜记录",
                    progress=int(done_units / total_units * 95),
                )

            await asyncio.gather(*(scrape_one(ld, grp) for ld, grp in tasks_to_run))

        final_status = "cancelled" if _CANCEL_FLAGS.get(job_id) else "completed"
        summary = {
            "leader_counts": leader_counts,
            "diamond_counts": diamond_counts,
            "total": total_saved,
            "diamond_total": diamond_saved,
        }
        _update_job_status(
            job_id,
            final_status,
            progress=100,
            total_records=total_saved,
            diamond_records=diamond_saved,
            summary=summary,
        )
        _append_job_log(job_id, f"任务结束（{final_status}）：主查询 {total_saved} 条，钻石组对照 {diamond_saved} 条。", progress=100)
    except Exception as e:
        _update_job_status(job_id, "failed", error_message=str(e))
        _append_job_log(job_id, f"任务异常终止: {e}")
    finally:
        _CANCEL_FLAGS.pop(job_id, None)
