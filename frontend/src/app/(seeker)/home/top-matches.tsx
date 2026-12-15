import { Skeleton } from "@/components/shadcn/skeleton";
import { LoadFailed } from "@/components/ui/load-failed";
import { TextLink } from "@/components/ui/text-link";

import { getApplicationStages } from "../auto-apply/applications";
import { formatPosted, placesOf } from "../jobs/format";
import { listingFacts } from "../jobs/listing-card";
import { drawnAt, isApplicant, type JobListing } from "../jobs/listings";
import { getMatches } from "./data";
import { SectionHeader } from "./section-header";
import { LIST, SHOWN, TOP_MATCHES_LINK } from "./top-matches-frame";
import { TopMatchesList, type TopMatchRow } from "./top-matches-list";
import { jobLogo } from "@/lib/job-logo";
import { Card } from "@/components/ui/card";

/**
 * Top Matches, under the headline numbers (KAN-342): the seeker's best-scoring
 * open jobs, best first, as flat rows in one tile. The scores are Best
 * Match's (`getMatches`, ./data.ts), with no score floor, unlike the Excellent Matches
 * number above: a new seeker's thin experience bank can score every job a
 * Weak Match, and their best weak ones are still where to start.
 *
 * This file reads; ./top-matches-list.tsx draws the heading and the rows. The
 * posted time and each row's facts are worked out here and handed down as
 * words, so the server's render and the browser's hydration print the same
 * thing.
 *
 * Its own <Suspense> in the page, since scoring takes a moment and the
 * numbers above should not wait; TopMatchesSkeleton holds its shape.
 *
 * THE READS START WITH THE PAGE, NOT WHEN THIS RENDERS. The page calls
 * loadTopMatches() before it awaits anything and hands the promise down. A
 * Suspense boundary only streams what is inside it; it does not start it
 * sooner. Started here, the two scoring calls waited for the page's own
 * reads (the Excellent Matches count is a full scoring pass) and only then
 * began, so Top Matches came one whole scoring call late. Both lists and
 * the Excellent Matches count now come from one call (getMatches, KAN-425),
 * which whichever starts first makes and the other shares.
 */

/**
 * Top Matches' three reads, started at once: the matches (the twelve best),
 * whether the viewer is an applicant, and the seeker's stages. The page
 * calls it before its own awaits. The API's `auto_apply` list, the twelve
 * best auto apply can fill, fed a picking mode that is gone (KAN-1030, 2026-12-06,
 * ./top-matches-list.tsx) and is unused here.
 *
 * NONE OF THE THREE MAY THROW. Each answers null, "empty", false or {} when
 * the API fails, so this promise never rejects. That matters because it is
 * started before the page awaits anything else: were the page to throw
 * first, nothing would ever await it, and a rejection here would be an
 * unhandled one. A new read added here must keep that.
 */
export function loadTopMatches() {
  // The seeker's stages beside the scores, for each row's Save and Apply,
  // as the Jobs page reads them.
  // Dated before the stages are read (../jobs/listings, drawnAt): the rows
  // lay the seeker's stage changes since over them.
  const at = drawnAt();
  return Promise.all([getMatches(), isApplicant(), getApplicationStages(), at]);
}

export type TopMatchesData = ReturnType<typeof loadTopMatches>;

export async function TopMatches({
  data,
  className,
}: {
  /** loadTopMatches(), started by the page. */
  data: TopMatchesData;
  className?: string;
}) {
  const [matches, canMarkApplied, stages, at] = await data;
  const top = matches && matches !== "empty" ? matches.top : matches;

  if (top === "empty" || top === null || top.length === 0) {
    return (
      <Card
        as="section"
        tone="tile"
        padding="lg"
        aria-labelledby="top-matches"
        className={className}
      >
        <StaticHeading />
        {top === null ? (
          <LoadFailed compact title="Your Matches Aren't Loading Right Now" className="mt-3">
            We couldn&apos;t score your jobs. Try again in a few minutes.
          </LoadFailed>
        ) : (
          <p className="text-body text-ink-meta mt-3">
            {top === "empty" ? (
              <>
                Add what you have done to your{" "}
                <TextLink href="/experiences">experience bank</TextLink>, and your best-fitting jobs
                show up here.
              </>
            ) : (
              "No open jobs to match yet. They show up here as companies post them."
            )}
          </p>
        )}
      </Card>
    );
  }

  const toRow = (job: JobListing): TopMatchRow => ({
    id: job.id,
    title: job.title,
    company: job.company,
    logoUrl: jobLogo(job),
    applyUrl: job.apply_url,
    match: job.match ?? null,
    posted: job.posted_at ? formatPosted(job.posted_at) : null,
    facts: rowFacts(job),
    autoApply: job.auto_apply,
    stage: stages[job.id] ?? null,
  });

  return (
    <Card as="section" tone="tile" padding="lg" aria-labelledby="top-matches" className={className}>
      <TopMatchesList rows={top.map(toRow)} canMarkApplied={canMarkApplied} drawnAt={at} />
    </Card>
  );
}

/** A row's facts, as the compact card reads them (../jobs/compact-job-card.tsx):
 *  where ("3 locations" for several), how, what kind, then the pay, each
 *  only where the posting states it. */
function rowFacts(job: JobListing): string[] {
  const facts = listingFacts(job);
  const places = placesOf(job.location_label ?? job.location);
  const where = places.length > 1 ? `${places.length} locations` : (places[0] ?? null);
  return [where, facts.workStyle, facts.jobType, facts.salary].filter(
    (fact): fact is string => typeof fact === "string" && fact !== "",
  );
}

/** The heading with only its way onward, where there is nothing to pick:
 *  the empty and failed states. */
function StaticHeading() {
  return (
    <div>
      <SectionHeader id="top-matches" title="Top Matches" link={TOP_MATCHES_LINK} />
      <p className="text-body text-ink-meta mt-1">Your highest-scoring jobs right now.</p>
    </div>
  );
}

/** Top Matches while the scores load: its heading over SHOWN rows in their
 *  own shape (a logo, a title line, a meta line, the buttons) and the See
 *  More rule under them, so Activity below does not jump when the jobs
 *  arrive. Below @xl/main a row's buttons take a full-width line under the
 *  text, as the real row's do (./top-matches-list.tsx); with the buttons
 *  beside the text, the skeleton stood 260px short of the list at 390px
 *  wide, and Activity jumped by that much when the jobs arrived (KAN-368). */
export function TopMatchesSkeleton({ className }: { className?: string }) {
  return (
    <Card
      as="section"
      tone="tile"
      padding="lg"
      aria-label="Top Matches"
      aria-busy="true"
      className={className}
    >
      {/* The heading's lines and View All, each a bar. */}
      <div aria-hidden="true" className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex h-[22px] items-center">
            <Skeleton className="h-4 w-28" />
          </div>
          <div className="mt-1 flex h-5 items-center">
            <Skeleton className="h-3.5 w-60 max-w-full" />
          </div>
        </div>
        <div className="flex h-[22px] items-center">
          <Skeleton className="h-3.5 w-16" />
        </div>
      </div>
      <ul aria-hidden="true" className={LIST}>
        {Array.from({ length: SHOWN }, (_, i) => (
          <li
            key={i}
            className="bg-well rounded-card flex shrink-0 flex-col gap-3 p-3 @xl/main:flex-row @xl/main:items-center"
          >
            <span className="flex min-w-0 flex-1 items-center gap-3">
              <span className="bg-panel rounded-control size-10 shrink-0 animate-pulse" />
              <span className="flex flex-1 flex-col gap-1.5">
                <span className="bg-panel h-3.5 w-2/3 animate-pulse rounded" />
                <span className="bg-panel h-3 w-1/3 animate-pulse rounded" />
                {/* The facts' own line below @xl/main, as the row's. */}
                <span className="bg-panel h-3 w-1/2 animate-pulse rounded @xl/main:hidden" />
              </span>
              {/* The match's column, its pill and its tier, against the
                  buttons. */}
              <span className="hidden shrink-0 items-center gap-2 @4xl/main:flex">
                <span className="bg-panel h-6 w-16 animate-pulse rounded-full" />
                <span className="bg-panel h-3 w-24 animate-pulse rounded" />
              </span>
            </span>
            {/* The match below @4xl/main, Save's bare bookmark, then Apply. */}
            <span className="flex shrink-0 items-center gap-3 @max-xl/main:w-full">
              <span className="bg-panel mr-auto h-6 w-16 shrink-0 animate-pulse rounded-full @md/main:w-40 @4xl/main:hidden" />
              <span className="bg-panel size-8 shrink-0 animate-pulse rounded-full" />
              <span className="bg-panel rounded-control h-9 w-38 animate-pulse @max-xl/main:flex-1" />
            </span>
          </li>
        ))}
      </ul>
      {/* The Show More strip, its 44px. */}
      <div
        aria-hidden="true"
        className="border-border-subtle -mx-5 mt-4 -mb-5 flex h-11 items-center justify-center border-t"
      >
        <Skeleton className="h-3.5 w-24" />
      </div>
    </Card>
  );
}
