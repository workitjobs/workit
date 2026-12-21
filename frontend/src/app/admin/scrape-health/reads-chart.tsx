import type { ScrapeHealth } from "@/lib/fill-health";

import { DayColumns, type Series } from "../day-columns";
import { count } from "../format";
import { SCRAPE_SECTIONS } from "../pages";

const DONE: readonly Series[] = [{ label: "Done", swatch: "bg-brand" }];
const FAILED: readonly Series[] = [{ label: "Failed", swatch: "bg-danger" }];

/**
 * Board reads per Eastern day for the page's period (KAN-879), on the admin
 * pages' shared chart (`../day-columns.tsx`), as two charts side by side:
 * the reads done, and the failed reads on an axis of their own. The Board
 * Reads table is the table view.
 *
 * THE FAILURES HAVE THEIR OWN AXIS (KAN-1010). Stacked on the reads done,
 * 25 failed reads on a 2,000 axis were a 2px red cap on a column of violet:
 * the one thing an admin looks for was the hardest to see, and 600px of
 * violet was the heaviest thing on the page. Both charts are short, since
 * neither is the page's answer: the opening is.
 */
export function ReadsChart({
  rows,
  dates,
}: {
  rows: ScrapeHealth["days"];
  /** The window's days, YYYY-MM-DD, oldest first. */
  dates: string[];
}) {
  const done = new Map<string, [number]>();
  const failed = new Map<string, [number]>();
  for (const r of rows) {
    done.set(r.day, [(done.get(r.day)?.[0] ?? 0) + r.done]);
    failed.set(r.day, [(failed.get(r.day)?.[0] ?? 0) + r.failed]);
  }
  const total = (m: Map<string, [number]>) => [...m.values()].reduce((sum, [n]) => sum + n, 0);

  return (
    <div className="grid gap-4 *:min-w-0 @4xl/main:grid-cols-3">
      <DayColumns
        section={SCRAPE_SECTIONS.perDay}
        dates={dates}
        series={DONE}
        values={done}
        says={([d]) => `${count(d)} done`}
        caption={`${count(total(done))} board reads done`}
        plotClassName="min-h-40"
        className="@4xl/main:col-span-2"
      />
      <DayColumns
        section={SCRAPE_SECTIONS.failedPerDay}
        dates={dates}
        series={FAILED}
        values={failed}
        says={([f]) => `${count(f)} failed`}
        caption={`${count(total(failed))} board reads failed`}
        plotClassName="min-h-40"
      />
    </div>
  );
}
