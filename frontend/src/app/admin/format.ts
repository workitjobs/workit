import { dayLabel } from "@/lib/scrape-status";

/** A count as the admin pages print it: "5,043". */
export const count = (n: number) => n.toLocaleString("en-US");

/**
 * A time as the admin pages print it, in UTC: "Nov 27 19:42". A day alone
 * is `dayLabel` ("Nov 27"), the same words, so every page writes a date one
 * way (KAN-1010). Scrape Health's header, its pending task and the tables'
 * days printed "2026-11-27" beside the charts' "Nov 27" until then.
 */
export const when = (iso: string) => {
  const stamp = new Date(iso).toISOString();
  return `${dayLabel(stamp.slice(0, 10))} ${stamp.slice(11, 16)}`;
};
