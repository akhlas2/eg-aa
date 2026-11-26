import type { MonthlyFiguresDto, ProfilePointDto } from '@eg-aa/contracts';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { formatKwhFine, formatMonth, formatMwh, formatNumber, formatPct } from '../format';
import {
  axisProps,
  CHART_MARGIN,
  COLORS,
  gridProps,
  legendProps,
  tooltipContent,
  yAxisProps,
} from './common';

/** Yearly ranges of the preset GEWERBEPARK (course repository). */
export const PRESET_RANGES = {
  coverage: [55, 75],
  surplusRatio: [12, 35],
} as const;

const monthTitle = (m: MonthlyFiguresDto) => {
  const daysInMonth = new Date(
    Date.UTC(+m.month.slice(0, 4), +m.month.slice(5, 7), 0),
  ).getUTCDate();
  return m.days < daysInMonth
    ? `${formatMonth(m.month)} (${m.days} of ${daysInMonth} days)`
    : formatMonth(m.month);
};

const energyTooltip = tooltipContent<MonthlyFiguresDto>(monthTitle, (m) => [
  { key: 'c', label: 'consumption', value: formatMwh(m.consumptionKwh), color: COLORS.consumption },
  { key: 'p', label: 'production', value: formatMwh(m.productionKwh), color: COLORS.production },
  {
    key: 'g',
    label: 'covered by the community',
    value: formatMwh(m.coveredKwh),
    color: COLORS.covered,
  },
]);

/** Consumption, production and covered consumption per month, grouped bars. */
export function MonthlyEnergyChart({ months }: { months: readonly MonthlyFiguresDto[] }) {
  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={months as MonthlyFiguresDto[]} margin={CHART_MARGIN} barGap={2}>
        <CartesianGrid {...gridProps} />
        <XAxis dataKey="month" {...axisProps} tickFormatter={formatMonth} minTickGap={16} />
        <YAxis {...yAxisProps} tickFormatter={(kwh: number) => formatNumber(kwh / 1000)} />
        <Tooltip
          cursor={{ fill: 'var(--hover)' }}
          content={energyTooltip}
          isAnimationActive={false}
        />
        <Legend {...legendProps} />
        <Bar
          dataKey="consumptionKwh"
          name="Consumption (G.01)"
          fill={COLORS.consumption}
          radius={[4, 4, 0, 0]}
          maxBarSize={16}
          isAnimationActive={false}
        />
        <Bar
          dataKey="productionKwh"
          name="Production (G.01)"
          fill={COLORS.production}
          radius={[4, 4, 0, 0]}
          maxBarSize={16}
          isAnimationActive={false}
        />
        <Bar
          dataKey="coveredKwh"
          name="Covered by the community (G.03)"
          fill={COLORS.covered}
          radius={[4, 4, 0, 0]}
          maxBarSize={16}
          isAnimationActive={false}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}

const keyFigureTooltip = tooltipContent<MonthlyFiguresDto>(monthTitle, (m) => [
  { key: 'd', label: 'coverage D', value: formatPct(m.coveragePct), color: COLORS.covered },
  {
    key: 'u',
    label: 'surplus ratio U',
    value: formatPct(m.surplusRatioPct),
    color: COLORS.production,
  },
]);

const dot = (color: string) => ({ r: 4, fill: color, stroke: 'var(--surface)', strokeWidth: 2 });

/** Coverage D and surplus ratio U per month against the preset's yearly ranges. */
export function KeyFiguresChart({ months }: { months: readonly MonthlyFiguresDto[] }) {
  const band = (fill: string) => ({
    fill,
    fillOpacity: 0.1,
    strokeOpacity: 0,
    ifOverflow: 'hidden' as const,
  });
  const bandLabel = (value: string) => ({
    value,
    position: 'insideTopRight' as const,
    fill: 'var(--muted)',
    fontSize: 11,
  });
  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={months as MonthlyFiguresDto[]} margin={CHART_MARGIN}>
        <CartesianGrid {...gridProps} />
        <ReferenceArea
          y1={PRESET_RANGES.coverage[0]}
          y2={PRESET_RANGES.coverage[1]}
          {...band(COLORS.covered)}
          label={bandLabel('preset range D')}
        />
        <ReferenceArea
          y1={PRESET_RANGES.surplusRatio[0]}
          y2={PRESET_RANGES.surplusRatio[1]}
          {...band(COLORS.production)}
          label={bandLabel('preset range U')}
        />
        <XAxis dataKey="month" {...axisProps} tickFormatter={formatMonth} minTickGap={16} />
        <YAxis
          {...yAxisProps}
          domain={[0, 100]}
          ticks={[0, 20, 40, 60, 80, 100]}
          tickFormatter={(v: number) => `${v} %`}
        />
        <Tooltip
          cursor={{ stroke: 'var(--axis)' }}
          content={keyFigureTooltip}
          isAnimationActive={false}
        />
        <Legend {...legendProps} />
        <Line
          dataKey="coveragePct"
          name="Coverage D = Σ G.03 / Σ consumption"
          stroke={COLORS.covered}
          strokeWidth={2}
          dot={dot(COLORS.covered)}
          activeDot={dot(COLORS.covered)}
          legendType="plainline"
          isAnimationActive={false}
        />
        <Line
          dataKey="surplusRatioPct"
          name="Surplus ratio U = Σ P.01T / Σ G.01T"
          stroke={COLORS.production}
          strokeWidth={2}
          dot={dot(COLORS.production)}
          activeDot={dot(COLORS.production)}
          legendType="plainline"
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

const profileTooltip = tooltipContent<ProfilePointDto>(
  (p) => `${p.time} (Vienna)`,
  (p) => [
    {
      key: 'c',
      label: 'consumption',
      value: formatKwhFine(p.consumptionKwh),
      color: COLORS.consumption,
    },
    {
      key: 'p',
      label: 'production',
      value: formatKwhFine(p.productionKwh),
      color: COLORS.production,
    },
    {
      key: 'g',
      label: 'covered by the community',
      value: formatKwhFine(p.coveredKwh),
      color: COLORS.covered,
    },
    { key: 's', label: 'surplus (P.01T)', value: formatKwhFine(p.surplusKwh) },
  ],
);

/** Community consumption, production and covered consumption per quarter-hour of one day. */
export function DayProfileChart({ points }: { points: readonly ProfilePointDto[] }) {
  const active = (color: string) => ({
    r: 4,
    fill: color,
    stroke: 'var(--surface)',
    strokeWidth: 2,
  });
  return (
    <ResponsiveContainer width="100%" height={300}>
      <ComposedChart data={points as ProfilePointDto[]} margin={CHART_MARGIN}>
        <CartesianGrid {...gridProps} />
        <XAxis dataKey="time" {...axisProps} interval={11} />
        <YAxis {...yAxisProps} tickFormatter={formatNumber} />
        <Tooltip
          cursor={{ stroke: 'var(--axis)' }}
          content={profileTooltip}
          isAnimationActive={false}
        />
        <Legend {...legendProps} />
        <Area
          dataKey="coveredKwh"
          name="Covered by the community"
          stroke={COLORS.covered}
          strokeWidth={2}
          fill={COLORS.covered}
          fillOpacity={0.12}
          legendType="rect"
          activeDot={active(COLORS.covered)}
          isAnimationActive={false}
        />
        <Line
          dataKey="consumptionKwh"
          name="Consumption"
          stroke={COLORS.consumption}
          strokeWidth={2}
          dot={false}
          activeDot={active(COLORS.consumption)}
          legendType="plainline"
          isAnimationActive={false}
        />
        <Line
          dataKey="productionKwh"
          name="Production"
          stroke={COLORS.production}
          strokeWidth={2}
          dot={false}
          activeDot={active(COLORS.production)}
          legendType="plainline"
          isAnimationActive={false}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
