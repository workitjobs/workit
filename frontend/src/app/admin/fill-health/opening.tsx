import {
  CalendarCheckIcon,
  ChartBarIcon,
  HardDrivesIcon,
  TextboxIcon,
} from "@phosphor-icons/react/ssr";

import { fillTotals, type FillHealthRow } from "@/lib/fill-health";
import { dayLabel, systemName } from "@/lib/scrape-status";

import { count } from "../format";
import { FILL_SECTIONS } from "../pages";
import { Summary } from "../summary";

/**
 * Fill Health's summary card (KAN-879, redrawn in KAN-1010,
 * `../summary.tsx`): the newest fill's day and job system, then the
 * period's fills, its job systems, the one with most fills and the days
 * with any. Every number is a sum or a count of the rows, so it is exact.
 * The page's two rates are left out on purpose: a rate for the whole
 * period would need the pages and fields behind each row, which the API
 * does not answer, and a mean of rates is a different number.
 *
 * ONE KIND OF NUMBER PER CELL. The row was the fills beside the two
 * largest job systems' fills, labelled with the systems' names ("Greenhouse
 * 426"), so a label was a value in a row of labels; before that, a chip per
 * system.
 *
 * It draws no level: no rule says when fills are unhealthy yet, and a
 * green it cannot back would teach admins to skip the glyph.
 */
export function FillOpening({ rows, days }: { rows: FillHealthRow[]; days: number }) {
  const { fills, systems } = fillTotals(rows);
  const newest = rows.reduce<FillHealthRow | null>(
    (n, r) => (r.fills > 0 && (!n || r.day > n.day) ? r : n),
    null,
  );

  if (!newest) {
    return (
      <Summary
        id={FILL_SECTIONS.metrics.id}
        level="none"
        title="No Fills"
        reason="The extension sent no fill in this period. Pick a longer one."
      />
    );
  }
  const top = systems[0];
  const active = new Set(rows.filter((r) => r.fills > 0).map((r) => r.day)).size;
  return (
    <Summary
      id={FILL_SECTIONS.metrics.id}
      title={`Last Fill ${dayLabel(newest.day)}`}
      reason={`From ${systemName(newest.job_system)}.`}
      figures={[
        { label: "Fills", value: count(fills), Icon: TextboxIcon },
        { label: "Job Systems", value: count(systems.length), Icon: HardDrivesIcon },
        {
          label: "Most Fills",
          value: systemName(top.job_system),
          unit: count(top.fills),
          Icon: ChartBarIcon,
        },
        {
          label: "Days With Fills",
          value: count(active),
          unit: `of ${count(days)}`,
          Icon: CalendarCheckIcon,
        },
      ]}
    />
  );
}
