import { FILL_WITH_SCOUT_LIVE } from "@/components/scout/live";
import { Skeleton } from "@/components/shadcn/skeleton";
import { Card } from "@/components/ui/card";
import { SectionHeadingSkeleton } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";

import { SEEKER_GUTTER } from "../gutter";
import { RESUMES_SEARCH, ResumesHeader } from "../resumes/header";

/**
 * Experiences while the bank loads (KAN-561): the page's frame (./page.tsx),
 * then the toolbar (the search, Fill With Scout while it is offered,
 * `FILL_WITH_SCOUT_LIVE`, Add Experience, the resume filter), the side
 * menu, or the section links where the page is too narrow for it, and the
 * first sections (./bank-screen.tsx), as bars in their real places, so
 * nothing moves as the page lands.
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
              <Skeleton aria-hidden="true" className="h-9 w-40 @max-lg/main:hidden" />
            </>
          }
        />
        <Skeleton aria-hidden="true" className="h-9 w-44" />
        <div
          role="status"
          className="flex flex-col gap-4 @4xl/main:grid @4xl/main:grid-cols-[15rem_minmax(0,1fr)] @4xl/main:items-start @4xl/main:gap-8"
        >
          <span className="sr-only">Loading your experiences</span>
          <div aria-hidden="true" className="hidden flex-col gap-1 @4xl/main:flex">
            {Array.from({ length: 7 }, (_, i) => (
              <Skeleton key={i} className="h-10" />
            ))}
          </div>
          <div aria-hidden="true" className="flex flex-wrap gap-2 px-1 @4xl/main:hidden">
            {Array.from({ length: 5 }, (_, i) => (
              <Skeleton key={i} className="h-8 w-24 rounded-full" />
            ))}
          </div>
          <div className="flex flex-col gap-4">
            {Array.from({ length: 2 }, (_, i) => (
              <Card key={i} aria-hidden="true">
                <SectionHeadingSkeleton />
                {Array.from({ length: 2 }, (_, j) => (
                  <div key={j} className="mt-4 flex flex-col gap-2 pl-6">
                    <Skeleton className="h-4 w-64 max-w-full" />
                    <Skeleton className="h-3.5 w-40" />
                    <Skeleton className="h-3.5 w-full" />
                    <Skeleton className="h-3.5 w-5/6" />
                  </div>
                ))}
              </Card>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
