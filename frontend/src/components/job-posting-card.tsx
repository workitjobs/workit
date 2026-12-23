import Link from "@/components/intent-link";
import type { ReactNode } from "react";

import { CompanyLogo } from "@/components/company-logo";
import IntentLink from "@/components/intent-link";
import { JobFacts, type JobFactsData } from "@/components/job-detail/job-facts";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/cn";
import type { LogoSrc } from "@/lib/job-logo";

/**
 * The job posting card a seeker sees on the Jobs page's Card View and in
 * /search's: the job's header card (`JobDetailHeader` in the panel,
 * components/job-detail/job-detail-header.tsx) as a card of the list, so a
 * card reads as the top of the job it opens (2026-12-16). Shared with the
 * company composer's Publish-step preview, so a recruiter sees the card a
 * seeker will see.
 *
 * WHAT IT TOOK FROM THE HEADER. The employer's 40px logo, its name and the
 * posting's age on one line, with the quick verdicts (Save, "⋯") at its
 * right end; the title under it; the buttons under the title, the way to
 * apply first; then, under a rule, the six facts each named, its glyph
 * before the name, over its value (`JobFacts`), a dash where the posting
 * says nothing; and the match tile beside all of it, the card's whole
 * height, from 576px of card (`rail`). Under 576px the tile is a row under
 * the facts. The cards stand 16px apart on the page's ground, as the job's
 * own cards do.
 *
 * WHAT IT HAD UNTIL 2026-12-16 (the mock cards' layout, KAN-157 to
 * KAN-1028): an 80px logo tile, the age as a green badge over the title,
 * six bare glyph-and-value facts with an empty slot where a fact was
 * missing, the buttons in a ruled row at the foot, right-aligned, Tailor
 * first, and the tile flush in a white rail at the card's edge. Once the
 * split view and the job's header changed (KAN-1067, KAN-1083), the cards
 * were the one place a job still looked that way: a student saw one card
 * in the list and another at the top of the job it opened. The age moved
 * into the company line as quiet text, as in the header and the compact
 * card: a fact about the posting, not a state to flag.
 *
 * THE WHOLE CARD OPENS THE ROLE (below). Its edge tints and its shadow
 * rises under the pointer, and the title turns brand. It does not lift: the
 * feed's heading and filters stick over the list (feed-header.tsx), and a
 * card just under them lifted into them and was cut off.
 *
 * THE TITLE IS ONE LINE, trailing off with an ellipsis, and two under 448px
 * of card, where no card stands beside it (2026-11-10). Scraped titles run
 * to 113 characters, and a title that wrapped made its card taller than the
 * ones round it. The whole title is the heading's `title`, so a hover shows
 * it. It is `text-title`, a step under the header's `text-heading`: the
 * header names the page, and a list of 26px titles shouted.
 *
 * THE TITLE AND COMPANY NAME ARE INK, NOT BRAND, turning brand only on
 * hover/focus, the same call RowLink makes for the company table's title
 * cell: a list where every title is blue has no contrast left.
 *
 * A FACT CAN BE NOT LISTED, which is not the same as null. Null means the
 * posting has nothing there (a remote role has no office location).
 * NOT_LISTED means the posting should say it but its source didn't. On the
 * card both draw a dash under the fact's name (`Missing`), which a screen
 * reader hears as "Not listed".
 *
 * Every field is a pre-formatted string, not a raw `job_postings` value: the
 * seeker feed formats real schema enums (see (seeker)/jobs/format.ts) while
 * the company composer's draft stores its select fields as the label itself
 * (see company/jobs/new/data.ts). Formatting at each call site keeps the card
 * audience-blind.
 *
 * `headerAction`, `actions` and `rail` are slots because what surrounds the
 * card differs by audience. A seeker's card carries Save and "⋯", the
 * buttons and the match tile; the composer's preview carries none of that:
 * the role is not live, so there is nothing to save, match against, or apply
 * to yet.
 */
/** A field this posting should state but whose source did not. See "A FACT
 *  CAN BE NOT LISTED" above. A plain object, not a symbol, so it survives
 *  being passed as a prop anywhere a string can. */
export const NOT_LISTED = { notListed: true } as const;
export type NotListed = typeof NOT_LISTED;

function isNotListed(value: unknown): value is NotListed {
  return typeof value === "object" && value !== null && "notListed" in value;
}

export type JobPostingCardData = {
  company: string;
  /** The company's logo; omit (or null) for its initials instead. */
  logoUrl?: LogoSrc;
  /** Omit to render the company name in the same ink without a real `<a>`
   *  under it — the composer's preview has nowhere to send a click that
   *  wouldn't abandon the draft being edited. */
  companyHref?: string;
  title: string;
  /** The posting's expanded view. Omit for a plain heading, for the same
   *  reason `companyHref` is optional. */
  titleHref?: string;
  /** "3 hours ago" — see (seeker)/jobs/format.ts's `formatPosted`.
   *  Printed after the company name. NOT_LISTED prints "Post date not
   *  listed", for a scraped role whose board never dated it. */
  timing: string | null | NotListed;
  /** Null for a fully remote posting, which has no location: `workStyle`
   *  already says "Remote". */
  location: string | null | NotListed;
  /** Every place the posting lists, where `location` names the first and
   *  "+N more": the fact then opens them all (`PlacesValue`). */
  places?: string[];
  /** NOT_LISTED for a scraped role with no job type. An internship's is
   *  "Internship" ((seeker)/jobs/listing-card.tsx); where any other posting
   *  is silent, the scraper fills Full-Time only for a new-grad role, which
   *  always is where it says (scraper/CLAUDE.md), and the rest stay empty
   *  rather than guessed. */
  jobType: string | null | NotListed;
  salary: string | null | NotListed;
  workStyle: string | null | NotListed;
  experienceLevel: string | NotListed;
  /** "3+ years", under the fact's name, Experience. Null when the role has
   *  no minimum (an internship, a new grad role). */
  minYearsExperience: string | null | NotListed;
  /** "Summer 2027", under Start Date: an internship's in place of years,
   *  since that is what a student plans around, in the same place. Omit for
   *  any other role: given at all, even as null, it takes the place of
   *  `minYearsExperience`. */
  startTerm?: string | null | NotListed;
};

/** A fact's words, or "" for one the posting does not state (`JobFacts`
 *  draws a dash). */
const text = (value: string | null | NotListed | undefined) =>
  typeof value === "string" ? value : "";

/** The card's six facts as `JobFacts` reads them, in the header's order and
 *  under its names. */
function factsOf(job: JobPostingCardData): JobFactsData {
  return {
    locationCity: text(job.location),
    places: job.places,
    jobType: text(job.jobType),
    salary: text(job.salary),
    workStyle: text(job.workStyle),
    level: text(job.experienceLevel),
    ...(job.startTerm === undefined
      ? { starts: text(job.minYearsExperience), startsLabel: "Experience" }
      : { starts: text(job.startTerm), startsLabel: "Start Date" }),
  };
}

/** Ink at rest, brand on hover, eased rather than snapped. See the note on
 *  the title and company name. */
const INK_LINK =
  "text-ink hover:text-brand focus-visible:ring-brand-ring rounded-xs transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none";

export function JobPostingCard({
  job,
  headerAction,
  actions,
  rail,
  marks,
}: {
  job: JobPostingCardData;
  /** Bare glyphs at the company line's right end: Save and "⋯". */
  headerAction?: ReactNode;
  /** The buttons under the title, the way to apply first. */
  actions?: ReactNode;
  /** The match tile (`MatchRail`, with `p-0`: the card's padding is its
   *  margin, as in the job's header). */
  rail?: ReactNode;
  /** Chips after the posting's age, about the seeker's own state with the
   *  role: the feed's Tailored (KAN-217). */
  marks?: ReactNode;
}) {
  const timing = isNotListed(job.timing) ? "Post date not listed" : job.timing;

  return (
    <Card
      as="article"
      padding="lg"
      elevated={false}
      className={cn(
        "@container",
        job.titleHref &&
          "group/card hover:border-ink-meta hover:shadow-lift ease-glide relative transition-[box-shadow,border-color] duration-200",
      )}
    >
      {/* THE WHOLE CARD OPENS THE ROLE, not only its title. This layer is
          the click target over the card; the title stays the real link that
          a keyboard and a screen reader reach, so this one is hidden from
          both. It is the card's own child rather than the title's stretched
          ::after: the facts are a size container, which would contain an
          absolute ::after inside them. The company line's glyphs, the title,
          the company and the buttons sit above it (z-2), and so does a
          place list's "+N more" (`PlacesValue`); the rest of the facts and
          the tile stay under it, so a click on them opens the role too. */}
      {job.titleHref && (
        <IntentLink
          href={job.titleHref}
          tabIndex={-1}
          aria-hidden="true"
          className="absolute inset-0 z-1"
        />
      )}
      {/* The header's own frame (JobDetailHeader in the panel): the tile
          beside the whole card, the company line to the facts, from 576px of
          card, and a row under the facts below that. */}
      <div className="flex flex-col gap-4 @xl:flex-row @xl:items-stretch @xl:gap-6">
        <div className="flex min-w-0 flex-1 flex-col gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-3">
              <CompanyLogo
                name={job.company}
                src={job.logoUrl}
                className="text-label rounded-control size-10 shrink-0"
              />

              {/* Under 448px of card the age takes its own line with no
                  dot, as in the header, rather than wrapping "ago" alone. */}
              <p className="text-label text-ink-muted min-w-0 flex-1 font-normal">
                {job.companyHref ? (
                  <Link
                    href={job.companyHref}
                    className={cn(INK_LINK, "text-subtitle relative z-2")}
                  >
                    {job.company}
                  </Link>
                ) : (
                  <span className="text-subtitle text-ink">{job.company}</span>
                )}
                {timing != null && (
                  <>
                    <span aria-hidden="true" className="text-ink-faint mx-1.5 @max-md:hidden">
                      ·
                    </span>
                    {/* "5 minutes ago" reads the clock, which moves between
                        the server render and hydration. */}
                    <span suppressHydrationWarning className="whitespace-nowrap @max-md:block">
                      {timing}
                    </span>
                  </>
                )}
                {marks && <span className="ml-2 inline-flex align-middle">{marks}</span>}
              </p>

              {/* Over the card's click layer (z-1): a glyph under it had no
                  hover, and a click on Save opened the job (2026-11-10). */}
              {headerAction && (
                <div className="relative z-2 flex shrink-0 items-center">{headerAction}</div>
              )}
            </div>

            {/* p-0.5 inside -m-0.5: room for the link's focus ring, which
                the truncation's overflow would otherwise cut, at no change of
                place (mt-1.5 plus the padding is the header's mt-2). */}
            <h3
              title={job.title}
              className="text-title text-ink -mx-0.5 mt-1.5 -mb-0.5 truncate p-0.5 @max-md:line-clamp-2 @max-md:whitespace-normal"
            >
              {job.titleHref ? (
                <IntentLink
                  href={job.titleHref}
                  className={cn(INK_LINK, "group-hover/card:text-brand relative z-2")}
                >
                  {job.title}
                </IntentLink>
              ) : (
                job.title
              )}
            </h3>
          </div>

          {actions && (
            <div className="relative z-2 flex flex-wrap items-center gap-2">{actions}</div>
          )}

          {/* Its own container, so the facts take three columns only once
              they have 448px themselves, as in the header (KAN-917). Each
              value is one line, so every card is one height. */}
          <div className="border-border-subtle @container min-w-0 border-t pt-4">
            <JobFacts posting={factsOf(job)} oneLine />
          </div>
        </div>

        {rail}
      </div>
    </Card>
  );
}
