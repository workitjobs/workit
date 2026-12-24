import type { ReactNode } from "react";

/**
 * THE CARD VIEW'S TWO COLUMNS ON A WIDE PAGE (KAN-1132): the Jobs page's
 * and /search's cards, and from 102rem of page (1632px: a 1728px window,
 * less the 88px rail and the page's 8px scroll bar) a 21rem column beside
 * them, Home's width
 * (../home/frame.tsx), with the student's search in it (./feed-aside.tsx).
 * There the cards stop at 80rem (1280px), and any room past both columns
 * stays on the right, as on a job's own page (KAN-1069: the page starts at
 * the top bar's title, never centred far from it).
 *
 * WHY 102rem. At 102rem of page the cards keep about 1200px beside the
 * column, so their six facts stay on one row and every card is 241px tall
 * (`ONE_ROW_FACTS`, from about a 1190px card). A narrower page would squeeze
 * them to two rows (295px), which is why the right column tried on
 * 2026-11-09 came out (../../../../../docs/auto_apply_in_jobs.md): from xl
 * it narrowed the cards on a 1280px window. Below 102rem there is no column
 * and the cards fill the page, as they have since 2026-12-16, so no bare
 * ground shows beside them.
 *
 * WHY A CAP AT ALL. With the page filling the width (KAN-1069) a card on a
 * 1920px window was 1760px wide: its title and buttons at the far left, its
 * match tile at the far right and its facts spread over about 1,100px. A
 * cap alone left bare ground on the right, which the user turned down on
 * 2026-12-16, so the cap comes with the column that fills that room.
 *
 * The column is sticky at the page's top padding, level with the search row,
 * so it stays in view as the cards scroll. The feed's header bleeds into the
 * gutter on its left and only into the 24px gap on its right
 * (`BESIDE_ASIDE`), or its white band and its rule would cross the column.
 * The split view has no column: it has its own list beside the open job.
 */
export function FeedColumns({ aside, children }: { aside: ReactNode; children: ReactNode }) {
  return (
    <div className="@min-[102rem]/main:grid @min-[102rem]/main:grid-cols-[minmax(0,80rem)_21rem] @min-[102rem]/main:items-start @min-[102rem]/main:gap-6">
      <div className="min-w-0">{children}</div>
      <aside
        aria-label="Your Search"
        className="hidden flex-col gap-4 @min-[102rem]/main:sticky @min-[102rem]/main:top-6 @min-[102rem]/main:flex"
      >
        {aside}
      </aside>
    </div>
  );
}

/** The feed header's right edge beside the column: into the 24px gap, not
 *  past it (`FeedHeader`'s `className`; the `!` wins over its bleed, which
 *  tailwind-merge keeps since it is a different variant). */
export const BESIDE_ASIDE = "@min-[102rem]/main:-mr-6! @min-[102rem]/main:pr-6!";
