import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { RetentionAnalytics } from '../types';

interface PlayerRetentionPageProps {
  onNotify: (msg: string) => void;
}

export const PlayerRetentionPage: React.FC<PlayerRetentionPageProps> = ({ onNotify }) => {
  const [prevSeason, setPrevSeason] = useState('66');
  const [currSeason, setCurrSeason] = useState('67');
  const [data, setData] = useState<RetentionAnalytics | null>(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.retention(prevSeason, currSeason);
      setData(res);
    } catch (e) {
      onNotify(`加载跨弹留存分析失败: ${(e as Error).message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">跨弹玩家活跃度与留存分析</h1>
          <p className="page-subtitle t-grad-secondary">
            原 SVCardRecog/util/processResult.py 与 analysis.py 的可视化升级版：洞察连续活跃玩家占比、多次连胜高活跃玩家、同卡组绝活哥及跨弹信仰玩家排行。
          </p>
        </div>

        <div className="toolbar-row">
          <input
            className="input-field"
            style={{ width: 100 }}
            value={prevSeason}
            onChange={(e) => setPrevSeason(e.target.value)}
            placeholder="上一弹ID"
          />
          <span className="t-grad-muted">对比</span>
          <input
            className="input-field"
            style={{ width: 100 }}
            value={currSeason}
            onChange={(e) => setCurrSeason(e.target.value)}
            placeholder="当前弹ID"
          />
          <button className="btn btn-primary" onClick={load} disabled={loading}>
            <span>{loading ? '计算中...' : '重新计算留存'}</span>
          </button>
        </div>
      </div>

      <div className="grid-4">
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">当弹活跃玩家总数</span>
          <span className="kpi-number kpi-value">{data?.curr_total_users ?? 0}</span>
          <span className="kpi-foot t-grad-secondary">上一弹 ({prevSeason}) 共 {data?.prev_total_users ?? 0} 位</span>
        </div>
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">连续活跃留存玩家</span>
          <span className="kpi-number kpi-value">{data?.returning_user_rate ?? 0}%</span>
          <span className="kpi-foot t-grad-secondary">共 {data?.returning_user_count ?? 0} 位连续两弹上榜</span>
        </div>
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">多次上传高活跃玩家</span>
          <span className="kpi-number kpi-value">{data?.hyperactive_user_rate ?? 0}%</span>
          <span className="kpi-foot t-grad-secondary">共 {data?.hyperactive_user_count ?? 0} 位上报 &ge; 2 次</span>
        </div>
        <div className="card kpi-card">
          <span className="kpi-label t-grad-muted">同卡组重复上榜（专精）</span>
          <span className="kpi-number kpi-value">{data?.same_deck_repeat_rate ?? 0}%</span>
          <span className="kpi-foot t-grad-secondary">
            跨弹坚守同卡组 {data?.cross_season_same_deck_count ?? 0} 位 ({data?.cross_season_same_deck_rate ?? 0}%)
          </span>
        </div>
      </div>

      <div className="card">
        <h3 style={{ margin: '0 0 12px', fontSize: 17, fontFamily: 'var(--font-display)' }}>
          当弹（卡包 {currSeason}）高活跃玩家与专精卡组榜
        </h3>
        <table className="data-table">
          <thead>
            <tr>
              <th>排名</th>
              <th>玩家 ID</th>
              <th>当弹上传次数</th>
              <th>跨弹状态</th>
              <th>主玩职业</th>
              <th>最常用卡组</th>
              <th>全部卡组构成</th>
            </tr>
          </thead>
          <tbody>
            {(data?.leaderboard ?? []).map((u, idx) => (
              <tr key={u.author}>
                <td>#{idx + 1}</td>
                <td>
                  <strong>@{u.author}</strong>
                </td>
                <td>{u.uploads}</td>
                <td>
                  <span className="pill-badge">
                    {u.returning ? `连续活跃 (上弹 ${u.prev_uploads} 次)` : '新进活跃'}
                  </span>
                </td>
                <td>{u.favorite_leader}</td>
                <td className="t-grad-accent">
                  <strong>
                    {u.favorite_deck} ({u.favorite_deck_count})
                  </strong>
                </td>
                <td>
                  <small className="t-grad-secondary">
                    {Object.entries(u.deck_breakdown)
                      .map(([k, v]) => `${k}×${v}`)
                      .join(' · ')}
                  </small>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
