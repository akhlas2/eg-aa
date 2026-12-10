// Types of the eg-aa REST API, shared by backend and dashboard.
// Type-only package: always import with `import type`.

export type MeterPointType = 'CONSUMER' | 'PRODUCER' | 'PROSUMER';
export type MeterPointStatus = 'ACTIVE' | 'INACTIVE';

export interface MeterPointDto {
  id: string;
  name: string;
  meteringPointNumber: string;
  type: MeterPointType;
  status: MeterPointStatus;
  /** OBIS codes of the registers, e.g. "1-1:1.9.0 G.01" */
  registers: string[];
}

export interface HealthStatus {
  status: 'ok' | 'ready' | 'unavailable';
  checks?: Record<string, 'up' | 'down'>;
}

/** Day-ahead position as decided from the forecast (course rule). */
export type PositionKind = 'OFFER' | 'DEMAND' | 'NONE';

/**
 * Daily balance of the community (course definition), one Vienna day.
 * Until OctoMesh has distributed the day (D+1, 20:00 UTC) `distributed` is false, the
 * distribution-based values are null and the position is NONE.
 */
export interface DailyBalanceDto {
  day: string;
  distributed: boolean;
  consumptionKwh: number;
  productionKwh: number;
  coveredKwh: number | null;
  fedInKwh: number | null;
  surplusKwh: number | null;
  /** consumption − covered */
  shortfallKwh: number | null;
  /** surplus − shortfall; > 0 offer, < 0 demand */
  netKwh: number | null;
  position: PositionKind;
  /** D = covered / consumption */
  coveragePct: number | null;
  /** U = surplus / fed in */
  surplusRatioPct: number | null;
  /** values present / values expected */
  completenessPct: number;
}

/** Monthly sums; covered, surplus, net and the key figures count distributed days only. */
export interface MonthlyFiguresDto {
  /** YYYY-MM */
  month: string;
  /** days with data in the requested range (fewer in a partial month) */
  days: number;
  distributedDays: number;
  consumptionKwh: number;
  productionKwh: number;
  coveredKwh: number;
  fedInKwh: number;
  surplusKwh: number;
  netKwh: number;
  coveragePct: number | null;
  surplusRatioPct: number | null;
  offerDays: number;
  demandDays: number;
  completenessPct: number;
}

/** One quarter-hour of the community, summed over all metering points. */
export interface ProfilePointDto {
  /** start of the quarter-hour, UTC */
  start: string;
  /** HH:mm, Vienna */
  time: string;
  consumptionKwh: number;
  productionKwh: number;
  coveredKwh: number;
  surplusKwh: number;
}

/** First and last day with data; both null while nothing is imported. */
export interface DataRangeDto {
  from: string | null;
  to: string | null;
}

export type ImportStatus = 'RUNNING' | 'SUCCEEDED' | 'FAILED';

/** Result of importing one Vienna day from OctoMesh. */
export interface DayImportStats {
  day: string;
  rowsReceived: number;
  inserted: number;
  corrections: number;
  unchanged: number;
  duplicateRows: number;
  unknownSeries: number;
  outsideDay: number;
  invalidRows: number;
  seriesChecked: number;
  seriesComplete: number;
  missingIntervals: number;
  seriesWithGaps: { octoRtId: string; missing: number }[];
}

export interface ImportRunDto {
  id: string;
  job: string;
  /** YYYY-MM-DD, Vienna calendar day */
  deliveryDay: string;
  status: ImportStatus;
  startedAt: string;
  finishedAt: string | null;
  stats: DayImportStats | null;
  error: string | null;
}

/** eg-aa's view of a day-ahead position (decision D16). */
export type PositionState =
  'PLANNED' | 'NOT_NEEDED' | 'SUBMITTED' | 'CLOSED' | 'SETTLED' | 'REJECTED' | 'FAILED';

/** A trade of the community. PLATFORM_BUYS: eg-aa sells energy; PLATFORM_SELLS: eg-aa buys. */
export interface TradeDto {
  direction: 'PLATFORM_BUYS' | 'PLATFORM_SELLS';
  fromReserve: boolean;
  quantityKwh: number;
  priceEurPerKwh: number;
  amountEur: number;
}

/** Forecast, position and market result of one delivery day (admins only). */
export interface TradingDayDto {
  deliveryDay: string;
  forecast: {
    source: 'AIT' | 'FALLBACK';
    netKwh: number;
    consumptionKwh: number | null;
    productionKwh: number | null;
    modelVersion: string | null;
    fallbackReason: string | null;
    createdAt: string;
  };
  decision: PositionKind;
  quantityKwh: number;
  state: PositionState;
  platform: string;
  platformStatus: string | null;
  submittedKwh: number | null;
  allocatedKwh: number | null;
  allocationReason: string | null;
  rejectionReason: string | null;
  lastError: string | null;
  closesAt: string | null;
  submittedAt: string | null;
  settledAt: string | null;
  trades: TradeDto[];
  /** revenue minus cost of the day's trades, EUR */
  amountEur: number;
  /** actual net once the day is distributed (D+1), for the deviation */
  actualNetKwh: number | null;
}
