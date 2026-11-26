import type { DailyBalanceDto } from '@eg-aa/contracts';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { formatDay, formatMonth, formatPct, formatShortDay } from '../format';
import { axisProps, CHART_MARGIN, dayTicks, gridProps, tooltipContent, yAxisProps } from './common';

const missingTooltip = tooltipContent<DailyBalanceDto & { missingPct: number }>(
  (d) => formatDay(d.day),
  (d) => [
    {
      key: 'm',
      label: 'of the values missing',
      value: formatPct(d.missingPct),
      color: 'var(--serious)',
    },
    {
      key: 'dist',
      label: 'distribution (G.03, G.01T, P.01T)',
      value: d.distributed ? 'present' : 'missing',
    },
  ],
);

/** Share of missing quarter-hour values per day; a single series, so no legend. */
export function MissingValuesChart({ days }: { days: readonly DailyBalanceDto[] }) {
  const data = days.map((d) => ({
    ...d,
    missingPct: Math.round((100 - d.completenessPct) * 10) / 10,
  }));
  const ticks = dayTicks(days.map((d) => d.day));
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={CHART_MARGIN} barCategoryGap={days.length > 120 ? 0 : 1}>
        <CartesianGrid {...gridProps} />
        <XAxis
          dataKey="day"
          {...axisProps}
          ticks={ticks}
          tickFormatter={(day: string) =>
            ticks ? formatMonth(day.slice(0, 7)) : formatShortDay(day)
          }
          minTickGap={24}
        />
        <YAxis
          {...yAxisProps}
          domain={[0, 100]}
          ticks={[0, 25, 50, 75, 100]}
          tickFormatter={(v: number) => `${v} %`}
        />
        <Tooltip
          cursor={{ fill: 'var(--hover)' }}
          content={missingTooltip}
          isAnimationActive={false}
        />
        <Bar
          dataKey="missingPct"
          name="Missing values"
          fill="var(--serious)"
          radius={[4, 4, 0, 0]}
          maxBarSize={24}
          minPointSize={0}
          isAnimationActive={false}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
