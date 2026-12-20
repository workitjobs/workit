import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/cn";

import { SEEKER_GUTTER } from "../gutter";
import { FillHeight } from "./fill-height";
import { RangeSwitch } from "./range-switch";

/**
 * Home's frame: the page's width and gutters, the range switch, the numbers'
 * grid and Top Matches, with the right rail beside them (KAN-1107:
 * Activity was full width under Top Matches). The greeting is in the top bar
 * (../layout.tsx). The page (./page.tsx) fills it with what it read and
 * ./loading.tsx with skeletons, so the two are one layout by construction:
 * the loading state is replaced by the page without a pixel moving, which
 * two copies of this markup would not keep for long.
 *
 * Every seeker page's spacing (KAN-821): 24px under the bar (`py-6`) and
 * 24px between groups (`gap-6`), set here once, so a card passes no margin
 * of its own. Home was 20px under the bar, 20px to the numbers and 16px
 * between cards, so the page jumped against the others in the sidebar.
 */
export function HomeFrame({
  installedToast,
  tiles,
  topMatches,
  rail,
}: {
  /** The extension's one-time "installed" toast (./installed-toast.tsx,
   *  KAN-864); draws nothing itself, so ./loading.tsx passes none. */
  installedToast?: ReactNode;
  /** The four numbers, each a cell of the grid. */
  tiles: ReactNode;
  topMatches: ReactNode;
  /** The right rail, the student
   *  as My Profile showed them and their Activity (./rail.tsx), each card an
   *  item of the rail. */
  rail: ReactNode;
}) {
  return (
    <div className={cn("max-w-dashboard mx-auto w-full flex-1 py-6", SEEKER_GUTTER)}>
      {installedToast}

      {/* Two columns from
          @5xl/main, the search on the left and the student on the right,
          21rem, the width Profile's cards read well at; below it the rail
          follows the search, two cards a row from @3xl/main. Activity
          stood full width under Top Matches, and Profile was a page of
          its own. */}
      {/* From @5xl/main the
          two columns run down to the page's foot (`--fill-height`, never
          under 32rem), so the page itself does not scroll: Top Matches'
          cards scroll inside their section (./top-matches-list.tsx) and
          the rail inside itself when it is taller than the screen. The
          user's ask: the whole page scrolled to reach the next match, and
          the numbers and the rail left with it. Below @5xl/main the rail
          stands under Top Matches and the page scrolls as one, since a box
          that scrolls inside a scrolling page traps the swipe (KAN-828). */}
      <FillHeight className="grid items-start gap-6 @5xl/main:h-[max(32rem,var(--fill-height,100svh))] @5xl/main:grid-cols-[minmax(0,1fr)_21rem] @5xl/main:grid-rows-[minmax(0,1fr)] @5xl/main:items-stretch">
        <div className="flex min-w-0 flex-col gap-6 @5xl/main:min-h-0">
          <header className="flex justify-end">
            {/* Find Jobs sat beside it until KAN-261: the sidebar's Jobs row and
                the Excellent Matches tile already lead there. */}
            <RangeSwitch />
          </header>

          {/* The four numbers are cells of
              one card, a hairline between each (the grid's 1px gaps over the
              hairline's grey), two by two below @4xl/main. They were four
              tiles 16px apart. */}
          {/* The card the job cards
              under it are, 10px corners and no shadow, where it was Home's
              20px tile: three card looks stood on one page. */}
          <Card padding="none" elevated={false} className="overflow-hidden">
            <div className="bg-border-subtle grid grid-cols-2 gap-px @4xl/main:grid-cols-4">
              {tiles}
            </div>
          </Card>

          {topMatches}
        </div>

        {/* The 4px of padding, taken back by the margin, is the cards'
            shadow's room, which a box that scrolls would clip. */}
        <aside
          aria-label="You"
          className="grid min-w-0 content-start gap-4 @3xl/main:grid-cols-2 @5xl/main:-m-1 @5xl/main:min-h-0 @5xl/main:grid-cols-1 @5xl/main:overflow-y-auto @5xl/main:overscroll-contain @5xl/main:p-1"
        >
          {rail}
        </aside>
      </FillHeight>
    </div>
  );
}
