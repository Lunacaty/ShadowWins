import { BrowserWindow } from 'electron';

export interface ScrapedSvwbCard {
  card_id: string;
  name: string;
  name_en?: string;
  name_jp?: string;
  leader: string;
  card_type: 'minion' | 'spell' | 'amulet';
  cost: number;
  rarity: string;
  expansion: string;
  image_url: string;
  source: string;
}

export interface ScrapedTierDeck {
  tier_rank: string;
  deck_name: string;
  leader: string;
  score: number;
  win_rate: number;
  share_percent: number;
  tags: string[];
  source_url: string;
}

export interface ScrapedCrItem {
  label: string;
  leader: string;
  value: number;
  percent: number;
  snapshot_date?: string;
}

function normalizeLeader(raw: unknown): string {
  const s = String(raw ?? '').trim().toLowerCase();
  if (!s) return 'C';
  if (['e', '1', 'elf', 'forest', 'forestcraft', '妖精', '精靈', 'エルフ'].some((k) => s.includes(k))) return 'E';
  if (['r', '2', 'royal', 'sword', 'swordcraft', '皇家', 'ロイヤル'].some((k) => s.includes(k))) return 'R';
  if (['w', '3', 'witch', 'rune', 'runecraft', '法师', '法師', '巫師', 'ウィッチ'].some((k) => s.includes(k))) return 'W';
  if (['d', '4', 'dragon', 'dragoncraft', '龙', '龍', 'ドラゴン'].some((k) => s.includes(k))) return 'D';
  if (['nmr', '5', 'nightmare', 'abyss', 'abysscraft', '梦魇', '夢魘', '夜魔', 'ナイトメア'].some((k) => s.includes(k))) return 'Nmr';
  if (['b', '6', 'bishop', 'haven', 'havencraft', '主教', 'ビショップ'].some((k) => s.includes(k))) return 'B';
  if (['nm', '7', 'nemesis', 'portal', 'portalcraft', '超越', '復仇者', '复仇者', 'ネメシス'].some((k) => s.includes(k))) return 'Nm';
  return 'C';
}

function normalizeCardType(raw: unknown): 'minion' | 'spell' | 'amulet' {
  const s = String(raw ?? '').toLowerCase();
  if (s === '2' || s.includes('spell') || s.includes('法术') || s.includes('法術') || s.includes('スペル')) return 'spell';
  if (s === '3' || s === '4' || s.includes('amulet') || s.includes('护符') || s.includes('護符') || s.includes('アミュレット')) return 'amulet';
  return 'minion';
}

function normalizeRarity(raw: unknown): string {
  const s = String(raw ?? '').toLowerCase();
  if (s === '4' || s.includes('legend') || s.includes('传说') || s.includes('傳說') || s.includes('虹')) return 'Legendary';
  if (s === '3' || s.includes('gold') || s.includes('金')) return 'Gold';
  if (s === '2' || s.includes('silver') || s.includes('银') || s.includes('銀')) return 'Silver';
  return 'Bronze';
}

function resolveUrl(raw: string, base: string): string {
  if (!raw) return '';
  if (raw.startsWith('http://') || raw.startsWith('https://')) return raw;
  try {
    return new URL(raw, base).toString();
  } catch {
    return raw;
  }
}

function extractCardsFromJson(payload: unknown, baseUrl: string, source: string): ScrapedSvwbCard[] {
  let arr: Array<Record<string, unknown>> = [];
  if (Array.isArray(payload)) {
    arr = payload.filter((x): x is Record<string, unknown> => Boolean(x && typeof x === 'object'));
  } else if (payload && typeof payload === 'object') {
    const obj = payload as Record<string, unknown>;
    for (const k of ['cards', 'data', 'items', 'list', 'results', 'records']) {
      const v = obj[k];
      if (Array.isArray(v) && v.length > 0 && typeof v[0] === 'object') {
        arr = v as Array<Record<string, unknown>>;
        break;
      }
    }
  }

  const out: ScrapedSvwbCard[] = [];
  const seen = new Set<string>();
  arr.forEach((row, idx) => {
    const name = String(
      row.name_zh ?? row.name_cn ?? row.name_tw ?? row.zh_name ?? row.cn_name ?? row.name ?? row.card_name ?? row.title ?? '',
    ).trim();
    if (!name) return;

    const rawImg = String(
      row.image_url ?? row.image ?? row.img ?? row.img_url ?? row.card_image ?? row.art_url ?? row.thumbnail ?? row.pic ?? '',
    ).trim();
    const imgUrl = resolveUrl(rawImg, baseUrl);
    const id = String(row.card_id ?? row.id ?? row.code ?? `${source}_${idx}_${name.slice(0, 10)}`);
    if (seen.has(id)) return;
    seen.add(id);

    const costNum = Number(row.cost ?? row.pp ?? 0);
    out.push({
      card_id: id,
      name,
      name_en: String(row.name_en ?? row.en_name ?? ''),
      name_jp: String(row.name_jp ?? row.jp_name ?? ''),
      leader: normalizeLeader(row.leader ?? row.class ?? row.craft ?? row.clan ?? row.job ?? row.class_id),
      card_type: normalizeCardType(row.card_type ?? row.type ?? row.kind),
      cost: Number.isFinite(costNum) ? costNum : 0,
      rarity: normalizeRarity(row.rarity),
      expansion: String(row.expansion ?? row.pack ?? row.set_name ?? row.card_set ?? row.card_set_name ?? ''),
      image_url: imgUrl,
      source,
    });
  });

  // 确认这是卡牌数组（至少含卡图或费用/职业字段）
  const validWithMediaOrMeta = out.filter((c) => c.image_url || c.cost > 0 || c.expansion);
  return validWithMediaOrMeta.length >= 5 ? out : [];
}

/**
 * 通用 Electron Chromium + CDP 网络拦截器：
 * 1. 自动拦截页面发出的所有 JSON API 响应（可拿到最精准的官方卡牌/Tier/CR字段）
 * 2. 若遇 Cloudflare 盾牌自动显示窗口供手动点一次通过，通过后自动采集并关闭
 */
async function openAndCaptureJson(
  targetUrl: string,
  title: string,
  maxWaitMs = 50_000,
): Promise<{ win: BrowserWindow; jsonPayloads: Array<{ url: string; data: unknown }> }> {
  const win = new BrowserWindow({
    width: 1260,
    height: 860,
    show: false,
    title,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
    },
  });
  // 用真实 Chrome UA（去掉 Electron 标识），否则 Cloudflare 会一直卡在"请稍候…"
  win.webContents.setUserAgent(
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
  );

  const jsonPayloads: Array<{ url: string; data: unknown }> = [];
  const pendingReqIds = new Map<string, string>();

  try {
    win.webContents.debugger.attach('1.3');
    await win.webContents.debugger.sendCommand('Network.enable');
    win.webContents.debugger.on('message', async (_event, method, params) => {
      if (method === 'Network.responseReceived') {
        const mime = String(params?.response?.mimeType ?? '').toLowerCase();
        const url = String(params?.response?.url ?? '');
        if (mime.includes('json') || url.includes('/api/') || url.endsWith('.json')) {
          pendingReqIds.set(params.requestId, url);
        }
      } else if (method === 'Network.loadingFinished') {
        const url = pendingReqIds.get(params.requestId);
        if (!url) return;
        pendingReqIds.delete(params.requestId);
        try {
          const bodyRes = await win.webContents.debugger.sendCommand('Network.getResponseBody', {
            requestId: params.requestId,
          });
          const text = bodyRes.base64Encoded
            ? Buffer.from(bodyRes.body, 'base64').toString('utf8')
            : String(bodyRes.body ?? '');
          const parsed = JSON.parse(text);
          jsonPayloads.push({ url, data: parsed });
        } catch {
          // ignore non-json
        }
      }
    });
  } catch {
    // debugger attach optional
  }

  await win.loadURL(targetUrl);

  const startedAt = Date.now();
  while (Date.now() - startedAt < maxWaitMs) {
    if (win.isDestroyed()) break;
    const pageTitle = win.getTitle().toLowerCase();
    if (pageTitle.includes('just a moment') || pageTitle.includes('attention required') || pageTitle.includes('cloudflare')) {
      if (!win.isVisible()) win.show();
      await new Promise((r) => setTimeout(r, 1500));
      continue;
    }
    if (jsonPayloads.length > 0 && Date.now() - startedAt > 4000) {
      break;
    }
    if (Date.now() - startedAt > 8500) {
      break;
    }
    await new Promise((r) => setTimeout(r, 800));
  }

  return { win, jsonPayloads };
}

export async function syncSvwbCardsViaBrowser(
  targetUrl = 'https://svwbmeta.com/cards',
): Promise<{ ok: boolean; cards: ScrapedSvwbCard[]; message: string }> {
  const origin = new URL(targetUrl).origin;
  const sourceTag = origin.includes('hypd.asia') ? 'sva.hypd.asia' : 'svwbmeta-browser';
  let win: BrowserWindow | null = null;

  try {
    const captured = await openAndCaptureJson(targetUrl, `正在同步官方卡牌 (${origin})...`);
    win = captured.win;

    // 1. 优先从拦截到的官方 JSON API 提取（包含完整费用、职业、稀有度、卡包、卡图）
    let bestCards: ScrapedSvwbCard[] = [];
    for (const p of captured.jsonPayloads) {
      const candidate = extractCardsFromJson(p.data, origin, sourceTag);
      if (candidate.length > bestCards.length) {
        bestCards = candidate;
      }
    }

    // 2. 若无 JSON API，回退到 DOM 智能提取
    if (bestCards.length === 0 && !win.isDestroyed()) {
      const domCards = await win.webContents.executeJavaScript(`
        (() => {
          const imgs = Array.from(document.querySelectorAll('img'));
          const results = [];
          const seen = new Set();
          imgs.forEach((img, idx) => {
            const src = img.currentSrc || img.src || img.getAttribute('data-src') || '';
            if (!src || src.startsWith('data:')) return;
            const low = src.toLowerCase();
            if (low.includes('logo') || low.includes('icon') || low.includes('favicon') || low.includes('banner')) return;
            const rect = img.getBoundingClientRect();
            if (rect.width < 44 || rect.height < 44) return;
            const cardEl = img.closest('[class*="card"], article, li, a, div');
            const rawText = (img.alt || img.title || (cardEl ? cardEl.innerText : '') || '').trim();
            const firstLine = rawText.split('\\n').map(s => s.trim()).filter(Boolean)[0] || '';
            if (!firstLine) return;
            const key = firstLine + '|' + src;
            if (seen.has(key)) return;
            seen.add(key);
            const costMatch = rawText.match(/(?:^|\\s)(\\d{1,2})(?:\\s|$)/);
            results.push({
              card_id: '${sourceTag}_dom_' + idx + '_' + encodeURIComponent(firstLine).slice(0, 16),
              name: firstLine.slice(0, 42),
              leader: 'C',
              card_type: 'minion',
              cost: costMatch ? parseInt(costMatch[1], 10) : 0,
              rarity: 'Bronze',
              expansion: '',
              image_url: src,
              source: '${sourceTag}'
            });
          });
          return results;
        })();
      `);
      if (Array.isArray(domCards)) {
        bestCards = domCards as ScrapedSvwbCard[];
      }
    }

    if (bestCards.length === 0) {
      return { ok: false, cards: [], message: `未能从 ${targetUrl} 捕获到官方卡牌，可尝试切换备用源 https://sva.hypd.asia/ 或检查代理。` };
    }
    return {
      ok: true,
      cards: bestCards,
      message: `已成功从 ${origin} 捕获 ${bestCards.length} 张官方影之诗2卡牌与卡图 URL！`,
    };
  } catch (err) {
    return { ok: false, cards: [], message: `内置浏览器同步失败: ${(err as Error).message}` };
  } finally {
    if (win && !win.isDestroyed()) win.destroy();
  }
}

export async function syncSvwbTierViaBrowser(
  targetUrl = 'https://svwbmeta.com/tier',
): Promise<{ ok: boolean; items: ScrapedTierDeck[]; message: string }> {
  let win: BrowserWindow | null = null;
  try {
    const captured = await openAndCaptureJson(targetUrl, '正在同步 svwbmeta.com/tier 卡组梯队...');
    win = captured.win;

    const items: ScrapedTierDeck[] = [];
    const seen = new Set<string>();

    // 1. 解析拦截到的 JSON
    for (const p of captured.jsonPayloads) {
      const list = Array.isArray(p.data)
        ? p.data
        : p.data && typeof p.data === 'object'
          ? ((p.data as Record<string, unknown>).decks ||
              (p.data as Record<string, unknown>).tiers ||
              (p.data as Record<string, unknown>).data ||
              [])
          : [];
      if (!Array.isArray(list)) continue;
      for (const row of list) {
        if (!row || typeof row !== 'object') continue;
        const r = row as Record<string, unknown>;
        const name = String(r.deck_name ?? r.archetype ?? r.name_zh ?? r.name ?? r.title ?? '').trim();
        if (!name || seen.has(name)) continue;
        if (!(r.tier || r.tier_rank || r.rank || r.score || r.winrate || r.win_rate || r.share)) continue;
        seen.add(name);
        items.push({
          tier_rank: String(r.tier_rank ?? r.tier ?? r.rank ?? 'T1').toUpperCase(),
          deck_name: name,
          leader: normalizeLeader(r.leader ?? r.class ?? r.craft ?? name),
          score: Number(r.score ?? 0) || 0,
          win_rate: Number(r.win_rate ?? r.winrate ?? 0) || 0,
          share_percent: Number(r.share_percent ?? r.share ?? r.usage ?? 0) || 0,
          tags: Array.isArray(r.tags) ? r.tags.map(String) : [],
          source_url: targetUrl,
        });
      }
    }

    // 2. DOM 回退提取 Tier 分组与卡组名
    if (items.length === 0 && !win.isDestroyed()) {
      const domItems = await win.webContents.executeJavaScript(`
        (() => {
          const out = [];
          const seen = new Set();
          let currentTier = 'T1';
          const nodes = document.querySelectorAll('h1,h2,h3,h4,[class*="tier"],[class*="deck"],a[href*="deck"],a[href*="type"]');
          nodes.forEach((el) => {
            const txt = (el.innerText || '').trim();
            if (!txt) return;
            const tierMatch = txt.match(/^(?:tier\\s*|t)([0-4sS])/i);
            if (tierMatch && txt.length <= 12) {
              currentTier = 'T' + tierMatch[1].toUpperCase();
              return;
            }
            const firstLine = txt.split('\\n').map(s => s.trim()).filter(Boolean)[0] || '';
            if (firstLine.length >= 2 && firstLine.length <= 28 && !seen.has(firstLine) && !/^tier/i.test(firstLine)) {
              const pctMatch = txt.match(/(\\d+(?:\\.\\d+)?)%/);
              seen.add(firstLine);
              out.push({
                tier_rank: currentTier,
                deck_name: firstLine,
                leader: 'C',
                score: 0,
                win_rate: 0,
                share_percent: pctMatch ? parseFloat(pctMatch[1]) : 0,
                tags: [],
                source_url: window.location.href
              });
            }
          });
          return out.slice(0, 40);
        })();
      `);
      if (Array.isArray(domItems)) {
        for (const d of domItems) {
          items.push({
            ...d,
            leader: normalizeLeader(d.leader || d.deck_name),
          });
        }
      }
    }

    if (items.length === 0) {
      return { ok: false, items: [], message: '未在 svwbmeta.com/tier 页面捕获到卡组列表，请确认网络连通后重试。' };
    }
    return { ok: true, items, message: `已从 svwbmeta.com/tier 同步 ${items.length} 个梯队卡组！` };
  } catch (err) {
    return { ok: false, items: [], message: `Tier 榜同步失败: ${(err as Error).message}` };
  } finally {
    if (win && !win.isDestroyed()) win.destroy();
  }
}

export async function syncSvwbCrViaBrowser(
  targetUrl = 'https://svwbmeta.com/cr',
): Promise<{ ok: boolean; items: ScrapedCrItem[]; snapshot_date: string; message: string }> {
  let win: BrowserWindow | null = null;
  const today = new Date().toISOString().slice(0, 10);

  try {
    const captured = await openAndCaptureJson(targetUrl, '正在同步 svwbmeta.com/cr 每日 CR 分数据...');
    win = captured.win;

    const items: ScrapedCrItem[] = [];
    const seen = new Set<string>();

    for (const p of captured.jsonPayloads) {
      const list = Array.isArray(p.data)
        ? p.data
        : p.data && typeof p.data === 'object'
          ? ((p.data as Record<string, unknown>).cr ||
              (p.data as Record<string, unknown>).items ||
              (p.data as Record<string, unknown>).data ||
              [])
          : [];
      if (!Array.isArray(list)) continue;
      for (const row of list) {
        if (!row || typeof row !== 'object') continue;
        const r = row as Record<string, unknown>;
        const label = String(r.deck_name ?? r.name ?? r.class ?? r.leader ?? r.label ?? '').trim();
        const val = Number(r.cr ?? r.value ?? r.score ?? r.count ?? r.points ?? 0);
        if (!label || !Number.isFinite(val) || val <= 0 || seen.has(label)) continue;
        seen.add(label);
        items.push({
          label,
          leader: normalizeLeader(r.leader ?? r.class ?? label),
          value: val,
          percent: Number(r.percent ?? 0) || 0,
        });
      }
    }

    if (items.length === 0 && !win.isDestroyed()) {
      const domCr = await win.webContents.executeJavaScript(`
        (() => {
          const out = [];
          const seen = new Set();
          const rows = document.querySelectorAll('tr, [class*="row"], [class*="item"], [class*="card"], li');
          rows.forEach((el) => {
            const txt = (el.innerText || '').trim();
            if (!txt || txt.length > 80) return;
            const numMatch = txt.match(/(\\d{3,5}(?:\\.\\d+)?)/);
            if (!numMatch) return;
            const label = txt.replace(numMatch[0], '').replace(/[：:|\\n\\t]+/g, ' ').trim().slice(0, 24);
            if (!label || seen.has(label)) return;
            seen.add(label);
            out.push({
              label,
              leader: 'C',
              value: parseFloat(numMatch[1]),
              percent: 0
            });
          });
          return out.slice(0, 20);
        })();
      `);
      if (Array.isArray(domCr)) {
        for (const d of domCr) {
          items.push({ ...d, leader: normalizeLeader(d.leader || d.label) });
        }
      }
    }

    if (items.length === 0) {
      return { ok: false, items: [], snapshot_date: today, message: '未在 svwbmeta.com/cr 页面捕获到 CR 分数值。' };
    }
    return { ok: true, items, snapshot_date: today, message: `已从 svwbmeta.com/cr 同步 ${items.length} 条每日 CR 分数据！` };
  } catch (err) {
    return { ok: false, items: [], snapshot_date: today, message: `CR 分同步失败: ${(err as Error).message}` };
  } finally {
    if (win && !win.isDestroyed()) win.destroy();
  }
}
