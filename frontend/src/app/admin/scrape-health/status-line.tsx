import {
  BriefcaseIcon,
  ClockCounterClockwiseIcon,
  CloudArrowDownIcon,
  HandGrabbingIcon,
  HourglassIcon,
  MoonIcon,
  PauseIcon,
  QueueIcon,
  TrayArrowDownIcon,
  WarningIcon,
  XCircleIcon,
} from "@phosphor-icons/react/ssr";

import type { ScrapeHealth } from "@/lib/fill-health";
import type { Status } from "@/lib/scrape-status";

import { count, whenET } from "../format";
import { SCRAPE_SECTIONS } from "../pages";
import { Summary } from "../summary";

/** A share as a percent with one decimal: "2.0%". */
const percent = (part: number, whole: number) =>
  whole === 0 ? "–" : `${((part / whole) * 100).toFixed(1)}%`;

/** A time in Eastern Time, or the word for none. */
const at = (iso: string | null, none: string) => (iso ? whenET(iso) : none);

/**
 * Scrape Health's summary card (KAN-879, redrawn in KAN-1010): whether the
 * scrape is running, the period's four numbers, then the facts now, the
 * boards' in one column and the tasks' in the other.
 *
 * THE FAILURE RATE COMES FIRST: the page asks whether the scrape is
 * healthy, and a share of failed reads says good or bad on its own, where
 * 31,915 reads done said nothing without a number to hold it against. The
 * failed reads themselves are its unit. Its glyph and Failing Boards' are
 * red only when there are failures.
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
    <Summary
      id={SCRAPE_SECTIONS.status.id}
      level={status.level}
      icon={status.level === "none" ? PauseIcon : undefined}
      title={status.title}
      reason={status.reason}
      figures={[
        {
          label: "Failure Rate",
          value: percent(failed, sum("done") + failed),
          unit: `${count(failed)} ${failed === 1 ? "read" : "reads"}`,
          Icon: XCircleIcon,
          danger: failed > 0,
        },
        { label: "Reads Done", value: count(sum("done")), Icon: CloudArrowDownIcon },
        { label: "New Jobs Seen", value: count(sum("new_jobs")), Icon: BriefcaseIcon },
        {
          label: "Failing Boards",
          value: count(boards.failing),
          unit: `of ${count(boards.boards)}`,
          Icon: WarningIcon,
          danger: boards.failing > 0,
        },
      ]}
      facts={[
        { label: "Last Import", value: at(data.last_import_at, "Never"), Icon: TrayArrowDownIcon },
        { label: "Stale Boards", value: count(boards.stale), Icon: ClockCounterClockwiseIcon },
        { label: "Resting Boards", value: count(boards.resting), Icon: MoonIcon },
        { label: "Tasks Pending", value: count(boards.pending), Icon: QueueIcon },
        { label: "Tasks Claimed", value: count(boards.claimed), Icon: HandGrabbingIcon },
        {
          label: "Oldest Pending Task",
          value: at(boards.oldest_pending_at, "None"),
          Icon: HourglassIcon,
        },
      ]}
    />
  );
}
