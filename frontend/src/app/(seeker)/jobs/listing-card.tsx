import { CloudSlashIcon } from "@phosphor-icons/react/ssr";

import { TailorIcon } from "@/components/icons";
import IntentLink from "@/components/intent-link";
import { TailoredChip } from "@/components/tailored-chip";
import { JobPostingCard, NOT_LISTED } from "@/components/job-posting-card";
import { ONE_ROW_FACTS } from "@/components/job-detail/job-facts";
import { AskScoutButton } from "@/components/scout/scout-buttons";
import { Skeleton } from "@/components/shadcn/skeleton";
import { buttonClasses } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/cn";

import {
  formatExperienceLevel,
  formatJobType,
  formatMinYears,
  formatPlaces,
  formatPosted,
  formatSalary,
  formatWorkStyle,
  placesOf,
} from "./format";
import { hasApplied } from "../applied";
import type { ApplicationStage } from "../auto-apply/actions";
import { ApplySplitButton } from "./apply-split-button";
import { ApplyButton } from "./apply-button";
import type { JobListing } from "./listings";
import { JobMoreMenu } from "./job-more-menu";
import { MatchRail } from "./match-rail";
import { NotInterestedButton } from "./not-interested-button";
import { SaveJobButton } from "./save-job-button";
import { jobLogo } from "@/lib/job-logo";

/* The live feed's card, and the two states that stand in for a list of them.
 * Shared by /jobs and /search, so a role found by searching is the same card,
 * with the same actions, as the role in the feed: the search screen used to
 * draw its own result card, with a different logo tile, a different Save and
 * no way to apply. */

/**
 * One scraped role in the shared <JobPostingCard> shell, with the seeker-only
 * chrome around it, in the full shape the card had when it showed fixture
 * postings: six facts and the match rail.
 *
 * EVERY FACT IS A `job_postings` COLUMN, filled from the scraped row where the
 * scraper has it and marked NOT_LISTED where it does not, which the card
 * draws as an empty slot in that fact's fixed place (see JobPostingCard), so
 * every card has the schema's shape rather than whatever a board gave:
 *
 *   location_city/country  `location`, one string from the board; a remote
 *                          role with none has nothing to list, so it is left
 *                          out (Work Style says Remote), as on a fixture
 *   job_type               "Internship" for every internship, whatever its
 *                          hours (as Jobright shows it: one kind of
 *                          internship, not a full-time and a part-time one).
 *                          Otherwise `job_type`, when the posting states it,
 *                          or the scraper's Full-Time for a silent new-grad
 *                          role: how the job is set up (Full-Time,
 *                          Part-Time, Contract)
 *   salary_*               `salary_*`, when the posting states pay
 *   work_style             `work_style`, when the board states it
 *   experience_level       `experience_level`, always: the scraper keeps
 *                          internship and new-grad roles only. Not listed
 *                          for a job a student added from its form
 *                          (KAN-515), whose page names none
 *   min_years_experience   `min_years_experience`, when the posting asks
 *                          for some; an internship shows `start_term` as
 *                          its own fact instead, since nobody asks an
 *                          intern for years
 *   uploaded_at            `posted_at`, when the board dated it
 *
 * The match rail shows the role's score and highlights in the Best
 * Match order, which scores against the seeker's resume, and its placeholder
 * (score null) everywhere else.
 * The card opens the role's own page, /jobs/[jobId] (KAN-73), which shows
 * its description; Apply Now opens the page's own Apply dialog (./apply-button,
 * KAN-290). Tailor
 * My Resume is the page's own button (KAN-241): it opens Tailor for this
 * role, and reads "Tailored Resume" once the seeker has one for it, with a
 * Tailored chip by the posting's age (KAN-217).
 */
export function ListingCard({
  job,
  stage,
  tailored,
  canMarkApplied,
  onApplied,
}: {
  job: JobListing;
  /** The seeker's application for it, for its Save and Auto Apply buttons;
   *  null: none. */
  stage: ApplicationStage | null;
  /** Whether the seeker has a resume tailored to it, for its Tailor button. */
  tailored: boolean;
  /** An applicant account, which Apply Now's dialog may ask "Did You
   *  Apply?". A company account can open /jobs too, and is never asked. */
  canMarkApplied: boolean;
  /** Takes the card off its list once the job is marked applied. */
  onApplied?: () => void;
}) {
  return (
    <JobPostingCard
      job={{
        company: job.company,
        logoUrl: jobLogo(job),
        title: job.title,
        titleHref: `/jobs/${job.id}`,
        timing: job.posted_at ? formatPosted(job.posted_at) : NOT_LISTED,
        ...listingFacts(job),
      }}
      // The card's top right: Not Interested (while it is live) and Save, as
      // bare glyphs on the white card, then "⋯" with Already Applied? and
      // Share (./job-more-menu). Save sat in the action row beside Tailor
      // and Apply until 2026-11-09; the user wanted the quick verdicts apart
      // from the steps toward applying.
      headerAction={
        <div className="flex items-center gap-4">
          <AskScoutButton id={job.id} title={job.title} company={job.company} quiet />
          <NotInterestedButton title={job.title} quiet />
          <SaveJobButton jobId={job.id} title={job.title} stage={stage} quiet />
          <JobMoreMenu
            jobId={job.id}
            title={job.title}
            company={job.company}
            canMarkApplied={canMarkApplied}
            applied={hasApplied(stage)}
            onApplied={onApplied}
          />
        </div>
      }
      // The card's padding is the tile's margin, as in the job's header. On
      // a wide card the tile is a row, so the body's one row of facts sets
      // the card's height.
      rail={
        <MatchRail
          score={job.match ?? null}
          highlights={job.highlights ?? []}
          rowWhenWide
          className="p-0"
        />
      }
      // A tailored job is saved, so it is rarely here: one auto apply holds
      // stays on the feed (./feed-stages), and the chip says it has a resume.
      // After the posting's age: Tailored once the job has a tailored
      // resume. No Auto Apply chip (KAN-1028): Auto Apply fills
      // about 9 in 10 scraped jobs, so it marked nearly every card, and the
      // card's own Auto Apply button already says which jobs take it.
      marks={tailored && <TailoredChip />}
      /* The job header's buttons, in its order (JobViewActions in
         ./[jobId]/job-view.tsx, 2026-12-15): the way to apply first, then
         Tailor My Resume, under the title, so the eye and the Tab key meet
         the main action first. Until 2026-12-16 they were a ruled row at
         the card's foot, right-aligned, Tailor first.
         UNDER 448px OF CARD THE APPLY BUTTON RUNS ACROSS IT, with Tailor
         filling the row under it (KAN-569's order, as the header's below
         md): a phone's one main action is the first thing found. The card
         measures itself, so the break follows the card, not the window. */
      actions={
        <>
          {/* The job posting page's own dialog (KAN-290): which resume to
              send, then "Did You Apply?". No new-tab glyph: the button opens
              the dialog, and the dialog's links to the employer carry it.
              An applied job is already gone from the seeker's feed. */}
          {/* One Apply where auto apply can fill the form (every hiring
              system in backend/app/auto_apply/hosts.py): Auto Apply, with
              Apply Manually under its arrow (./apply-split-button.tsx);
              Apply Now everywhere else. */}
          {job.auto_apply ? (
            <ApplySplitButton
              jobId={job.id}
              title={job.title}
              company={job.company}
              applyUrl={job.apply_url}
              stage={stage}
              canMarkApplied={canMarkApplied}
              applied={hasApplied(stage)}
              onApplied={onApplied}
              className="@max-md:basis-full @max-md:*:first:grow"
            />
          ) : (
            <ApplyButton
              jobId={job.id}
              title={job.title}
              applyUrl={job.apply_url}
              canMarkApplied={canMarkApplied}
              applied={hasApplied(stage)}
              onApplied={onApplied}
              className="shrink-0 @max-md:basis-full"
            />
          )}
          {/* On intent only, as every signed-in link (components/intent-link):
              Tailor's metadata reads GET /jobs/{id}, so five cards in view
              cost five API calls on every filter change (KAN-916). */}
          <IntentLink
            href={`/jobs/${encodeURIComponent(job.id)}/tailor`}
            className={buttonClasses({
              variant: "secondary",
              size: "sm",
              className: "shrink-0 @max-md:grow",
            })}
          >
            <TailorIcon className="size-4" />
            {tailored ? "Tailored Resume" : "Tailor My Resume"}
          </IntentLink>
        </>
      }
    />
  );
}

/** A scraped role's six facts as the card prints them, NOT_LISTED where the
 *  posting doesn't say. Shared with the role's own page (/jobs/[jobId]), so
 *  the page and its card never describe one job two ways. */
export function listingFacts(job: JobListing) {
  return {
    // The import's label where it placed a US city ("San Francisco, CA" for
    // "SF"), else the board's text tidied ("Philadelphia, PA"); several read
    // "Bellevue, WA +2 more", and the job posting's page lists every place.
    location:
      formatPlaces(job.location_label ?? job.location) ??
      (job.work_style === "remote" ? null : NOT_LISTED),
    // Every place, for "+N more" to open (components/places-value.tsx).
    places: placesOf(job.location_label ?? job.location),
    jobType: job.job_type ? formatJobType(job.job_type) : NOT_LISTED,
    salary: salary(job),
    workStyle: job.work_style ? formatWorkStyle(job.work_style) : NOT_LISTED,
    experienceLevel: job.experience_level
      ? formatExperienceLevel(job.experience_level)
      : NOT_LISTED,
    ...yearsOrStart(job),
  };
}

/** An internship shows when it starts; any other role its minimum years. */
function yearsOrStart(job: JobListing) {
  if (job.job_type === "internship") {
    return {
      minYearsExperience: null,
      startTerm: job.start_term ?? NOT_LISTED,
    };
  }
  return {
    minYearsExperience:
      job.min_years_experience != null ? formatMinYears(job.min_years_experience) : NOT_LISTED,
  };
}

function salary(job: JobListing) {
  if (!job.salary_currency || !job.salary_period) return NOT_LISTED;
  return formatSalary({
    salary: job.salary ?? undefined,
    salaryMin: job.salary_min ?? undefined,
    salaryMax: job.salary_max ?? undefined,
    salaryCurrency: job.salary_currency,
    salaryPeriod: job.salary_period,
  });
}

/**
 * A list's place while the feed loads: four cards (`count`; Home's Top
 * Matches draws its own number) in the listing card's own
 * shape (components/job-posting-card.tsx), each part a bar of its line's
 * height: the 40px logo beside the company line, the title, the buttons at
 * their widths (Auto Apply with its arrow, 151px, which most cards show,
 * then Tailor My Resume, 160px), each fact's name over its value under the
 * rule, and the match tile beside it all from 576px of card, a row under
 * the facts below that, as `MatchRail` draws it. It is nested as the card is
 * (a card container, the header's row, the facts' own container), so its
 * parts break at the same widths. Stated once for a screen reader; the
 * shapes themselves are hidden.
 *
 * It drew the card of November until 2026-12-14, then the mock cards'
 * layout until the card took the job header's (2026-12-16). A change to the
 * card changes this in the same change.
 */
export function ListingsSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div role="status" className="mt-4">
      <span className="sr-only">Loading jobs</span>
      <ul aria-hidden="true" className="flex flex-col gap-4">
        {Array.from({ length: count }, (_, index) => (
          <li key={index}>
            <Card padding="lg" elevated={false} className="@container">
              <div className="flex flex-col gap-4 @xl:flex-row @xl:items-stretch @xl:gap-6">
                <div className="flex min-w-0 flex-1 flex-col gap-4">
                  <div>
                    <div className="flex items-center gap-3">
                      <Skeleton className="rounded-control size-10 shrink-0" />
                      <Skeleton className="h-4 w-48" />
                    </div>
                    {/* The title's 28px line: two under 448px of card, where
                        it may wrap, one above. */}
                    <div className="mt-2 flex h-7 items-center">
                      <Skeleton className="h-5 w-2/3" />
                    </div>
                    <div className="flex h-7 items-center @md:hidden">
                      <Skeleton className="h-5 w-1/2" />
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Skeleton className="h-9 w-38" />
                    <Skeleton className="h-9 w-40" />
                  </div>
                  {/* Each fact's name on its 16px line over its value's 20px
                      one (components/job-detail/job-facts.tsx). */}
                  <div className="border-border-subtle @container border-t pt-4">
                    {/* One row of six once they have 800px, in the facts'
                        own column sizes. */}
                    <div
                      className={cn(
                        "grid grid-cols-2 gap-x-6 gap-y-4 @md:grid-cols-3",
                        ONE_ROW_FACTS,
                      )}
                    >
                      {Array.from({ length: 6 }, (_, fact) => (
                        <div key={fact} className="flex flex-col gap-0.5">
                          <div className="flex h-4 items-center">
                            <Skeleton className="h-3 w-16" />
                          </div>
                          <div className="flex h-5 items-center">
                            <Skeleton className="h-4 w-4/5" />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
                {/* The match tile: beside the card's whole height from @xl,
                    320px wide from @5xl, a row about 88px tall under the
                    facts below @xl. */}
                <Skeleton className="rounded-card h-22 shrink-0 @xl:h-auto @xl:w-60 @5xl:w-80" />
              </div>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * What a list shows when the feed did not load. `retryHref` is the page's own
 * URL, query and all, so Try Again reloads the screen the seeker was on.
 */
export function ListingsError({ error, retryHref }: { error: string; retryHref: string }) {
  return (
    <EmptyState
      Icon={CloudSlashIcon}
      title="Jobs Aren't Loading Right Now"
      className="mt-4"
      /* A plain link, not <Link>: a full reload is what re-runs the fetch. */
      action={
        <a href={retryHref} className={buttonClasses({ variant: "secondary", size: "sm" })}>
          Try Again
        </a>
      }
      /* The API's own message is for whoever runs this locally ("No scraped
         jobs yet. Run `python3 -m workit_scraper`"), not for a seeker, who
         can't act on it. */
      detail={process.env.NODE_ENV === "development" ? error : undefined}
    >
      We couldn&apos;t reach the job feed. Try again in a few minutes.
    </EmptyState>
  );
}
