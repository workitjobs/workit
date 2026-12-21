import { Skeleton } from "@/components/shadcn/skeleton";
import { LoadFailed } from "@/components/ui/load-failed";
import { TextLink } from "@/components/ui/text-link";

import { getApplicationStages } from "../auto-apply/applications";
import { ListingsSkeleton } from "../jobs/listing-card";
import { drawnAt, getTailoredJobIds, isApplicant } from "../jobs/listings";
import { getMatches } from "./data";
import { SectionHeader } from "./section-header";
import { cn } from "@/lib/cn";
import { Card } from "@/components/ui/card";

import { SECTION_FILL, SHOWN, TOP_MATCHES_LINK } from "./top-matches-frame";
import { TopMatchesList } from "./top-matches-list";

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
  // Which jobs have a tailored
  // resume, for each card's Tailored chip, as the Jobs page reads it. It
  // answers [] on a failure, so the promise still never rejects.
  const tailored = getTailoredJobIds().catch((): string[] => []);
  return Promise.all([getMatches(), isApplicant(), getApplicationStages(), at, tailored]);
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
  const [matches, canMarkApplied, stages, at, tailored] = await data;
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

  return (
    <section aria-labelledby="top-matches" className={cn(SECTION_FILL, className)}>
      <TopMatchesList
        jobs={top}
        stages={stages}
        tailored={tailored}
        canMarkApplied={canMarkApplied}
        drawnAt={at}
      />
    </section>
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

/** Top Matches while the scores load: its heading over SHOWN of the Jobs
 *  page's own card skeletons (../jobs/listing-card.tsx), so Activity below
 *  does not jump when the jobs arrive.
 *
 *  Until KAN-1107 it drew rows of its own shape in
 *  one tile while the matches were rows. */
export function TopMatchesSkeleton({ className }: { className?: string }) {
  return (
    <section aria-label="Top Matches" aria-busy="true" className={cn(SECTION_FILL, className)}>
      <div aria-hidden="true" className="flex items-center justify-between gap-3">
        <div className="flex h-[22px] items-center">
          <Skeleton className="h-4 w-28" />
        </div>
        <div className="flex h-[22px] items-center">
          <Skeleton className="h-3.5 w-16" />
        </div>
      </div>
      <div className="@5xl/main:min-h-0 @5xl/main:flex-1 @5xl/main:overflow-hidden">
        <ListingsSkeleton count={SHOWN} />
      </div>
    </section>
  );
}
