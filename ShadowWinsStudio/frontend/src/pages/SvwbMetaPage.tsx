import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';
import { CardPickerModal } from '../components/CardPickerModal';
import { DeckPieChart } from '../components/DeckPieChart';
import type { ThemeSpec } from '../themes/registry';
import type { CrResponse, LeaderInfo, TierDeckItem } from '../types';

interface SvwbMetaPageProps {
  theme: ThemeSpec;
  leaders: LeaderInfo[];
  onNotify: (msg: string) => void;
}

export const SvwbMetaPage: React.FC<SvwbMetaPageProps> = ({ theme, leaders, onNotify }) => {
  const [subTab, setSubTab] = useState<'tier' | 'cr'>('tier');
  const [tiers, setTiers] = useState<TierDeckItem[]>([]);
  const [crData, setCrData] = useState<CrResponse>({ dates: [], active_date: '', items: [] });
  const [selectedCrDate, setSelectedCrDate] = useState<string>('');
  const [syncingTier, setSyncingTier] = useState(false);
  const [syncingCr, setSyncingCr] = useState(false);

  // 点击 Tier 榜某个卡组弹出选卡窗口
  const [pickerDeck, setPickerDeck] = useState<TierDeckItem | null>(null);

  const leaderMap = useMemo(() => Object.fromEntries(leaders.map((l) => [l.code, l.zh])), [leaders]);

  const loadTiers = async () => {
    try {
      const res = await api.getTiers();
      setTiers(res.items);
    } catch (e) {
      onNotify(`加载 Tier 榜失败: ${(e as Error).message}`);
    }
  };

  const loadCr = async (dt?: string) => {
    try {
      const res = await api.getCr(dt);
      setCrData(res);
      if (res.active_date) setSelectedCrDate(res.active_date);
    } catch (e) {
      onNotify(`加载 CR 分数据失败: ${(e as Error).message}`);
    }
  };

  useEffect(() => {
    void loadTiers();
    void loadCr();
  }, []);

  const handleSyncTier = async () => {
    setSyncingTier(true);
    try {
      // 优先走后端官方 manifest 直连
      const res = await api.syncTiers('https://svwbmeta.com/tier');
      if (res.ok) {
        onNotify(res.message);
        await loadTiers();
        return;
      }
      // 后端失败再回退 Electron 内置浏览器
      if (window.shadowwinsDesktop?.syncSvwbTierViaBrowser) {
        onNotify('后端直连失败，改用 Electron 内置浏览器同步 ...');
        const br = await window.shadowwinsDesktop.syncSvwbTierViaBrowser('https://svwbmeta.com/tier');
        if (br.ok && br.items.length > 0) {
          const imp = await api.importTiers(br.items, true);
          onNotify(`已同步 ${imp.imported} 个 Tier 榜卡组！点击任意卡组即可弹出选卡窗配置关键卡。`);
          await loadTiers();
          return;
        }
        onNotify(br.message);
        return;
      }
      onNotify(res.message);
    } catch (e) {
      onNotify(`Tier 同步失败: ${(e as Error).message}`);
    } finally {
      setSyncingTier(false);
    }
  };

  const handleSyncCr = async () => {
    setSyncingCr(true);
    try {
      const res = await api.syncCr('https://svwbmeta.com/cr');
      if (res.ok) {
        onNotify(res.message);
        await loadCr();
        return;
      }
      if (window.shadowwinsDesktop?.syncSvwbCrViaBrowser) {
        onNotify('后端直连失败，改用 Electron 内置浏览器同步 ...');
        const br = await window.shadowwinsDesktop.syncSvwbCrViaBrowser('https://svwbmeta.com/cr');
        if (br.ok && br.items.length > 0) {
          const imp = await api.importCr(br.items, br.snapshot_date);
          onNotify(`已实时同步 ${br.snapshot_date} 共 ${imp.imported} 条 CR 分数据！`);
          await loadCr(br.snapshot_date);
          return;
        }
        onNotify(br.message);
        return;
      }
      onNotify(res.message);
    } catch (e) {
      onNotify(`CR 同步失败: ${(e as Error).message}`);
    } finally {
      setSyncingCr(false);
    }
  };

  const groupedTiers = useMemo(() => {
    const map = new Map<string, TierDeckItem[]>();
    for (const item of tiers) {
      const key = item.tier_rank || 'T1';
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(item);
    }
    return Array.from(map.entries());
  }, [tiers]);

  const crPieData = useMemo(
    () =>
      crData.items.map((item) => ({
        name: item.label,
        count: item.value,
        percent: item.percent,
      })),
    [crData.items],
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">svwbmeta Tier 梯队联动 & 每日 CR 分看板</h1>
          <p className="page-subtitle t-grad-secondary">
            直连 svwbmeta.com/tier 读取环境梯队卡组，点击任意卡组即刻弹出完整筛选选卡窗口快捷绑定关键卡集；同步 svwbmeta.com/cr 实时绘制每日 CR 分饼图。
          </p>
        </div>
        <div className="toolbar-row">
          <button className={`btn ${subTab === 'tier' ? 'btn-primary' : ''}`} onClick={() => setSubTab('tier')}>
            <span>Tier 梯队快捷选卡 ({tiers.length})</span>
          </button>
          <button className={`btn ${subTab === 'cr' ? 'btn-primary' : ''}`} onClick={() => setSubTab('cr')}>
            <span>每日 CR 分饼图 ({crData.items.length})</span>
          </button>
        </div>
      </div>

      {subTab === 'tier' && (
        <>
          <div className="card">
            <div className="toolbar-row" style={{ justifyContent: 'space-between' }}>
              <p className="t-grad-secondary" style={{ margin: 0, fontSize: 13 }}>
                点击下方任意 Tier 卡组卡片，将自动弹出带完整筛选条件的选卡窗口，为该卡组绑定 OpenCV 识别关键卡集。
              </p>
              <button className="btn btn-primary" onClick={handleSyncTier} disabled={syncingTier}>
                <span>{syncingTier ? '同步 Tier 中...' : '同步 svwbmeta.com/tier'}</span>
              </button>
            </div>
          </div>

          {groupedTiers.length === 0 ? (
            <div className="card" style={{ textAlign: 'center', padding: '42px 20px' }}>
              <p className="t-grad-muted" style={{ margin: '0 auto 14px' }}>
                尚未同步 Tier 榜卡组数据。点击上方「同步 svwbmeta.com/tier」即可读取实时环境梯队。
              </p>
              <button className="btn btn-primary" onClick={handleSyncTier} disabled={syncingTier}>
                <span>立即同步 Tier 榜</span>
              </button>
            </div>
          ) : (
            groupedTiers.map(([tierRank, decks]) => (
              <div key={tierRank} className="card">
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
                  <span className="pill-badge" style={{ fontSize: 13, padding: '4px 12px' }}>
                    {tierRank}
                  </span>
                  <small className="t-grad-muted">{decks.length} 套环境卡组（点击卡组配置关键卡）</small>
                </div>
                <div className="grid-3">
                  {decks.map((d) => (
                    <button
                      key={d.id}
                      className="theme-tile"
                      style={{ width: '100%' }}
                      onClick={() => setPickerDeck(d)}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
                        <strong style={{ fontSize: 14.5 }}>{d.deck_name}</strong>
                        <span className="pill-badge">{leaderMap[d.leader] ?? d.leader}</span>
                      </div>
                      <div style={{ display: 'flex', gap: 12, fontSize: 12 }}>
                        {d.share_percent > 0 && <small className="t-grad-accent">占比 {d.share_percent.toFixed(1)}%</small>}
                        {d.win_rate > 0 && <small className="t-grad-secondary">胜率 {d.win_rate.toFixed(1)}%</small>}
                        {d.score > 0 && <small className="t-grad-muted">评分 {d.score}</small>}
                      </div>
                      <small className="t-grad-muted">点击弹出选卡窗 → 绑定识别关键卡</small>
                    </button>
                  ))}
                </div>
              </div>
            ))
          )}
        </>
      )}

      {subTab === 'cr' && (
        <>
          <div className="card">
            <div className="toolbar-row" style={{ justifyContent: 'space-between' }}>
              <div className="toolbar-row">
                <select
                  className="input-field"
                  style={{ width: 160 }}
                  value={selectedCrDate}
                  onChange={(e) => {
                    setSelectedCrDate(e.target.value);
                    void loadCr(e.target.value);
                  }}
                >
                  {crData.dates.length === 0 ? (
                    <option value="">暂无 CR 日期快照</option>
                  ) : (
                    crData.dates.map((dt) => (
                      <option key={dt} value={dt}>
                        {dt}
                      </option>
                    ))
                  )}
                </select>
                <small className="t-grad-muted">数据源：https://svwbmeta.com/cr</small>
              </div>
              <button className="btn btn-primary" onClick={handleSyncCr} disabled={syncingCr}>
                <span>{syncingCr ? '同步每日 CR 中...' : '实时同步 svwbmeta.com/cr'}</span>
              </button>
            </div>
          </div>

          <DeckPieChart
            title={`每日 CR 分职业分布饼图${crData.active_date ? ` (${crData.active_date})` : ''}`}
            subtitle="按 svwbmeta /cr 口径：各职业达到基准线（各职业榜尾分中的最高者）的玩家占比"
            unitLabel="达标人数"
            data={crPieData}
            theme={theme}
          />

          {crData.items.length > 0 && (
            <div className="card">
              <h3 style={{ margin: '0 0 10px', fontSize: 16, fontFamily: 'var(--font-display)' }}>每日 CR 分明细</h3>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>排名</th>
                    <th>项目 / 职业 / 卡组</th>
                    <th>达标人数</th>
                    <th>占比</th>
                  </tr>
                </thead>
                <tbody>
                  {crData.items.map((it, idx) => (
                    <tr key={it.id}>
                      <td>#{idx + 1}</td>
                      <td>
                        <strong>{it.label}</strong>
                      </td>
                      <td>{it.value}</td>
                      <td className="t-grad-accent">
                        <strong>{it.percent.toFixed(2)}%</strong>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {/* Tier 卡组点击弹出的完整筛选选卡窗口 */}
      <CardPickerModal
        open={Boolean(pickerDeck)}
        title={`为 Tier 卡组「${pickerDeck?.deck_name ?? ''}」快捷选定识别关键卡`}
        defaultLeader={pickerDeck?.leader ?? 'W'}
        defaultArchetypeName={pickerDeck?.deck_name ?? ''}
        leaders={leaders}
        onClose={() => setPickerDeck(null)}
        onConfirm={async ({ cards, archetypeName, leader, seasonId, logic }) => {
          const names = cards.map((c) => c.name);
          const conditionGroups =
            logic === 'AND'
              ? [{ require_all: names, exclude_any: [] }]
              : names.map((n) => ({ require_all: [n], exclude_any: [] }));
          await api.createRule({
            season_id: seasonId,
            leader,
            archetype_name: archetypeName,
            priority: 15,
            condition_groups: conditionGroups,
            key_card_ids: cards.map((c) => c.card_id),
            notes: `由 svwbmeta Tier 榜「${pickerDeck?.tier_rank ?? ''}」快捷选卡生成`,
          });
          const withImg = cards.filter((c) => c.image_url).map((c) => c.card_id);
          if (withImg.length > 0) {
            await api.buildTemplates(withImg, false);
          }
          onNotify(`已为「${archetypeName}」绑定 ${names.length} 张关键卡并自动生成 OpenCV 模板！`);
        }}
      />
    </div>
  );
};
