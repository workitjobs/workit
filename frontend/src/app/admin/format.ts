import { easternClock, easternDay } from "@/lib/admin-time";
import { dayLabel } from "@/lib/scrape-status";

/** A count as the admin pages print it: "5,043". */
export const count = (n: number) => n.toLocaleString("en-US");

/**
 * A time as the admin pages print it, in Eastern Time (`lib/admin-time.ts`):
 * "Nov 27 14:42". A day alone is `dayLabel` ("Nov 27"), the same words, so
 * every page writes a date one way (KAN-1010). Scrape Health's header, its
 * pending task and the tables' days printed "2026-11-27" beside the charts'
 * "Nov 27" until then. It names no zone: a table says "(ET)" in its column's
 * heading, and a time on its own adds " ET" (`whenET`).
 */
export const when = (iso: string) => `${dayLabel(easternDay(iso))} ${easternClock(iso)}`;

/** A time on its own, with its zone: "Nov 27 14:42 ET". */
export const whenET = (iso: string) => `${when(iso)} ET`;
