import { useState } from 'react';
import { presetRange, useDataRange, useMonthly, useProfile, useRangeKey } from '../analytics';
import { ChartCard } from '../charts/common';
import {
  DayProfileChart,
  KeyFiguresChart,
  MonthlyEnergyChart,
  PRESET_RANGES,
} from '../charts/EnergyCharts';
import { DataState, FilterRow } from '../components/Controls';
import { formatDay, formatDecimal, formatMonth, formatMwh, formatPct } from '../format';

export function ProfilesPage() {
  const [rangeKey, setRangeKey] = useRangeKey('1y');
  const dataRange = useDataRange();
  const range = dataRange.data ? presetRange(rangeKey, dataRange.data) : null;
  const monthly = useMonthly(range);
  const months = monthly.data ?? [];

  const [pickedDay, setPickedDay] = useState<string | null>(null);
  const day = pickedDay ?? dataRange.data?.to ?? null;
  const profile = useProfile(day);
  const points = profile.data ?? [];

  return (
    <>
      <h1>Energy profiles</h1>
      <FilterRow value={rangeKey} onChange={setRangeKey} data={dataRange.data} />
      <DataState
        loading={dataRange.isPending || (range !== null && monthly.isPending)}
        error={dataRange.error ?? monthly.error}
        empty={dataRange.isSuccess && range === null}
      />
      {months.length > 0 && (
        <>
          <ChartCard
            title="Energy per month"
            subtitle="MWh per month. Only energy produced in the same quarter-hour can be shared, so the covered part stays below both."
            fading={monthly.isPlaceholderData}
          >
            <MonthlyEnergyChart months={months} />
          </ChartCard>

          <ChartCard
            title="Key figures per month"
            subtitle={`Shaded: the preset's yearly ranges, D ${PRESET_RANGES.coverage.join('–')} % and U ${PRESET_RANGES.surplusRatio.join('–')} %.`}
            fading={monthly.isPlaceholderData}
          >
            <KeyFiguresChart months={months} />
          </ChartCard>

          <details className="table-details">
            <summary>Monthly figures as a table</summary>
            <table className="numeric">
              <thead>
                <tr>
                  <th>Month</th>
                  <th>Days</th>
                  <th>Consumption</th>
                  <th>Production</th>
                  <th>Covered</th>
                  <th>D</th>
                  <th>U</th>
                  <th>Offer / demand days</th>
                </tr>
              </thead>
              <tbody>
                {months.map((m) => (
                  <tr key={m.month}>
                    <td>{formatMonth(m.month)}</td>
                    <td>{m.days}</td>
                    <td>{formatMwh(m.consumptionKwh)}</td>
                    <td>{formatMwh(m.productionKwh)}</td>
                    <td>{formatMwh(m.coveredKwh)}</td>
                    <td>{formatPct(m.coveragePct)}</td>
                    <td>{formatPct(m.surplusRatioPct)}</td>
                    <td>
                      {m.offerDays} / {m.demandDays}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}

      {day && (
        <section className="chart-card">
          <div className="card-header">
            <h2>One day, per quarter-hour</h2>
            <label className="day-input">
              Day{' '}
              <input
                type="date"
                value={day}
                min={dataRange.data?.from ?? undefined}
                max={dataRange.data?.to ?? undefined}
                onChange={(e) => setPickedDay(e.target.value || null)}
              />
            </label>
          </div>
          <p className="hint">
            {formatDay(day)}, kWh per 15 minutes, community total. Production above the covered area
            is surplus (P.01T) the community could sell.
          </p>
          {profile.isError && (
            <p className="error">Could not load the day: {profile.error.message}</p>
          )}
          {profile.isSuccess && points.length === 0 && (
            <p className="hint">No values for this day.</p>
          )}
          {points.length > 0 && (
            <div className={profile.isPlaceholderData ? 'fading' : undefined}>
              <DayProfileChart points={points} />
              <details className="table-details">
                <summary>Quarter-hours as a table</summary>
                <table className="numeric">
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Consumption</th>
                      <th>Production</th>
                      <th>Covered</th>
                      <th>Surplus</th>
                    </tr>
                  </thead>
                  <tbody>
                    {points.map((p) => (
                      <tr key={p.start}>
                        <td>{p.time}</td>
                        <td>{formatDecimal(p.consumptionKwh)}</td>
                        <td>{formatDecimal(p.productionKwh)}</td>
                        <td>{formatDecimal(p.coveredKwh)}</td>
                        <td>{formatDecimal(p.surplusKwh)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </details>
            </div>
          )}
        </section>
      )}
    </>
  );
}
