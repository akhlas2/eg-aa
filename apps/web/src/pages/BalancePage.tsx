import type { DailyBalanceDto } from '@eg-aa/contracts';
import { presetRange, useDaily, useDataRange, useRangeKey } from '../analytics';
import { ChartCard, COLORS } from '../charts/common';
import { NetBalanceChart } from '../charts/NetBalanceChart';
import { DataState, FilterRow, Key, Tile } from '../components/Controls';
import {
  formatDay,
  formatMwh,
  formatNumber,
  formatPct,
  formatSignedMwh,
  formatSignedNumber,
} from '../format';
import { summarize } from '../summary';

function PositionCell({ day }: { day: DailyBalanceDto }) {
  if (!day.distributed) return <span className="hint">not distributed yet</span>;
  if (day.position === 'NONE') return <>balanced</>;
  const offer = day.position === 'OFFER';
  return (
    <>
      <Key color={offer ? COLORS.offer : COLORS.demand} />
      {offer ? 'offer' : 'demand'}
    </>
  );
}

const kwhCell = (kwh: number | null) => (kwh === null ? '–' : formatNumber(kwh));

export function BalancePage() {
  const [rangeKey, setRangeKey] = useRangeKey('90d');
  const dataRange = useDataRange();
  const range = dataRange.data ? presetRange(rangeKey, dataRange.data) : null;
  const daily = useDaily(range);
  const days = daily.data ?? [];
  const s = summarize(days);

  return (
    <>
      <h1>Daily balance</h1>
      <p className="lead">
        Surplus = Σ P.01T, shortfall = Σ (consumption − G.03), net = surplus − shortfall. A positive
        net means the community could offer energy on that day, a negative net that it has to buy.
      </p>
      <FilterRow value={rangeKey} onChange={setRangeKey} data={dataRange.data} />
      <DataState
        loading={dataRange.isPending || (range !== null && daily.isPending)}
        error={dataRange.error ?? daily.error}
        empty={dataRange.isSuccess && range === null}
      />
      {days.length > 0 && (
        <>
          <section className="cards">
            <Tile
              label="Net balance"
              value={formatSignedMwh(s.netKwh)}
              hint={`sum over ${s.distributedDays} distributed days`}
            />
            <Tile
              label="Offer and demand days"
              value={`${s.offerDays} / ${s.demandDays}`}
              hint={`of ${s.days} days`}
            />
            <Tile
              label="Coverage D"
              value={formatPct(s.coveragePct)}
              hint="covered / consumption"
            />
            <Tile
              label="Surplus ratio U"
              value={formatPct(s.surplusRatioPct)}
              hint="surplus / fed in"
            />
          </section>

          <ChartCard
            title="Net balance per day"
            subtitle={`kWh per day, ${formatDay(days[0]!.day)} to ${formatDay(days.at(-1)!.day)}`}
            fading={daily.isPlaceholderData}
          >
            <NetBalanceChart days={days} />
          </ChartCard>

          <section className="chart-card">
            <h2>Days</h2>
            <p className="hint">
              Newest first; kWh. Consumption {formatMwh(s.consumptionKwh)}, production{' '}
              {formatMwh(s.productionKwh)}, covered {formatMwh(s.coveredKwh)} in this range.
            </p>
            <div className="table-scroll">
              <table className="numeric">
                <thead>
                  <tr>
                    <th>Day</th>
                    <th>Consumption</th>
                    <th>Covered (G.03)</th>
                    <th>Shortfall</th>
                    <th>Surplus (P.01T)</th>
                    <th>Net</th>
                    <th className="text">Position</th>
                    <th>Complete</th>
                  </tr>
                </thead>
                <tbody>
                  {[...days].reverse().map((d) => (
                    <tr key={d.day}>
                      <td>{formatDay(d.day)}</td>
                      <td>{kwhCell(d.consumptionKwh)}</td>
                      <td>{kwhCell(d.coveredKwh)}</td>
                      <td>{kwhCell(d.shortfallKwh)}</td>
                      <td>{kwhCell(d.surplusKwh)}</td>
                      <td>{d.netKwh === null ? '–' : formatSignedNumber(d.netKwh)}</td>
                      <td className="text">
                        <PositionCell day={d} />
                      </td>
                      <td>{formatPct(d.completenessPct)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </>
  );
}
