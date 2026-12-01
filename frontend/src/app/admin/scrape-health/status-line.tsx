import type { ScrapeHealth } from "@/lib/fill-health";
import type { Status } from "@/lib/scrape-status";

import { count, when } from "../format";
import { Figure, Now } from "../now";
import { SCRAPE_SECTIONS } from "../pages";

const whenOrNever = (iso: string | null) => (iso ? `${when(iso)} UTC` : "Never");

/**
 * Scrape Health's opening (KAN-879, redrawn in KAN-1010): whether the
 * scrape is running, the window's four numbers with the reads done leading,
 * and the queue's facts in one quiet line under them.
 *
 * It was a status card with a red edge beside a box of four equal tiles,
 * and six facts in the card under a hairline: two boxes, ten numbers at
 * three sizes, and no number that led. The facts are body text now, since
 * an admin reads them only when the numbers look wrong.
 *
 * A NUMBER HAS NO LINE OF WORDS UNDER IT. Each had one ("56% of all reads",
 * "43 open now"), and the user had them removed: they did not help, and
 * they read as written by a machine (2026-11-22).
 */
export function StatusLine({
  status,
  all,
  days,
}: {
  status: Status;
  /** The whole answer, for the facts that are now, not per day. */
  all: ScrapeHealth;
  /** The answer's days cut to the page's window, for the numbers. */
  days: ScrapeHealth["days"];
}) {
  const sum = (key: "done" | "failed" | "new_jobs") => days.reduce((n, d) => n + d[key], 0);
  const { boards } = all;
  return (
    <Now
      id={SCRAPE_SECTIONS.status.id}
      level={status.level}
      title={status.title}
      reason={status.reason}
      facts={[
        { label: "Last Import", value: whenOrNever(all.last_import_at) },
        { label: "Stale Boards", value: count(boards.stale) },
        { label: "Resting Boards", value: count(boards.resting) },
        { label: "Tasks Pending", value: count(boards.pending) },
        { label: "Tasks Claimed", value: count(boards.claimed) },
        { label: "Oldest Pending Task", value: whenOrNever(boards.oldest_pending_at) },
      ]}
    >
      <Figure lead label="Reads Done" value={count(sum("done"))} />
      <Figure label="Reads Failed" value={count(sum("failed"))} />
      <Figure label="New Jobs Seen" value={count(sum("new_jobs"))} />
      <Figure
        label="Failing Boards"
        value={count(boards.failing)}
        unit={`of ${count(boards.boards)}`}
      />
    </Now>
  );
}
