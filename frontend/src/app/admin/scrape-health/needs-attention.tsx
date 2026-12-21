import type { ScrapeHealth } from "@/lib/fill-health";
import { easternDay } from "@/lib/admin-time";
import { dayLabel, systemName } from "@/lib/scrape-status";

import { count } from "../format";
import { SCRAPE_SECTIONS } from "../pages";
import { Panel } from "../panel";
import { ErrorText } from "../error-text";
import { ShowMore } from "../show-more";

const SUBHEAD = "text-label text-ink-meta bg-well border-border-subtle border-b px-5 py-2";
const ROW = "border-border-subtle border-b px-5 py-3 last:border-b-0";
/** The rows a list shows before See More. */
const SHOWN = 5;

/**
 * What an admin acts on (KAN-879), in two lists.
 *
 * FAILED READS BY REASON comes first: one line per reason (the error's text
 * before its first ": "), with the boards it failed and its newest read's
 * whole error. It holds boards the list under it lacks: a failed publish
 * does not count as a board failure, so the page once showed 2 failing
 * boards while 90 reads had failed, 88 for one cause (2026-11-15). It also
 * folds the boards that fail by design (robots.txt, oversized) into a line
 * each, where they would fill the 25 rows below. It covers the page's
 * period, as everything on the page does: it covered 90 days under a
 * control that said 14 until KAN-1010.
 *
 * FAILING BOARDS is each board with failed reads in a row, most first, with
 * its last error. The API sends 25 at most; the summary card's Failing
 * Boards has the total, so the list says only that it is cut.
 *
 * A count is a number in its row, red where it counts failures, never a
 * pill: every row's red pill made the card a column of alarms (KAN-1010).
 * The newest error shows under its reason, where a disclosure hid it.
 * Each list shows its first `SHOWN` rows and the rest behind See More, the
 * admin pages' one expand control (`../show-more.tsx`).
 */
export function NeedsAttention({
  failing,
  failingTotal,
  errors,
}: {
  failing: ScrapeHealth["failing"];
  /** Every failing board, where `failing` holds 25 at most. */
  failingTotal: number;
  errors: ScrapeHealth["errors"];
}) {
  return (
    <Panel section={SCRAPE_SECTIONS.attention} bodyClassName="p-0">
      {failing.length === 0 && errors.length === 0 && (
        <p className="text-body text-ink-muted p-5">Nothing failed in this period.</p>
      )}

      {/* The two lists side by side where the page is wide, one over the other below. */}
      <div className="@4xl/main:divide-border-subtle grid *:min-w-0 @4xl/main:grid-cols-2 @4xl/main:divide-x">
        {errors.length > 0 && (
          <div>
            <h3 className={SUBHEAD}>Failed Reads by Reason</h3>
            <ShowMore shown={SHOWN}>
              {errors.map((e) => (
                <li key={e.reason} className={ROW}>
                  <div className="flex items-baseline gap-3">
                    <p className="text-body text-ink min-w-0 flex-1 font-medium [overflow-wrap:anywhere]">
                      {e.reason || "No Error Text"}
                    </p>
                    <p className="text-body text-ink-muted shrink-0 tabular-nums">
                      <span className="text-danger font-medium">{count(e.boards)}</span>{" "}
                      {e.boards === 1 ? "board" : "boards"}
                    </p>
                  </div>
                  {/* Both counts sit at the row's end, the boards over the reads, as the
                      failing boards' one count does: the reads sat in the line under the
                      name, a second count in a second place (KAN-1010). */}
                  <div className="flex items-baseline gap-3">
                    <p className="text-note text-ink-meta min-w-0 flex-1">
                      Last {dayLabel(easternDay(e.last_at))} · {e.company} ({systemName(e.ats)})
                    </p>
                    <p className="text-note text-ink-meta shrink-0 tabular-nums">
                      {count(e.reads)} {e.reads === 1 ? "read" : "reads"}
                    </p>
                  </div>
                  {/* An error with no detail ("robots.txt") is its reason: nothing more to show. */}
                  {e.error && e.error !== e.reason && <ErrorText text={e.error} />}
                </li>
              ))}
            </ShowMore>
          </div>
        )}

        {failing.length > 0 && (
          <div>
            <h3 className={`${SUBHEAD} ${errors.length > 0 ? "@max-4xl/main:border-t" : ""}`}>
              Failing Boards
              {failing.length < failingTotal && ` · Worst ${count(failing.length)}`}
            </h3>
            <ShowMore shown={SHOWN}>
              {failing.map((b) => (
                <li key={`${b.ats}:${b.token}`} className={ROW}>
                  <div className="flex items-baseline gap-3">
                    <p className="text-body text-ink min-w-0 flex-1 font-medium">{b.company}</p>
                    <p className="text-body text-ink-muted shrink-0 tabular-nums">
                      <span className="text-danger font-medium">{b.consecutive_failures}</span> in a
                      row
                    </p>
                  </div>
                  <p className="text-note text-ink-meta [overflow-wrap:anywhere]">
                    {systemName(b.ats)} · {b.token}
                  </p>
                  {b.last_error && <ErrorText text={b.last_error} />}
                </li>
              ))}
            </ShowMore>
          </div>
        )}
      </div>
    </Panel>
  );
}
