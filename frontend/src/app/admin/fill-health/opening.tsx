import { fillTotals, type FillHealthRow } from "@/lib/fill-health";
import { dayLabel, systemName } from "@/lib/scrape-status";

import { count } from "../format";
import { Figure, Now } from "../now";
import { FILL_SECTIONS } from "../pages";

/** The figures beside the lead: job systems, the last one "Other" when more are left. */
const BESIDE = 3;

/**
 * Fill Health's opening (KAN-879, redrawn in KAN-1010), on the row every
 * admin page opens with: a line on the newest fill, then the window's
 * fills leading and the largest job systems' fills beside it. Every number
 * is a sum of the rows' fills, so it is exact. The page's two rates are
 * left out on purpose: a rate for the whole window would need the pages
 * and fields behind each row, which the API does not answer, and a mean of
 * rates is a different number.
 *
 * It draws no level: no rule says when fills are unhealthy yet, and a
 * green it cannot back would teach admins to skip the glyph. A job system
 * was a chip with its count beside "Total Fills" until KAN-1010, a count
 * in a pill the admin pages stopped drawing.
 */
export function FillOpening({ rows }: { rows: FillHealthRow[] }) {
  const { fills, systems } = fillTotals(rows);
  const newest = rows.reduce<FillHealthRow | null>(
    (n, r) => (r.fills > 0 && (!n || r.day > n.day) ? r : n),
    null,
  );
  const named = systems.slice(0, systems.length > BESIDE ? BESIDE - 1 : BESIDE);
  const other = systems.slice(named.length).reduce((sum, s) => sum + s.fills, 0);

  if (!newest) {
    return (
      <Now
        id={FILL_SECTIONS.metrics.id}
        level="none"
        title="No Fills"
        reason="The extension sent no fill in this period. Pick a longer one."
      />
    );
  }
  return (
    <Now
      id={FILL_SECTIONS.metrics.id}
      title={`Last Fill ${dayLabel(newest.day)}`}
      reason={`From ${systemName(newest.job_system)}, one of ${count(systems.length)} job ${systems.length === 1 ? "system" : "systems"} this period.`}
    >
      <Figure lead label="Fills" value={count(fills)} />
      {named.map((s) => (
        <Figure key={s.job_system} label={systemName(s.job_system)} value={count(s.fills)} />
      ))}
      {other > 0 && <Figure label="Other Job Systems" value={count(other)} />}
    </Now>
  );
}
