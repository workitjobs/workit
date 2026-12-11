import { easternDay } from "@/lib/admin-time";
import { cn } from "@/lib/cn";
import type { ScrapeHealth } from "@/lib/fill-health";
import { datesOf, statusOf, type Window } from "@/lib/scrape-status";

import { whenET } from "../format";
import { ADMIN_FRAME } from "../panel";
import { NeedsAttention } from "./needs-attention";
import { ReadsChart } from "./reads-chart";
import { ReadsExplorer } from "./reads-explorer";
import { StatusLine } from "./status-line";
import { WindowControls } from "./window-controls";

/**
 * Scrape Health as drawn from one answer (KAN-1010): the page reads the
 * API and passes the answer here, so a sample answer draws the same page
 * for a design review with no API.
 *
 * It answers one question first, whether the scrape is running, with the
 * period's numbers and facts in one card (`../summary.tsx`, the card
 * every admin page opens with); then the reads per day beside what needs
 * attention, the boards per hiring system, and the Board Reads table.
 */
export function ScrapeView({
  all,
  window,
  path,
}: {
  all: ScrapeHealth;
  window: Window;
  /** The address the period links open: the page's own, or a local preview's. */
  path?: string;
}) {
  /** The newest day the page can show: the Eastern day the API's answer was read. */
  const today = easternDay(all.read_at);
  const dates = datesOf(window, today);
  /** The answer cut to the page's window, for the numbers, the chart and the table. */
  const rows = all.days.filter((r) => r.day >= dates[0] && r.day <= dates[dates.length - 1]);
  const status = statusOf(all, Date.parse(all.read_at));
  const data = { ...all, days: rows };

  return (
    <main className={cn("@container/main", ADMIN_FRAME)}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-heading text-ink">Scrape Health</h1>
          <p className="text-note text-ink-meta mt-1">Updated {whenET(all.read_at)}</p>
        </div>
        <WindowControls window={window} path={path} />
      </div>

      <div className="mt-8 flex flex-col gap-8">
        <StatusLine status={status} data={data} />
        {/* The charts take the page's width and the lists under them split it: beside each
            other, a 280px chart stood by 900px of lists over an empty hole, or stretched
            its columns to the lists' height (KAN-1010). */}
        <ReadsChart rows={rows} dates={dates} />
        <NeedsAttention
          failing={all.failing}
          failingTotal={all.boards.failing}
          errors={all.errors}
        />
        <ReadsExplorer systems={all.systems} rows={rows} />
      </div>
    </main>
  );
}
