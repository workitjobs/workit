/** An application's page (./page.tsx, ./loading.tsx) fills the width, as
 *  Home and the tracker's list do. It stopped at 1280px until 2026-12-25,
 *  which left 400px bare on a 1920px window. */
export const APPLICATION_PAGE_WIDTH = "max-w-dashboard w-full flex-1 py-6";

/*
 * TWO COLUMNS (the user's call, 2026-12-25): the job as its own page draws
 * it, and beside it what is the student's own, its status, its timeline and
 * the company's other jobs. Never three: it was too much at once.
 *
 * The small one is Home's rail's 21rem from 1024px of page. From 1504px it is
 * 27rem, where a job card has its score's tile as on the Jobs page
 * (compact-job-card.tsx).
 *
 * BELOW 1024px IT IS ONE COLUMN, and the status comes before the tabs, since
 * it is what the page is about. The small column is then no box of its own
 * (`contents`), and each part takes its place by `order`.
 */
export const APPLICATION_COLUMNS =
  "grid gap-4 @5xl/main:grid-cols-[minmax(0,1fr)_21rem] @5xl/main:grid-rows-[auto_1fr] @5xl/main:gap-x-6 @min-[94rem]/main:grid-cols-[minmax(0,1fr)_27rem]";

/** The job's header card. */
export const APPLICATION_HEADER = "order-1 min-w-0 @5xl/main:col-start-1 @5xl/main:row-start-1";

/** The tabs and the open one, 24px under the header as on the job's page. */
export const APPLICATION_VIEW = "order-3 mt-2 min-w-0 @5xl/main:col-start-1 @5xl/main:row-start-2";

export const APPLICATION_SIDE =
  "contents @5xl/main:col-start-2 @5xl/main:row-span-2 @5xl/main:row-start-1 @5xl/main:flex @5xl/main:min-w-0 @5xl/main:flex-col @5xl/main:gap-4";

/** The small column's first part, and the rest of it. */
export const APPLICATION_STATUS = "order-2 min-w-0";
export const APPLICATION_REST = "order-4 flex min-w-0 flex-col gap-4";

/** The small column stays in view beside a long view. Stuck to the scroller's
 *  foot, at least as tall as it: a short column then holds at the top, and a
 *  tall one scrolls with the page until its own foot shows, so neither leaves
 *  a blank column and no part is out of reach. Only where the view is taller
 *  than the screen: the least height would add a scroll with nothing in it. */
export const FOLLOW =
  "@5xl/main:sticky @5xl/main:bottom-6 @5xl/main:min-h-[calc(100dvh-10.75rem)] @5xl/main:self-end";
