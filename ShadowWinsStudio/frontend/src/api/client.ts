import type {
  AppSettings,
  ArchetypeRule,
  CardItem,
  CrResponse,
  CrSnapshotItem,
  DeckRecord,
  LeaderInfo,
  OverviewAnalytics,
  RetentionAnalytics,
  RuleConditionGroup,
  ScrapeJob,
  SingleImageTestResult,
  TierDeckItem,
} from '../types';

const API_BASE =
  typeof window !== 'undefined' && window.location.protocol === 'file:'
    ? 'http://127.0.0.1:8765'
    : '';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers ?? {}),
    },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || data.message || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export function cardImageProxyUrl(imageUrl: string): string {
  if (!imageUrl) return '';
  return `${API_BASE}/api/cards/image-proxy?url=${encodeURIComponent(imageUrl)}`;
}

export const api = {
  health: () => request<{ ok: boolean; version: string }>('/api/health'),

  meta: () =>
    request<{
      leaders: LeaderInfo[];
      mps: string[];
      groups: string[];
      group_labels: Record<string, string>;
      streak_options: string[];
      settings: AppSettings;
    }>('/api/meta'),

  updateSettings: (payload: Partial<AppSettings>) =>
    request<{ ok: boolean }>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  listCards: (params: Record<string, string | number | boolean | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== 'all') qs.set(k, String(v));
    });
    return request<{
      cards: CardItem[];
      total: number;
      page: number;
      page_size: number;
      expansions: string[];
      rarities?: string[];
    }>(`/api/cards?${qs.toString()}`);
  },

  syncSvwbCards: (payload: { url?: string; proxy?: string }) =>
    request<{ ok: boolean; count: number; needs_browser_bridge: boolean; message: string; details: string[] }>(
      '/api/cards/sync',
      { method: 'POST', body: JSON.stringify(payload) },
    ),

  importCards: (cards: Array<Partial<CardItem>>, replace_existing = false) =>
    request<{ ok: boolean; imported: number }>('/api/cards/import', {
      method: 'POST',
      body: JSON.stringify({ cards, replace_existing }),
    }),

  clearCards: (only_starter = false) =>
    request<{ ok: boolean; deleted: number }>(`/api/cards/clear?only_starter=${only_starter}`, {
      method: 'DELETE',
    }),

  buildTemplates: (card_ids: string[], force_rebuild = false) =>
    request<{ ok: boolean; built: number; skipped: number; failed: Array<{ card_id: string; name: string; reason: string }> }>(
      '/api/cards/build-templates',
      { method: 'POST', body: JSON.stringify({ card_ids, force_rebuild }) },
    ),

  // Tier 榜与每日 CR 分
  getTiers: () => request<{ items: TierDeckItem[]; total: number }>('/api/svwb/tier'),
  syncTiers: (url = 'https://svwbmeta.com/tier') =>
    request<{ ok: boolean; count: number; needs_browser_bridge: boolean; message: string }>(
      `/api/svwb/tier/sync?url=${encodeURIComponent(url)}`,
      { method: 'POST' },
    ),
  importTiers: (items: Array<Partial<TierDeckItem>>, replace_all = true) =>
    request<{ ok: boolean; imported: number }>('/api/svwb/tier/import', {
      method: 'POST',
      body: JSON.stringify({ items, replace_all }),
    }),

  getCr: (snapshot_date?: string) =>
    request<CrResponse>(
      `/api/svwb/cr${snapshot_date ? `?snapshot_date=${encodeURIComponent(snapshot_date)}` : ''}`,
    ),
  syncCr: (url = 'https://svwbmeta.com/cr') =>
    request<{ ok: boolean; count: number; needs_browser_bridge: boolean; message: string }>(
      `/api/svwb/cr/sync?url=${encodeURIComponent(url)}`,
      { method: 'POST' },
    ),
  importCr: (items: Array<Partial<CrSnapshotItem>>, snapshot_date?: string) =>
    request<{ ok: boolean; imported: number }>('/api/svwb/cr/import', {
      method: 'POST',
      body: JSON.stringify({ items, snapshot_date }),
    }),

  // 规则
  listRules: (season_id?: string, leader?: string) => {
    const qs = new URLSearchParams();
    if (season_id && season_id !== 'all') qs.set('season_id', season_id);
    if (leader && leader !== 'all') qs.set('leader', leader);
    return request<{ rules: ArchetypeRule[]; total: number }>(`/api/rules?${qs.toString()}`);
  },

  createRule: (payload: {
    season_id: string;
    leader: string;
    archetype_name: string;
    priority: number;
    condition_groups: RuleConditionGroup[];
    key_card_ids: string[];
    notes: string;
  }) =>
    request<{ ok: boolean; id: number }>('/api/rules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateRule: (
    ruleId: number,
    payload: {
      season_id: string;
      leader: string;
      archetype_name: string;
      priority: number;
      condition_groups: RuleConditionGroup[];
      key_card_ids: string[];
      notes: string;
    },
  ) =>
    request<{ ok: boolean; id: number }>(`/api/rules/${ruleId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  deleteRule: (ruleId: number) => request<{ ok: boolean }>(`/api/rules/${ruleId}`, { method: 'DELETE' }),

  seedSeason67Rules: () => request<{ ok: boolean; inserted: number }>('/api/rules/seed-season67', { method: 'POST' }),

  // 采集
  startScrapeJob: (payload: {
    start_date: string;
    end_date: string;
    mp: string;
    group: string;
    more: string;
    season_id: string;
    format: string;
    leaders: string[];
    include_diamond_split: boolean;
    save_images: boolean;
    proxy?: string;
  }) =>
    request<{ ok: boolean; job_id: string; status: string }>('/api/scraper/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listScrapeJobs: () => request<{ jobs: ScrapeJob[] }>('/api/scraper/jobs'),
  getScrapeJob: (jobId: string) => request<ScrapeJob>(`/api/scraper/jobs/${jobId}`),
  cancelScrapeJob: (jobId: string) =>
    request<{ ok: boolean }>(`/api/scraper/jobs/${jobId}/cancel`, { method: 'POST' }),

  // 识别
  runRecognition: (payload: {
    job_id?: string;
    season_id: string;
    threshold: number;
    only_unclassified: boolean;
  }) =>
    request<{ ok: boolean; processed: number; classified: number; skipped_no_image: number; distribution: Record<string, number> }>(
      '/api/recognition/run',
      { method: 'POST', body: JSON.stringify(payload) },
    ),

  testSingleImage: (file: File, leader: string, season_id: string, threshold: number) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('leader', leader);
    fd.append('season_id', season_id);
    fd.append('threshold', String(threshold));
    return request<SingleImageTestResult>('/api/recognition/test-image', {
      method: 'POST',
      body: fd,
    });
  },

  listRecords: (params: { season_id?: string; leader?: string; archetype?: string; limit?: number } = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== 'all') qs.set(k, String(v));
    });
    return request<{ records: DeckRecord[]; total: number }>(`/api/recognition/records?${qs.toString()}`);
  },

  correctRecord: (recordId: number, archetype_name: string, verified = true) =>
    request<{ ok: boolean }>(`/api/recognition/records/${recordId}`, {
      method: 'PATCH',
      body: JSON.stringify({ archetype_name, verified }),
    }),

  resetSeasonClassifications: (season_id: string) =>
    request<{ ok: boolean; reset_count: number }>(`/api/recognition/reset?season_id=${encodeURIComponent(season_id)}`, {
      method: 'POST',
    }),

  // 分析与导出
  overview: (season_id?: string, leader?: string, group_name?: string, job_id?: string) => {
    const qs = new URLSearchParams();
    if (season_id && season_id !== 'all') qs.set('season_id', season_id);
    if (leader && leader !== 'all') qs.set('leader', leader);
    if (group_name && group_name !== 'all') qs.set('group_name', group_name);
    if (job_id && job_id !== 'all') qs.set('job_id', job_id);
    return request<OverviewAnalytics>(`/api/analytics/overview?${qs.toString()}`);
  },

  retention: (prev_season: string, curr_season: string) =>
    request<RetentionAnalytics>(
      `/api/analytics/retention?prev_season=${encodeURIComponent(prev_season)}&curr_season=${encodeURIComponent(curr_season)}`,
    ),

  exportPiePngBackend: async (payload: {
    season_id?: string;
    job_id?: string;
    leader?: string;
    group_by: 'archetype' | 'leader';
    title?: string;
    theme_palette: string[];
    dark_mode: boolean;
    min_percent_merge?: number;
  }): Promise<Blob> => {
    const res = await fetch(`${API_BASE}/api/analytics/export-pie`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`导出失败 HTTP ${res.status}`);
    return res.blob();
  },

  exportCsvUrl: (season_id?: string, job_id?: string) => {
    const qs = new URLSearchParams();
    if (season_id && season_id !== 'all') qs.set('season_id', season_id);
    if (job_id && job_id !== 'all') qs.set('job_id', job_id);
    return `${API_BASE}/api/analytics/export-csv${qs.toString() ? `?${qs.toString()}` : ''}`;
  },

  seedDemo: () => request<{ ok: boolean; cards: number; rules: number; records: number }>('/api/analytics/seed-demo', { method: 'POST' }),
  clearDemo: () => request<{ ok: boolean; deleted: number }>('/api/analytics/clear-demo', { method: 'DELETE' }),
};
