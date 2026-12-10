/** Days are calendar days in Vienna; OctoMesh archives store UTC. */
export const COMMUNITY_TIME_ZONE = 'Europe/Vienna';
export const INTERVAL_MINUTES = 15;

export interface DayBounds {
  start: Temporal.Instant;
  end: Temporal.Instant;
}

export function toPlainDate(day: Temporal.PlainDate | string): Temporal.PlainDate {
  return typeof day === 'string' ? Temporal.PlainDate.from(day) : day;
}

/** Start (inclusive) and end (exclusive) of a Vienna calendar day as UTC instants. */
export function dayBoundsUtc(day: Temporal.PlainDate | string): DayBounds {
  const date = toPlainDate(day);
  return {
    start: date.toZonedDateTime(COMMUNITY_TIME_ZONE).toInstant(),
    end: date.add({ days: 1 }).toZonedDateTime(COMMUNITY_TIME_ZONE).toInstant(),
  };
}

/** 96 quarter-hours on a normal day, 92 when summer time starts, 100 when it ends. */
export function expectedIntervals(day: Temporal.PlainDate | string): number {
  const { start, end } = dayBoundsUtc(day);
  return start.until(end).total({ unit: 'minutes' }) / INTERVAL_MINUTES;
}

/** A Vienna day as value of a PostgreSQL `date` column (Prisma maps it to midnight UTC). */
export function toDbDate(day: Temporal.PlainDate | string): Date {
  return new Date(`${toPlainDate(day).toString()}T00:00:00Z`);
}

/** The Vienna day stored in a PostgreSQL `date` column. */
export function fromDbDate(value: Date): Temporal.PlainDate {
  return Temporal.PlainDate.from(value.toISOString().slice(0, 10));
}

/** Today's date in Vienna, optionally shifted (e.g. -1 = yesterday). */
export function viennaToday(offsetDays = 0): Temporal.PlainDate {
  return Temporal.Now.plainDateISO(COMMUNITY_TIME_ZONE).add({ days: offsetDays });
}
