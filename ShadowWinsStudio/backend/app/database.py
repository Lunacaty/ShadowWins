from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator

from app.config import DB_PATH


def utc_now_iso() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cards (
                card_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                name_en TEXT DEFAULT '',
                name_jp TEXT DEFAULT '',
                leader TEXT NOT NULL DEFAULT 'C',
                card_type TEXT NOT NULL DEFAULT 'minion',
                cost INTEGER NOT NULL DEFAULT 0,
                rarity TEXT DEFAULT 'Bronze',
                expansion TEXT DEFAULT '',
                image_url TEXT DEFAULT '',
                local_image_path TEXT DEFAULT '',
                has_templates INTEGER NOT NULL DEFAULT 0,
                template_count INTEGER NOT NULL DEFAULT 0,
                source TEXT DEFAULT 'svwbmeta',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS archetype_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                season_id TEXT NOT NULL,
                leader TEXT NOT NULL,
                archetype_name TEXT NOT NULL,
                priority INTEGER NOT NULL DEFAULT 100,
                condition_groups_json TEXT NOT NULL DEFAULT '[]',
                key_card_ids_json TEXT NOT NULL DEFAULT '[]',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scrape_jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                params_json TEXT NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                total_records INTEGER NOT NULL DEFAULT 0,
                diamond_records INTEGER NOT NULL DEFAULT 0,
                logs_json TEXT NOT NULL DEFAULT '[]',
                summary_json TEXT NOT NULL DEFAULT '{}',
                error_message TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS deck_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT DEFAULT '',
                season_id TEXT NOT NULL,
                leader TEXT NOT NULL,
                group_name TEXT NOT NULL DEFAULT 'diamond',
                mp TEXT NOT NULL DEFAULT 'Master',
                win_streak INTEGER NOT NULL DEFAULT 5,
                record_date TEXT NOT NULL,
                author TEXT DEFAULT '',
                image_urls_json TEXT NOT NULL DEFAULT '[]',
                local_image_paths_json TEXT NOT NULL DEFAULT '[]',
                recognized_cards_json TEXT NOT NULL DEFAULT '[]',
                archetype_name TEXT DEFAULT '未分类',
                confidence REAL DEFAULT 0.0,
                verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS svwb_tiers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tier_rank TEXT NOT NULL DEFAULT 'T1',
                deck_name TEXT NOT NULL,
                leader TEXT NOT NULL DEFAULT 'C',
                score REAL DEFAULT 0.0,
                win_rate REAL DEFAULT 0.0,
                share_percent REAL DEFAULT 0.0,
                tags_json TEXT NOT NULL DEFAULT '[]',
                source_url TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS svwb_cr_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_date TEXT NOT NULL,
                label TEXT NOT NULL,
                leader TEXT NOT NULL DEFAULT 'C',
                value REAL NOT NULL DEFAULT 0.0,
                percent REAL NOT NULL DEFAULT 0.0,
                raw_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_deck_season ON deck_records(season_id);
            CREATE INDEX IF NOT EXISTS idx_deck_leader ON deck_records(leader);
            CREATE INDEX IF NOT EXISTS idx_deck_archetype ON deck_records(archetype_name);
            CREATE INDEX IF NOT EXISTS idx_deck_author ON deck_records(author);
            CREATE INDEX IF NOT EXISTS idx_cr_date ON svwb_cr_snapshots(snapshot_date);

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL
            );
            """
        )


def get_setting(key: str, default=None):
    with get_conn() as conn:
        row = conn.execute("SELECT value_json FROM app_settings WHERE key = ?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["value_json"])
        except Exception:
            return default


def set_setting(key: str, value) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO app_settings(key, value_json) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
            """,
            (key, json.dumps(value, ensure_ascii=False)),
        )
