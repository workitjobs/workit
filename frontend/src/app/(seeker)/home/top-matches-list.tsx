"use client";

import { useSyncExternalStore } from "react";

import type { ApplicationStage } from "../auto-apply/actions";
import { stagesNow } from "../jobs/feed-stages";
import { ListingCard } from "../jobs/listing-card";
import type { JobListing } from "../jobs/listings";
import { readStageChanges, subscribeStageChanges } from "../jobs/shown-list";
import { cn } from "@/lib/cn";

import { SectionHeader } from "./section-header";
import { LIST_SCROLL, SHOWN, TOP_MATCHES_LINK } from "./top-matches-frame";

/**
 * Top Matches' heading and cards (KAN-342).
 *
 * Each match is the Jobs page's own (KAN-1107)
 * card (../jobs/listing-card.tsx, `ListingCard`): its Save and more menu,
 * Auto Apply in the brand's violet, Tailor My Resume, the six facts and the
 * match tile with its reasons, under the section's heading on the page
 * ground, as the Jobs page's Cards view stands. From @5xl/main all twelve
 * scroll inside the section under its heading; below it the first SHOWN show and the page scrolls.
 * View All opens the Jobs page in Best Match order, the same list.
 *
 * Until then each match was a row of its own in one tile (KAN-1030): the
 * compact card's line, a ring pill with its tier, and a quiet white Auto
 * Apply, so five violet buttons would not make a wall. On 2026-12-19 a
 * Tracker-style trial added a heading row and a column per fact; the user
 * found it half a table and half a feed of cards, and the white Auto Apply
 * unlike every other. A job that can be acted on is drawn one way: the
 * Jobs page's card.
 *
 * Each card's stage is the server's, with the seeker's changes since
 * `drawnAt` laid over it (../jobs/feed-stages, as the Jobs page does), so a
 * job queued or saved from its card keeps that stage when the list draws
 * again.
 */
export function TopMatchesList({
  jobs,
  stages,
  tailored,
  canMarkApplied,
  drawnAt,
}: {
  jobs: JobListing[];
  /** The seeker's stage for each job they have one for. */
  stages: Record<string, ApplicationStage>;
  /** The jobs with a tailored resume, for each card's Tailored chip. */
  tailored: string[];
  canMarkApplied: boolean;
  /** When the server read the stages (ms since the epoch). */
  drawnAt: number;
}) {
  // Each job's stage as of now: the server's, with the seeker's changes since.
  const changes = useSyncExternalStore(subscribeStageChanges, readStageChanges, () => null);
  const now = stagesNow(
    Object.fromEntries(jobs.map((job) => [job.id, stages[job.id] ?? null])),
    changes,
    drawnAt,
  );
  const tailoredIds = new Set(tailored);

  return (
    <>
      <SectionHeader id="top-matches" title="Top Matches" link={TOP_MATCHES_LINK} />
      <ul aria-label="Top Matches" className={cn("mt-4 flex flex-col gap-4", LIST_SCROLL)}>
        {jobs.map((job, i) => (
          // The cards rise in as the scores arrive, 50ms apart, as the
          // Jobs page's do. Past SHOWN they show only where the list
          // scrolls.
          <li
            key={job.id}
            style={{ animationDelay: `${Math.min(i, SHOWN) * 50}ms` }}
            className={cn("animate-rise", i >= SHOWN && "hidden @5xl/main:block")}
          >
            <ListingCard
              job={job}
              stage={now[job.id] ?? null}
              tailored={tailoredIds.has(job.id)}
              canMarkApplied={canMarkApplied}
            />
          </li>
        ))}
      </ul>
    </>
  );
}
