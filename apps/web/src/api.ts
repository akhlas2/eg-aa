import type {
  DailyBalanceDto,
  DataRangeDto,
  HealthStatus,
  ImportRunDto,
  MeterPointDto,
  MonthlyFiguresDto,
  ProfilePointDto,
  TradingDayDto,
} from '@eg-aa/contracts';

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function getJson<T>(path: string, params?: Record<string, string>): Promise<T> {
  const query = params ? `?${new URLSearchParams(params).toString()}` : '';
  const response = await fetch(path + query, { headers: { Accept: 'application/json' } });
  if (!response.ok) {
    throw new ApiError(response.status, `${response.status} ${response.statusText}`);
  }
  return (await response.json()) as T;
}

/** Inclusive range of Vienna days, YYYY-MM-DD. */
export interface DayRange {
  from: string;
  to: string;
}

export const api = {
  ready: () => getJson<HealthStatus>('/ready'),
  meterPoints: () => getJson<MeterPointDto[]>('/api/v1/meter-points'),
  imports: (limit: number) => getJson<ImportRunDto[]>('/api/v1/imports', { limit: String(limit) }),
  range: () => getJson<DataRangeDto>('/api/v1/analytics/range'),
  daily: (range: DayRange) => getJson<DailyBalanceDto[]>('/api/v1/analytics/daily', { ...range }),
  monthly: (range: DayRange) =>
    getJson<MonthlyFiguresDto[]>('/api/v1/analytics/monthly', { ...range }),
  profile: (day: string) => getJson<ProfilePointDto[]>('/api/v1/analytics/profile', { day }),
  tradingDays: (limit: number) =>
    getJson<TradingDayDto[]>('/api/v1/trading/days', { limit: String(limit) }),
};
