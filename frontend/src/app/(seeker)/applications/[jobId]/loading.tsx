import { Skeleton } from "@/components/shadcn/skeleton";
import { Card } from "@/components/ui/card";
import { SectionHeadingSkeleton } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";

import { BackLink } from "../../back-link";
import { SEEKER_GUTTER } from "../../gutter";
import { JobActionBar } from "../../jobs/[jobId]/action-bar";
import { JobCard } from "../../jobs/[jobId]/job-card";
import { JobHeaderSkeleton } from "../../jobs/[jobId]/job-view";
import {
  APPLICATION_COLUMNS,
  APPLICATION_HEADER,
  APPLICATION_PAGE_WIDTH,
  APPLICATION_REST,
  APPLICATION_SIDE,
  APPLICATION_STATUS,
  APPLICATION_VIEW,
} from "./page-width";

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
 * The page's own frame (./views.tsx): the action bar with Back to the
 * tracker (live), the job's header card as its own page's skeleton draws it,
 * the tabs as one bar on their rule and the open tab's first card, beside the
 * status card and the timeline. More Jobs is left out: it comes after the
 * page, and a quarter of applications have none.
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
        <div className={APPLICATION_COLUMNS} aria-hidden="true">
          <div className={APPLICATION_HEADER}>
            <JobCard as="div">
              <JobHeaderSkeleton />
            </JobCard>
          </div>
          <div className={APPLICATION_VIEW}>
            {/* Three tabs, over their rule (ui/tabs.tsx, `ruled`). */}
            <div className="border-border-subtle mb-4 border-b pb-3">
              <Skeleton className="h-9 w-80 max-w-full rounded-full" />
            </div>
            <JobCard as="div">
              <SkeletonSection rows={8} />
            </JobCard>
          </div>
          <div className={APPLICATION_SIDE}>
            <div className={APPLICATION_STATUS}>
              <Card padding="lg">
                <div className="flex h-8 items-center justify-between gap-4">
                  <SectionHeadingSkeleton />
                  <Skeleton className="h-7 w-28 rounded-full" />
                </div>
                <div className="mt-4 flex items-center gap-4">
                  <Skeleton className="rounded-card size-16 shrink-0" />
                  <div className="flex min-w-0 flex-1 flex-col gap-2">
                    <Skeleton className="h-6 w-2/3" />
                    <Skeleton className="h-4 w-full" />
                  </div>
                </div>
              </Card>
            </div>
            <div className={APPLICATION_REST}>
              <Card padding="lg">
                <SkeletonSection rows={3} />
              </Card>
            </div>
          </div>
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
