import "server-only";

import { Suspense } from "react";

import { getQueuePreview } from "../auto-apply/applications";
import { QueueCard, QueueCardSkeleton, RecentlyViewedCard } from "./feed-aside-cards";

/**
 * What the Card View's right column holds (./feed-columns.tsx, KAN-1132):
 * the student's search beside the jobs, the user's pick of three
 * (2026-12-21, over Home's profile card and a cap with no column). The Auto
 * Apply queue, since a card's Auto Apply fills it and the sidebar shows only
 * its count; then Recently Viewed, the jobs the student opened. Both pages
 * that draw the Card View pass it, the Jobs page and /search.
 *
 * It is drawn at every width and shown only where the page has the room, so
 * the queue is read on every visit; the read is the one the sidebar's count
 * makes in the same request (React's `cache`), not a second call.
 */
export function FeedAside() {
  return (
    <>
      <Suspense fallback={<QueueCardSkeleton />}>
        <Queue />
      </Suspense>
      <RecentlyViewedCard />
    </>
  );
}

async function Queue() {
  return <QueueCard initial={await getQueuePreview()} />;
}
