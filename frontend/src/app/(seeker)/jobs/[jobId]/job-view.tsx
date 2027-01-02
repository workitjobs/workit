import type { ReactNode } from "react";

import { CompanyLogo } from "@/components/company-logo";
import { TailorIcon } from "@/components/icons";
import type { JobPosting } from "@/components/job-detail/data";
import { JobDetailHeader } from "@/components/job-detail/job-detail-header";
import { AskScoutButton } from "@/components/scout/scout-buttons";
import { Skeleton } from "@/components/shadcn/skeleton";
import { buttonClasses } from "@/components/ui/button";
import IntentLink from "@/components/intent-link";
import { SectionHeading } from "@/components/ui/section-heading";
import { listBuiltResumes } from "@/lib/built-resume-actions";
import { cn } from "@/lib/cn";
import { listSentResumes } from "@/lib/sent-resume-actions";

import type { ApplicationStage } from "../../auto-apply/actions";
import { getApplicationStage } from "../../auto-apply/applications";
import { placesOf } from "../format";
import { listingFacts } from "../listing-card";
import type { Highlight } from "../data";
import { getApplied, getJobListing, getJobMatch, isApplicant, type JobListing } from "../listings";
import { MatchRail } from "../match-rail";
import { NotInterestedButton } from "../not-interested-button";
import { SaveJobButton } from "../save-job-button";
import { factText } from "../to-posting";
import { ApplySplitButton } from "../apply-split-button";
import { JobMoreMenu } from "../job-more-menu";
import { ApplyButton } from "../apply-button";
import { companyFromPosting, JobDescription } from "./description";
import { CompanyTab, getCompany, type JobCompany } from "./company-tab";
import { getRequirements, KeyRequirementsCard, type Requirement } from "./key-requirements";
import { JobCard } from "./job-card";
import { AppliedNote } from "./page-actions";
import { SentNote } from "./sent-note";
import { TailorLabel } from "./tailor-label";
import { jobLogo, type LogoSrc } from "@/lib/job-logo";

/**
 * One live role as its job page draws it: the actions, the header and the
 * body (the sent and applied notes, the Key Requirements card, About the
 * Role). /jobs/[jobId] and the application's own page (/applications/[jobId],
 * KAN-256) both draw the role from here, so the two
 * look the same and cannot drift apart. ./page.tsx says what each part does.
 */
export type JobView = Awaited<ReturnType<typeof loadJobView>>;

/** A job's page width (2026-11-10): the Jobs page Cards view's column,
 *  `max-w-feed` (1008px with the gutters, 944px inside them), so the page
 *  reads as the card it was opened from, with the same edges: the action bar
 *  and the job's cards (`JobPanel`) take the whole 944px, the header beside
 *  its 240px match tile as the card's body beside its rail. It was `max-w-job` (800px) from
 *  2026-11-09 to keep the description's lines short, which left the page
 *  208px narrower than the cards (the user's call to match them), and the
 *  1440px dashboard column before that. It starts at the page's left edge,
 *  under the top bar's title, as the Cards view does (KAN-1069; it was
 *  centred, so on a wide screen the title stood far left of it). In the
 *  split view's pane the page takes the pane, with no padding of its own (the
 *  list stands 24px from it), and the job's cards fill it (KAN-1069; it stopped at
 *  736px, which left empty space beside it once the split view filled the
 *  width): only the description keeps a line of about 90 characters
 *  (./description.tsx). The job page and the application's own page share
 *  it, so the two stay identical. */
export const JOB_PAGE_WIDTH =
  "max-w-feed w-full flex-1 py-6 in-data-split:@4xl/main:max-w-none in-data-split:@4xl/main:px-0!";

/** What the application page already knows about its job from the
 *  tracker's row: its stage and when it was applied. Null when the row is
 *  missing (the page is then not found). */
export type KnownApplication = { stage: ApplicationStage | null; appliedAt: string | null } | null;

/** No built resumes read: the split view's open job (`fromList`). */
const NO_RESUMES: Promise<{ data: null }> = Promise.resolve({ data: null });

/** A job's match for the viewer, as its card's rail draws it; null for none. */
export type JobMatch = { score: number; highlights: Highlight[] } | null;

/** What the split view's list already knows about its open job (KAN-916):
 *  its score, so `/jobs/{id}/match` does not score it again. */
export type FromList = { match: JobMatch };

/**
 * Everything the job page reads, in parallel. `job` is null for one that has
 * closed (or never existed); `error` when the API can't be read.
 *
 * EVERY READ STARTS HERE, AT ONCE, the Key Requirements card's included
 * (getRequirements, which never rejects). A read a component makes for
 * itself begins only once the page has rendered it, after all of these.
 *
 * The application's own page (/applications/[jobId]) passes `application`:
 * its tracker row, read beside this one, already says the stage and when it
 * was applied, so those two reads are skipped and the row's answers taken
 * instead. It is a promise, not the row, so the tracker read and these run
 * together rather than one after the other.
 *
 * The split view's open job passes `fromList` (KAN-916), what its list row
 * already holds, and three reads go: the score is the row's (no
 * `/jobs/{id}/match`, which scored the job again, about 1 s), "Did You
 * Apply?" is offered to an applicant from the token (a listed job is never
 * applied: the feed leaves applied jobs out), and the Tailor button's label
 * comes from the tailored ids /jobs read once (./tailor-label.tsx), not a
 * second read of every built resume. 5 reads where there were 8.
 */
export async function loadJobView(
  jobId: string,
  {
    application,
    fromList,
  }: {
    application?: Promise<KnownApplication>;
    fromList?: FromList;
  } = {},
) {
  const [{ job, error }, resumes, sent, applied, stage, requirements, company, match] =
    await Promise.all([
      getJobListing(jobId),
      fromList ? NO_RESUMES : listBuiltResumes(),
      listSentResumes(),
      application
        ? application.then((known) => known && { appliedAt: known.appliedAt })
        : fromList
          ? isApplicant().then((applicant) => (applicant ? { appliedAt: null } : null))
          : getApplied(jobId),
      application ? application.then((known) => known?.stage ?? null) : getApplicationStage(jobId),
      getRequirements(jobId),
      getCompany(jobId),
      fromList ? fromList.match : getJobMatch(jobId),
    ]);
  // The sent resumes linked to this posting, newest first, so the first is
  // the last one sent. By the address's id when the posting has closed and
  // has no job: its application's page still shows them (KAN-1162).
  const sentHere = (sent.data ?? []).filter((s) => s.job_posting_id === (job?.id ?? jobId));
  return {
    job,
    error,
    stage,
    applied,
    sent: sentHere,
    tailored: resumes.data?.some((r) => r.job_posting_id === job?.id) ?? false,
    requirements,
    company,
    match,
  };
}

/** The job's buttons: Auto Apply where it can fill the form (with Apply
 *  Manually under its arrow) or Apply Now, and Tailor My Resume. What only
 *  keeps or sets the job aside sits on the company line as glyphs
 *  (JobCardActions).
 *
 *  In the header's card (the default) the main action comes first, in a row
 *  that starts at the card's left edge under the title; in the bar
 *  (`inBar`, JobBarSummary) it comes last, at the row's right end. Either
 *  way it sits at the row's outer edge, and the order on screen is the
 *  page's order, so Tab moves the way the eye does.
 *
 *  BELOW md APPLY COMES FIRST, ACROSS THE CARD (KAN-569), with Tailor
 *  across the row under it: a phone's one main action is the first thing
 *  found. The bar shows the buttons from md only. */
export function JobViewActions({
  view,
  job,
  inBar = false,
}: {
  view: JobView;
  job: JobListing;
  inBar?: boolean;
}) {
  const { stage, applied, tailored } = view;
  const tailor = (
    // Prefetched on intent only (components/intent-link.tsx): Tailor's
    // metadata reads GET /jobs/{id}, and in view this link was prefetched
    // twice per open job, two reads of a job the page had just read
    // (KAN-916).
    <IntentLink
      href={`/jobs/${encodeURIComponent(job.id)}/tailor`}
      className={buttonClasses({
        variant: "secondary",
        size: "sm",
        className: cn("shrink-0", !inBar && "max-md:grow"),
      })}
    >
      <TailorIcon className="size-4" />
      <TailorLabel jobId={job.id} tailored={tailored} />
    </IntentLink>
  );
  // One Apply where auto apply can fill the form (Greenhouse for now): Auto
  // Apply, with Apply Manually under its arrow (../apply-split-button.tsx);
  // Apply Now everywhere else.
  const apply = job.auto_apply ? (
    <ApplySplitButton
      jobId={job.id}
      title={job.title}
      company={job.company}
      applyUrl={job.apply_url}
      stage={stage}
      canMarkApplied={applied != null}
      applied={applied?.appliedAt != null}
      className={cn(!inBar && "max-md:basis-full max-md:*:first:grow")}
    />
  ) : (
    <ApplyButton
      jobId={job.id}
      title={job.title}
      applyUrl={job.apply_url}
      canMarkApplied={applied != null}
      applied={applied?.appliedAt != null}
      showsSent
      className={cn("shrink-0", !inBar && "max-md:basis-full")}
    />
  );
  return inBar ? (
    <>
      {tailor}
      {apply}
    </>
  ) : (
    <>
      {apply}
      {tailor}
    </>
  );
}

/** What the bar over the job shows once the header's buttons have scrolled
 *  away (./action-bar.tsx, `condensed`): the employer's logo, the title and
 *  the company, then the same buttons, so a student can act from anywhere
 *  in a long posting and still see which job the buttons are for. */
export function JobBarSummary({ view, job }: { view: JobView; job: JobListing }) {
  return (
    <>
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <CompanyLogo
          name={job.company}
          src={jobLogo(job)}
          className="text-note rounded-control size-8 shrink-0"
        />
        <div className="min-w-0">
          <p title={job.title} className="text-body text-ink truncate font-semibold">
            {job.title}
          </p>
          <p className="text-note text-ink-meta truncate">{job.company}</p>
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <JobViewActions view={view} job={job} inBar />
      </div>
    </>
  );
}

/** The job card's bare glyphs, at its top right, in the compact card's order:
 *  Ask Scout, then Not Interested on the job's own page (inert, as on the compact
 *  card) and Save. gap-4 clears each glyph's tap area. */
export function JobCardActions({
  view,
  job,
  notInterested = false,
}: {
  view: JobView;
  job: JobListing;
  notInterested?: boolean;
}) {
  return (
    <div className="flex items-center gap-4">
      <AskScoutButton id={job.id} title={job.title} company={job.company} quiet />
      {notInterested && <NotInterestedButton title={job.title} quiet />}
      <SaveJobButton jobId={job.id} title={job.title} stage={view.stage} quiet />
      <JobMoreMenu
        jobId={job.id}
        title={job.title}
        company={job.company}
        canMarkApplied={view.applied != null}
        applied={view.applied?.appliedAt != null}
      />
    </div>
  );
}

/** Who is hiring, the title and the facts, the job's header card
 *  (`JobPanel`), and beside them the match tile its card in the feed shows
 *  (`match`, 2026-11-10), at the card's 240px and in the card's own style
 *  (a grey tile, the ring over its tier and reasons), stretched to the
 *  header's height: the page reads as the card it was opened from. It was
 *  a bordered white box beside the facts alone, which left a hole under
 *  them and drew the rail a second way. No tile without a score (signed
 *  out, an empty bank), as the card then draws none either. The split
 *  view's pane shows it too (2026-11-10): it was hidden there, since the
 *  list card beside it has a score, but that small tile has no reasons and
 *  the open job read as unscored.
 *  `titleAs` is h2 beside the list on /jobs, where the bar's "Jobs" is the h1.
 *  It takes the posting (`toPosting`), not the row, since an application's
 *  page can have the tracker's facts alone. */
export function JobViewHeader({
  posting,
  logo,
  timing,
  actions,
  buttons,
  titleAs,
  match = null,
}: {
  posting: JobPosting;
  /** The employer's own logo, as on the card (`jobLogo`). */
  logo: LogoSrc;
  /** In place of the day it was posted: a closed posting's closing day. */
  timing?: ReactNode;
  actions?: ReactNode;
  /** The job's buttons (JobViewActions), inside the card. */
  buttons?: ReactNode;
  titleAs?: "h1" | "h2";
  match?: { score: number; highlights: Highlight[] } | null;
}) {
  return (
    <JobDetailHeader
      posting={posting}
      timing={timing}
      titleAs={titleAs}
      inPanel
      buttons={buttons}
      rail={
        match && (
          <MatchRail
            score={match.score}
            highlights={match.highlights}
            // The panel's padding is the tile's margin. In the split
            // view's pane too (2026-11-10): the list card's small tile
            // has no reasons, and the open job read as unscored.
            className="p-0"
          />
        )
      }
      // The employer's own logo, as on the card, at the header's 40px; its
      // initials when it has none.
      tile={
        <CompanyLogo
          name={posting.companyName}
          src={logo}
          className="text-label rounded-control size-10"
        />
      }
      actions={actions}
    />
  );
}

/** JobViewHeader while the posting loads (./loading.tsx, and the
 *  application's page's): the company line, the title, the buttons and the
 *  facts under their rule, as JobDetailHeader draws them in the panel, each a bar of
 *  its line's height, and the match tile beside them, so the panel is its
 *  own size and the page under it holds still. */
export function JobHeaderSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="@container flex flex-col gap-4 @xl:flex-row @xl:items-stretch @xl:gap-6"
    >
      <div className="flex min-w-0 flex-1 flex-col gap-4">
        <div>
          <div className="flex items-center gap-3">
            <Skeleton className="rounded-control size-10 shrink-0" />
            <Skeleton className="h-4 w-48" />
          </div>
          {/* The title's 32px lines: two below 448px of card, where nearly
              every title wraps, one above. */}
          <div className="mt-2 flex h-8 items-center">
            <Skeleton className="h-6 w-3/4" />
          </div>
          <div className="flex h-8 items-center @md:hidden">
            <Skeleton className="h-6 w-1/2" />
          </div>
        </div>
        {/* The buttons, each its sm button's 36px: Auto Apply with its
            arrow (151px), which most top matches show (45 of 50 on
            2026-12-14), then Tailor My Resume (160px). */}
        <div className="flex flex-wrap items-center gap-2">
          <Skeleton className="h-9 w-38" />
          <Skeleton className="h-9 w-40" />
        </div>
        {/* Each fact's name on its 16px line over its value's 20px one
            (components/job-detail/job-facts.tsx). */}
        <div className="border-border-subtle grid grid-cols-2 gap-x-6 gap-y-4 border-t pt-4 @md:grid-cols-3">
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="flex flex-col gap-0.5">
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
      {/* The match tile as MatchRail draws it in the panel: 240px beside the
          header from @xl, at least its height with two reasons (194px; 218px
          with three), and below @xl a row under the facts, its 48px ring
          beside the tier and two reasons (about 88px, worked out from its
          parts, not measured). Stretched to the text alone, it was 163px,
          and the tabs dropped 30 to 55px as the page landed; hidden below
          @xl, the row pushed them down as it landed (2026-12-14). */}
      <Skeleton className="rounded-card h-22 shrink-0 @xl:h-auto @xl:min-h-48.5 @xl:w-60" />
    </div>
  );
}

/**
 * The posting as a stack of cards 16px apart (the draft of 2026-12-15, after
 * Glassdoor's): the header's card (JobViewHeader), the Overview and Company
 * tabs on their rule under it, then the open tab's cards (the Overview's
 * sections, JobViewBody, or the Company tab's). The gaps say where
 * one section ends, and the eye can drop to the one it wants.
 *
 * From 2026-11-10 it was one white panel, after Jobright's, its parts under
 * rules across it: three cards before that, a header with its rail and two
 * narrower cards under it that stopped where the rail started, left an empty
 * column down the page's right side. These run the header's whole width.
 */
export function JobPanel({
  header,
  tabs,
  children,
  className,
}: {
  /** None on the application's page, whose status card comes between the
   *  two on a phone (applications/[jobId]/views.tsx). */
  header?: ReactNode;
  /** The job's Overview and Company (./job-tabs), under the header's card,
   *  over the cards they switch. */
  tabs?: ReactNode;
  /** The open tab's cards (JobCard). */
  children?: ReactNode;
  className?: string;
}) {
  return (
    <article className={cn("flex flex-col gap-4", className)}>
      {header && <JobCard as="div">{header}</JobCard>}
      {/* The tabs head what they switch: on the page's ground under the
          header's card, ruled, 24px under it and 16px over the open tab's
          first card, so they sit nearer what they change. At the card's
          foot (the draft of 2026-12-15) they read as part of the header,
          which no tab changes. */}
      {tabs && <div className={cn(header && "mt-2")}>{tabs}</div>}
      {children}
    </article>
  );
}

/** Under the header, a card each: what was sent and when it was applied
 *  to, the Key Requirements, and About the Role's sections (./description).
 *  `tracked` leaves the two notes out: the application's page (KAN-256),
 *  where what was sent has its own tab and when is on the timeline. */
export function JobViewBody({
  view,
  job,
  tracked = false,
  requirements = view.requirements,
  closed = false,
}: {
  view: JobView;
  job: JobListing;
  tracked?: boolean;
  /** A closed posting's, from the student's application: the Jobs page has
   *  none to read them from. */
  requirements?: Requirement[];
  /** The posting has closed: its text shows with no link to its page. */
  closed?: boolean;
}) {
  const { sent, applied } = view;
  const lastSent = sent[0];
  const places = placesOf(job.location_label ?? job.location);
  const notes = !tracked && (lastSent || applied?.appliedAt);

  return (
    <>
      {notes && (
        <JobCard as="div" className="[&>p:first-child]:mt-0">
          {lastSent && <SentNote name={lastSent.name} at={lastSent.created_at} />}
          {applied?.appliedAt && <AppliedNote at={applied.appliedAt} />}
        </JobCard>
      )}
      <KeyRequirementsCard
        requirements={requirements}
        minYearsExperience={job.min_years_experience}
      />

      {/* Its title is for screen readers: the tab names it, and
          the description's own 20px section headings (description.tsx)
          carry it on screen, as Jobright's do. Each of its sections is a
          card of its own. */}
      <section aria-label="About the Role" className="flex flex-col gap-4">
        <SectionHeading className="sr-only">About the Role</SectionHeading>
        {job.description ? (
          <JobDescription
            text={job.description}
            company={job.company}
            applyUrl={closed ? null : job.apply_url}
            pay={factText(listingFacts(job).salary) || null}
            // The card names one place and how many more; here, all of them.
            lead={
              places.length > 1 && (
                <p className="text-ink text-base">
                  {closed ? "Listed in" : "Open in"} {places.join(" · ")}.
                </p>
              )
            }
          />
        ) : (
          <JobCard>
            <h3 className="text-title text-ink">About the Role</h3>
            <p className="text-body text-ink-meta mt-3">
              This posting has no description here. Apply Now opens it on {job.company}&apos;s site.
            </p>
          </JobCard>
        )}
      </section>
    </>
  );
}

/** The Company tab's card: the employer's brief, and what the posting says
 *  about it. */
export function JobViewCompany({
  name,
  company,
  description,
}: {
  name: string;
  company: JobCompany | null;
  description: string | null | undefined;
}) {
  return (
    <JobCard as="div">
      <CompanyTab
        name={name}
        company={company}
        about={description ? companyFromPosting(description, name) : null}
      />
    </JobCard>
  );
}
