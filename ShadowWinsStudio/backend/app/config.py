from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("SHADOWWINS_DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = DATA_DIR / "shadowwins.db"
CARD_CACHE_DIR = DATA_DIR / "cache" / "card_images"
TEMPLATE_DIR = DATA_DIR / "templates"
DECK_IMAGE_DIR = DATA_DIR / "decks"
EXPORT_DIR = DATA_DIR / "exports"

for _d in (DATA_DIR, CARD_CACHE_DIR, TEMPLATE_DIR, DECK_IMAGE_DIR, EXPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# 职业代码与中英文映射（兼容原 shadowverse-wins.com 与 svwbmeta.com）
LEADERS = [
    {"code": "E", "zh": "妖精", "en": "Forestcraft", "svwb_aliases": ["elf", "forest", "forestcraft", "妖精", "精靈", "エルフ"]},
    {"code": "R", "zh": "皇家", "en": "Swordcraft", "svwb_aliases": ["royal", "sword", "swordcraft", "皇家", "皇家護衛", "ロイヤル"]},
    {"code": "W", "zh": "法师", "en": "Runecraft", "svwb_aliases": ["witch", "rune", "runecraft", "法师", "巫師", "ウィッチ"]},
    {"code": "D", "zh": "龙族", "en": "Dragoncraft", "svwb_aliases": ["dragon", "dragoncraft", "龙族", "龍族", "ドラゴン"]},
    {"code": "Nmr", "zh": "梦魇", "en": "Abysscraft", "svwb_aliases": ["nightmare", "abyss", "abysscraft", "梦魇", "夜魔", "ナイトメア"]},
    {"code": "B", "zh": "主教", "en": "Havencraft", "svwb_aliases": ["bishop", "haven", "havencraft", "主教", "ビショップ"]},
    {"code": "Nm", "zh": "超越", "en": "Portalcraft", "svwb_aliases": ["nemesis", "portal", "portalcraft", "avenger", "超越", "復仇者", "复仇者", "ネメシス"]},
    {"code": "C", "zh": "中立", "en": "Neutral", "svwb_aliases": ["neutral", "common", "c", "中立", "ニュートラル"]},
]

LEADER_CODE_TO_ZH = {item["code"]: item["zh"] for item in LEADERS}
ACTIVE_LEADER_CODES = ["E", "R", "W", "D", "B", "Nmr", "Nm"]

MPS = ["B", "A", "AA", "Master", "GrandMaster"]
GROUPS = ["topaz", "ruby", "sapphire", "diamond"]
GROUP_LABELS = {
    "topaz": "黄宝石 (Topaz)",
    "ruby": "红宝石 (Ruby)",
    "sapphire": "蓝宝石 (Sapphire)",
    "diamond": "钻石 (Diamond)",
}
STREAK_OPTIONS = ["5", "10"]

# 原 SVCardRecog/尺寸.txt 与 pro_card_to_content.py 中验证的多尺度模板尺寸
CARD_CROP_BOXES = {
    "amulet": (67, 162, 467, 590, (112, 120)),
    "minion": (67, 162, 467, 557, (112, 108)),
    "follower": (67, 162, 467, 557, (112, 108)),
    "spell": (67, 162, 467, 612, (112, 127)),
}

TARGET_TEMPLATE_SIZES = [
    (112, 127), (92, 105), (97, 110), (108, 124),
    (88, 100), (89, 102), (86, 98), (105, 120),
    (77, 87), (74, 85), (123, 140), (129, 146),
    (103, 118), (81, 93), (84, 97), (116, 133),
]

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def normalize_leader_code(raw: str | None) -> str:
    if not raw:
        return "C"
    s = str(raw).strip()
    if s in LEADER_CODE_TO_ZH:
        return s
    low = s.lower()
    for item in LEADERS:
        if low == item["code"].lower() or low in item["svwb_aliases"]:
            return item["code"]
    return "C"
