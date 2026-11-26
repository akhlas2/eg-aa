import type { ReactNode } from 'react';

/**
 * Series colours. They follow the meaning, not the position: consumption and demand are blue,
 * production and offer orange, covered by the community aqua. The values are CSS variables
 * (styles.css) with separate light and dark steps, checked for colour-vision deficiencies.
 */
export const COLORS = {
  consumption: 'var(--series-consumption)',
  production: 'var(--series-production)',
  covered: 'var(--series-covered)',
  demand: 'var(--series-consumption)',
  offer: 'var(--series-production)',
} as const;

export const CHART_MARGIN = { top: 8, right: 8, bottom: 0, left: 0 };

/** Recessive axes: muted ticks, no tick marks. */
export const axisProps = {
  tick: { fill: 'var(--muted)', fontSize: 12 },
  tickLine: false,
  axisLine: { stroke: 'var(--axis)' },
} as const;

export const yAxisProps = { ...axisProps, axisLine: false, width: 56 } as const;

export const gridProps = { stroke: 'var(--grid)', vertical: false } as const;

/** Legend text stays in ink; only the key next to it carries the series colour. */
export const legendProps = {
  verticalAlign: 'top',
  align: 'left',
  height: 32,
  iconSize: 10,
  // keep the order of the series instead of sorting by name
  itemSorter: null,
  formatter: (value: string) => <span className="legend-text">{value}</span>,
} as const;

export interface TooltipRow {
  key: string;
  label: string;
  value: string;
  color?: string;
}

/**
 * Tooltip content for Recharts: a title and one row per value, the value first.
 * Every value shown here is also in a table on the same page.
 */
export function tooltipContent<T>(title: (row: T) => ReactNode, rows: (row: T) => TooltipRow[]) {
  return function ChartTooltip({
    active,
    payload,
  }: {
    active?: boolean;
    payload?: ReadonlyArray<{ payload?: unknown }>;
  }) {
    const row = payload?.[0]?.payload as T | undefined;
    if (!active || row === undefined) return null;
    return (
      <div className="chart-tooltip">
        <div className="chart-tooltip-title">{title(row)}</div>
        {rows(row).map((r) => (
          <div className="chart-tooltip-row" key={r.key}>
            <span
              className="line-key"
              style={{ background: r.color ?? 'transparent' }}
              aria-hidden="true"
            />
            <strong>{r.value}</strong>
            <span>{r.label}</span>
          </div>
        ))}
      </div>
    );
  };
}

/** Explicit x ticks for a daily axis: every day for short ranges, month starts for long ones. */
export function dayTicks(days: readonly string[]): string[] | undefined {
  if (days.length <= 120) return undefined;
  const monthStarts = days.filter((d) => d.endsWith('-01'));
  const step = Math.ceil(monthStarts.length / 12);
  return monthStarts.filter((_, i) => i % step === 0);
}

interface ChartCardProps {
  title: string;
  subtitle?: ReactNode;
  /** true while newer data loads: keep the old chart, dimmed */
  fading?: boolean;
  children: ReactNode;
}

export function ChartCard({ title, subtitle, fading, children }: ChartCardProps) {
  return (
    <section className={`chart-card${fading ? ' fading' : ''}`}>
      <h2>{title}</h2>
      {subtitle && <p className="hint">{subtitle}</p>}
      {children}
    </section>
  );
}
