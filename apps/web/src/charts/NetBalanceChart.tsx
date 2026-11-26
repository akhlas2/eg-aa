import type { DailyBalanceDto } from '@eg-aa/contracts';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  formatDay,
  formatKwh,
  formatMonth,
  formatNumber,
  formatShortDay,
  formatSignedKwh,
} from '../format';
import {
  axisProps,
  CHART_MARGIN,
  COLORS,
  dayTicks,
  gridProps,
  legendProps,
  tooltipContent,
  yAxisProps,
} from './common';

const netTooltip = tooltipContent<DailyBalanceDto>(
  (d) => formatDay(d.day),
  (d) =>
    d.netKwh === null
      ? [{ key: 'state', label: 'not distributed by OctoMesh yet', value: 'no balance' }]
      : [
          {
            key: 'net',
            label:
              d.position === 'OFFER' ? 'offer' : d.position === 'DEMAND' ? 'demand' : 'balanced',
            value: formatSignedKwh(d.netKwh),
            color: d.netKwh >= 0 ? COLORS.offer : COLORS.demand,
          },
          { key: 'surplus', label: 'surplus (P.01T)', value: formatKwh(d.surplusKwh ?? 0) },
          {
            key: 'shortfall',
            label: 'shortfall (consumption − G.03)',
            value: formatKwh(d.shortfallKwh ?? 0),
          },
        ],
);

interface NetBalanceChartProps {
  days: readonly DailyBalanceDto[];
  height?: number;
}

/**
 * Net balance per day as bars around zero: offers (net > 0) up, demands (net < 0) down.
 * Days OctoMesh has not distributed yet have no bar.
 */
export function NetBalanceChart({ days, height = 280 }: NetBalanceChartProps) {
  const data = days.map((d) => ({
    ...d,
    offer: d.netKwh !== null && d.netKwh > 0 ? d.netKwh : 0,
    demand: d.netKwh !== null && d.netKwh < 0 ? d.netKwh : 0,
  }));
  const ticks = dayTicks(days.map((d) => d.day));

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart
        data={data}
        margin={CHART_MARGIN}
        stackOffset="sign"
        barCategoryGap={days.length > 120 ? 0 : 1}
      >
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
        <YAxis {...yAxisProps} tickFormatter={formatNumber} />
        <Tooltip cursor={{ fill: 'var(--hover)' }} content={netTooltip} isAnimationActive={false} />
        <Legend {...legendProps} />
        <ReferenceLine y={0} stroke="var(--axis)" />
        <Bar
          dataKey="offer"
          name="Offer (net > 0)"
          stackId="net"
          fill={COLORS.offer}
          radius={[4, 4, 0, 0]}
          maxBarSize={24}
          isAnimationActive={false}
        />
        <Bar
          dataKey="demand"
          name="Demand (net < 0)"
          stackId="net"
          fill={COLORS.demand}
          radius={[4, 4, 0, 0]}
          maxBarSize={24}
          isAnimationActive={false}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
