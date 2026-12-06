import React, { useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { DeckPieChart } from '../components/DeckPieChart';
import { DailyTrendChart, LeaderBarChart } from '../components/LeaderBarChart';
import type { ThemeSpec } from '../themes/registry';
import type { LeaderInfo, OverviewAnalytics } from '../types';

interface DashboardPageProps {
  theme: ThemeSpec;
  leaders: LeaderInfo[];
  onNotify: (msg: string) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ theme, leaders, onNotify }) => {
  const [seasonId, setSeasonId] = useState<string>('67');
  const [leader, setLeader] = useState<string>('all');
  const [groupName, setGroupName] = useState<string>('all');
  const [batchId, setBatchId] = useState<string>('all');
  const batchTouched = useRef(false);
  const [pieMode, setPieMode] = useState<'archetype' | 'leader'>('archetype');
  const [data, setData] = useState<OverviewAnalytics | null>(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.overview(seasonId, leader, groupName, batchId);
      setData(res);
    } catch (e) {
      onNotify(`加载统计失败: ${(e as Error).message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [seasonId, leader, groupName, batchId]);

  // 切换卡包时重置为"全部批次"；随后自动选中该卡包最近一次查询（用户手动选过则不再覆盖）
  useEffect(() => {
    batchTouched.current = false;
    setBatchId('all');
  }, [seasonId]);

  useEffect(() => {
    const list = data?.available_batches ?? [];
    if (seasonId === 'all' || batchTouched.current || batchId !== 'all' || list.length === 0) return;
    setBatchId(list[0].job_id);
  }, [data, seasonId, batchId]);

  const handleBackendPieExport = async () => {
    try {
      const blob = await api.exportPiePngBackend({
        season_id: seasonId,
        job_id: batchId === 'all' ? undefined : batchId,
        leader: leader === 'all' ? undefined : leader,
        group_by: pieMode,
        theme_palette: theme.chartPalette,
        dark_mode: theme.mode === 'dark',
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `shadowwins_pie_${seasonId}_${batchId === 'all' ? 'all' : batchId.slice(0, 8)}_${pieMode}.png`;
      a.click();
      URL.revokeObjectURL(url);
      onNotify('已导出 300 DPI 高清卡组饼图 PNG');
    } catch (e) {
      onNotify(`导出失败: ${(e as Error).message}`);
    }
  };

  const handleSeedDemo = async () => {
    const res = await api.seedDemo();
    onNotify(`演示数据已就绪：卡牌 ${res.cards} 张，规则 ${res.rules} 条，记录 ${res.records} 条`);
    void load();
  };

  const handleClearDemo = async () => {
    const res = await api.clearDemo();
    onNotify(`已清理 ${res.deleted} 条演示记录`);
    void load();
  };

  const pieData =
    pieMode === 'leader'
      ? (data?.leader_distribution ?? []).map((x) => ({ name: x.name, count: x.count, percent: x.percent }))
      : (data?.archetype_distribution ?? []).map((x) => ({
          name: `${x.name} (${x.leader_zh})`,
          count: x.count,
          percent: x.percent,
        }));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">环境数据总览与卡组饼图</h1>
          <p className="page-subtitle t-grad-secondary">
            实时汇总 shadowverse-wins 连胜采集数据与 OpenCV 卡组分类结果，支持按卡包/职业筛选并一键导出高清卡组饼图。
          </p>
        </div>

        <div className="toolbar-row">
          <select className="input-field" style={{ width: 130 }} value={seasonId} onChange={(e) => setSeasonId(e.target.value)}>
            <option value="all">全部卡包</option>
            {(data?.available_seasons ?? ['67', '66']).map((s) => (
              <option key={s} value={s}>
                卡包 {s}
              </option>
            ))}
          </select>

          <select className="input-field" style={{ width: 120 }} value={leader} onChange={(e) => setLeader(e.target.value)}>
            <option value="all">全部职业</option>
            {leaders
              .filter((l) => l.code !== 'C')
              .map((l) => (
                <option key={l.code} value={l.code}>
                  {l.zh}
                </option>
              ))}
          </select>

          <select className="input-field" style={{ width: 128 }} value={groupName} onChange={(e) => setGroupName(e.target.value)}>
            <option value="all">全部分组</option>
            <option value="diamond">钻石组</option>
            <option value="sapphire">蓝宝石组</option>
            <option value="ruby">红宝石组</option>
            <option value="topaz">黄宝石组</option>
          </select>

          <select
            className="input-field"
            style={{ width: 330 }}
            value={batchId}
            onChange={(e) => {
              batchTouched.current = true;
              setBatchId(e.target.value);
            }}
            title="同一卡包可能查询过多次，这里可选择某一次查询结果"
          >
            <option value="all">全部批次（合并所有查询）</option>
            {(data?.available_batches ?? []).map((b) => (
              <option key={b.job_id} value={b.job_id}>
                {b.label}
              </option>
            ))}
          </select>

          <a className="btn" href={api.exportCsvUrl(seasonId, batchId)} download>
            <span>导出 CSV</span>
          </a>
          <button className="btn" onClick={load} disabled={loading}>
            <span>{loading ? '刷新中...' : '刷新数据'}</span>
          </button>
        </div>
      </div>

      {/* KPI 卡片行 */}
      <div className="grid-4">
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">连胜卡组样本总数</span>
          <span className="kpi-number kpi-value">{data?.kpis.total_records ?? 0}</span>
          <span className="kpi-foot t-grad-secondary">
            已识别分类 {data?.kpis.classified_records ?? 0} 条 ({data?.kpis.classified_rate ?? 0}%)
          </span>
        </div>
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">活跃卡组构筑形态</span>
          <span className="kpi-number kpi-value">{data?.kpis.unique_archetypes ?? 0}</span>
          <span className="kpi-foot t-grad-secondary">已配置分类规则 {data?.kpis.rule_count ?? 0} 条</span>
        </div>
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">活跃上传玩家数</span>
          <span className="kpi-number kpi-value">{data?.kpis.unique_players ?? 0}</span>
          <span className="kpi-foot t-grad-secondary">去重 Twitter / X 连胜作者</span>
        </div>
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">影之诗2 卡牌图鉴库</span>
          <span className="kpi-number kpi-value">{data?.kpis.card_library_count ?? 0}</span>
          <span className="kpi-foot t-grad-secondary">
            已生成 OpenCV 模板 {data?.kpis.template_ready_count ?? 0} 张
          </span>
        </div>
      </div>

      {/* 卡组饼图主卡片 */}
      <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
        <button className={`btn ${pieMode === 'archetype' ? 'btn-primary' : ''}`} onClick={() => setPieMode('archetype')}>
          <span>按具体卡组形态展示</span>
        </button>
        <button className={`btn ${pieMode === 'leader' ? 'btn-primary' : ''}`} onClick={() => setPieMode('leader')}>
          <span>按七大职业展示</span>
        </button>
      </div>

      <DeckPieChart
        title={pieMode === 'archetype' ? `卡组形态占比饼图 (卡包 ${seasonId})` : `七大职业连胜占比饼图 (卡包 ${seasonId})`}
        subtitle="悬停切片查看精确数量，支持自动合并长尾小众卡组，并一键导出带当前主题配色的 PNG / SVG 饼图"
        data={pieData}
        theme={theme}
        onExportBackendPng={handleBackendPieExport}
      />

      {/* 职业分布 + 每日趋势 */}
      <div className="grid-2">
        <LeaderBarChart title="各职业连胜数量排行" data={data?.leader_distribution ?? []} theme={theme} />
        <DailyTrendChart title="每日连胜上报趋势" data={data?.daily_trend ?? []} theme={theme} />
      </div>

      {/* 详细排名表 + 演示数据管理 */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
          <h3 style={{ margin: 0, fontSize: 17, fontFamily: 'var(--font-display)' }}>卡组环境占比明细表</h3>
          <div className="toolbar-row">
            <button className="btn" onClick={handleSeedDemo}>
              <span>补充演示数据</span>
            </button>
            <button className="btn" onClick={handleClearDemo}>
              <span>清空演示记录</span>
            </button>
          </div>
        </div>
        <table className="data-table">
          <thead>
            <tr>
              <th>排名</th>
              <th>卡组名称</th>
              <th>所属职业</th>
              <th>连胜记录数</th>
              <th>环境占比</th>
            </tr>
          </thead>
          <tbody>
            {(data?.archetype_distribution ?? []).map((item, idx) => (
              <tr key={item.name}>
                <td>#{idx + 1}</td>
                <td>
                  <strong>{item.name}</strong>
                </td>
                <td>{item.leader_zh}</td>
                <td>{item.count}</td>
                <td className="t-grad-accent">
                  <strong>{item.percent.toFixed(2)}%</strong>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
