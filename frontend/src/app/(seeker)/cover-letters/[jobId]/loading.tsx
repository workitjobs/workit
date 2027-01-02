import { Skeleton } from "@/components/shadcn/skeleton";
import { cn } from "@/lib/cn";

import { BackLink } from "../../back-link";
import { SEEKER_GUTTER } from "../../gutter";
import { PageSkeleton } from "../../resumes/[resumeId]/pdf-pages";
import { DESK, DESK_BAR, DESK_PAGES } from "../../resumes/[resumeId]/slim-bar";

/** A letter's page while it loads: its frame (./page.tsx), Back live, as an
 *  uploaded resume's page (../../resumes/uploaded/[id]/loading.tsx). */
export default function CoverLetterLoading() {
  return (
    <div className={cn("max-w-dashboard mx-auto w-full flex-1 py-6", SEEKER_GUTTER)}>
      <BackLink parent={{ href: "/cover-letters", name: "Cover Letters" }} />
      <div role="status">
        <span className="sr-only">Loading the cover letter</span>
        <div aria-hidden="true" className="mt-4 flex h-9 items-center @3xl/main:h-10">
          <Skeleton className="h-6 w-56 max-w-full @3xl/main:h-8" />
        </div>
        <div aria-hidden="true" className={cn(DESK, "mt-3")}>
          <div className={cn(DESK_BAR, "@max-md/main:hidden")}>
            <Skeleton className="ml-auto h-7 w-28" />
          </div>
          <div className={DESK_PAGES}>
            <div className="mx-auto w-full max-w-[1224px]">
              <PageSkeleton />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
