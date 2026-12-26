/**
 * The Resumes tab's two layouts (KAN-766): the table after the Tracker's,
 * or the grid of first pages, after Google Drive's and Simplify's. The
 * choice is a cookie, so the server draws the chosen layout with no flash
 * of the other, as the Jobs page's view is (../jobs/view.ts); the loading
 * frame reads it too ((list)/loading.tsx). Its own module, with no client
 * code, because the action, the server's reads and the switch all need
 * these: a constant a server file takes from a "use client" module arrives
 * as a client reference, not its value.
 */
export type ResumesLayout = "list" | "grid";

/**
 * Whether the Grid View is shown. It is archived (the user's call,
 * 2026-12-25): Cover Letters beside it is a table only, so the switch came
 * and went between Documents' two tabs, and the table says more of each
 * resume in less room.
 *
 * Off, every server read of the layout is the table, whatever the cookie
 * says (`readResumesLayout`), so an old "grid" cookie opens the table, and
 * the switch is not drawn (./built-resumes.tsx, (list)/loading.tsx). The
 * grid's code, its frame and its cookie stay as they are, as the Jobs
 * page's Card View does (`CARD_VIEW_LIVE`, ../jobs/view.ts). Set this to
 * true to bring all of it back at once.
 */
export const GRID_VIEW_LIVE: boolean = false;

export const RESUMES_LAYOUT_COOKIE = "workit-resumes-layout";

/** The cookie's layout: the grid only when it says so and the Grid View is
 *  shown; the table always, while it is archived. */
export function readResumesLayout(value: string | undefined): ResumesLayout {
  if (!GRID_VIEW_LIVE) return "list";
  return value === "grid" ? "grid" : "list";
}

/** The grid's columns: two, then four from `@3xl` of the page's column. */
export const RESUME_GRID = "grid grid-cols-2 gap-4 @3xl:grid-cols-4";

/** A grid card's picture's shape: the top of the page, not all of it
 *  (`ResumeThumbnail`). */
export const THUMBNAIL_RATIO = "4 / 3";
