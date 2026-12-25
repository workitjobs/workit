import { Skeleton } from "@/components/shadcn/skeleton";
import { Card } from "@/components/ui/card";
import { SectionHeadingSkeleton } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";

import { BackLink } from "../../back-link";
import { SEEKER_GUTTER } from "../../gutter";
import { JobActionBar } from "../../jobs/[jobId]/action-bar";
import { APPLICATION_PAGE_WIDTH } from "./page-width";

/**
 * One application while the tracker and the job's reads land (KAN-368):
 * the page (./page.tsx) waits on the scored tracker read and on the job
 * page's loader, so a click on a tracker row or card drew nothing new until
 * both answered. Now the prefetched state below is drawn in the click's
 * next frame (../../home/loading.tsx says why only the slow pages have
 * one).
 *
 * PREFETCHING THIS ROUTE IS CHEAP ONLY BECAUSE ITS TITLE IS. A loading
 * boundary makes every visible link to it prefetch, and a prefetch renders
 * the route's head, so generateMetadata reads the job posting alone, never
 * the scored tracker (./page.tsx).
 *
 * The page's own frame (KAN-1162): the action bar with Back to the tracker
 * (live), the header's logo, title and facts line with its two controls,
 * the tabs as a bar on their rule, then the headline and the timeline
 * beside What You Sent and Job Posting, in the two columns the page takes.
 */
export default function ApplicationLoading() {
  return (
    <div className={cn(APPLICATION_PAGE_WIDTH, SEEKER_GUTTER)}>
      <JobActionBar
        back={
          <BackLink
            parent={{ href: "/applications", name: "Application Tracker" }}
            named
            className="group/back"
          />
        }
      />

      <div role="status">
        <span className="sr-only">Loading the application</span>
        <div aria-hidden="true" className="flex flex-wrap items-center gap-x-6 gap-y-4">
          <div className="flex min-w-0 flex-1 basis-80 items-center gap-4">
            <Skeleton className="rounded-card size-14 shrink-0" />
            <div className="flex min-w-0 flex-1 flex-col gap-2">
              <Skeleton className="h-7 w-72 max-w-full" />
              <Skeleton className="h-4 w-96 max-w-full" />
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Skeleton className="h-8 w-28 rounded-full" />
            <Skeleton className="h-9 w-32" />
          </div>
        </div>

        {/* The tabs (./tab-panes.tsx), ruled, as the job page's skeleton
            draws its own. */}
        <div aria-hidden="true" className="border-border-subtle mt-6 border-b pb-3">
          <Skeleton className="h-9 w-45 rounded-full" />
        </div>

        <div className="mt-4 grid gap-5 @5xl/main:grid-cols-[minmax(0,1fr)_21rem] @5xl/main:gap-6">
          <div className="flex min-w-0 flex-col gap-5">
            <Card padding="lg" aria-hidden="true">
              <div className="flex items-center gap-4">
                <Skeleton className="rounded-card size-16 shrink-0" />
                <div className="flex min-w-0 flex-1 flex-col gap-2">
                  <Skeleton className="h-6 w-2/3" />
                  <Skeleton className="h-4 w-1/2" />
                </div>
              </div>
              <div className="border-border-subtle mt-5 grid grid-cols-2 gap-2 border-t pt-4 @2xl/main:grid-cols-4">
                {[0, 1, 2, 3].map((n) => (
                  <Skeleton key={n} className="h-9" />
                ))}
              </div>
            </Card>
            <Card padding="lg" aria-hidden="true" className="flex-1">
              <SkeletonSection rows={3} />
            </Card>
          </div>
          <Card padding="none" aria-hidden="true" className="divide-border-subtle divide-y">
            <div className="p-5">
              <SkeletonSection rows={2} />
            </div>
            <div className="p-5">
              <SkeletonSection rows={3} />
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

/** A title and its lines. */
function SkeletonSection({ rows }: { rows: number }) {
  return (
    <>
      <SectionHeadingSkeleton />
      <div className="mt-4 flex flex-col gap-4">
        {Array.from({ length: rows }, (_, n) => (
          <Skeleton key={n} className="h-4 w-full" />
        ))}
      </div>
    </>
  );
}
