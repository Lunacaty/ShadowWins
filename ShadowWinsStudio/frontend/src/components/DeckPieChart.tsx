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
  unitLabel?: string;
  data: PieDatum[];
  theme: ThemeSpec;
  onExportBackendPng?: () => Promise<void>;
}

interface CalloutSlice extends PieDatum {
  startAngle: number;
  endAngle: number;
  midAngle: number;
  color: string;
  side: 'left' | 'right';
  p0: { x: number; y: number };
  pKnee: { x: number; y: number };
  labelY: number;
}

const SVG_W = 900;
const SVG_H = 520;
const CX = 450;
const CY = 278;
const R_OUTER = 148;
const R_INNER = 68;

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

function relaxSideLabels(items: CalloutSlice[], minGap = 28, yMin = 84, yMax = SVG_H - 28) {
  items.sort((a, b) => a.labelY - b.labelY);
  for (let i = 1; i < items.length; i++) {
    if (items[i].labelY - items[i - 1].labelY < minGap) {
      items[i].labelY = items[i - 1].labelY + minGap;
    }
  }
  if (items.length > 0 && items[items.length - 1].labelY > yMax) {
    const shift = items[items.length - 1].labelY - yMax;
    for (const it of items) it.labelY -= shift;
    for (let i = items.length - 2; i >= 0; i--) {
      if (items[i + 1].labelY - items[i].labelY < minGap) {
        items[i].labelY = items[i + 1].labelY - minGap;
      }
    }
  }
  for (const it of items) {
    it.labelY = Math.max(yMin, Math.min(yMax, it.labelY));
  }
}

export const DeckPieChart: React.FC<DeckPieChartProps> = ({
  title,
  subtitle,
  unitLabel = '总样本',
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
    if (sum === 0) return { slices: [] as CalloutSlice[], total: 0 };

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
    const built: CalloutSlice[] = kept.map((item, idx) => {
      const angle = (item.count / sum) * 360;
      const startAngle = cursor;
      const endAngle = cursor + angle;
      const midAngle = startAngle + angle / 2;
      cursor = endAngle;
      const p0 = polarToCartesian(CX, CY, R_OUTER + 4, midAngle);
      const pKnee = polarToCartesian(CX, CY, R_OUTER + 28, midAngle);
      const side: 'left' | 'right' = pKnee.x >= CX ? 'right' : 'left';
      return {
        ...item,
        startAngle,
        endAngle,
        midAngle,
        color: theme.chartPalette[idx % theme.chartPalette.length],
        side,
        p0,
        pKnee,
        labelY: pKnee.y,
      };
    });

    const leftSide = built.filter((s) => s.side === 'left');
    const rightSide = built.filter((s) => s.side === 'right');
    relaxSideLabels(leftSide);
    relaxSideLabels(rightSide);

    return { slices: built, total: sum };
  }, [data, mergeThreshold, theme.chartPalette]);

  const exportInstantPng = async () => {
    if (!svgRef.current) return;
    setExporting(true);
    try {
      const svgText = new XMLSerializer().serializeToString(svgRef.current);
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
      canvas.width = Math.round(SVG_W * scale);
      canvas.height = Math.round(SVG_H * scale);
      const ctx = canvas.getContext('2d');
      if (ctx) {
        ctx.fillStyle = theme.previewSwatches[0];
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.scale(scale, scale);
        ctx.drawImage(img, 0, 0, SVG_W, SVG_H);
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
  const gradPrefix = `svg-ink-pie-${title.length}`;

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
        <div style={{ padding: '44px 0', textAlign: 'center' }}>
          <p className="t-grad-muted" style={{ margin: '0 auto' }}>
            暂无数据，请先同步数据或执行采集。
          </p>
        </div>
      ) : (
        <svg
          ref={svgRef}
          viewBox={`0 0 ${SVG_W} ${SVG_H}`}
          style={{ width: '100%', height: 'auto', display: 'block' }}
          xmlns="http://www.w3.org/2000/svg"
        >
          <SvgGradientDefs theme={theme} prefix={gradPrefix} />

          {/* 顶部居中标题 */}
          <text x={CX} y="28" textAnchor="middle" fontSize="16" fontWeight="700" fill={`url(#${gradPrefix}-primary)`}>
            {title}
          </text>
          <text x={CX} y="47" textAnchor="middle" fontSize="11" fill={`url(#${gradPrefix}-muted)`}>
            ShadowWins Studio · 主题「{theme.name}」 · {unitLabel} {Number.isInteger(total) ? total : total.toFixed(1)}
          </text>

          {/* 饼图主体 */}
          <g>
            {slices.map((s, idx) => {
              const isHover = hoveredIdx === idx;
              const d = describeDonutArc(CX, CY, isHover ? R_OUTER + 9 : R_OUTER, R_INNER, s.startAngle, s.endAngle);
              return (
                <path
                  key={s.name}
                  d={d}
                  fill={s.color}
                  stroke={theme.previewSwatches[0]}
                  strokeWidth={2.5}
                  style={{
                    cursor: 'pointer',
                    transition: 'all 0.2s ease',
                    opacity: hoveredIdx !== null && !isHover ? 0.55 : 1,
                  }}
                  onMouseEnter={() => setHoveredIdx(idx)}
                  onMouseLeave={() => setHoveredIdx(null)}
                />
              );
            })}

            {/* 圆心汇总 */}
            <text x={CX} y={CY - 4} textAnchor="middle" fontSize="26" fontWeight="800" fill={`url(#${gradPrefix}-primary)`}>
              {activeSlice ? `${activeSlice.percent.toFixed(1)}%` : Number.isInteger(total) ? total : total.toFixed(0)}
            </text>
            <text x={CX} y={CY + 18} textAnchor="middle" fontSize="12" fontWeight="600" fill={`url(#${gradPrefix}-secondary)`}>
              {activeSlice ? `${activeSlice.name} (${activeSlice.count})` : unitLabel}
            </text>
          </g>

          {/* 饼周每一块连出折线引线直接指向卡组名与占比 */}
          <g>
            {slices.map((s, idx) => {
              const isRight = s.side === 'right';
              const isHover = hoveredIdx === idx;
              const elbowX = isRight ? Math.max(s.pKnee.x, CX + R_OUTER + 24) : Math.min(s.pKnee.x, CX - R_OUTER - 24);
              const endX = isRight ? CX + R_OUTER + 68 : CX - R_OUTER - 68;
              const textX = isRight ? endX + 10 : endX - 10;
              const anchor = isRight ? 'start' : 'end';
              const dim = hoveredIdx !== null && !isHover;

              return (
                <g
                  key={`callout-${s.name}`}
                  style={{ cursor: 'pointer', opacity: dim ? 0.42 : 1, transition: 'opacity 0.2s ease' }}
                  onMouseEnter={() => setHoveredIdx(idx)}
                  onMouseLeave={() => setHoveredIdx(null)}
                >
                  <polyline
                    points={`${s.p0.x.toFixed(1)},${s.p0.y.toFixed(1)} ${elbowX.toFixed(1)},${s.labelY.toFixed(1)} ${endX.toFixed(1)},${s.labelY.toFixed(1)}`}
                    fill="none"
                    stroke={s.color}
                    strokeWidth={isHover ? 2.6 : 1.7}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <circle cx={s.p0.x} cy={s.p0.y} r={isHover ? 4 : 3} fill={s.color} />
                  <circle cx={endX} cy={s.labelY} r={isHover ? 4.5 : 3.5} fill={s.color} />

                  <text
                    x={textX}
                    y={s.labelY - 2}
                    textAnchor={anchor}
                    fontSize={isHover ? '13.5' : '12.5'}
                    fontWeight="700"
                    fill={`url(#${gradPrefix}-primary)`}
                  >
                    {s.name}
                  </text>
                  <text
                    x={textX}
                    y={s.labelY + 13}
                    textAnchor={anchor}
                    fontSize="11"
                    fontWeight="600"
                    fill={`url(#${gradPrefix}-accent)`}
                  >
                    {Number.isInteger(s.count) ? s.count : s.count.toFixed(1)} · {s.percent.toFixed(1)}%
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
