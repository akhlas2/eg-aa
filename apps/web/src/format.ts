// Number and date formats of the dashboard (English UI, Vienna days).

const kwhFormat = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 });
const kwhFineFormat = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 2 });
const mwhFormat = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 1 });
const pctFormat = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 1 });

/** Plain number for axis ticks and tables, e.g. 1,438 */
export const formatNumber = (n: number) => kwhFormat.format(n);
export const formatKwh = (kwh: number) => `${kwhFormat.format(kwh)} kWh`;
/** For quarter-hour values, which are small. */
export const formatKwhFine = (kwh: number) => `${kwhFineFormat.format(kwh)} kWh`;
export const formatMwh = (kwh: number) => `${mwhFormat.format(kwh / 1000)} MWh`;
/** Two decimals, for quarter-hour values. */
export const formatDecimal = (n: number) => kwhFineFormat.format(n);
export const formatPct = (pct: number | null) =>
  pct === null ? '–' : `${pctFormat.format(pct)} %`;

const sign = (n: number) => (n > 0 ? '+' : n < 0 ? '−' : '');
export const formatSignedNumber = (n: number) => `${sign(n)}${kwhFormat.format(Math.abs(n))}`;
export const formatSignedKwh = (kwh: number) => `${formatSignedNumber(kwh)} kWh`;
export const formatSignedMwh = (kwh: number) =>
  `${sign(kwh)}${mwhFormat.format(Math.abs(kwh) / 1000)} MWh`;

const dayFormat = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
});
const shortDayFormat = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  timeZone: 'UTC',
});
const monthFormat = new Intl.DateTimeFormat('en-GB', {
  month: 'short',
  year: '2-digit',
  timeZone: 'UTC',
});
const timestampFormat = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'Europe/Vienna',
});

const utcDate = (day: string) => new Date(`${day}T00:00:00Z`);

/** "21 Jun 2026" from YYYY-MM-DD */
export const formatDay = (day: string) => dayFormat.format(utcDate(day));
/** "21 Jun" from YYYY-MM-DD */
export const formatShortDay = (day: string) => shortDayFormat.format(utcDate(day));
/** "Jun 26" from YYYY-MM */
export const formatMonth = (month: string) => monthFormat.format(utcDate(`${month}-01`));
/** Date and time in Vienna from an ISO instant. */
export const formatTimestamp = (iso: string) => timestampFormat.format(new Date(iso));

/** Adds days to a YYYY-MM-DD day. */
export function addDays(day: string, days: number): string {
  const date = utcDate(day);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}
