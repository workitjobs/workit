import { PauseIcon } from "@phosphor-icons/react/ssr";

import type { ScrapeHealth } from "@/lib/fill-health";
import type { Status } from "@/lib/scrape-status";

import { count, when } from "../format";
import { Figure, Now } from "../now";
import { SCRAPE_SECTIONS } from "../pages";

/** A share as a percent with one decimal: "2.0%". */
export const percent = (part: number, whole: number) =>
  whole === 0 ? "–" : `${((part / whole) * 100).toFixed(1)}%`;

/** The period's sums the opening shows: reads done and failed, and new jobs. */
export function sumsOf(data: ScrapeHealth) {
  const sum = (key: "done" | "failed" | "new_jobs") => data.days.reduce((n, d) => n + d[key], 0);
  return { done: sum("done"), failed: sum("failed"), newJobs: sum("new_jobs") };
}

/** The worker's and the queue's facts now, as label and value. */
export function factsOf(data: ScrapeHealth) {
  const { boards } = data;
  return {
    lastImport: data.last_import_at ? `${when(data.last_import_at)} UTC` : "Never",
    stale: count(boards.stale),
    resting: count(boards.resting),
    pending: count(boards.pending),
    claimed: count(boards.claimed),
    oldest: boards.oldest_pending_at ? `${when(boards.oldest_pending_at)} UTC` : "None",
  };
}

/**
 * Scrape Health's opening (KAN-879, redrawn in KAN-1010): whether the
 * scrape is running, the period's numbers, and the queue's facts in
 * columns under them.
 *
 * THE FAILURE RATE LEADS: the page asks whether the scrape is healthy, and
 * a share of failed reads says good or bad on its own, where 31,915 reads
 * done said nothing without a number to hold it against. The failed reads
 * themselves sit beside it as its unit. Reads Done led until a review the
 * same day (2026-12-01).
 *
 * It was a status card with a red edge beside a box of four equal tiles,
 * and six facts in the card under a hairline: two boxes, ten numbers at
 * three sizes, and no number that led.
 *
 * A NUMBER HAS NO LINE OF WORDS UNDER IT. Each had one ("56% of all reads",
 * "43 open now"), and the user had them removed: they did not help, and
 * they read as written by a machine (2026-11-22).
 */
export function StatusLine({ status, data }: { status: Status; data: ScrapeHealth }) {
  const sum = (key: "done" | "failed" | "new_jobs") => data.days.reduce((n, d) => n + d[key], 0);
  const { boards } = data;
  const failed = sum("failed");
  return (
    <Now
      id={SCRAPE_SECTIONS.status.id}
      level={status.level}
      icon={status.level === "none" ? PauseIcon : undefined}
      title={status.title}
      reason={status.reason}
      facts={[
        {
          label: "Last Import",
          value: data.last_import_at ? `${when(data.last_import_at)} UTC` : "Never",
        },
        { label: "Stale Boards", value: count(boards.stale) },
        { label: "Resting Boards", value: count(boards.resting) },
        { label: "Tasks Pending", value: count(boards.pending) },
        { label: "Tasks Claimed", value: count(boards.claimed) },
        {
          label: "Oldest Pending Task",
          value: boards.oldest_pending_at ? `${when(boards.oldest_pending_at)} UTC` : "None",
        },
      ]}
    >
      <Figure
        lead
        label="Failure Rate"
        value={percent(failed, sum("done") + failed)}
        unit={`${count(failed)} ${failed === 1 ? "read" : "reads"}`}
      />
      <Figure label="Reads Done" value={count(sum("done"))} />
      <Figure label="New Jobs Seen" value={count(sum("new_jobs"))} />
      <Figure
        label="Failing Boards"
        value={count(boards.failing)}
        unit={`of ${count(boards.boards)}`}
      />
    </Now>
  );
}
