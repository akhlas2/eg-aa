import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';
import { presetRange, useDaily, useDataRange } from '../analytics';
import { ApiError, api } from '../api';
import { ChartCard } from '../charts/common';
import { NetBalanceChart } from '../charts/NetBalanceChart';
import { Tile } from '../components/Controls';
import { formatDay, formatPct, formatSignedMwh, formatTimestamp } from '../format';
import { summarize } from '../summary';

export function OverviewPage() {
  const ready = useQuery({ queryKey: ['ready'], queryFn: api.ready, retry: false });
  const meterPoints = useQuery({ queryKey: ['meter-points'], queryFn: api.meterPoints });
  const lastImport = useQuery({
    queryKey: ['imports', 1],
    queryFn: () => api.imports(1),
    retry: false,
  });
  const dataRange = useDataRange();
  const range = dataRange.data ? presetRange('30d', dataRange.data) : null;
  const daily = useDaily(range);
  const days = daily.data ?? [];
  const s = summarize(days);

  const active = meterPoints.data?.filter((m) => m.status === 'ACTIVE').length;
  const run = lastImport.data?.[0];

  return (
    <>
      <h1>Overview</h1>
      <section className="cards">
        <Tile
          label="Backend"
          value={ready.isPending ? '…' : ready.isSuccess ? 'ready' : 'not ready'}
          tone={ready.isPending ? undefined : ready.isSuccess ? 'ok' : 'bad'}
          hint={`Database ${ready.data?.checks?.database ?? 'unknown'}`}
        />
        <Tile
          label="Metering points"
          value={meterPoints.data ? meterPoints.data.length : '–'}
          hint={
            meterPoints.isError
              ? `could not load (${meterPoints.error.message})`
              : `${active ?? '–'} active`
          }
        />
        <Tile
          label="Data"
          value={dataRange.data?.to ? formatDay(dataRange.data.to) : '–'}
          hint={
            dataRange.data?.from
              ? `last day; first ${formatDay(dataRange.data.from)}`
              : 'nothing imported yet'
          }
        />
        <Tile
          label="Last import"
          value={
            run ? (run.status === 'SUCCEEDED' ? '✓' : run.status === 'FAILED' ? '✕' : '…') : '–'
          }
          tone={
            run
              ? run.status === 'FAILED'
                ? 'bad'
                : run.status === 'SUCCEEDED'
                  ? 'ok'
                  : undefined
              : undefined
          }
          hint={
            run
              ? `${run.status.toLowerCase()} at ${formatTimestamp(run.startedAt)} (delivery day ${formatDay(run.deliveryDay)})`
              : lastImport.error instanceof ApiError && lastImport.error.status === 403
                ? 'only visible to admins'
                : 'no import yet'
          }
        />
      </section>

      {days.length > 0 && (
        <>
          <h2 className="section-title">
            Last 30 days with data <Link to="/balance?range=30d">daily balance →</Link>
          </h2>
          <section className="cards">
            <Tile
              label="Net balance"
              value={formatSignedMwh(s.netKwh)}
              hint={
                s.netKwh < 0
                  ? 'the community buys more than it can offer'
                  : 'the community can offer energy'
              }
            />
            <Tile
              label="Offer and demand days"
              value={`${s.offerDays} / ${s.demandDays}`}
              hint={`of ${s.days} days`}
            />
            <Tile
              label="Coverage D"
              value={formatPct(s.coveragePct)}
              hint="preset range 55–75 % per year"
            />
            <Tile
              label="Surplus ratio U"
              value={formatPct(s.surplusRatioPct)}
              hint="preset range 12–35 % per year"
            />
          </section>
          <ChartCard
            title="Net balance per day"
            subtitle="kWh per day; offers up, demands down"
            fading={daily.isPlaceholderData}
          >
            <NetBalanceChart days={days} height={240} />
          </ChartCard>
        </>
      )}
    </>
  );
}
