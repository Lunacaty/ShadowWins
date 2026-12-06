from __future__ import annotations

import json
import random
from datetime import date, timedelta

from app.database import get_conn, utc_now_iso
from app.models import CardItem
from app.services.classifier import seed_default_season67_rules
from app.services.svwbmeta import upsert_cards

STARTER_CARDS = [
    CardItem(card_id="svwb_c_sandalphon", name="圣德芬", name_en="Sandalphon", leader="C", card_type="minion", cost=6, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_e_skyspear", name="天枪", name_en="Sky Spear", leader="E", card_type="spell", cost=3, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_e_fan", name="歌迷姐", name_en="Devoted Fan", leader="E", card_type="minion", cost=2, rarity="Silver", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_w_mindctrl", name="脑控哥", name_en="Mind Weaver", leader="W", card_type="minion", cost=7, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_w_apprentice", name="法小妹", name_en="Arcane Apprentice", leader="W", card_type="minion", cost=2, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_w_earthgirl", name="地雷妹", name_en="Earth Sigil Alchemist", leader="W", card_type="minion", cost=4, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_r_snowleopard", name="雪豹", name_en="Frost Leopard Commander", leader="R", card_type="minion", cost=5, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_d_xiaofeng", name="小风", name_en="Gale Draker", leader="D", card_type="minion", cost=4, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_d_nanniang", name="男娘", name_en="Azure Dragoon", leader="D", card_type="minion", cost=5, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_d_serpent", name="蛇妹", name_en="Serpent Oracle", leader="D", card_type="minion", cost=3, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_nmr_shamu", name="莎木", name_en="Shamu", leader="Nmr", card_type="minion", cost=4, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_nmr_check", name="验牌", name_en="Soul Inspector", leader="Nmr", card_type="spell", cost=2, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_nmr_belial", name="彼列", name_en="Belial", leader="Nmr", card_type="minion", cost=8, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_nmr_lover", name="恋人", name_en="The Lovers", leader="Nmr", card_type="minion", cost=6, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_nmr_esela", name="艾瑟拉", name_en="Esela", leader="Nmr", card_type="minion", cost=3, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_nm_mowan", name="魔丸", name_en="Chaos Orb", leader="Nm", card_type="amulet", cost=5, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_nm_jiaxin", name="嘉欣", name_en="Artifact Architect", leader="Nm", card_type="minion", cost=4, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_b_sige", name="四哥", name_en="Crest Warden", leader="B", card_type="minion", cost=6, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_b_tianshu", name="天书", name_en="Celestial Tome", leader="B", card_type="amulet", cost=2, rarity="Gold", expansion="第7弹", image_url="", source="starter"),
    CardItem(card_id="svwb_b_kangdima", name="康蒂玛", name_en="Candima", leader="B", card_type="minion", cost=5, rarity="Legendary", expansion="第7弹", image_url="", source="starter"),
]

SAMPLE_ARCHETYPES = [
    ("W", "手法", ["脑控哥", "法小妹"], 28),
    ("W", "土法", ["地雷妹"], 16),
    ("Nmr", "抉择梦", ["莎木"], 24),
    ("Nmr", "奥义梦", ["彼列", "圣德芬"], 18),
    ("Nmr", "快攻梦", ["艾瑟拉"], 11),
    ("R", "连协皇", ["雪豹"], 22),
    ("D", "跳费龙", ["蛇妹"], 19),
    ("D", "控龙", ["圣德芬", "男娘"], 10),
    ("E", "进化妖", ["圣德芬", "天枪", "歌迷姐"], 17),
    ("Nm", "二妹鱼", ["魔丸"], 15),
    ("Nm", "造物鱼", ["嘉欣"], 12),
    ("B", "纹章教", ["四哥"], 14),
    ("B", "护符教", ["天书", "康蒂玛"], 9),
]


def seed_starter_workspace() -> dict[str, int]:
    """初始化演示卡牌、第67弹经典分类规则与第66/67弹示例连胜数据，让用户首次打开即可体验完整图表与导出。"""
    cards_added = upsert_cards(STARTER_CARDS, replace_existing=False)
    rules_added = seed_default_season67_rules()

    with get_conn() as conn:
        existing_records = conn.execute("SELECT COUNT(*) AS c FROM deck_records").fetchone()["c"]
        if existing_records > 0:
            return {"cards": cards_added, "rules": rules_added, "records": 0}

        rng = random.Random(20261206)
        players_pool = [f"SVPlayer_{i:02d}" for i in range(1, 56)]
        now = utc_now_iso()
        records_inserted = 0

        # 生成第 66 弹与第 67 弹示例数据，便于直接体验跨弹留存分析
        for season_id, base_day, weight_scale in (("66", date(2026, 10, 15), 0.72), ("67", date(2026, 11, 20), 1.0)):
            for leader, arch, key_cards, base_cnt in SAMPLE_ARCHETYPES:
                cnt = max(3, int(base_cnt * weight_scale))
                for _ in range(cnt):
                    dt = base_day + timedelta(days=rng.randint(0, 13))
                    author = rng.choice(players_pool[:38] if season_id == "66" else players_pool[8:])
                    streak = rng.choice([5, 5, 6, 7, 8, 10, 12, 15])
                    conn.execute(
                        """
                        INSERT INTO deck_records (
                            job_id, season_id, leader, group_name, mp, win_streak,
                            record_date, author, image_urls_json, local_image_paths_json,
                            recognized_cards_json, archetype_name, confidence, verified, created_at
                        ) VALUES ('seed_demo', ?, ?, 'diamond', 'Master', ?, ?, ?, '[]', '[]', ?, ?, ?, 1, ?)
                        """,
                        (
                            season_id, leader, streak, dt.strftime("%Y-%m-%d"), author,
                            json.dumps(key_cards, ensure_ascii=False), arch,
                            round(rng.uniform(0.84, 0.98), 3), now,
                        ),
                    )
                    records_inserted += 1

    return {"cards": cards_added, "rules": rules_added, "records": records_inserted}
