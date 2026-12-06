import React, { useMemo, useRef, useState } from 'react';
import type { ThemeSpec } from '../themes/registry';
import { SvgGradientDefs } from './SvgGradientDefs';

export interface PieDatum {
  name: string;
  count: number;
  percent: number;
  sublabel?: string;
}

interface DeckPieChartProps {
  title: string;
  subtitle?: string;
  data: PieDatum[];
  theme: ThemeSpec;
  onExportBackendPng?: () => Promise<void>;
}

function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function describeDonutArc(cx: number, cy: number, rOuter: number, rInner: number, startAngle: number, endAngle: number) {
  const span = Math.min(359.99, Math.max(0.1, endAngle - startAngle));
  const end = startAngle + span;
  const p1 = polarToCartesian(cx, cy, rOuter, startAngle);
  const p2 = polarToCartesian(cx, cy, rOuter, end);
  const p3 = polarToCartesian(cx, cy, rInner, end);
  const p4 = polarToCartesian(cx, cy, rInner, startAngle);
  const largeArc = span > 180 ? 1 : 0;
  return [
    `M ${p1.x.toFixed(2)} ${p1.y.toFixed(2)}`,
    `A ${rOuter} ${rOuter} 0 ${largeArc} 1 ${p2.x.toFixed(2)} ${p2.y.toFixed(2)}`,
    `L ${p3.x.toFixed(2)} ${p3.y.toFixed(2)}`,
    `A ${rInner} ${rInner} 0 ${largeArc} 0 ${p4.x.toFixed(2)} ${p4.y.toFixed(2)}`,
    'Z',
  ].join(' ');
}

export const DeckPieChart: React.FC<DeckPieChartProps> = ({
  title,
  subtitle,
  data,
  theme,
  onExportBackendPng,
}) => {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);
  const [mergeThreshold, setMergeThreshold] = useState<number>(1.5);
  const [exporting, setExporting] = useState(false);

  const { slices, total } = useMemo(() => {
    const sum = data.reduce((acc, d) => acc + d.count, 0);
    if (sum === 0) return { slices: [], total: 0 };

    const kept: PieDatum[] = [];
    let otherCount = 0;
    for (const item of data) {
      const pct = (item.count / sum) * 100;
      if (pct < mergeThreshold && data.length > 7) {
        otherCount += item.count;
      } else {
        kept.push({ ...item, percent: Number(pct.toFixed(2)) });
      }
    }
    if (otherCount > 0) {
      kept.push({
        name: '其他小众卡组',
        count: otherCount,
        percent: Number(((otherCount / sum) * 100).toFixed(2)),
      });
    }

    let cursor = 0;
    const built = kept.map((item, idx) => {
      const angle = (item.count / sum) * 360;
      const startAngle = cursor;
      const endAngle = cursor + angle;
      cursor = endAngle;
      return {
        ...item,
        startAngle,
        endAngle,
        color: theme.chartPalette[idx % theme.chartPalette.length],
      };
    });
    return { slices: built, total: sum };
  }, [data, mergeThreshold, theme.chartPalette]);

  const exportInstantPng = async () => {
    if (!svgRef.current) return;
    setExporting(true);
    try {
      const svgEl = svgRef.current;
      const serializer = new XMLSerializer();
      const svgText = serializer.serializeToString(svgEl);
      const blob = new Blob([svgText], { type: 'image/svg+xml;charset=utf-8' });
      const url = URL.createObjectURL(blob);

      const img = new Image();
      await new Promise<void>((resolve, reject) => {
        img.onload = () => resolve();
        img.onerror = () => reject(new Error('SVG 渲染失败'));
        img.src = url;
      });

      const scale = 2.5;
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(760 * scale);
      canvas.height = Math.round(440 * scale);
      const ctx = canvas.getContext('2d');
      if (ctx) {
        ctx.fillStyle = theme.previewSwatches[0];
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.scale(scale, scale);
        ctx.drawImage(img, 0, 0, 760, 440);
      }
      URL.revokeObjectURL(url);

      const pngUrl = canvas.toDataURL('image/png');
      const a = document.createElement('a');
      a.href = pngUrl;
      a.download = `${title.replace(/\s+/g, '_')}_${theme.id}.png`;
      a.click();
    } finally {
      setExporting(false);
    }
  };

  const exportSvg = () => {
    if (!svgRef.current) return;
    const svgText = new XMLSerializer().serializeToString(svgRef.current);
    const blob = new Blob([svgText], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${title.replace(/\s+/g, '_')}_${theme.id}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const activeSlice = hoveredIdx !== null ? slices[hoveredIdx] : null;

  return (
    <div className="card">
      <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10, marginBottom: 10 }}>
        <div>
          <h3 style={{ margin: 0, fontSize: 17, fontFamily: 'var(--font-display)' }}>{title}</h3>
          {subtitle && (
            <p className="t-grad-muted" style={{ margin: '3px 0 0', fontSize: 12 }}>
              {subtitle}
            </p>
          )}
        </div>
        <div className="toolbar-row">
          <select
            className="input-field"
            style={{ width: 132, padding: '5px 8px', fontSize: 12 }}
            value={mergeThreshold}
            onChange={(e) => setMergeThreshold(Number(e.target.value))}
          >
            <option value={0}>不合并小占比</option>
            <option value={1.5}>合并 &lt; 1.5%</option>
            <option value={3}>合并 &lt; 3%</option>
            <option value={5}>合并 &lt; 5%</option>
          </select>
          <button className="btn btn-primary" onClick={exportInstantPng} disabled={exporting || total === 0}>
            <span>{exporting ? '导出中...' : '一键导出 PNG 饼图'}</span>
          </button>
          <button className="btn" onClick={exportSvg} disabled={total === 0}>
            <span>导出 SVG</span>
          </button>
          {onExportBackendPng && (
            <button className="btn" onClick={onExportBackendPng} disabled={total === 0}>
              <span>300DPI 出版图</span>
            </button>
          )}
        </div>
      </div>

      {total === 0 ? (
        <div style={{ padding: '42px 0', textAlign: 'center' }}>
          <p className="t-grad-muted" style={{ margin: '0 auto' }}>
            当前筛选条件下暂无卡组记录，请先执行采集或加载演示数据。
          </p>
        </div>
      ) : (
        <svg
          ref={svgRef}
          viewBox="0 0 760 440"
          style={{ width: '100%', height: 'auto', display: 'block' }}
          xmlns="http://www.w3.org/2000/svg"
        >
          <SvgGradientDefs theme={theme} prefix="svg-ink-pie" />

          <text x="16" y="26" fontSize="15" fontWeight="700" fill="url(#svg-ink-pie-primary)">
            {title}
          </text>
          <text x="16" y="45" fontSize="11" fill="url(#svg-ink-pie-muted)">
            ShadowWins Studio · 主题「{theme.name}」 · 样本总计 {total}
          </text>

          <g>
            {slices.map((s, idx) => {
              const isHover = hoveredIdx === idx;
              const d = describeDonutArc(210, 240, isHover ? 148 : 140, 74, s.startAngle, s.endAngle);
              return (
                <path
                  key={s.name}
                  d={d}
                  fill={s.color}
                  stroke={theme.previewSwatches[0]}
                  strokeWidth={2.5}
                  style={{ cursor: 'pointer', transition: 'all 0.2s ease' }}
                  onMouseEnter={() => setHoveredIdx(idx)}
                  onMouseLeave={() => setHoveredIdx(null)}
                />
              );
            })}

            <text x="210" y="232" textAnchor="middle" fontSize="26" fontWeight="800" fill="url(#svg-ink-pie-primary)">
              {activeSlice ? `${activeSlice.percent}%` : total}
            </text>
            <text x="210" y="256" textAnchor="middle" fontSize="12" fontWeight="600" fill="url(#svg-ink-pie-secondary)">
              {activeSlice ? `${activeSlice.name} (${activeSlice.count})` : '总连胜样本'}
            </text>
          </g>

          <g transform="translate(395, 76)">
            {slices.slice(0, 12).map((s, idx) => {
              const y = idx * 28;
              const isHover = hoveredIdx === idx;
              return (
                <g
                  key={s.name}
                  transform={`translate(0, ${y})`}
                  style={{ cursor: 'pointer', opacity: hoveredIdx !== null && !isHover ? 0.55 : 1 }}
                  onMouseEnter={() => setHoveredIdx(idx)}
                  onMouseLeave={() => setHoveredIdx(null)}
                >
                  <rect x="0" y="3" width="14" height="14" rx="4" fill={s.color} />
                  <text x="22" y="14" fontSize="12.5" fontWeight={isHover ? '700' : '500'} fill="url(#svg-ink-pie-primary)">
                    {s.name}
                  </text>
                  <text x="245" y="14" textAnchor="end" fontSize="12" fontWeight="600" fill="url(#svg-ink-pie-secondary)">
                    {s.count} 组
                  </text>
                  <text x="325" y="14" textAnchor="end" fontSize="12.5" fontWeight="700" fill="url(#svg-ink-pie-accent)">
                    {s.percent.toFixed(1)}%
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      )}
    </div>
  );
};
