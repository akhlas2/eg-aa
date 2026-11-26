import type { ImportRunDto } from '@eg-aa/contracts';
import { useQuery } from '@tanstack/react-query';
import { presetRange, useDaily, useDataRange, useRangeKey } from '../analytics';
import { ApiError, api } from '../api';
import { ChartCard } from '../charts/common';
import { MissingValuesChart } from '../charts/QualityChart';
import { DataState, FilterRow, Tile } from '../components/Controls';
import { formatDay, formatNumber, formatPct, formatTimestamp } from '../format';

const STATUS_TEXT: Record<ImportRunDto['status'], string> = {
  SUCCEEDED: '✓ succeeded',
  FAILED: '✕ failed',
  RUNNING: '… running',
};

function duration(run: ImportRunDto): string {
  if (!run.finishedAt) return '–';
  const ms = new Date(run.finishedAt).getTime() - new Date(run.startedAt).getTime();
  return `${(ms / 1000).toFixed(1)} s`;
}

function ImportRuns() {
  const runs = useQuery({
    queryKey: ['imports', 20],
    queryFn: () => api.imports(20),
    retry: false,
  });
  if (runs.isPending) return <p className="hint">Loading…</p>;
  if (runs.isError) {
    const forbidden = runs.error instanceof ApiError && runs.error.status === 403;
    return (
      <p className={forbidden ? 'hint' : 'error'}>
        {forbidden
          ? 'Import runs are only visible to admins.'
          : `Could not load: ${runs.error.message}`}
      </p>
    );
  }
  if (runs.data.length === 0) return <p className="hint">No import runs yet.</p>;
  return (
    <div className="table-scroll">
      <table className="numeric">
        <thead>
          <tr>
            <th>Delivery day</th>
            <th className="text">Job</th>
            <th className="text">Status</th>
            <th className="text">Started</th>
            <th>Duration</th>
            <th>Rows</th>
            <th>New</th>
            <th>Corrections</th>
            <th>Missing</th>
          </tr>
        </thead>
        <tbody>
          {runs.data.map((run) => (
            <tr key={run.id}>
              <td>{formatDay(run.deliveryDay)}</td>
              <td className="text">{run.job}</td>
              <td
                className={`text status-${run.status.toLowerCase()}`}
                title={run.error ?? undefined}
              >
                {STATUS_TEXT[run.status]}
              </td>
              <td className="text">{formatTimestamp(run.startedAt)}</td>
              <td>{duration(run)}</td>
              <td>{run.stats ? formatNumber(run.stats.rowsReceived) : '–'}</td>
              <td>{run.stats ? formatNumber(run.stats.inserted) : '–'}</td>
              <td>{run.stats ? formatNumber(run.stats.corrections) : '–'}</td>
              <td>{run.stats ? formatNumber(run.stats.missingIntervals) : '–'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function DataQualityPage() {
  const [rangeKey, setRangeKey] = useRangeKey('all');
  const dataRange = useDataRange();
  const range = dataRange.data ? presetRange(rangeKey, dataRange.data) : null;
  const daily = useDaily(range);
  const days = daily.data ?? [];
  const incomplete = days.filter((d) => d.completenessPct < 100 || !d.distributed);
  const withGaps = days.filter((d) => d.completenessPct < 100).length;
  const undistributed = days.filter((d) => !d.distributed).length;

  return (
    <>
      <h1>Data quality</h1>
      <p className="lead">
        Every day should have all quarter-hours of all 36 registers (92 or 100 on the days of the
        time change) and the distribution values OctoMesh writes the evening after.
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
            <Tile label="Days with data" value={formatNumber(days.length)} />
            <Tile
              label="Complete days"
              value={formatNumber(days.length - withGaps)}
              hint={formatPct(Math.round(((days.length - withGaps) / days.length) * 1000) / 10)}
            />
            <Tile
              label="Days with gaps"
              value={formatNumber(withGaps)}
              tone={withGaps > 0 ? 'bad' : 'ok'}
            />
            <Tile
              label="Not distributed yet"
              value={formatNumber(undistributed)}
              hint="no G.03, G.01T, P.01T"
            />
          </section>

          <ChartCard
            title="Missing values per day"
            subtitle="Share of the expected quarter-hour values that are missing."
            fading={daily.isPlaceholderData}
          >
            {withGaps === 0 ? (
              <p className="hint">No gaps in this range.</p>
            ) : (
              <MissingValuesChart days={days} />
            )}
          </ChartCard>

          {incomplete.length > 0 && (
            <section className="chart-card">
              <h2>Incomplete days</h2>
              <table className="numeric">
                <thead>
                  <tr>
                    <th>Day</th>
                    <th>Values present</th>
                    <th className="text">Distribution</th>
                  </tr>
                </thead>
                <tbody>
                  {incomplete.map((d) => (
                    <tr key={d.day}>
                      <td>{formatDay(d.day)}</td>
                      <td>{formatPct(d.completenessPct)}</td>
                      <td className="text">{d.distributed ? 'present' : 'missing'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </>
      )}

      <section className="chart-card">
        <h2>Latest import runs</h2>
        <ImportRuns />
      </section>
    </>
  );
}
