import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';
import type { ArchetypeRule, LeaderInfo } from '../types';

interface KeyCardRulesPageProps {
  leaders: LeaderInfo[];
  onNotify: (msg: string) => void;
}

export const KeyCardRulesPage: React.FC<KeyCardRulesPageProps> = ({ leaders, onNotify }) => {
  const [rules, setRules] = useState<ArchetypeRule[]>([]);
  const [seasonFilter, setSeasonFilter] = useState('67');
  const [leaderFilter, setLeaderFilter] = useState('all');

  // 新建规则表单
  const [newSeason, setNewSeason] = useState('67');
  const [newLeader, setNewLeader] = useState('W');
  const [newName, setNewName] = useState('');
  const [newPriority, setNewPriority] = useState(20);
  const [newRequireExpr, setNewRequireExpr] = useState('');
  const [newExcludeExpr, setNewExcludeExpr] = useState('');
  const [newNotes, setNewNotes] = useState('');

  const leaderMap = useMemo(() => Object.fromEntries(leaders.map((l) => [l.code, l.zh])), [leaders]);

  const loadRules = async () => {
    try {
      const res = await api.listRules(seasonFilter, leaderFilter);
      setRules(res.rules);
    } catch (e) {
      onNotify(`加载规则失败: ${(e as Error).message}`);
    }
  };

  useEffect(() => {
    void loadRules();
  }, [seasonFilter, leaderFilter]);

  const handleAddRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) {
      onNotify('请输入卡组形态名称');
      return;
    }
    // 支持 "卡A+卡B | 卡C" 语法：| 分隔 OR 条件组，+ 或 逗号 分隔组内 AND 必选卡
    const excludeList = newExcludeExpr
      .split(/[,，+]/g)
      .map((s) => s.trim())
      .filter(Boolean);

    const groups = newRequireExpr
      .split('|')
      .map((part) =>
        part
          .split(/[,，+]/g)
          .map((s) => s.trim())
          .filter(Boolean),
      )
      .filter((arr) => arr.length > 0)
      .map((req) => ({ require_all: req, exclude_any: excludeList }));

    try {
      await api.createRule({
        season_id: newSeason,
        leader: newLeader,
        archetype_name: newName.trim(),
        priority: Number(newPriority) || 50,
        condition_groups: groups,
        key_card_ids: [],
        notes: newNotes.trim(),
      });
      onNotify(`已添加规则：${leaderMap[newLeader] ?? newLeader} · ${newName.trim()}`);
      setNewName('');
      setNewRequireExpr('');
      setNewExcludeExpr('');
      setNewNotes('');
      await loadRules();
    } catch (err) {
      onNotify(`创建失败: ${(err as Error).message}`);
    }
  };

  const handleDelete = async (id: number) => {
    await api.deleteRule(id);
    onNotify('已删除该分类规则');
    await loadRules();
  };

  const handleSeed67 = async () => {
    const res = await api.seedSeason67Rules();
    onNotify(`已从原 classifier67 迁移并补全 ${res.inserted} 条默认规则`);
    await loadRules();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">卡组关键卡集与分类规则工坊</h1>
          <p className="page-subtitle t-grad-secondary">
            完全取代原 SVCardRecog 中手写的 classifier61~67.py，支持优先级排序与 AND / OR / 排除卡组合逻辑，随时在线增改即时生效。
          </p>
        </div>
        <div className="toolbar-row">
          <input
            className="input-field"
            style={{ width: 100 }}
            placeholder="卡包ID"
            value={seasonFilter}
            onChange={(e) => setSeasonFilter(e.target.value)}
          />
          <select className="input-field" style={{ width: 120 }} value={leaderFilter} onChange={(e) => setLeaderFilter(e.target.value)}>
            <option value="all">全部职业</option>
            {leaders
              .filter((l) => l.code !== 'C')
              .map((l) => (
                <option key={l.code} value={l.code}>
                  {l.zh}
                </option>
              ))}
          </select>
          <button className="btn" onClick={handleSeed67}>
            <span>导入原第67弹预设</span>
          </button>
        </div>
      </div>

      {/* 快速新增规则表单 */}
      <form className="card" onSubmit={handleAddRule}>
        <h3 style={{ margin: '0 0 12px', fontSize: 16, fontFamily: 'var(--font-display)' }}>快速创建卡组关键卡规则</h3>
        <div className="grid-4" style={{ marginBottom: 10 }}>
          <div>
            <label style={{ fontSize: 12 }}>卡包 ID</label>
            <input className="input-field" value={newSeason} onChange={(e) => setNewSeason(e.target.value)} />
          </div>
          <div>
            <label style={{ fontSize: 12 }}>所属职业</label>
            <select className="input-field" value={newLeader} onChange={(e) => setNewLeader(e.target.value)}>
              {leaders
                .filter((l) => l.code !== 'C')
                .map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.zh}
                  </option>
                ))}
            </select>
          </div>
          <div>
            <label style={{ fontSize: 12 }}>卡组名称</label>
            <input className="input-field" placeholder="例如：进化妖 / 控龙" value={newName} onChange={(e) => setNewName(e.target.value)} />
          </div>
          <div>
            <label style={{ fontSize: 12 }}>匹配优先级（越小越先匹配）</label>
            <input className="input-field" type="number" value={newPriority} onChange={(e) => setNewPriority(Number(e.target.value))} />
          </div>
        </div>
        <div className="grid-2" style={{ marginBottom: 12 }}>
          <div>
            <label style={{ fontSize: 12 }}>关键卡逻辑（+ 表示 AND，| 表示 OR，留空则为职业默认兜底）</label>
            <input
              className="input-field"
              placeholder="例如：圣德芬 | 天枪 + 歌迷姐"
              value={newRequireExpr}
              onChange={(e) => setNewRequireExpr(e.target.value)}
            />
          </div>
          <div>
            <label style={{ fontSize: 12 }}>排除卡（可选，逗号分隔）</label>
            <input
              className="input-field"
              placeholder="例如：地雷妹"
              value={newExcludeExpr}
              onChange={(e) => setNewExcludeExpr(e.target.value)}
            />
          </div>
        </div>
        <div className="toolbar-row">
          <input
            className="input-field"
            style={{ flex: 1 }}
            placeholder="规则备注（可选）"
            value={newNotes}
            onChange={(e) => setNewNotes(e.target.value)}
          />
          <button className="btn btn-primary" type="submit">
            <span>新增规则</span>
          </button>
        </div>
      </form>

      {/* 规则列表 */}
      <div className="card">
        <table className="data-table">
          <thead>
            <tr>
              <th>优先级</th>
              <th>卡包</th>
              <th>职业</th>
              <th>卡组名称</th>
              <th>关键卡命中逻辑</th>
              <th>备注</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {rules.map((r) => (
              <tr key={r.id}>
                <td>#{r.priority}</td>
                <td>{r.season_id}</td>
                <td>{leaderMap[r.leader] ?? r.leader}</td>
                <td>
                  <strong>{r.archetype_name}</strong>
                </td>
                <td>
                  {r.condition_groups.length === 0 ? (
                    <span className="pill-badge">该职业默认兜底分类</span>
                  ) : (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                      {r.condition_groups.map((grp, idx) => (
                        <React.Fragment key={idx}>
                          {idx > 0 && <small className="t-grad-accent">或</small>}
                          <span className="rule-chip">
                            {grp.require_all.join(' + ')}
                            {grp.exclude_any.length > 0 ? ` (排除: ${grp.exclude_any.join('/')})` : ''}
                          </span>
                        </React.Fragment>
                      ))}
                    </div>
                  )}
                </td>
                <td>
                  <small className="t-grad-muted">{r.notes || '—'}</small>
                </td>
                <td>
                  <button className="btn" onClick={() => handleDelete(r.id)}>
                    <span>删除</span>
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
