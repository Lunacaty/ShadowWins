import React, { useMemo, useState } from 'react';
import { ACTIVE_THEMES, type ActiveThemeId } from '../themes/registry';

interface ThemeGalleryModalProps {
  open: boolean;
  activeTheme: ActiveThemeId;
  onSelect: (id: ActiveThemeId) => void;
  onClose: () => void;
}

export const ThemeGalleryModal: React.FC<ThemeGalleryModalProps> = ({
  open,
  activeTheme,
  onSelect,
  onClose,
}) => {
  const [category, setCategory] = useState<string>('全部');

  const categories = useMemo(() => {
    const set = new Set(ACTIVE_THEMES.map((t) => t.category));
    return ['全部', ...Array.from(set)];
  }, []);

  const filtered = useMemo(() => {
    if (category === '全部') return ACTIVE_THEMES;
    return ACTIVE_THEMES.filter((t) => t.category === category);
  }, [category]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
        <div className="page-header" style={{ marginBottom: 14 }}>
          <div>
            <h2 className="page-title" style={{ fontSize: 22 }}>
              20 套艺术主题画廊
            </h2>
            <p className="page-subtitle t-grad-secondary">
              完整承袭 TiebaAnalytics 20 套动态 SVG 主题舞台与整段文字微渐变系统，点击即刻切换全局视觉氛围。
            </p>
          </div>
          <button className="btn" onClick={onClose}>
            <span>关闭画廊</span>
          </button>
        </div>

        <div className="toolbar-row" style={{ marginBottom: 16 }}>
          {categories.map((cat) => (
            <button
              key={cat}
              className={`btn ${category === cat ? 'btn-primary' : ''}`}
              onClick={() => setCategory(cat)}
            >
              <span>{cat}</span>
            </button>
          ))}
        </div>

        <div className="theme-grid">
          {filtered.map((t) => {
            const isActive = t.id === activeTheme;
            return (
              <button
                key={t.id}
                className={`theme-tile ${isActive ? 'active' : ''}`}
                onClick={() => onSelect(t.id)}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
                  <strong style={{ fontSize: 14 }}>{t.name}</strong>
                  <span className="pill-badge">{t.mode === 'dark' ? '暗夜' : '日间'}</span>
                </div>
                <small className="t-grad-muted">{t.enName} · {t.category}</small>
                <div className="swatch-row">
                  {t.previewSwatches.map((hex, idx) => (
                    <span key={idx} className="swatch-dot" style={{ background: hex }} />
                  ))}
                </div>
                <p className="t-grad-secondary" style={{ margin: 0, fontSize: 11.5, lineHeight: 1.5 }}>
                  {t.tagline}
                </p>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};
