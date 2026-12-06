from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.config import TEMPLATE_DIR
from app.database import get_conn
from app.services.classifier import classify_deck


def _load_bgr_image(path: str | Path) -> np.ndarray | None:
    try:
        pil_img = Image.open(str(path)).convert("RGB")
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def match_cards_in_image(
    deck_image_bgr: np.ndarray,
    leader: str,
    threshold: float = 0.75,
) -> list[dict[str, Any]]:
    """
    原 SVCardRecog/main.py 的 OpenCV 多尺度模板匹配识别核心（升级版）：
    同时返回命中的卡牌名、最高匹配置信度及边界框坐标，便于前端叠加可视化识别框。
    """
    if deck_image_bgr is None or deck_image_bgr.size == 0:
        return []

    dh, dw = deck_image_bgr.shape[:2]
    search_dirs = [TEMPLATE_DIR / "C", TEMPLATE_DIR / leader]
    best_by_card: dict[str, dict[str, Any]] = {}

    for root in search_dirs:
        if not root.exists():
            continue
        for card_dir in root.iterdir():
            if not card_dir.is_dir():
                continue
            card_name = card_dir.name
            for tpl_file in card_dir.glob("*.png"):
                tpl = _load_bgr_image(tpl_file)
                if tpl is None:
                    continue
                th, tw = tpl.shape[:2]
                if th > dh or tw > dw:
                    continue
                res = cv2.matchTemplate(deck_image_bgr, tpl, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(res)
                if max_val >= threshold:
                    prev = best_by_card.get(card_name)
                    if prev is None or max_val > prev["confidence"]:
                        best_by_card[card_name] = {
                            "card_name": card_name,
                            "confidence": round(float(max_val), 4),
                            "bbox": {
                                "x": int(max_loc[0]),
                                "y": int(max_loc[1]),
                                "w": int(tw),
                                "h": int(th),
                            },
                            "template_file": tpl_file.name,
                        }

    return sorted(best_by_card.values(), key=lambda x: x["confidence"], reverse=True)


def recognize_single_image_bytes(
    raw_bytes: bytes,
    leader: str,
    season_id: str,
    threshold: float = 0.75,
) -> dict[str, Any]:
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        return {"ok": False, "error": "无法解码上传的图片"}

    matches = match_cards_in_image(bgr, leader=leader, threshold=threshold)
    card_names = [m["card_name"] for m in matches]
    archetype = classify_deck(card_names, leader=leader, season_id=season_id)
    avg_conf = round(sum(m["confidence"] for m in matches) / len(matches), 4) if matches else 0.0
    h, w = bgr.shape[:2]
    return {
        "ok": True,
        "image_size": {"width": int(w), "height": int(h)},
        "matched_cards": matches,
        "recognized_card_names": card_names,
        "archetype_name": archetype,
        "avg_confidence": avg_conf,
    }


def batch_recognize_records(
    job_id: str | None = None,
    season_id: str = "67",
    threshold: float = 0.75,
    only_unclassified: bool = True,
) -> dict[str, Any]:
    """对已抓取并保存本地图片的卡组记录执行批量 OpenCV 识别与分类。"""
    sql = "SELECT * FROM deck_records WHERE 1=1"
    params: list[Any] = []
    if job_id:
        sql += " AND job_id = ?"
        params.append(job_id)
    else:
        sql += " AND season_id = ?"
        params.append(season_id)
    if only_unclassified:
        sql += " AND (archetype_name = '未分类' OR archetype_name = '')"

    with get_conn() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()

    processed = 0
    classified = 0
    no_image = 0
    distribution: dict[str, int] = {}

    for row in rows:
        local_paths = json.loads(row["local_image_paths_json"] or "[]")
        valid_paths = [p for p in local_paths if p and Path(p).exists()]
        if not valid_paths:
            no_image += 1
            continue

        all_cards: dict[str, float] = {}
        for img_path in valid_paths:
            bgr = _load_bgr_image(img_path)
            if bgr is None:
                continue
            matches = match_cards_in_image(bgr, leader=row["leader"], threshold=threshold)
            for m in matches:
                cname = m["card_name"]
                if cname not in all_cards or m["confidence"] > all_cards[cname]:
                    all_cards[cname] = m["confidence"]

        card_names = list(all_cards.keys())
        archetype = classify_deck(card_names, leader=row["leader"], season_id=row["season_id"])
        avg_conf = round(sum(all_cards.values()) / len(all_cards), 4) if all_cards else 0.0

        with get_conn() as conn:
            conn.execute(
                """
                UPDATE deck_records
                SET recognized_cards_json = ?, archetype_name = ?, confidence = ?
                WHERE id = ?
                """,
                (json.dumps(card_names, ensure_ascii=False), archetype, avg_conf, row["id"]),
            )
        processed += 1
        if archetype not in ("无效图片", "未分类"):
            classified += 1
        distribution[archetype] = distribution.get(archetype, 0) + 1

    return {
        "processed": processed,
        "classified": classified,
        "skipped_no_image": no_image,
        "distribution": distribution,
    }
