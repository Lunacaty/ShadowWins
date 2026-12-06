import React, { Component, useEffect, useMemo, useState } from 'react';
import { api } from './api/client';
import { ThemeGalleryModal } from './components/ThemeGalleryModal';
import { CardLibraryPage } from './pages/CardLibraryPage';
import { DashboardPage } from './pages/DashboardPage';
import { KeyCardRulesPage } from './pages/KeyCardRulesPage';
import { PlayerRetentionPage } from './pages/PlayerRetentionPage';
import { RecognitionPage } from './pages/RecognitionPage';
import { ScraperPage } from './pages/ScraperPage';
import { SvwbMetaPage } from './pages/SvwbMetaPage';
import { ACTIVE_THEMES, type ActiveThemeId } from './themes/registry';
import { ThemeStage } from './themes/ThemeStage';
import type { LeaderInfo } from './types';

type TabId = 'dashboard' | 'svwbmeta' | 'cards' | 'rules' | 'scraper' | 'recognition' | 'retention';

const NAV_ITEMS: Array<{ id: TabId; label: string; desc: string }> = [
  { id: 'dashboard', label: '环境总览 & 饼图', desc: '引线饼图与一键导出' },
  { id: 'svwbmeta', label: 'Tier 榜 & CR 看板', desc: '梯队快捷选卡 · 每日 CR' },
  { id: 'cards', label: '影之诗2 卡牌图鉴', desc: 'svwbmeta / sva 官方卡' },
  { id: 'rules', label: '关键卡集规则', desc: '可视化卡组分类引擎' },
  { id: 'scraper', label: '连胜数据采集', desc: 'shadowverse-wins 异步爬' },
  { id: 'recognition', label: 'OpenCV 卡牌识别', desc: '多尺度匹配与复核' },
  { id: 'retention', label: '玩家活跃与留存', desc: '跨弹连续活跃统计' },
];

const FALLBACK_LEADERS: LeaderInfo[] = [
  { code: 'E', zh: '妖精', en: 'Forestcraft' },
  { code: 'R', zh: '皇家', en: 'Swordcraft' },
  { code: 'W', zh: '法师', en: 'Runecraft' },
  { code: 'D', zh: '龙族', en: 'Dragoncraft' },
  { code: 'Nmr', zh: '梦魇', en: 'Abysscraft' },
  { code: 'B', zh: '主教', en: 'Havencraft' },
  { code: 'Nm', zh: '超越', en: 'Portalcraft' },
  { code: 'C', zh: '中立', en: 'Neutral' },
];

class PageErrorBoundary extends Component<
  { children: React.ReactNode; resetKey: string },
  { hasError: boolean; errorMsg: string }
> {
  constructor(props: { children: React.ReactNode; resetKey: string }) {
    super(props);
    this.state = { hasError: false, errorMsg: '' };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, errorMsg: error?.message || '页面渲染发生未知错误' };
  }

  componentDidUpdate(prevProps: { resetKey: string }) {
    if (prevProps.resetKey !== this.props.resetKey && this.state.hasError) {
      this.setState({ hasError: false, errorMsg: '' });
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>当前视图加载遇到异常</h2>
          <p className="t-grad-secondary">{this.state.errorMsg}</p>
          <button className="btn btn-primary" onClick={() => this.setState({ hasError: false, errorMsg: '' })}>
            <span>重新加载页面</span>
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<TabId>('dashboard');
  const [themeId, setThemeId] = useState<ActiveThemeId>(() => {
    const saved = localStorage.getItem('shadowwins_theme') as ActiveThemeId | null;
    return saved && ACTIVE_THEMES.some((t) => t.id === saved) ? saved : 'jasmine';
  });
  const [themeModalOpen, setThemeModalOpen] = useState(false);
  const [leaders, setLeaders] = useState<LeaderInfo[]>(FALLBACK_LEADERS);
  const [defaultProxy, setDefaultProxy] = useState('');
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const activeTheme = useMemo(
    () => ACTIVE_THEMES.find((t) => t.id === themeId) ?? ACTIVE_THEMES[0],
    [themeId],
  );

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', themeId);
    localStorage.setItem('shadowwins_theme', themeId);
  }, [themeId]);

  useEffect(() => {
    api
      .meta()
      .then((m) => {
        if (m.leaders?.length) setLeaders(m.leaders);
        if (m.settings?.proxy) setDefaultProxy(m.settings.proxy);
        setBackendOnline(true);
      })
      .catch(() => {
        setBackendOnline(false);
      });
  }, []);

  const notify = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((curr) => (curr === msg ? null : curr));
    }, 4500);
  };

  const cycleTheme = () => {
    const idx = ACTIVE_THEMES.findIndex((t) => t.id === themeId);
    const next = ACTIVE_THEMES[(idx + 1) % ACTIVE_THEMES.length];
    setThemeId(next.id);
    notify(`已切换主题：${next.name} (${next.enName})`);
  };

  return (
    <>
      <ThemeStage theme={themeId} />

      <div className="app-shell">
        <aside className="sidebar">
          <div style={{ padding: '4px 4px 8px' }}>
            <h1 style={{ margin: 0, fontSize: 20, fontFamily: 'var(--font-display)', letterSpacing: '0.02em' }}>
              ShadowWins Studio
            </h1>
            <p className="t-grad-muted" style={{ margin: '4px 0 0', fontSize: 11.5 }}>
              影之诗2 一体化采集 · 识别 · 分析工坊
            </p>
          </div>

          <nav style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                className={`nav-item ${activeTab === item.id ? 'active' : ''}`}
                onClick={() => setActiveTab(item.id)}
              >
                <div style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                  <span>{item.label}</span>
                  <small className="t-grad-muted" style={{ fontSize: 11 }}>
                    {item.desc}
                  </small>
                </div>
              </button>
            ))}
          </nav>

          <div className="card" style={{ marginTop: 'auto', padding: '12px 13px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <strong style={{ fontSize: 12.5 }}>{activeTheme.name}</strong>
              <small className="t-grad-muted">{ACTIVE_THEMES.findIndex((t) => t.id === themeId) + 1}/20</small>
            </div>
            <p className="t-grad-muted" style={{ margin: '0 0 10px', fontSize: 11, lineHeight: 1.45 }}>
              {activeTheme.category} · {backendOnline === false ? '后端未连接' : 'Python 引擎在线'}
            </p>
            <div style={{ display: 'flex', gap: 6 }}>
              <button className="btn btn-primary" style={{ flex: 1, padding: '6px 8px' }} onClick={() => setThemeModalOpen(true)}>
                <span>20套主题</span>
              </button>
              <button className="btn" style={{ padding: '6px 9px' }} onClick={cycleTheme}>
                <span>换一套</span>
              </button>
            </div>
          </div>
        </aside>

        <main className="main-stage">
          <PageErrorBoundary resetKey={activeTab}>
            {activeTab === 'dashboard' && <DashboardPage theme={activeTheme} leaders={leaders} onNotify={notify} />}
            {activeTab === 'svwbmeta' && <SvwbMetaPage theme={activeTheme} leaders={leaders} onNotify={notify} />}
            {activeTab === 'cards' && (
              <CardLibraryPage
                leaders={leaders}
                onNotify={notify}
                onJumpToRules={() => setActiveTab('rules')}
              />
            )}
            {activeTab === 'rules' && <KeyCardRulesPage leaders={leaders} onNotify={notify} />}
            {activeTab === 'scraper' && <ScraperPage leaders={leaders} defaultProxy={defaultProxy} onNotify={notify} />}
            {activeTab === 'recognition' && <RecognitionPage leaders={leaders} onNotify={notify} />}
            {activeTab === 'retention' && <PlayerRetentionPage onNotify={notify} />}
          </PageErrorBoundary>
        </main>
      </div>

      <ThemeGalleryModal
        open={themeModalOpen}
        activeTheme={themeId}
        onSelect={(id) => {
          setThemeId(id);
          const spec = ACTIVE_THEMES.find((t) => t.id === id);
          if (spec) notify(`已切换主题：${spec.name}`);
        }}
        onClose={() => setThemeModalOpen(false)}
      />

      {toast && (
        <div className="toast-banner">
          <p style={{ margin: 0, fontSize: 13, fontWeight: 600 }}>{toast}</p>
        </div>
      )}
    </>
  );
};
