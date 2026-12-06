import React from 'react';
import type { ThemeSpec } from '../themes/registry';

interface SvgGradientDefsProps {
  theme: ThemeSpec;
  prefix?: string;
}

/**
 * 为 SVG 图表内所有 <text> 提供与当前主题严格同步的线性微渐变定义，
 * 贯彻「凡有字的，皆须段级微渐变」视觉原则。
 */
export const SvgGradientDefs: React.FC<SvgGradientDefsProps> = ({ theme, prefix = 'svg-ink' }) => {
  const { primary, secondary, accent, muted } = theme.textGradients;
  return (
    <defs>
      <linearGradient id={`${prefix}-primary`} x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor={primary.start} />
        <stop offset="100%" stopColor={primary.end} />
      </linearGradient>
      <linearGradient id={`${prefix}-secondary`} x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor={secondary.start} />
        <stop offset="100%" stopColor={secondary.end} />
      </linearGradient>
      <linearGradient id={`${prefix}-accent`} x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor={accent.start} />
        <stop offset="100%" stopColor={accent.end} />
      </linearGradient>
      <linearGradient id={`${prefix}-muted`} x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor={muted.start} />
        <stop offset="100%" stopColor={muted.end} />
      </linearGradient>
    </defs>
  );
};
