from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any, Optional

from PIL import Image

from app.config import CARD_CROP_BOXES, TARGET_TEMPLATE_SIZES, TEMPLATE_DIR
from app.database import get_conn, utc_now_iso
from app.services.svwbmeta import fetch_or_cache_card_image, get_cached_image_path


def _safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("_") or "card"


def crop_card_art(img: Image.Image, card_type: str = "minion") -> Image.Image:
    """
    沿用原 SVCardRecog/util/pro_card_to_content.py 的精准裁切逻辑，
    同时兼容不同分辨率来源（svwbmeta 高清卡图 / 游戏截图），按比例自适应裁切卡面核心区域。
    """
    w, h = img.size
    box_spec = CARD_CROP_BOXES.get(card_type, CARD_CROP_BOXES["minion"])
    x0, y0, x1, y1, std_size = box_spec

    # 若原图接近官方标准大图 (约 534x700~540x720)，直接按原像素坐标裁切
    if 500 <= w <= 600 and 650 <= h <= 780:
        crop_img = img.crop((x0, y0, min(x1, w), min(y1, h)))
    else:
        # 按比例映射标准卡画区域（避开顶部费用水晶与底部文字框）
        rx0, ry0 = int(w * 0.125), int(h * 0.22)
        rx1 = int(w * 0.875)
        ry1_ratio = 0.78 if card_type == "minion" else (0.83 if card_type == "amulet" else 0.86)
        ry1 = int(h * ry1_ratio)
        crop_img = img.crop((rx0, ry0, max(rx0 + 16, rx1), max(ry0 + 16, ry1)))

    return crop_img.convert("RGB").resize(std_size, Image.Resampling.LANCZOS)


def generate_multiscale_templates_from_image(
    img: Image.Image,
    leader: str,
    card_name: str,
    card_type: str = "minion",
) -> list[Path]:
    """将单张卡图裁剪并生成 16 种 OpenCV 多尺度模板，保存至 data/templates/<leader>/<card_name>/。"""
    base_cropped = crop_card_art(img, card_type)
    target_dir = TEMPLATE_DIR / leader / _safe_filename(card_name)
    target_dir.mkdir(parents=True, exist_ok=True)

    saved_paths: list[Path] = []
    for idx, (tw, th) in enumerate(TARGET_TEMPLATE_SIZES):
        scaled_h = max(12, int(base_cropped.size[1] * (th / 127.0)))
        resized = base_cropped.resize((tw, scaled_h), Image.Resampling.LANCZOS)
        out_path = target_dir / f"{_safe_filename(card_name)}_{idx:02d}.png"
        resized.save(out_path, format="PNG")
        saved_paths.append(out_path)
    return saved_paths


async def build_templates_for_cards(
    card_ids: list[str],
    proxy: Optional[str] = None,
    force_rebuild: bool = False,
) -> dict[str, Any]:
    """批量从 svwbmeta 卡图 URL 下载并生成多尺度 OpenCV 识别模板。"""
    built = 0
    skipped = 0
    failed: list[dict[str, str]] = []

    with get_conn() as conn:
        placeholders = ",".join("?" for _ in card_ids)
        if not card_ids:
            return {"built": 0, "skipped": 0, "failed": []}
        rows = conn.execute(
            f"SELECT * FROM cards WHERE card_id IN ({placeholders})",
            tuple(card_ids),
        ).fetchall()

    for row in rows:
        cid = row["card_id"]
        name = row["name"]
        leader = row["leader"]
        card_type = row["card_type"]
        image_url = row["image_url"]
        local_path = row["local_image_path"]

        if row["has_templates"] and not force_rebuild:
            skipped += 1
            continue

        try:
            img: Optional[Image.Image] = None
            resolved_local = local_path

            if local_path and Path(local_path).exists():
                img = Image.open(local_path).convert("RGB")
            elif image_url:
                cached = get_cached_image_path(image_url)
                if cached:
                    img = Image.open(cached).convert("RGB")
                    resolved_local = str(cached)
                else:
                    raw_bytes, _ = await fetch_or_cache_card_image(image_url, proxy=proxy)
                    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
                    cached_after = get_cached_image_path(image_url)
                    resolved_local = str(cached_after) if cached_after else ""

            if img is None:
                failed.append({"card_id": cid, "name": name, "reason": "缺少卡图 URL 或本地图片"})
                continue

            paths = generate_multiscale_templates_from_image(img, leader, name, card_type)
            with get_conn() as conn:
                conn.execute(
                    """
                    UPDATE cards
                    SET local_image_path = ?, has_templates = 1, template_count = ?, updated_at = ?
                    WHERE card_id = ?
                    """,
                    (resolved_local, len(paths), utc_now_iso(), cid),
                )
            built += 1
        except Exception as e:
            failed.append({"card_id": cid, "name": name, "reason": str(e)})

    return {"built": built, "skipped": skipped, "failed": failed}
