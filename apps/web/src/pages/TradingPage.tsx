import type { PositionState, TradingDayDto } from '@eg-aa/contracts';
import { useQuery } from '@tanstack/react-query';
import { ApiError, api } from '../api';
import { Tile } from '../components/Controls';
import { formatDay, formatKwh, formatSignedKwh, formatTimestamp } from '../format';

const STATE_TEXT: Record<PositionState, string> = {
  PLANNED: 'planned',
  NOT_NEEDED: 'nothing to submit',
  SUBMITTED: 'submitted',
  CLOSED: 'market closed',
  SETTLED: '✓ settled',
  REJECTED: '✕ rejected',
  FAILED: '✕ failed',
};

const STATE_CLASS: Partial<Record<PositionState, string>> = {
  SETTLED: 'status-succeeded',
  SUBMITTED: 'status-succeeded',
  REJECTED: 'status-failed',
  FAILED: 'status-failed',
};

const eur = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR' });

function position(day: TradingDayDto): string {
  return day.decision === 'NONE'
    ? 'none'
    : `${day.decision === 'OFFER' ? 'Offer' : 'Demand'} ${formatKwh(day.quantityKwh)}`;
}

function note(day: TradingDayDto): string | undefined {
  return day.rejectionReason ?? day.lastError ?? day.forecast.fallbackReason ?? undefined;
}

function Summary({ days }: { days: TradingDayDto[] }) {
  const next = days[0];
  const settled = days.find((d) => d.state === 'SETTLED');
  return (
    <section className="cards">
      {next && (
        <Tile
          label={`Position for ${formatDay(next.deliveryDay)}`}
          value={position(next)}
          hint={`${STATE_TEXT[next.state]} · platform ${next.platform}${next.closesAt ? ` · closes ${formatTimestamp(next.closesAt)}` : ''}`}
        />
      )}
      {next && (
        <Tile
          label="Forecast net"
          value={formatSignedKwh(next.forecast.netKwh)}
          hint={
            next.forecast.source === 'AIT'
              ? `AIT, model ${next.forecast.modelVersion ?? '–'}`
              : 'fallback: own daily totals'
          }
          tone={next.forecast.source === 'AIT' ? undefined : 'bad'}
        />
      )}
      {settled && (
        <Tile
          label={`Result ${formatDay(settled.deliveryDay)}`}
          value={eur.format(settled.amountEur)}
          hint={`${formatKwh(settled.allocatedKwh ?? 0)} of ${formatKwh(settled.quantityKwh)} allocated (${settled.allocationReason ?? '–'})`}
          tone={settled.amountEur >= 0 ? 'ok' : 'bad'}
        />
      )}
    </section>
  );
}

function DaysTable({ days }: { days: TradingDayDto[] }) {
  return (
    <div className="table-scroll">
      <table className="numeric">
        <thead>
          <tr>
            <th>Delivery day</th>
            <th>Forecast net</th>
            <th className="text">Source</th>
            <th className="text">Position</th>
            <th className="text">Platform</th>
            <th className="text">Status</th>
            <th>Allocated</th>
            <th>Trades</th>
            <th>Amount</th>
            <th>Actual net</th>
            <th className="text">Note</th>
          </tr>
        </thead>
        <tbody>
          {days.map((day) => (
            <tr key={day.deliveryDay}>
              <td>{formatDay(day.deliveryDay)}</td>
              <td>{formatSignedKwh(day.forecast.netKwh)}</td>
              <td className="text">{day.forecast.source === 'AIT' ? 'AIT' : 'fallback'}</td>
              <td className="text">{position(day)}</td>
              <td className="text">{day.platform}</td>
              <td
                className={`text ${STATE_CLASS[day.state] ?? ''}`}
                title={day.platformStatus ?? undefined}
              >
                {STATE_TEXT[day.state]}
              </td>
              <td>{day.allocatedKwh === null ? '–' : formatKwh(day.allocatedKwh)}</td>
              <td
                title={day.trades
                  .map(
                    (t) =>
                      `${t.direction}${t.fromReserve ? ' (reserve)' : ''}: ${t.quantityKwh} kWh × ${t.priceEurPerKwh} EUR`,
                  )
                  .join('\n')}
              >
                {day.trades.length || '–'}
              </td>
              <td>{day.trades.length ? eur.format(day.amountEur) : '–'}</td>
              <td>{day.actualNetKwh === null ? '–' : formatSignedKwh(day.actualNetKwh)}</td>
              <td className="text hint">{note(day) ?? ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function TradingPage() {
  const days = useQuery({
    queryKey: ['trading', 30],
    queryFn: () => api.tradingDays(30),
    retry: false,
  });
  return (
    <>
      <h1>Forecast and trading</h1>
      <p className="lead">
        The forecast job asks AIT for the net energy of the next delivery day (or uses its own daily
        totals as marked fallback) and stores exactly one position; the trading job submits it to
        the configured platform, corrects it until market close and stores allocation and trades.
        Amounts are revenue minus cost for the community.
      </p>
      {days.isPending && <p className="hint">Loading…</p>}
      {days.isError && (
        <p
          className={days.error instanceof ApiError && days.error.status === 403 ? 'hint' : 'error'}
        >
          {days.error instanceof ApiError && days.error.status === 403
            ? 'Forecasts, positions and trades are only visible to admins.'
            : `Could not load: ${days.error.message}`}
        </p>
      )}
      {days.data?.length === 0 && (
        <p className="hint">
          No positions yet: run the forecast-position job (see apps/partner-sim/README.md).
        </p>
      )}
      {days.data && days.data.length > 0 && (
        <>
          <Summary days={days.data} />
          <DaysTable days={days.data} />
        </>
      )}
    </>
  );
}
