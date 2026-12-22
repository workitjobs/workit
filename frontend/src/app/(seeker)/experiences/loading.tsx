import { FILL_WITH_SCOUT_LIVE } from "@/components/scout/live";
import { Skeleton } from "@/components/shadcn/skeleton";
import { Card } from "@/components/ui/card";
import { SectionHeadingSkeleton } from "@/components/ui/section-heading";
import { TimelineDot } from "@/components/ui/timeline-rail";
import { cn } from "@/lib/cn";

import { SEEKER_GUTTER } from "../gutter";
import { RESUMES_SEARCH, ResumesHeader } from "../resumes/header";

/** The side menu's labels, as wide as the sections' names at 14px:
 *  Education, Work Experience, Projects, Leadership & Activities, Awards,
 *  Certifications, Skills. */
const MENU = ["w-17", "w-28", "w-14", "w-38", "w-12", "w-22", "w-9"];

/** The section links' widths below @4xl/main, glyph, name and count. */
const LINKS = ["w-29", "w-37", "w-26", "w-46", "w-24", "w-33", "w-22"];

/**
 * Experiences while the bank loads (KAN-561): the page's frame (./page.tsx),
 * then the toolbar on one row (the search, Fill With Scout while it is
 * offered, `FILL_WITH_SCOUT_LIVE`, and Add Experience at every width; it has
 * no filter row since KAN-1129), the side menu on its track, or the row of
 * section links where the page is too narrow for it, and the first two
 * sections as timelines (./bank-screen.tsx, ./timeline-entry.tsx), as bars
 * in their real places, so nothing moves as the page lands. A change to the
 * page's layout changes this file with it: it kept the resume filter's bar,
 * solid menu blocks and plain card rows for a day after the page lost them
 * (the user's catch, 2026-12-21).
 *
 * The lines are drawn still: the page's own draw in as it lands, and a
 * skeleton's that drew in too drew twice in a second.
 */
export default function ExperiencesLoading() {
  return (
    <div className={cn("max-w-dashboard mx-auto w-full flex-1 py-6", SEEKER_GUTTER)}>
      <div className="flex flex-col gap-4">
        <ResumesHeader
          view="experiences"
          search={
            <Skeleton aria-hidden="true" className={cn(RESUMES_SEARCH, "h-10 rounded-full")} />
          }
          action={
            <>
              {FILL_WITH_SCOUT_LIVE && <Skeleton aria-hidden="true" className="h-9 w-36" />}
              <Skeleton aria-hidden="true" className="h-9 w-43" />
            </>
          }
        />
        <div
          role="status"
          // pt-4: the page's menu and cards stand 16px under the toolbar's line
          className="flex flex-col gap-4 @4xl/main:grid @4xl/main:grid-cols-[15rem_minmax(0,1fr)] @4xl/main:items-start @4xl/main:gap-8 @4xl/main:pt-4"
        >
          <span className="sr-only">Loading your experiences</span>

          {/* The side menu (components/side-nav.tsx, `track`): its line, 8px
              short of the list's ends, and 36px items 16px in from it */}
          <div aria-hidden="true" className="relative hidden @4xl/main:block">
            <span className="bg-border absolute top-2 bottom-2 left-0 w-0.5 rounded-full" />
            <div className="flex flex-col gap-1">
              {MENU.map((width, i) => (
                <div key={i} className="flex h-9 items-center gap-2.5 pr-3 pl-4">
                  <Skeleton className="size-4.5 shrink-0 rounded-sm" />
                  <Skeleton className={cn("h-3.5", width)} />
                  <Skeleton className="ml-auto h-3.5 w-4" />
                </div>
              ))}
            </div>
          </div>

          {/* The section links (./section-nav.tsx): one row, cut at the edge
              as the real one scrolls sideways, never wrapped */}
          <div aria-hidden="true" className="flex gap-1 overflow-hidden @4xl/main:hidden">
            {LINKS.map((width, i) => (
              <Skeleton key={i} className={cn("rounded-control h-7.5 shrink-0", width)} />
            ))}
          </div>

          <div className="flex min-w-0 flex-col gap-4">
            {Array.from({ length: 2 }, (_, i) => (
              <Card key={i} aria-hidden="true">
                {/* The heading's row is 32px: its + and pencil */}
                <div className="flex h-8 items-center">
                  <SectionHeadingSkeleton />
                </div>
                {/* The rail as ENTRY_RAIL draws it (./timeline-entry.tsx, a
                    client module a server file cannot read values from): an
                    18px dot column, the line 26px from the top and 16px from
                    the foot */}
                <div className="relative mt-1">
                  <span className="bg-border absolute top-[26px] bottom-4 left-2 w-0.5" />
                  {Array.from({ length: 2 }, (_, j) => (
                    <div key={j} className="py-4">
                      <EntryBars school={i === 0} />
                    </div>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/** One timeline entry's lines, each bar in its line's box (`TimelineEntry`):
 *  the place beside its tile, the title, the dates, then a school's degree
 *  (the first card is Education) or two bullets, one line each (the second
 *  is Work Experience). A row folds nothing, so it has no Show More. */
function EntryBars({ school }: { school: boolean }) {
  return (
    <div className="pl-6">
      <div className="relative flex h-4 items-center gap-2 sm:h-6">
        <TimelineDot className="ring-panel bg-panel border-ink/10 absolute top-px -left-[22px] size-3.5 border-2 ring-4 sm:top-[5px]" />
        <Skeleton className="rounded-control hidden size-6 shrink-0 sm:block" />
        <Skeleton className="h-3 w-48 max-w-full" />
      </div>
      {/* The title, with the dates at its right from @xl/main up and under
          it below, as `TimelineEntry` sets them */}
      <div className="mt-1.5 flex h-5.5 items-center justify-between gap-4">
        <Skeleton className="h-4 w-64 max-w-full" />
        <Skeleton className="hidden h-3 w-32 shrink-0 @xl/main:block" />
      </div>
      <div className="mt-1 flex h-4 items-center @xl/main:hidden">
        <Skeleton className="h-3 w-36" />
      </div>
      {school ? (
        <div className="mt-1.5 flex h-5 items-center">
          <Skeleton className="h-3.5 w-52 max-w-full" />
        </div>
      ) : (
        // Two bullets of one 20px line, 4px apart, as the row's list
        <div className="mt-2 flex max-w-[68ch] flex-col gap-1 pl-5">
          <div className="flex h-5 items-center">
            <Skeleton className="h-3.5 w-full" />
          </div>
          <div className="flex h-5 items-center">
            <Skeleton className="h-3.5 w-4/6" />
          </div>
        </div>
      )}
    </div>
  );
}
