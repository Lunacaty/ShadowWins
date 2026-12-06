export interface LeaderInfo {
  code: string;
  zh: string;
  en: string;
}

export interface CardItem {
  card_id: string;
  name: string;
  name_en: string;
  name_jp: string;
  leader: string;
  card_type: 'minion' | 'spell' | 'amulet';
  cost: number;
  rarity: string;
  expansion: string;
  image_url: string;
  local_image_path: string;
  has_templates: boolean;
  template_count: number;
  source: string;
}

export interface RuleConditionGroup {
  require_all: string[];
  exclude_any: string[];
}

export interface ArchetypeRule {
  id: number;
  season_id: string;
  leader: string;
  archetype_name: string;
  priority: number;
  condition_groups: RuleConditionGroup[];
  key_card_ids: string[];
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface TierDeckItem {
  id: number;
  tier_rank: string;
  deck_name: string;
  leader: string;
  score: number;
  win_rate: number;
  share_percent: number;
  tags: string[];
  source_url: string;
  updated_at: string;
}

export interface CrSnapshotItem {
  id: number;
  snapshot_date: string;
  label: string;
  leader: string;
  value: number;
  percent: number;
  updated_at: string;
}

export interface CrResponse {
  dates: string[];
  active_date: string;
  items: CrSnapshotItem[];
}

export interface ScrapeJob {
  job_id: string;
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  params: Record<string, unknown>;
  progress: number;
  total_records: number;
  diamond_records: number;
  logs: string[];
  summary: {
    leader_counts?: Record<string, number>;
    diamond_counts?: Record<string, number>;
    total?: number;
    diamond_total?: number;
  };
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface DeckRecord {
  id: number;
  job_id: string;
  season_id: string;
  leader: string;
  group_name: string;
  mp: string;
  win_streak: number;
  record_date: string;
  author: string;
  image_urls: string[];
  local_image_paths: string[];
  recognized_cards: string[];
  archetype_name: string;
  confidence: number;
  verified: boolean;
}

export interface ScrapeBatch {
  job_id: string;
  season_id: string;
  status: string;
  start_date: string;
  end_date: string;
  mp: string;
  group: string;
  win_streak: string;
  total_records: number;
  diamond_records: number;
  created_at: string;
  updated_at: string;
  label: string;
}

export interface OverviewAnalytics {
  kpis: {
    total_records: number;
    classified_records: number;
    classified_rate: number;
    unique_players: number;
    unique_archetypes: number;
    card_library_count: number;
    template_ready_count: number;
    rule_count: number;
  };
  available_seasons: string[];
  available_batches: ScrapeBatch[];
  active_batch: string;
  leader_distribution: Array<{
    leader: string;
    name: string;
    count: number;
    percent: number;
  }>;
  archetype_distribution: Array<{
    name: string;
    leader: string;
    leader_zh: string;
    count: number;
    percent: number;
  }>;
  daily_trend: Array<{
    date: string;
    count: number;
  }>;
  top_players: Array<{
    author: string;
    count: number;
  }>;
}

export interface RetentionAnalytics {
  prev_season: string;
  curr_season: string;
  prev_total_users: number;
  curr_total_users: number;
  returning_user_count: number;
  returning_user_rate: number;
  hyperactive_user_count: number;
  hyperactive_user_rate: number;
  same_deck_repeat_count: number;
  same_deck_repeat_rate: number;
  cross_season_same_deck_count: number;
  cross_season_same_deck_rate: number;
  leaderboard: Array<{
    author: string;
    uploads: number;
    returning: boolean;
    prev_uploads: number;
    favorite_deck: string;
    favorite_deck_count: number;
    favorite_leader: string;
    deck_breakdown: Record<string, number>;
  }>;
}

export interface RecognitionMatch {
  card_name: string;
  confidence: number;
  bbox: { x: number; y: number; w: number; h: number };
  template_file: string;
}

export interface SingleImageTestResult {
  ok: boolean;
  error?: string;
  image_size?: { width: number; height: number };
  matched_cards?: RecognitionMatch[];
  recognized_card_names?: string[];
  archetype_name?: string;
  avg_confidence?: number;
}

export interface AppSettings {
  proxy: string;
  svwbmeta_url: string;
  default_season_id: string;
  recognition_threshold: number;
}

export interface DesktopBridge {
  isElectron: boolean;
  syncSvwbCardsViaBrowser: (url?: string) => Promise<{
    ok: boolean;
    cards: Array<Partial<CardItem>>;
    message: string;
  }>;
  syncSvwbTierViaBrowser?: (url?: string) => Promise<{
    ok: boolean;
    items: Array<Partial<TierDeckItem>>;
    message: string;
  }>;
  syncSvwbCrViaBrowser?: (url?: string) => Promise<{
    ok: boolean;
    items: Array<Partial<CrSnapshotItem>>;
    snapshot_date: string;
    message: string;
  }>;
  openExternal: (url: string) => Promise<void>;
}

declare global {
  interface Window {
    shadowwinsDesktop?: DesktopBridge;
  }
}
