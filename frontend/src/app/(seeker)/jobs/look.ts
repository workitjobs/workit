/**
 * A TRIAL, NOT A SETTING: the Jobs page's split view in two looks, so the
 * team can compare them on one page (2026-12-13, after a side-by-side with
 * Glassdoor's split view). "current" is the page as it is; "new" draws three
 * changes on top of it, each a `new-look:` class (`globals.css`) beside the
 * class it overrides:
 *
 *   1. A compact card's title is 600, as `text-subtitle` sets it, not 450
 *      (./compact-job-card.tsx): it read as barely heavier than the company.
 *   2. The split view's list is flat rows under hairlines, not a stack of
 *      edged cards (./jobs-rail.tsx, SPLIT_LIST and SPLIT_ROW).
 *   3. The open job's buttons sit under its facts, Auto Apply first
 *      (./[jobId]/job-page.tsx), and the pinned bar shows them only once
 *      those have scrolled away (./[jobId]/action-bar.tsx).
 *
 * The switch is drawn in development only (./look-switch.tsx). Once the
 * team picks, the losing classes, this file, the switch and the cookie go.
 */
export type JobsLook = "current" | "new";

export const JOBS_LOOK_COOKIE = "workit-jobs-look";

/** The element whose `data-look` the `new-look:` classes read. */
export const JOBS_LOOK_ROOT = "jobs-look";

export function readJobsLook(value: string | undefined): JobsLook {
  return value === "new" ? "new" : "current";
}
