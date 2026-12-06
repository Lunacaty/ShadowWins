import { BrowserWindow } from 'electron';

export interface ScrapedSvwbCard {
  card_id: string;
  name: string;
  leader: string;
  card_type: 'minion' | 'spell' | 'amulet';
  cost: number;
  rarity: string;
  expansion: string;
  image_url: string;
  source: string;
}

/**
 * Electron 内置 Chromium 同步桥：
 * 访问 https://svwbmeta.com/cards，自动等待 SPA 渲染（如遇 Cloudflare 验证则自动显示窗口供点击通过），
 * 随后直接从已渲染 DOM 提取全部影之诗2卡牌名称与高清卡图 URL 返回给前端入库。
 */
export async function syncSvwbCardsViaBrowser(
  targetUrl = 'https://svwbmeta.com/cards',
): Promise<{ ok: boolean; cards: ScrapedSvwbCard[]; message: string }> {
  const win = new BrowserWindow({
    width: 1220,
    height: 840,
    show: false,
    title: '正在连接 svwbmeta.com/cards 同步影之诗2卡牌...',
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
    },
  });

  try {
    await win.loadURL(targetUrl);

    const startedAt = Date.now();
    const maxWaitMs = 45_000;
    let cards: ScrapedSvwbCard[] = [];

    while (Date.now() - startedAt < maxWaitMs) {
      if (win.isDestroyed()) {
        return { ok: false, cards: [], message: '同步窗口已关闭' };
      }

      const title = win.getTitle().toLowerCase();
      if (title.includes('just a moment') || title.includes('attention required') || title.includes('cloudflare')) {
        if (!win.isVisible()) win.show();
        await new Promise((r) => setTimeout(r, 1500));
        continue;
      }

      const extracted = await win.webContents.executeJavaScript(`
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
            if (rect.width < 48 || rect.height < 48) return;

            const cardEl = img.closest('[class*="card"], article, li, a, div');
            const rawText = (img.alt || img.title || (cardEl ? cardEl.innerText : '') || '').trim();
            const firstLine = rawText.split('\\n').map(s => s.trim()).filter(Boolean)[0] || '';
            if (!firstLine) return;

            const key = firstLine + '|' + src;
            if (seen.has(key)) return;
            seen.add(key);

            const costMatch = rawText.match(/(?:^|\\s)(\\d{1,2})(?:\\s|$)/);
            results.push({
              card_id: 'svwb_dom_' + idx + '_' + encodeURIComponent(firstLine).slice(0, 18),
              name: firstLine.slice(0, 40),
              leader: 'C',
              card_type: 'minion',
              cost: costMatch ? parseInt(costMatch[1], 10) : 0,
              rarity: 'Bronze',
              expansion: '',
              image_url: src,
              source: 'svwbmeta-browser'
            });
          });
          return results;
        })();
      `);

      if (Array.isArray(extracted) && extracted.length >= 4) {
        cards = extracted as ScrapedSvwbCard[];
        break;
      }

      await new Promise((r) => setTimeout(r, 1200));
    }

    if (cards.length === 0) {
      return {
        ok: false,
        cards: [],
        message: '在超时时间内未从 svwbmeta.com/cards 捕获到卡牌列表，请检查网络或代理设置。',
      };
    }

    return {
      ok: true,
      cards,
      message: `已通过内置浏览器捕获 ${cards.length} 张影之诗2卡牌与卡图 URL`,
    };
  } catch (err) {
    return {
      ok: false,
      cards: [],
      message: `内置浏览器加载失败: ${(err as Error).message}`,
    };
  } finally {
    if (!win.isDestroyed()) {
      win.destroy();
    }
  }
}
