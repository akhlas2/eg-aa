import { keepPreviousData, useQuery } from '@tanstack/react-query';
import type { DataRangeDto } from '@eg-aa/contracts';
import { useSearchParams } from 'react-router';
import { api, type DayRange } from './api';
import { addDays } from './format';

export type RangeKey = '30d' | '90d' | '1y' | 'all';

export const RANGE_PRESETS: { key: RangeKey; label: string; days: number | null }[] = [
  { key: '30d', label: 'Last 30 days', days: 30 },
  { key: '90d', label: 'Last 90 days', days: 90 },
  { key: '1y', label: 'Last year', days: 365 },
  { key: 'all', label: 'All data', days: null },
];

/** The API answers at most 800 days per request. */
const MAX_DAYS = 800;

/**
 * Range of a preset, counted back from the last day with data (not from today), so the
 * charts stay filled while an import is behind.
 */
export function presetRange(key: RangeKey, data: DataRangeDto): DayRange | null {
  if (!data.from || !data.to) return null;
  const preset = RANGE_PRESETS.find((p) => p.key === key) ?? RANGE_PRESETS[0]!;
  const days = preset.days ?? MAX_DAYS;
  const from = addDays(data.to, -(days - 1));
  return { from: from < data.from ? data.from : from, to: data.to };
}

export const useDataRange = () =>
  useQuery({ queryKey: ['analytics', 'range'], queryFn: api.range });

/** Selected range preset, kept in the URL (?range=90d) so a view can be shared. */
export function useRangeKey(fallback: RangeKey): [RangeKey, (key: RangeKey) => void] {
  const [params, setParams] = useSearchParams();
  const value = params.get('range');
  const key = RANGE_PRESETS.some((p) => p.key === value) ? (value as RangeKey) : fallback;
  const setKey = (next: RangeKey) =>
    setParams(
      (prev) => {
        prev.set('range', next);
        return prev;
      },
      { replace: true },
    );
  return [key, setKey];
}

export const useDaily = (range: DayRange | null) =>
  useQuery({
    queryKey: ['analytics', 'daily', range],
    queryFn: () => api.daily(range!),
    enabled: range !== null,
    placeholderData: keepPreviousData,
  });

export const useMonthly = (range: DayRange | null) =>
  useQuery({
    queryKey: ['analytics', 'monthly', range],
    queryFn: () => api.monthly(range!),
    enabled: range !== null,
    placeholderData: keepPreviousData,
  });

export const useProfile = (day: string | null) =>
  useQuery({
    queryKey: ['analytics', 'profile', day],
    queryFn: () => api.profile(day!),
    enabled: day !== null,
    placeholderData: keepPreviousData,
  });
