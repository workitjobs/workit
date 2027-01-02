"use client";

import { useEffect, useRef, useState, useSyncExternalStore, useTransition } from "react";

import { CompanyLogo } from "@/components/company-logo";
import Link from "@/components/intent-link";
import { Skeleton } from "@/components/shadcn/skeleton";
import { Card } from "@/components/ui/card";
import { SectionHeading } from "@/components/ui/section-heading";
import { SectionLink } from "@/components/ui/section-link";
import type { LogoSrc } from "@/lib/job-logo";

import { readQueuePreview } from "../auto-apply/actions";
import type { QueuePreview } from "../auto-apply/applications";
import { formatPostedShort } from "./format";
import { readViewed, readViewedOnServer, subscribeViewed } from "./recently-viewed";
import { readStageChanges, subscribeStageChanges } from "./shown-list";

/**
 * The Card View's right column (./feed-aside.tsx, ./feed-columns.tsx,
 * KAN-1132): two small cards about the student's own search, beside the
 * jobs. Each is Home's rail card (20px of padding, the section title) with
 * rows of a 32px logo, the title and the company, as Recently Viewed under
 * the search box draws them (../search/recent-jobs.tsx).
 */
const CARD = "p-5";
const ROW =
  "hover:bg-hover focus-visible:ring-brand-ring -mx-2 flex items-center gap-3 rounded-md px-2 py-2 transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none";
const NOTE = "text-body text-ink-meta mt-2";

/** One job as a row that opens its page. */
function JobRow({
  id,
  title,
  company,
  logo,
  meta,
}: {
  id: string;
  title: string;
  company: string;
  logo: LogoSrc;
  meta?: string;
}) {
  return (
    <li>
      <Link href={`/jobs/${id}`} className={ROW}>
        <CompanyLogo
          name={company}
          src={logo}
          className="text-note rounded-control size-8 shrink-0"
        />
        <span className="min-w-0 flex-1">
          <span className="text-body text-ink block truncate font-semibold">{title}</span>
          <span className="text-note text-ink-meta block truncate">
            {meta ? `${company} · ${meta}` : company}
          </span>
        </span>
      </Link>
    </li>
  );
}

const noChanges = () => null;

/**
 * The Auto Apply queue: how many jobs wait, how many need the student, and
 * the newest three, with View All to the rest. It reads the queue again
 * when a card's Auto Apply, Save or Undo changes a stage, as the sidebar's
 * count does (../queue-badge.tsx), since none of them reloads the page.
 * `initial` is the server's read, shared with that count (React's `cache`
 * in ../auto-apply/applications.ts); null when it could not be read.
 */
export function QueueCard({ initial }: { initial: QueuePreview | null }) {
  const [queue, setQueue] = useState(initial);
  const [, startTransition] = useTransition();
  const changes = useSyncExternalStore(subscribeStageChanges, readStageChanges, noChanges);
  const first = useRef(changes);

  useEffect(() => {
    // The changes already there when the page drew are in `initial`.
    if (changes === first.current) return;
    startTransition(async () => {
      setQueue(await readQueuePreview());
    });
  }, [changes]);

  return (
    <Card as="section" padding="none" aria-labelledby="aside-queue" className={CARD}>
      <SectionHeading
        id="aside-queue"
        action={
          queue && queue.count > 0 ? (
            // Home's link words (../home/up-next.tsx): the label starts with
            // the words shown, as WCAG 2.5.3 asks.
            <SectionLink href="/auto-apply" label="View All in the Auto Apply Queue">
              View All
            </SectionLink>
          ) : undefined
        }
      >
        Auto Apply Queue
      </SectionHeading>
      {!queue ? (
        <p className={NOTE}>Your queue isn&apos;t loading right now. Try again in a few minutes.</p>
      ) : queue.count === 0 ? (
        <p className={NOTE}>No jobs waiting. Press Auto Apply on a job to add it here.</p>
      ) : (
        <>
          <p className={NOTE}>
            {queue.count === 1 ? "1 job waiting" : `${queue.count} jobs waiting`}
            {queue.needsYou > 0 &&
              ` · ${queue.needsYou} need${queue.needsYou === 1 ? "s" : ""} you`}
          </p>
          <ul className="mt-2 flex flex-col">
            {queue.newest.map((job) => (
              <JobRow key={job.id} {...job} />
            ))}
          </ul>
        </>
      )}
    </Card>
  );
}

/** The queue card while the server reads the queue. */
export function QueueCardSkeleton() {
  return (
    <Card as="section" padding="none" aria-label="Auto Apply Queue" className={CARD}>
      <Skeleton className="h-5 w-40" />
      <Skeleton className="mt-3 h-4 w-28" />
      <RowsSkeleton />
    </Card>
  );
}

function RowsSkeleton() {
  return (
    <div className="mt-3 flex flex-col gap-3" aria-hidden="true">
      {[0, 1].map((i) => (
        <div key={i} className="flex items-center gap-3">
          <Skeleton className="rounded-control size-8 shrink-0" />
          <div className="flex-1">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="mt-1.5 h-3 w-1/2" />
          </div>
        </div>
      ))}
    </div>
  );
}

const noSubscribe = () => () => {};

/**
 * Recently Viewed (KAN-1070, ./recently-viewed.ts): the last five jobs the
 * student opened, newest first, kept in this browser, as the search box
 * lists them while it is empty. The server cannot read them, so until the
 * page hydrates the card shows skeleton rows, not the empty line, which
 * would flash for a student who has opened jobs.
 */
export function RecentlyViewedCard() {
  const jobs = useSyncExternalStore(subscribeViewed, readViewed, readViewedOnServer);
  const hydrated = useSyncExternalStore(
    noSubscribe,
    () => true,
    () => false,
  );

  return (
    <Card as="section" padding="none" aria-labelledby="aside-viewed" className={CARD}>
      <SectionHeading id="aside-viewed">Recently Viewed</SectionHeading>
      {!hydrated ? (
        <RowsSkeleton />
      ) : jobs.length === 0 ? (
        <p className={NOTE}>Jobs you open show up here.</p>
      ) : (
        <ul className="mt-2 flex flex-col">
          {jobs.map((job) => (
            <JobRow
              key={job.id}
              id={job.id}
              title={job.title}
              company={job.company}
              logo={job.logo}
              meta={formatPostedShort(new Date(job.at).toISOString())}
            />
          ))}
        </ul>
      )}
    </Card>
  );
}
