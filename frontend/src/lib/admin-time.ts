/**
 * The admin pages' clock (2026-12-11): every admin page counts its days and
 * prints its times in Eastern Time, where the team works, and writes it
 * "ET" (EST in winter, EDT in summer; "EST" all year would be wrong half of
 * it). The API counts the same days (`backend/app/queries/admin_days.py`).
 * The pages counted UTC days until then, so a day ended at 7 PM in New York.
 *
 * The students' daily limits still count UTC days (`services/usage.py`), so
 * they reset at 7 PM ET, 8 PM in summer: `limitReset` says which.
 */

export const ZONE = "America/New_York";

const DAY = 86_400_000;

// hourCycle h23, not hour12: false, which writes midnight as "24" in some engines
const PARTS = new Intl.DateTimeFormat("en-US", {
  timeZone: ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

const HOUR = new Intl.DateTimeFormat("en-US", { timeZone: ZONE, hour: "numeric" });

const msOf = (at: string | number) => (typeof at === "string" ? Date.parse(at) : at);

function partsOf(at: string | number): Record<string, string> {
  return Object.fromEntries(PARTS.formatToParts(msOf(at)).map((p) => [p.type, p.value]));
}

/** A moment's day in New York, YYYY-MM-DD: the day an admin page counts it on. */
export function easternDay(at: string | number): string {
  const p = partsOf(at);
  return `${p.year}-${p.month}-${p.day}`;
}

/** A moment's clock time in New York, on a 24-hour clock: "19:42". */
export function easternClock(at: string | number): string {
  const p = partsOf(at);
  return `${p.hour}:${p.minute}`;
}

/**
 * When the students' daily limits next reset after `at`, as a New York
 * time: "7 PM ET" in winter, "8 PM ET" in summer. A limit's day is a UTC
 * day, so it resets at the next UTC midnight.
 */
export function limitReset(at: string | number): string {
  const next = Math.floor(msOf(at) / DAY) * DAY + DAY;
  // Newer ICU puts a narrow no-break space before "PM"
  return `${HOUR.format(next).replace(/\s/g, " ")} ET`;
}
