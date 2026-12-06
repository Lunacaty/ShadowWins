import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { LeaderInfo, ScrapeJob } from '../types';

interface ScraperPageProps {
  leaders: LeaderInfo[];
  defaultProxy: string;
  onNotify: (msg: string) => void;
}

export const ScraperPage: React.FC<ScraperPageProps> = ({ leaders, defaultProxy, onNotify }) => {
  const [startDate, setStartDate] = useState('2026/11/20');
  const [endDate, setEndDate] = useState('2026/12/06');
  const [mp, setMp] = useState('Master');
  const [group, setGroup] = useState('diamond');
  const [more, setMore] = useState('5');
  const [seasonId, setSeasonId] = useState('67');
  const [format, setFormat] = useState('rotation');
  const [selectedLeaders, setSelectedLeaders] = useState<string[]>(['E', 'R', 'W', 'D', 'B', 'Nmr', 'Nm']);
  const [includeDiamond, setIncludeDiamond] = useState(true);
  const [saveImages, setSaveImages] = useState(true);
  const [proxy, setProxy] = useState(defaultProxy || '');

  const [jobs, setJobs] = useState<ScrapeJob[]>([]);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadJobs = async () => {
    try {
      const res = await api.listScrapeJobs();
      setJobs(res.jobs);
      if (!activeJobId && res.jobs.length > 0) {
        setActiveJobId(res.jobs[0].job_id);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    void loadJobs();
  }, []);

  useEffect(() => {
    const running = jobs.some((j) => j.status === 'running' || j.status === 'queued');
    if (!running) return;
    const timer = setInterval(() => {
      void loadJobs();
    }, 1800);
    return () => clearInterval(timer);
  }, [jobs]);

  const toggleLeader = (code: string) => {
    setSelectedLeaders((prev) => (prev.includes(code) ? prev.filter((x) => x !== code) : [...prev, code]));
  };

  const handleStart = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedLeaders.length === 0) {
      onNotify('请至少选择一个职业');
      return;
    }
    setSubmitting(true);
    try {
      if (proxy.trim()) {
        await api.updateSettings({ proxy: proxy.trim() });
      }
      const res = await api.startScrapeJob({
        start_date: startDate,
        end_date: endDate,
        mp,
        group,
        more,
        season_id: seasonId,
        format,
        leaders: selectedLeaders,
        include_diamond_split: includeDiamond,
        save_images: saveImages,
        proxy: proxy.trim() || undefined,
      });
      setActiveJobId(res.job_id);
      onNotify(`已启动连胜采集任务 ${res.job_id}`);
      await loadJobs();
    } catch (err) {
      onNotify(`启动失败: ${(err as Error).message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const activeJob = jobs.find((j) => j.job_id === activeJobId) ?? jobs[0] ?? null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">shadowverse-wins 连胜数据采集中心</h1>
          <p className="page-subtitle t-grad-secondary">
            原 Java 爬虫的 Python 异步高并发重写版：保留自适应起始页估算、七职业并发采集、钻石组对照与卡组图片本地落盘，并升级为实时进度监控与 SQLite 入库。
          </p>
        </div>
      </div>

      <form className="card" onSubmit={handleStart}>
        <h3 style={{ margin: '0 0 12px', fontSize: 16, fontFamily: 'var(--font-display)' }}>采集参数配置</h3>
        <div className="grid-4" style={{ marginBottom: 12 }}>
          <div>
            <label style={{ fontSize: 12 }}>起始日期 (yyyy/MM/dd)</label>
            <input className="input-field" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </div>
          <div>
            <label style={{ fontSize: 12 }}>结束日期 (yyyy/MM/dd)</label>
            <input className="input-field" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>
          <div>
            <label style={{ fontSize: 12 }}>卡包 ID (传说揭幕=61, 依此类推)</label>
            <input className="input-field" value={seasonId} onChange={(e) => setSeasonId(e.target.value)} />
          </div>
          <div>
            <label style={{ fontSize: 12 }}>段位 (MP)</label>
            <select className="input-field" value={mp} onChange={(e) => setMp(e.target.value)}>
              {['B', 'A', 'AA', 'Master', 'GrandMaster'].map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid-4" style={{ marginBottom: 12 }}>
          <div>
            <label style={{ fontSize: 12 }}>分组 (Group)</label>
            <select className="input-field" value={group} onChange={(e) => setGroup(e.target.value)}>
              <option value="diamond">钻石组 (diamond)</option>
              <option value="sapphire">蓝宝石组 (sapphire)</option>
              <option value="ruby">红宝石组 (ruby)</option>
              <option value="topaz">黄宝石组 (topaz)</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 12 }}>连胜门槛</label>
            <select className="input-field" value={more} onChange={(e) => setMore(e.target.value)}>
              <option value="5">5 连胜以上</option>
              <option value="10">10 连胜以上</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 12 }}>赛制 (Format)</label>
            <select className="input-field" value={format} onChange={(e) => setFormat(e.target.value)}>
              <option value="rotation">指定系列 (rotation)</option>
              <option value="unlimited">无限系列 (unlimited)</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 12 }}>HTTP/SOCKS 代理（可选）</label>
            <input
              className="input-field"
              placeholder="如 http://127.0.0.1:7897"
              value={proxy}
              onChange={(e) => setProxy(e.target.value)}
            />
          </div>
        </div>

        <div style={{ marginBottom: 12 }}>
          <label style={{ fontSize: 12, display: 'block', marginBottom: 6 }}>目标职业</label>
          <div className="toolbar-row">
            {leaders
              .filter((l) => l.code !== 'C')
              .map((l) => {
                const active = selectedLeaders.includes(l.code);
                return (
                  <button
                    key={l.code}
                    type="button"
                    className={`btn ${active ? 'btn-primary' : ''}`}
                    onClick={() => toggleLeader(l.code)}
                  >
                    <span>{l.zh}</span>
                  </button>
                );
              })}
          </div>
        </div>

        <div className="toolbar-row" style={{ justifyContent: 'space-between' }}>
          <div className="toolbar-row">
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, cursor: 'pointer' }}>
              <input type="checkbox" checked={saveImages} onChange={(e) => setSaveImages(e.target.checked)} />
              <span>同时下载卡组图片到本地（用于 OpenCV 识别）</span>
            </label>
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, cursor: 'pointer' }}>
              <input type="checkbox" checked={includeDiamond} onChange={(e) => setIncludeDiamond(e.target.checked)} />
              <span>非钻石查询时附带统计钻石组对照</span>
            </label>
          </div>
          <button className="btn btn-primary" type="submit" disabled={submitting}>
            <span>{submitting ? '正在创建任务...' : '启动异步采集'}</span>
          </button>
        </div>
      </form>

      {/* 任务状态与实时日志 */}
      <div className="grid-2">
        <div className="card">
          <h3 style={{ margin: '0 0 10px', fontSize: 16, fontFamily: 'var(--font-display)' }}>历史采集任务</h3>
          {jobs.length === 0 ? (
            <p className="t-grad-muted">暂无采集任务记录。</p>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>任务 ID</th>
                  <th>状态</th>
                  <th>进度</th>
                  <th>入库数</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr
                    key={j.job_id}
                    style={{ cursor: 'pointer', background: activeJob?.job_id === j.job_id ? 'var(--accent-soft)' : undefined }}
                    onClick={() => setActiveJobId(j.job_id)}
                  >
                    <td>
                      <small>{j.job_id}</small>
                    </td>
                    <td>
                      <span className="pill-badge">{j.status}</span>
                    </td>
                    <td>{j.progress}%</td>
                    <td>{j.total_records}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
            <h3 style={{ margin: 0, fontSize: 16, fontFamily: 'var(--font-display)' }}>实时采集进度与日志</h3>
            {activeJob && (activeJob.status === 'running' || activeJob.status === 'queued') && (
              <button className="btn" onClick={() => api.cancelScrapeJob(activeJob.job_id)}>
                <span>停止任务</span>
              </button>
            )}
          </div>
          {activeJob ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div className="progress-track">
                <div className="progress-fill" style={{ width: `${activeJob.progress}%` }} />
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                <span className="t-grad-secondary">状态：{activeJob.status}</span>
                <span className="t-grad-accent">
                  主采集 {activeJob.total_records} 条 / 钻石对照 {activeJob.diamond_records} 条
                </span>
              </div>
              <div className="log-terminal">
                {activeJob.logs.length === 0 ? (
                  <span className="t-grad-muted">等待日志输出...</span>
                ) : (
                  activeJob.logs.map((line, i) => (
                    <div key={i}>
                      <span>{line}</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          ) : (
            <p className="t-grad-muted">选择左侧任意任务查看详情。</p>
          )}
        </div>
      </div>
    </div>
  );
};
