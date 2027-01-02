/**
 * The Jobs page's two views (KAN-519): the large cards, or the split view, a
 * list of compact cards beside the open job. The choice is a cookie, so the
 * server draws the chosen view with no flash of the other; it stays with the
 * browser, as Key Requirements' folded state does. Its own module because the
 * server's read, the browser's store (./view-store) and the switch all need
 * these.
 */
export type JobsView = "cards" | "split";

/**
 * Whether the Card View is shown. It is archived (the user's call,
 * 2026-12-21): its large cards never found a width that worked across
 * screens. They stretched to 1,700px on a wide one, and a column beside
 * them (KAN-1132, built and not merged) or the wider sidebar (KAN-1133)
 * only moved the stretch to another band of widths. The split view has a
 * list of a set width beside the job's pane, so it holds at every width.
 *
 * Off, every server read of the view is the split view, whatever the
 * cookie says (`readJobsView`), so an old "cards" cookie opens the split
 * view. The switch at the heading's end is hidden (./view-switch.tsx), on
 * /jobs and /search. Below `@4xl/main` the split view is the list of
 * compact cards, as before. The Card View's code, its frames and its
 * cookie stay as they are. Set this to true to bring all of it back at
 * once.
 */
export const CARD_VIEW_LIVE = false;

export const JOBS_VIEW_COOKIE = "workit-jobs-view";

/** How long the choice is kept: a year, renewed by every switch. */
export const JOBS_VIEW_MAX_AGE = 60 * 60 * 24 * 365;

/** A cookie value as a view: anything but "split" is the cards, while the
 *  Card View is shown; the split view always, while it is archived. */
export function readJobsView(value: string | undefined | null): JobsView {
  if (!CARD_VIEW_LIVE) return "split";
  return value === "split" ? "split" : "cards";
}
