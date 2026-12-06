import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';
import type { DeckRecord, LeaderInfo, SingleImageTestResult } from '../types';

interface RecognitionPageProps {
  leaders: LeaderInfo[];
  onNotify: (msg: string) => void;
}

export const RecognitionPage: React.FC<RecognitionPageProps> = ({ leaders, onNotify }) => {
  const [seasonId, setSeasonId] = useState('67');
  const [threshold, setThreshold] = useState(0.75);
  const [onlyUnclassified, setOnlyUnclassified] = useState(true);
  const [running, setRunning] = useState(false);

  // 单图测试
  const [testLeader, setTestLeader] = useState('W');
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<SingleImageTestResult | null>(null);
  const [testing, setTesting] = useState(false);

  // 记录人工复核
  const [records, setRecords] = useState<DeckRecord[]>([]);
  const [filterLeader, setFilterLeader] = useState('all');
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingName, setEditingName] = useState('');

  const leaderMap = useMemo(() => Object.fromEntries(leaders.map((l) => [l.code, l.zh])), [leaders]);

  const loadRecords = async () => {
    try {
      const res = await api.listRecords({ season_id: seasonId, leader: filterLeader, limit: 80 });
      setRecords(res.records);
    } catch (e) {
      onNotify(`加载记录失败: ${(e as Error).message}`);
    }
  };

  useEffect(() => {
    void loadRecords();
  }, [seasonId, filterLeader]);

  const handleBatchRun = async () => {
    setRunning(true);
    try {
      const res = await api.runRecognition({
        season_id: seasonId,
        threshold,
        only_unclassified: onlyUnclassified,
      });
      onNotify(`批量识别完成：处理 ${res.processed} 条，成功分类 ${res.classified} 条（无本地图片跳过 ${res.skipped_no_image} 条）`);
      await loadRecords();
    } catch (e) {
      onNotify(`识别失败: ${(e as Error).message}`);
    } finally {
      setRunning(false);
    }
  };

  const handleReset = async () => {
    const res = await api.resetSeasonClassifications(seasonId);
    onNotify(`已重置卡包 ${seasonId} 共 ${res.reset_count} 条记录为未分类（原 return_deck.py 功能）`);
    await loadRecords();
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(URL.createObjectURL(file));
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testSingleImage(file, testLeader, seasonId, threshold);
      setTestResult(res);
      if (res.ok) {
        onNotify(`识别完成：命中 ${res.matched_cards?.length ?? 0} 张关键卡 → 判定为「${res.archetype_name}」`);
      }
    } catch (err) {
      onNotify(`单图识别失败: ${(err as Error).message}`);
    } finally {
      setTesting(false);
    }
  };

  const saveCorrection = async (recordId: number) => {
    if (!editingName.trim()) return;
    await api.correctRecord(recordId, editingName.trim(), true);
    setEditingId(null);
    onNotify('已保存人工修正结果');
    await loadRecords();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">OpenCV 卡牌识别与人工复核工作台</h1>
          <p className="page-subtitle t-grad-secondary">
            融合原 SVCardRecog 的 16 尺度模板匹配、单图可视化检测框验证、抽样复核（check.py）与一键回滚重置（return_deck.py）。
          </p>
        </div>
      </div>

      {/* 批量识别控制条 */}
      <div className="card">
        <h3 style={{ margin: '0 0 10px', fontSize: 16, fontFamily: 'var(--font-display)' }}>批量识别已采集卡组</h3>
        <div className="toolbar-row">
          <input className="input-field" style={{ width: 100 }} value={seasonId} onChange={(e) => setSeasonId(e.target.value)} placeholder="卡包ID" />
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5 }}>
            <span>匹配阈值：{threshold.toFixed(2)}</span>
            <input
              type="range"
              min={0.55}
              max={0.95}
              step={0.01}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
          </label>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, cursor: 'pointer' }}>
            <input type="checkbox" checked={onlyUnclassified} onChange={(e) => setOnlyUnclassified(e.target.checked)} />
            <span>仅识别未分类记录</span>
          </label>
          <button className="btn btn-primary" onClick={handleBatchRun} disabled={running}>
            <span>{running ? 'OpenCV 识别中...' : '开始批量识别'}</span>
          </button>
          <button className="btn" onClick={handleReset}>
            <span>重置本弹分类</span>
          </button>
        </div>
      </div>

      {/* 单图实时测试 */}
      <div className="card">
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 10, marginBottom: 12 }}>
          <h3 style={{ margin: 0, fontSize: 16, fontFamily: 'var(--font-display)' }}>上传卡组截图即时测试识别</h3>
          <div className="toolbar-row">
            <select className="input-field" style={{ width: 120 }} value={testLeader} onChange={(e) => setTestLeader(e.target.value)}>
              {leaders
                .filter((l) => l.code !== 'C')
                .map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.zh}
                  </option>
                ))}
            </select>
            <label className="btn btn-primary" style={{ cursor: 'pointer' }}>
              <span>{testing ? '识别中...' : '选择卡组截图 (.png/.jpg)'}</span>
              <input type="file" accept="image/*" style={{ display: 'none' }} onChange={handleFileChange} />
            </label>
          </div>
        </div>

        {previewUrl && (
          <div className="grid-2" style={{ alignItems: 'start' }}>
            <div style={{ position: 'relative', borderRadius: 12, overflow: 'hidden', border: '1px solid var(--border-subtle)' }}>
              <img src={previewUrl} alt="deck preview" style={{ width: '100%', display: 'block' }} />
              {testResult?.ok && testResult.image_size && testResult.matched_cards && (
                <svg
                  viewBox={`0 0 ${testResult.image_size.width} ${testResult.image_size.height}`}
                  style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}
                >
                  {testResult.matched_cards.map((m, i) => (
                    <g key={i}>
                      <rect
                        x={m.bbox.x}
                        y={m.bbox.y}
                        width={m.bbox.w}
                        height={m.bbox.h}
                        fill="rgba(35, 220, 130, 0.14)"
                        stroke="#10b981"
                        strokeWidth={3}
                      />
                    </g>
                  ))}
                </svg>
              )}
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div className="pill-badge">
                判定卡组：<strong>{testResult?.archetype_name ?? '等待识别'}</strong>
              </div>
              <p className="t-grad-secondary" style={{ margin: 0, fontSize: 13 }}>
                平均置信度：{((testResult?.avg_confidence ?? 0) * 100).toFixed(1)}% · 共命中 {testResult?.matched_cards?.length ?? 0} 张模板卡
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {(testResult?.matched_cards ?? []).map((m) => (
                  <span key={m.card_name} className="rule-chip">
                    {m.card_name} ({(m.confidence * 100).toFixed(1)}%)
                  </span>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 卡组记录复核表 */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <h3 style={{ margin: 0, fontSize: 16, fontFamily: 'var(--font-display)' }}>卡组识别记录复核与纠错</h3>
          <select className="input-field" style={{ width: 120 }} value={filterLeader} onChange={(e) => setFilterLeader(e.target.value)}>
            <option value="all">全部职业</option>
            {leaders
              .filter((l) => l.code !== 'C')
              .map((l) => (
                <option key={l.code} value={l.code}>
                  {l.zh}
                </option>
              ))}
          </select>
        </div>

        <table className="data-table">
          <thead>
            <tr>
              <th>日期</th>
              <th>职业</th>
              <th>作者</th>
              <th>识别关键卡</th>
              <th>判定卡组</th>
              <th>置信度</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.id}>
                <td>{r.record_date}</td>
                <td>{leaderMap[r.leader] ?? r.leader}</td>
                <td>{r.author || '—'}</td>
                <td>
                  <small className="t-grad-secondary">{r.recognized_cards.join('、') || '—'}</small>
                </td>
                <td>
                  {editingId === r.id ? (
                    <input
                      className="input-field"
                      style={{ width: 130, padding: '4px 8px' }}
                      value={editingName}
                      onChange={(e) => setEditingName(e.target.value)}
                    />
                  ) : (
                    <strong>{r.archetype_name}</strong>
                  )}
                </td>
                <td>{r.confidence ? `${(r.confidence * 100).toFixed(1)}%` : '—'}</td>
                <td>
                  {editingId === r.id ? (
                    <div className="toolbar-row">
                      <button className="btn btn-primary" onClick={() => saveCorrection(r.id)}>
                        <span>保存</span>
                      </button>
                      <button className="btn" onClick={() => setEditingId(null)}>
                        <span>取消</span>
                      </button>
                    </div>
                  ) : (
                    <button
                      className="btn"
                      onClick={() => {
                        setEditingId(r.id);
                        setEditingName(r.archetype_name);
                      }}
                    >
                      <span>人工修正</span>
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
