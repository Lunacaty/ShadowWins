import React, { useEffect, useMemo, useState } from 'react';
import { api, cardImageProxyUrl } from '../api/client';
import type { CardItem, LeaderInfo } from '../types';

interface CardPickerModalProps {
  open: boolean;
  title: string;
  defaultLeader?: string;
  defaultArchetypeName?: string;
  defaultSeasonId?: string;
  leaders: LeaderInfo[];
  onClose: () => void;
  onConfirm: (payload: {
    cards: CardItem[];
    archetypeName: string;
    leader: string;
    seasonId: string;
    logic: 'AND' | 'OR';
  }) => Promise<void>;
}

const COST_PILLS = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '10+'];
const TYPE_OPTIONS = [
  { value: 'minion', label: '随从' },
  { value: 'spell', label: '法术' },
  { value: 'amulet', label: '护符' },
];
const RARITY_OPTIONS = [
  { value: 'Legendary', label: '传说' },
  { value: 'Gold', label: '黄金' },
  { value: 'Silver', label: '白银' },
  { value: 'Bronze', label: '青铜' },
];

export const CardPickerModal: React.FC<CardPickerModalProps> = ({
  open,
  title,
  defaultLeader = 'W',
  defaultArchetypeName = '',
  defaultSeasonId = '67',
  leaders,
  onClose,
  onConfirm,
}) => {
  const [cards, setCards] = useState<CardItem[]>([]);
  const [expansions, setExpansions] = useState<string[]>([]);
  const [search, setSearch] = useState('');
  const [selectedLeaders, setSelectedLeaders] = useState<string[]>(defaultLeader && defaultLeader !== 'C' ? [defaultLeader, 'C'] : []);
  const [selectedCosts, setSelectedCosts] = useState<string[]>([]);
  const [selectedTypes, setSelectedTypes] = useState<string[]>([]);
  const [selectedRarities, setSelectedRarities] = useState<string[]>([]);
  const [expansionFilter, setExpansionFilter] = useState('all');

  const [pickedIds, setPickedIds] = useState<Set<string>>(new Set());
  const [pickedCache, setPickedCache] = useState<Record<string, CardItem>>({});
  const [archetypeName, setArchetypeName] = useState(defaultArchetypeName);
  const [leader, setLeader] = useState(defaultLeader === 'C' ? 'W' : defaultLeader);
  const [seasonId, setSeasonId] = useState(defaultSeasonId);
  const [logic, setLogic] = useState<'AND' | 'OR'>('AND');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setArchetypeName(defaultArchetypeName);
    setLeader(defaultLeader === 'C' ? 'W' : defaultLeader);
    setSelectedLeaders(defaultLeader && defaultLeader !== 'C' ? [defaultLeader, 'C'] : []);
    setPickedIds(new Set());
  }, [open, defaultArchetypeName, defaultLeader]);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => {
      api
        .listCards({
          leader: selectedLeaders.length ? selectedLeaders.join(',') : undefined,
          costs: selectedCosts.length ? selectedCosts.join(',') : undefined,
          card_type: selectedTypes.length ? selectedTypes.join(',') : undefined,
          rarity: selectedRarities.length ? selectedRarities.join(',') : undefined,
          expansion: expansionFilter,
          q: search.trim() || undefined,
        })
        .then((res) => {
          setCards(res.cards);
          setExpansions(res.expansions);
        })
        .catch(() => {});
    }, 100);
    return () => window.clearTimeout(timer);
  }, [open, selectedLeaders, selectedCosts, selectedTypes, selectedRarities, expansionFilter, search]);

  const toggleArr = (setter: React.Dispatch<React.SetStateAction<string[]>>, val: string) => {
    setter((prev) => (prev.includes(val) ? prev.filter((x) => x !== val) : [...prev, val]));
  };

  const togglePick = (card: CardItem) => {
    setPickedIds((prev) => {
      const next = new Set(prev);
      if (next.has(card.card_id)) next.delete(card.card_id);
      else next.add(card.card_id);
      return next;
    });
    setPickedCache((prev) => ({ ...prev, [card.card_id]: card }));
  };

  const pickedCards = useMemo(
    () =>
      Array.from(pickedIds)
        .map((id) => cards.find((c) => c.card_id === id) || pickedCache[id])
        .filter((c): c is CardItem => Boolean(c)),
    [pickedIds, cards, pickedCache],
  );

  if (!open) return null;

  const handleSave = async () => {
    if (pickedCards.length === 0 || !archetypeName.trim()) return;
    setSaving(true);
    try {
      await onConfirm({
        cards: pickedCards,
        archetypeName: archetypeName.trim(),
        leader,
        seasonId,
        logic,
      });
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-panel" style={{ width: 'min(1160px, 96vw)' }} onClick={(e) => e.stopPropagation()}>
        <div className="page-header" style={{ marginBottom: 12 }}>
          <div>
            <h2 className="page-title" style={{ fontSize: 20 }}>
              {title}
            </h2>
            <p className="page-subtitle t-grad-secondary">
              支持按卡包、费用、职业、类型、稀有度筛选官方卡牌，点选后自动保存为该卡组的 OpenCV 识别关键卡集并生成 16 尺度模板。
            </p>
          </div>
          <button className="btn" onClick={onClose}>
            <span>关闭</span>
          </button>
        </div>

        {/* 筛选控制条 */}
        <div className="card" style={{ marginBottom: 12, padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <div className="toolbar-row">
            <input
              className="input-field"
              style={{ flex: '1 1 200px' }}
              placeholder="搜索卡牌名 / ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select className="input-field" style={{ width: 140 }} value={expansionFilter} onChange={(e) => setExpansionFilter(e.target.value)}>
              <option value="all">全部卡包</option>
              {expansions.map((e) => (
                <option key={e} value={e}>
                  {e}
                </option>
              ))}
            </select>
            <button
              className="btn"
              onClick={() => {
                setSearch('');
                setSelectedLeaders([]);
                setSelectedCosts([]);
                setSelectedTypes([]);
                setSelectedRarities([]);
                setExpansionFilter('all');
              }}
            >
              <span>重置筛选</span>
            </button>
          </div>

          <div className="toolbar-row" style={{ gap: 5 }}>
            <small className="t-grad-muted">职业：</small>
            {leaders.map((l) => (
              <button
                key={l.code}
                className={`btn ${selectedLeaders.includes(l.code) ? 'btn-primary' : ''}`}
                style={{ padding: '3px 8px', fontSize: 11.5 }}
                onClick={() => toggleArr(setSelectedLeaders, l.code)}
              >
                <span>{l.zh}</span>
              </button>
            ))}
          </div>

          <div className="toolbar-row" style={{ gap: 5 }}>
            <small className="t-grad-muted">费用：</small>
            {COST_PILLS.map((c) => (
              <button
                key={c}
                className={`btn ${selectedCosts.includes(c) ? 'btn-primary' : ''}`}
                style={{ padding: '3px 8px', fontSize: 11.5 }}
                onClick={() => toggleArr(setSelectedCosts, c)}
              >
                <span>{c}</span>
              </button>
            ))}
            <small className="t-grad-muted" style={{ marginLeft: 8 }}>类型：</small>
            {TYPE_OPTIONS.map((t) => (
              <button
                key={t.value}
                className={`btn ${selectedTypes.includes(t.value) ? 'btn-primary' : ''}`}
                style={{ padding: '3px 8px', fontSize: 11.5 }}
                onClick={() => toggleArr(setSelectedTypes, t.value)}
              >
                <span>{t.label}</span>
              </button>
            ))}
            <small className="t-grad-muted" style={{ marginLeft: 8 }}>稀有度：</small>
            {RARITY_OPTIONS.map((r) => (
              <button
                key={r.value}
                className={`btn ${selectedRarities.includes(r.value) ? 'btn-primary' : ''}`}
                style={{ padding: '3px 8px', fontSize: 11.5 }}
                onClick={() => toggleArr(setSelectedRarities, r.value)}
              >
                <span>{r.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* 卡牌网格 */}
        <div style={{ maxHeight: '42vh', overflowY: 'auto', paddingRight: 4 }}>
          {cards.length === 0 ? (
            <div style={{ padding: '32px 0', textAlign: 'center' }}>
              <p className="t-grad-muted" style={{ margin: '0 auto' }}>
                卡牌库为空或无匹配卡牌，请先在「影之诗2 卡牌图鉴」中同步 svwbmeta.com 或 sva.hypd.asia 官方卡牌。
              </p>
            </div>
          ) : (
            <div className="sv-card-grid" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(138px, 1fr))' }}>
              {cards.map((card) => {
                const active = pickedIds.has(card.card_id);
                return (
                  <div
                    key={card.card_id}
                    className={`sv-card-tile ${active ? 'selected' : ''}`}
                    style={{ padding: 7 }}
                    onClick={() => togglePick(card)}
                  >
                    <div className="sv-card-art-wrap">
                      {card.image_url ? (
                        <img src={cardImageProxyUrl(card.image_url)} alt={card.name} loading="lazy" />
                      ) : (
                        <div className="sv-card-placeholder">
                          <strong style={{ fontSize: 13 }}>{card.name}</strong>
                        </div>
                      )}
                      <div className="sv-card-cost">
                        <span className="t-grad-on-accent">{card.cost}</span>
                      </div>
                      <div className="sv-card-check">
                        <span className={active ? 't-grad-on-accent' : ''}>{active ? '✓' : '+'}</span>
                      </div>
                    </div>
                    <strong style={{ fontSize: 12, lineHeight: 1.25 }}>{card.name}</strong>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* 底部确认条 */}
        <div className="toolbar-row" style={{ marginTop: 14, justifyContent: 'space-between', paddingTop: 12, borderTop: '1px solid var(--border-subtle)' }}>
          <div className="toolbar-row">
            <input className="input-field" style={{ width: 82 }} value={seasonId} onChange={(e) => setSeasonId(e.target.value)} placeholder="卡包ID" />
            <select className="input-field" style={{ width: 100 }} value={leader} onChange={(e) => setLeader(e.target.value)}>
              {leaders
                .filter((l) => l.code !== 'C')
                .map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.zh}
                  </option>
                ))}
            </select>
            <input
              className="input-field"
              style={{ width: 165 }}
              value={archetypeName}
              onChange={(e) => setArchetypeName(e.target.value)}
              placeholder="卡组名称"
            />
            <select className="input-field" style={{ width: 126 }} value={logic} onChange={(e) => setLogic(e.target.value as 'AND' | 'OR')}>
              <option value="AND">同时命中 (AND)</option>
              <option value="OR">任一命中 (OR)</option>
            </select>
          </div>

          <div className="toolbar-row">
            <small className="t-grad-accent">已选 {pickedCards.length} 张</small>
            <button
              className="btn btn-primary"
              disabled={saving || pickedCards.length === 0 || !archetypeName.trim()}
              onClick={handleSave}
            >
              <span>{saving ? '保存中...' : '保存为该卡组关键卡集'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
