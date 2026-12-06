from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class CardItem(BaseModel):
    card_id: str
    name: str
    name_en: str = ""
    name_jp: str = ""
    leader: str = "C"  # E, R, W, D, B, Nmr, Nm, C
    card_type: Literal["minion", "spell", "amulet"] = "minion"
    cost: int = 0
    rarity: str = "Bronze"
    expansion: str = ""
    image_url: str = ""
    local_image_path: str = ""
    has_templates: bool = False
    template_count: int = 0
    source: str = "svwbmeta"


class CardImportRequest(BaseModel):
    cards: list[CardItem]
    replace_existing: bool = False


class SyncSvwbRequest(BaseModel):
    url: str = "https://svwbmeta.com/cards"
    proxy: Optional[str] = None
    download_images: bool = False


class BuildTemplatesRequest(BaseModel):
    card_ids: list[str]
    proxy: Optional[str] = None
    force_rebuild: bool = False


class RuleConditionGroup(BaseModel):
    """一个条件组内所有卡同时命中(AND)，多个条件组之间为(OR)。"""
    require_all: list[str] = Field(default_factory=list)
    exclude_any: list[str] = Field(default_factory=list)


class ArchetypeRuleIn(BaseModel):
    season_id: str = "67"
    leader: str
    archetype_name: str
    priority: int = 100
    condition_groups: list[RuleConditionGroup] = Field(default_factory=list)
    key_card_ids: list[str] = Field(default_factory=list)
    notes: str = ""


class ArchetypeRuleOut(ArchetypeRuleIn):
    id: int
    created_at: str
    updated_at: str


class ScrapeJobCreate(BaseModel):
    start_date: str  # yyyy/MM/dd or yyyy-MM-dd
    end_date: str
    mp: str = "Master"
    group: str = "diamond"
    more: str = "5"
    season_id: str = "67"
    format: str = "rotation"
    leaders: list[str] = Field(default_factory=lambda: ["E", "R", "W", "D", "B", "Nmr", "Nm"])
    include_diamond_split: bool = True
    save_images: bool = False
    proxy: Optional[str] = None
    max_pages_per_leader: int = 80


class RecognitionRunRequest(BaseModel):
    job_id: Optional[str] = None
    season_id: str = "67"
    threshold: float = 0.75
    only_unclassified: bool = True


class DeckCorrectionRequest(BaseModel):
    archetype_name: str
    verified: bool = True


class PieExportRequest(BaseModel):
    season_id: Optional[str] = None
    leader: Optional[str] = None
    job_id: Optional[str] = None
    group_by: Literal["archetype", "leader"] = "archetype"
    title: Optional[str] = None
    theme_palette: list[str] = Field(default_factory=list)
    dark_mode: bool = False
    min_percent_merge: float = 1.5
    width: int = 1400
    height: int = 920


class SettingsUpdate(BaseModel):
    proxy: Optional[str] = None
    svwbmeta_url: Optional[str] = None
    default_season_id: Optional[str] = None
    recognition_threshold: Optional[float] = None
    extra: dict[str, Any] = Field(default_factory=dict)
