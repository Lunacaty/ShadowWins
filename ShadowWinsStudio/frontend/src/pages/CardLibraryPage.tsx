import React, { useEffect, useMemo, useState } from 'react';
import { api, cardImageProxyUrl } from '../api/client';
import type { CardItem, LeaderInfo } from '../types';

interface CardLibraryPageProps {
  leaders: LeaderInfo[];
  onNotify: (msg: string) => void;
  onJumpToRules: () => void;
}

const TYPE_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'minion', label: '随从' },
  { value: 'spell', label: '法术' },
  { value: 'amulet', label: '护符' },
];

const RARITY_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'Legendary', label: '传说 (虹)' },
  { value: 'Gold', label: '黄金 (金)' },
  { value: 'Silver', label: '白银 (银)' },
  { value: 'Bronze', label: '青铜 (铜)' },
];

const COST_PILLS = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '10+'];

const TYPE_LABELS: Record<string, string> = {
  minion: '随从',
  spell: '法术',
  amulet: '护符',
};

const RARITY_LABELS: Record<string, string> = {
  Legendary: '传说',
  Gold: '黄金',
  Silver: '白银',
  Bronze: '青铜',
};

const DATA_SOURCES = [
  { id: 'svwbmeta', label: 'svwbmeta.com/cards (主源)', url: 'https://svwbmeta.com/cards' },
  { id: 'sva', label: 'sva.hypd.asia (备用源)', url: 'https://sva.hypd.asia/' },
];

export const CardLibraryPage: React.FC<CardLibraryPageProps> = ({ leaders, onNotify, onJumpToRules }) => {
  const [cards, setCards] = useState<CardItem[]>([]);
  const [expansions, setExpansions] = useState<string[]>([]);
  const [sourceUrl, setSourceUrl] = useState<string>(DATA_SOURCES[0].url);

  // 完整多维筛选状态
  const [search, setSearch] = useState('');
  const [selectedLeaders, setSelectedLeaders] = useState<string[]>([]);
  const [selectedTypes, setSelectedTypes] = useState<string[]>([]);
  const [selectedRarities, setSelectedRarities] = useState<string[]>([]);
  const [selectedCosts, setSelectedCosts] = useState<string[]>([]);
  const [expansionFilter, setExpansionFilter] = useState('all');
  const [templateStatus, setTemplateStatus] = useState<'all' | 'ready' | 'missing'>('all');
  const [onlyWithImage, setOnlyWithImage] = useState(false);
  const [sortBy, setSortBy] = useState<'cost_asc' | 'cost_desc' | 'rarity_desc' | 'name_asc'>('cost_asc');

  // 已选关键卡
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [selectedCardCache, setSelectedCardCache] = useState<Record<string, CardItem>>({});
  const [syncing, setSyncing] = useState(false);
  const [buildingTpl, setBuildingTpl] = useState(false);

  // 服务端分页
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(48);
  const [total, setTotal] = useState(0);

  // 一键归入关键卡集表单
  const [targetSeason, setTargetSeason] = useState('67');
  const [targetLeader, setTargetLeader] = useState('W');
  const [targetArchetype, setTargetArchetype] = useState('');
  const [ruleLogic, setRuleLogic] = useState<'AND' | 'OR'>('AND');
  const [showImportJson, setShowImportJson] = useState(false);
  const [rawJsonInput, setRawJsonInput] = useState('');

  const leaderMap = useMemo(() => Object.fromEntries(leaders.map((l) => [l.code, l.zh])), [leaders]);

  const toggleArr = (setter: React.Dispatch<React.SetStateAction<string[]>>, val: string) => {
    setter((prev) => (prev.includes(val) ? prev.filter((x) => x !== val) : [...prev, val]));
  };

  const resetAllFilters = () => {
    setSearch('');
    setSelectedLeaders([]);
    setSelectedTypes([]);
    setSelectedRarities([]);
    setSelectedCosts([]);
    setExpansionFilter('all');
    setTemplateStatus('all');
    setOnlyWithImage(false);
    setSortBy('cost_asc');
  };

  const activeFilterCount =
    selectedLeaders.length +
    selectedTypes.length +
    selectedRarities.length +
    selectedCosts.length +
    (expansionFilter !== 'all' ? 1 : 0) +
    (templateStatus !== 'all' ? 1 : 0) +
    (onlyWithImage ? 1 : 0) +
    (search.trim() ? 1 : 0);

  const loadCards = async () => {
    try {
      const res = await api.listCards({
        leader: selectedLeaders.length ? selectedLeaders.join(',') : undefined,
        card_type: selectedTypes.length ? selectedTypes.join(',') : undefined,
        rarity: selectedRarities.length ? selectedRarities.join(',') : undefined,
        costs: selectedCosts.length ? selectedCosts.join(',') : undefined,
        expansion: expansionFilter,
        template_status: templateStatus,
        only_with_image: onlyWithImage || undefined,
        sort_by: sortBy,
        q: search.trim() || undefined,
        page,
        page_size: pageSize,
      });
      setCards(res.cards);
      setExpansions(res.expansions);
      setTotal(res.total);
    } catch (e) {
      onNotify(`加载卡牌失败: ${(e as Error).message}`);
    }
  };

  // 筛选条件变化时回到第 1 页
  useEffect(() => {
    setPage(1);
  }, [selectedLeaders, selectedTypes, selectedRarities, selectedCosts, expansionFilter, templateStatus, onlyWithImage, sortBy, search]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadCards();
    }, 120);
    return () => window.clearTimeout(timer);
  }, [selectedLeaders, selectedTypes, selectedRarities, selectedCosts, expansionFilter, templateStatus, onlyWithImage, sortBy, search, page, pageSize]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  // 数据变少（如同步后数量变化）时把页码拉回合法范围
  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);

  const toggleSelect = (card: CardItem) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(card.card_id)) next.delete(card.card_id);
      else next.add(card.card_id);
      return next;
    });
    setSelectedCardCache((prev) => ({ ...prev, [card.card_id]: card }));
    if (card.leader !== 'C') {
      setTargetLeader(card.leader);
    }
  };

  const selectedCards = useMemo(
    () =>
      Array.from(selectedIds)
        .map((id) => cards.find((c) => c.card_id === id) || selectedCardCache[id])
        .filter((c): c is CardItem => Boolean(c)),
    [cards, selectedIds, selectedCardCache],
  );

  const handleSyncOfficial = async (targetUrl = sourceUrl) => {
    setSyncing(true);
    try {
      // 优先走后端官方 manifest 直连（后端已内置 Cloudflare 穿透）
      const res = await api.syncSvwbCards({ url: targetUrl });
      if (res.ok) {
        onNotify(res.message);
        await loadCards();
        return;
      }

      // 后端直连失败时，Electron 环境回退到内置浏览器 CDP 同步
      if (window.shadowwinsDesktop?.isElectron && window.shadowwinsDesktop.syncSvwbCardsViaBrowser) {
        onNotify('后端直连失败，改用 Electron 内置浏览器同步 ...');
        const br = await window.shadowwinsDesktop.syncSvwbCardsViaBrowser(targetUrl);
        if (br.ok && br.cards.length > 0) {
          const imported = await api.importCards(br.cards, false);
          onNotify(`同步成功！已入库 ${imported.imported} 张官方卡牌。`);
          await loadCards();
          return;
        }
        onNotify(br.message);
        return;
      }

      onNotify(res.message);
    } catch (e) {
      onNotify(`同步失败: ${(e as Error).message}`);
    } finally {
      setSyncing(false);
    }
  };

  const handleClearCards = async () => {
    const res = await api.clearCards(false);
    onNotify(`已清空 ${res.deleted} 张卡牌缓存，请重新同步官方卡牌。`);
    setSelectedIds(new Set());
    await loadCards();
  };

  const handleBuildTemplates = async () => {
    if (selectedIds.size === 0) return;
    setBuildingTpl(true);
    try {
      const res = await api.buildTemplates(Array.from(selectedIds), true);
      onNotify(`多尺度模板生成完成：成功 ${res.built} 张，跳过 ${res.skipped} 张，失败 ${res.failed.length} 张`);
      await loadCards();
    } catch (e) {
      onNotify(`模板生成失败: ${(e as Error).message}`);
    } finally {
      setBuildingTpl(false);
    }
  };

  const handleSaveAsKeyCardRule = async () => {
    if (selectedCards.length === 0) return;
    if (!targetArchetype.trim()) {
      onNotify('请先输入目标卡组名称');
      return;
    }
    const cardNames = selectedCards.map((c) => c.name);
    const conditionGroups =
      ruleLogic === 'AND'
        ? [{ require_all: cardNames, exclude_any: [] }]
        : cardNames.map((n) => ({ require_all: [n], exclude_any: [] }));

    try {
      await api.createRule({
        season_id: targetSeason,
        leader: targetLeader,
        archetype_name: targetArchetype.trim(),
        priority: 20,
        condition_groups: conditionGroups,
        key_card_ids: selectedCards.map((c) => c.card_id),
        notes: `从官方卡牌图鉴直选创建（${ruleLogic} 逻辑）`,
      });
      const withImg = selectedCards.filter((c) => c.image_url).map((c) => c.card_id);
      if (withImg.length > 0) {
        await api.buildTemplates(withImg, false);
      }
      onNotify(`已保存卡组「${targetArchetype.trim()}」的关键卡集（${cardNames.join(' / ')}）！`);
      setTargetArchetype('');
      setSelectedIds(new Set());
      await loadCards();
    } catch (e) {
      onNotify(`保存关键卡集失败: ${(e as Error).message}`);
    }
  };

  const handleManualJsonImport = async () => {
    try {
      const parsed = JSON.parse(rawJsonInput);
      const arr = Array.isArray(parsed) ? parsed : parsed.cards || parsed.data || [];
      if (!Array.isArray(arr) || arr.length === 0) {
        onNotify('JSON 中未找到有效的卡牌数组');
        return;
      }
      const res = await api.importCards(arr, false);
      onNotify(`已导入 ${res.imported} 张官方卡牌`);
      setShowImportJson(false);
      setRawJsonInput('');
      await loadCards();
    } catch (e) {
      onNotify(`JSON 解析失败: ${(e as Error).message}`);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">影之诗2 官方卡牌图鉴与关键卡收集</h1>
          <p className="page-subtitle t-grad-secondary">
            支持直连 / Electron 浏览器穿透同步 svwbmeta.com/cards 与备用源 sva.hypd.asia 官方卡牌及卡图，按卡包、费用、职业、类型、稀有度多维筛选并一键构建关键卡集。
          </p>
        </div>
        <div className="toolbar-row">
          <select className="input-field" style={{ width: 215 }} value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)}>
            {DATA_SOURCES.map((s) => (
              <option key={s.id} value={s.url}>
                {s.label}
              </option>
            ))}
          </select>
          <button className="btn btn-primary" onClick={() => handleSyncOfficial(sourceUrl)} disabled={syncing}>
            <span>{syncing ? '正在同步官方卡牌...' : '同步官方卡牌与卡图'}</span>
          </button>
          <button className="btn" onClick={() => setShowImportJson((v) => !v)}>
            <span>JSON 导入</span>
          </button>
          <button className="btn" onClick={handleClearCards}>
            <span>清空卡库</span>
          </button>
          <button className="btn" onClick={onJumpToRules}>
            <span>查看关键卡规则</span>
          </button>
        </div>
      </div>

      {showImportJson && (
        <div className="card">
          <h3 style={{ margin: '0 0 8px', fontSize: 15 }}>粘贴官方卡牌 JSON 数据快速入库</h3>
          <textarea
            className="input-field"
            rows={5}
            placeholder='[{"card_id":"101","name":"官方卡名","leader":"W","card_type":"minion","cost":5,"rarity":"Legendary","expansion":"第1弹","image_url":"https://..."}]'
            value={rawJsonInput}
            onChange={(e) => setRawJsonInput(e.target.value)}
          />
          <div className="toolbar-row" style={{ marginTop: 10 }}>
            <button className="btn btn-primary" onClick={handleManualJsonImport}>
              <span>确认导入</span>
            </button>
            <button className="btn" onClick={() => setShowImportJson(false)}>
              <span>取消</span>
            </button>
          </div>
        </div>
      )}

      {/* 完整多维筛选面板 */}
      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div className="toolbar-row">
          <input
            className="input-field"
            style={{ flex: '1 1 220px' }}
            placeholder="搜索卡牌中文名 / 英文名 / 日文名 / ID / 卡包..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select className="input-field" style={{ width: 145 }} value={expansionFilter} onChange={(e) => setExpansionFilter(e.target.value)}>
            <option value="all">全部卡包 ({expansions.length})</option>
            {expansions.map((exp) => (
              <option key={exp} value={exp}>
                {exp}
              </option>
            ))}
          </select>
          <select
            className="input-field"
            style={{ width: 138 }}
            value={templateStatus}
            onChange={(e) => setTemplateStatus(e.target.value as 'all' | 'ready' | 'missing')}
          >
            <option value="all">全部模板状态</option>
            <option value="ready">已建 OpenCV 模板</option>
            <option value="missing">未建 OpenCV 模板</option>
          </select>
          <select
            className="input-field"
            style={{ width: 136 }}
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'cost_asc' | 'cost_desc' | 'rarity_desc' | 'name_asc')}
          >
            <option value="cost_asc">按费用升序</option>
            <option value="cost_desc">按费用降序</option>
            <option value="rarity_desc">按稀有度降序</option>
            <option value="name_asc">按名称排序</option>
          </select>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, cursor: 'pointer' }}>
            <input type="checkbox" checked={onlyWithImage} onChange={(e) => setOnlyWithImage(e.target.checked)} />
            <span>仅看有卡图</span>
          </label>
          {activeFilterCount > 0 && (
            <button className="btn" onClick={resetAllFilters}>
              <span>重置筛选 ({activeFilterCount})</span>
            </button>
          )}
          <span className="pill-badge">
            共 {total} 张 · 第 {page}/{totalPages} 页
          </span>
        </div>

        <div className="toolbar-row" style={{ gap: 6 }}>
          <small className="t-grad-muted" style={{ minWidth: 46 }}>职业：</small>
          <button className={`btn ${selectedLeaders.length === 0 ? 'btn-primary' : ''}`} style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => setSelectedLeaders([])}>
            <span>全部</span>
          </button>
          {leaders.map((l) => (
            <button
              key={l.code}
              className={`btn ${selectedLeaders.includes(l.code) ? 'btn-primary' : ''}`}
              style={{ padding: '4px 10px', fontSize: 12 }}
              onClick={() => toggleArr(setSelectedLeaders, l.code)}
            >
              <span>{l.zh}</span>
            </button>
          ))}
        </div>

        <div className="toolbar-row" style={{ gap: 6 }}>
          <small className="t-grad-muted" style={{ minWidth: 46 }}>费用：</small>
          <button className={`btn ${selectedCosts.length === 0 ? 'btn-primary' : ''}`} style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => setSelectedCosts([])}>
            <span>全部</span>
          </button>
          {COST_PILLS.map((c) => (
            <button
              key={c}
              className={`btn ${selectedCosts.includes(c) ? 'btn-primary' : ''}`}
              style={{ padding: '4px 9px', fontSize: 12, minWidth: 34 }}
              onClick={() => toggleArr(setSelectedCosts, c)}
            >
              <span>{c}</span>
            </button>
          ))}
        </div>

        <div className="toolbar-row" style={{ gap: 16 }}>
          <div className="toolbar-row" style={{ gap: 6 }}>
            <small className="t-grad-muted" style={{ minWidth: 46 }}>类型：</small>
            <button className={`btn ${selectedTypes.length === 0 ? 'btn-primary' : ''}`} style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => setSelectedTypes([])}>
              <span>全部</span>
            </button>
            {TYPE_OPTIONS.map((t) => (
              <button
                key={t.value}
                className={`btn ${selectedTypes.includes(t.value) ? 'btn-primary' : ''}`}
                style={{ padding: '4px 10px', fontSize: 12 }}
                onClick={() => toggleArr(setSelectedTypes, t.value)}
              >
                <span>{t.label}</span>
              </button>
            ))}
          </div>

          <div className="toolbar-row" style={{ gap: 6 }}>
            <small className="t-grad-muted" style={{ minWidth: 54 }}>稀有度：</small>
            <button className={`btn ${selectedRarities.length === 0 ? 'btn-primary' : ''}`} style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => setSelectedRarities([])}>
              <span>全部</span>
            </button>
            {RARITY_OPTIONS.map((r) => (
              <button
                key={r.value}
                className={`btn ${selectedRarities.includes(r.value) ? 'btn-primary' : ''}`}
                style={{ padding: '4px 10px', fontSize: 12 }}
                onClick={() => toggleArr(setSelectedRarities, r.value)}
              >
                <span>{r.label}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* 卡牌网格 */}
      {cards.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: '42px 20px' }}>
          <p className="t-grad-secondary" style={{ margin: '0 auto 14px', fontSize: 14 }}>
            当前卡牌图鉴为空（已彻底移除旧项目手写外号演示卡）。点击下方按钮从官方数据源同步影之诗2全量卡牌与卡图：
          </p>
          <div className="toolbar-row" style={{ justifyContent: 'center' }}>
            <button className="btn btn-primary" onClick={() => handleSyncOfficial('https://svwbmeta.com/cards')} disabled={syncing}>
              <span>同步 svwbmeta.com/cards</span>
            </button>
            <button className="btn" onClick={() => handleSyncOfficial('https://sva.hypd.asia/')} disabled={syncing}>
              <span>同步备用源 sva.hypd.asia</span>
            </button>
            {activeFilterCount > 0 && (
              <button className="btn" onClick={resetAllFilters}>
                <span>重置筛选</span>
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="sv-card-grid">
          {cards.map((card) => {
            const isSelected = selectedIds.has(card.card_id);
            return (
              <div
                key={card.card_id}
                className={`sv-card-tile ${isSelected ? 'selected' : ''}`}
                onClick={() => toggleSelect(card)}
              >
                <div className="sv-card-art-wrap">
                  {card.image_url ? (
                    <img src={cardImageProxyUrl(card.image_url)} alt={card.name} loading="lazy" />
                  ) : (
                    <div className="sv-card-placeholder">
                      <strong style={{ fontSize: 15 }}>{card.name}</strong>
                      <small className="t-grad-muted">{card.name_en || card.source}</small>
                    </div>
                  )}
                  <div className="sv-card-cost">
                    <span className="t-grad-on-accent">{card.cost}</span>
                  </div>
                  <div className="sv-card-check">
                    <span className={isSelected ? 't-grad-on-accent' : ''}>{isSelected ? '✓' : '+'}</span>
                  </div>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                  <strong style={{ fontSize: 13.5, lineHeight: 1.3 }}>{card.name}</strong>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 4 }}>
                    <small className="t-grad-secondary">
                      {leaderMap[card.leader] ?? card.leader} · {TYPE_LABELS[card.card_type] ?? card.card_type} · {RARITY_LABELS[card.rarity] ?? card.rarity}
                    </small>
                    <small className={card.has_templates ? 't-grad-accent' : 't-grad-muted'}>
                      {card.has_templates ? `模板×${card.template_count}` : '未建模板'}
                    </small>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* 分页控制 */}
      {total > 0 && (
        <div className="card">
          <div className="toolbar-row" style={{ justifyContent: 'center', gap: 8 }}>
            <button className="btn" onClick={() => setPage(1)} disabled={page <= 1}>
              <span>首页</span>
            </button>
            <button className="btn" onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page <= 1}>
              <span>上一页</span>
            </button>
            <span className="pill-badge" style={{ fontSize: 13, padding: '4px 12px' }}>
              第 {page} / {totalPages} 页 · 共 {total} 张
            </span>
            <button className="btn" onClick={() => setPage((p) => Math.min(totalPages, p + 1))} disabled={page >= totalPages}>
              <span>下一页</span>
            </button>
            <button className="btn" onClick={() => setPage(totalPages)} disabled={page >= totalPages}>
              <span>末页</span>
            </button>
            <select
              className="input-field"
              style={{ width: 118 }}
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
            >
              <option value={24}>24 张 / 页</option>
              <option value={48}>48 张 / 页</option>
              <option value={96}>96 张 / 页</option>
              <option value={192}>192 张 / 页</option>
            </select>
            <input
              className="input-field"
              style={{ width: 96 }}
              type="number"
              min={1}
              max={totalPages}
              placeholder="跳转页"
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  const v = Number((e.target as HTMLInputElement).value);
                  if (Number.isFinite(v) && v >= 1 && v <= totalPages) setPage(Math.floor(v));
                }
              }}
            />
          </div>
        </div>
      )}

      {/* 底部浮动已选关键卡操作栏 */}
      {selectedCards.length > 0 && (
        <div className="floating-selection-bar">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 320px' }}>
            <strong style={{ fontSize: 14 }}>
              已选择 {selectedCards.length} 张关键卡：{selectedCards.map((c) => c.name).join('、')}
            </strong>
            <div className="toolbar-row">
              <input className="input-field" style={{ width: 92 }} placeholder="卡包ID" value={targetSeason} onChange={(e) => setTargetSeason(e.target.value)} />
              <select className="input-field" style={{ width: 108 }} value={targetLeader} onChange={(e) => setTargetLeader(e.target.value)}>
                {leaders
                  .filter((l) => l.code !== 'C')
                  .map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.zh}
                    </option>
                  ))}
              </select>
              <input className="input-field" style={{ width: 170 }} placeholder="输入卡组名" value={targetArchetype} onChange={(e) => setTargetArchetype(e.target.value)} />
              <select className="input-field" style={{ width: 132 }} value={ruleLogic} onChange={(e) => setRuleLogic(e.target.value as 'AND' | 'OR')}>
                <option value="AND">同时命中 (AND)</option>
                <option value="OR">任一命中 (OR)</option>
              </select>
            </div>
          </div>

          <div className="toolbar-row">
            <button className="btn btn-primary" onClick={handleSaveAsKeyCardRule}>
              <span>保存为卡组关键卡集</span>
            </button>
            <button className="btn" onClick={handleBuildTemplates} disabled={buildingTpl}>
              <span>{buildingTpl ? '生成模板中...' : '一键生成16尺度模板'}</span>
            </button>
            <button className="btn" onClick={() => setSelectedIds(new Set())}>
              <span>清空选择</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
