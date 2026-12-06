import React from 'react';
import type { ThemeSpec } from '../themes/registry';
import { SvgGradientDefs } from './SvgGradientDefs';

interface BarItem {
  name: string;
  count: number;
  percent: number;
}

interface LeaderBarChartProps {
  title: string;
  data: BarItem[];
  theme: ThemeSpec;
}

export const LeaderBarChart: React.FC<LeaderBarChartProps> = ({ title, data, theme }) => {
  const maxVal = Math.max(1, ...data.map((d) => d.count));

  return (
    <div className="card">
      <h3 style={{ margin: '0 0 12px', fontSize: 17, fontFamily: 'var(--font-display)' }}>{title}</h3>
      {data.length === 0 ? (
        <p className="t-grad-muted">暂无职业统计数据。</p>
      ) : (
        <svg viewBox="0 0 540 280" style={{ width: '100%', height: 'auto', display: 'block' }}>
          <SvgGradientDefs theme={theme} prefix="svg-ink-bar" />
          {data.map((d, idx) => {
            const y = 14 + idx * 36;
            const barW = Math.max(8, (d.count / maxVal) * 320);
            const color = theme.chartPalette[idx % theme.chartPalette.length];
            return (
              <g key={d.name} transform={`translate(0, ${y})`}>
                <text x="0" y="17" fontSize="13" fontWeight="600" fill="url(#svg-ink-bar-primary)">
                  {d.name}
                </text>
                <rect x="68" y="4" width="320" height="18" rx="9" fill={theme.previewSwatches[1]} opacity={0.12} />
                <rect x="68" y="4" width={barW} height="18" rx="9" fill={color} opacity={0.92} />
                <text x="402" y="17" fontSize="12.5" fontWeight="700" fill="url(#svg-ink-bar-accent)">
                  {d.count} ({d.percent.toFixed(1)}%)
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
};

interface TrendChartProps {
  title: string;
  data: Array<{ date: string; count: number }>;
  theme: ThemeSpec;
}

export const DailyTrendChart: React.FC<TrendChartProps> = ({ title, data, theme }) => {
  const maxVal = Math.max(1, ...data.map((d) => d.count));
  const w = 540;
  const h = 230;
  const padL = 36;
  const padR = 20;
  const padT = 22;
  const padB = 34;

  const points = data.map((d, idx) => {
    const x = padL + (data.length <= 1 ? 0 : (idx / (data.length - 1)) * (w - padL - padR));
    const y = h - padB - (d.count / maxVal) * (h - padT - padB);
    return { x, y, ...d };
  });

  const linePath = points.map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
  const areaPath =
    points.length > 0
      ? `${linePath} L ${points[points.length - 1].x.toFixed(1)} ${h - padB} L ${points[0].x.toFixed(1)} ${h - padB} Z`
      : '';

  return (
    <div className="card">
      <h3 style={{ margin: '0 0 10px', fontSize: 17, fontFamily: 'var(--font-display)' }}>{title}</h3>
      {data.length === 0 ? (
        <p className="t-grad-muted">暂无日期趋势数据。</p>
      ) : (
        <svg viewBox={`0 0 ${w} ${h}`} style={{ width: '100%', height: 'auto', display: 'block' }}>
          <SvgGradientDefs theme={theme} prefix="svg-ink-trend" />
          <defs>
            <linearGradient id="trendAreaFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={theme.chartPalette[0]} stopOpacity="0.35" />
              <stop offset="100%" stopColor={theme.chartPalette[0]} stopOpacity="0.02" />
            </linearGradient>
          </defs>
          {areaPath && <path d={areaPath} fill="url(#trendAreaFill)" />}
          {linePath && <path d={linePath} fill="none" stroke={theme.chartPalette[0]} strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />}
          {points.map((p, idx) => (
            <g key={p.date}>
              <circle cx={p.x} cy={p.y} r="4" fill={theme.chartPalette[1] ?? theme.chartPalette[0]} stroke={theme.previewSwatches[0]} strokeWidth="1.5" />
              {(idx === 0 || idx === points.length - 1 || idx % Math.max(1, Math.floor(points.length / 5)) === 0) && (
                <text x={p.x} y={h - 10} textAnchor="middle" fontSize="10.5" fill="url(#svg-ink-trend-muted)">
                  {p.date.slice(5)}
                </text>
              )}
              <text x={p.x} y={p.y - 9} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="url(#svg-ink-trend-primary)">
                {p.count}
              </text>
            </g>
          ))}
        </svg>
      )}
    </div>
  );
};
