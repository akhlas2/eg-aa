import type { DataRangeDto } from '@eg-aa/contracts';
import type { ReactNode } from 'react';
import { RANGE_PRESETS, type RangeKey } from '../analytics';
import { formatDay } from '../format';

interface FilterRowProps {
  value: RangeKey;
  onChange: (key: RangeKey) => void;
  data: DataRangeDto | undefined;
}

/** The one filter row above a page's charts; it scopes every chart, tile and table below it. */
export function FilterRow({ value, onChange, data }: FilterRowProps) {
  return (
    <div className="filter-row">
      <div className="range-picker" role="radiogroup" aria-label="Time range">
        {RANGE_PRESETS.map((preset) => {
          const selected = preset.key === value;
          return (
            <button
              key={preset.key}
              type="button"
              role="radio"
              aria-checked={selected}
              className={selected ? 'selected' : undefined}
              onClick={() => onChange(preset.key)}
            >
              {selected && (
                <span className="check" aria-hidden="true">
                  ✓
                </span>
              )}
              {preset.label}
            </button>
          );
        })}
      </div>
      {data?.to && <span className="hint">data until {formatDay(data.to)}</span>}
    </div>
  );
}

interface TileProps {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: 'ok' | 'bad';
}

export function Tile({ label, value, hint, tone }: TileProps) {
  return (
    <div className="card">
      <h2>{label}</h2>
      <p className={`value${tone ? ` ${tone}` : ''}`}>{value}</p>
      {hint && <p className="hint">{hint}</p>}
    </div>
  );
}

/** Loading, error and empty states of a page that needs imported data. */
export function DataState({
  loading,
  error,
  empty,
}: {
  loading: boolean;
  error: Error | null;
  empty: boolean;
}) {
  if (error) return <p className="error">Could not load the data: {error.message}</p>;
  if (loading) return <p className="hint">Loading…</p>;
  if (empty) {
    return (
      <p className="hint">
        No data imported yet. Run the importer first (see the README: backfill-readings).
      </p>
    );
  }
  return null;
}

/** Colour key next to a text label, so a colour never stands alone. */
export function Key({ color }: { color: string }) {
  return <span className="key" style={{ background: color }} aria-hidden="true" />;
}
