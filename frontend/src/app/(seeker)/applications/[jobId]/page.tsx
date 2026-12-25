import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LoadFailed } from "@/components/ui/load-failed";
import { Section } from "@/components/ui/section";
import { apiGet } from "@/lib/api";
import { cn } from "@/lib/cn";
import { getApplicantSession } from "@/lib/session";

import { hasApplied } from "../../applied";
import type { Application as Stored } from "../../auto-apply/applications";
import { BackLink } from "../../back-link";
import { SEEKER_GUTTER } from "../../gutter";
import { INBOX_LIVE } from "../../inbox/live";
import { JobActionBar } from "../../jobs/[jobId]/action-bar";
import {
  JobBarSummary,
  JobViewActions,
  JobViewBody,
  JobCardActions,
  JobPanel,
  loadJobView,
  type KnownApplication,
} from "../../jobs/[jobId]/job-view";
import { getJobListing } from "../../jobs/listings";
import { getEmailsOnce, getNow, getTracker } from "../data";
import { AlreadyApplied } from "./already-applied";
import { ApplicationHeader } from "./application-header";
import { EmailsTab } from "./emails-tab";
import { APPLICATION_PAGE_WIDTH } from "./page-width";
import type { SentAnswer } from "./sent-answers";
import { ApplicationTabs, TabPanes } from "./tab-panes";
import type { SentAnswers } from "./what-you-sent";
import { YourApplication } from "./your-application";

/**
 * The tab's title, "<role> at <company>", from the job posting's own read,
 * which the page makes too (fetch memoization keeps the two one request).
 * It came from the scored tracker read, and once the route has a
 * loading.tsx every visible link to it prefetches its head: each tracker
 * row in view would have run a scoring pass. A closed posting has no job
 * page (`GET /jobs/{id}` is a 404), so its title comes from the seeker's one
 * application instead, read unscored, and only one the tracker lists (saved,
 * applied or after): a queued one keeps the page's own name.
 */
export async function generateMetadata({
  params,
}: PageProps<"/applications/[jobId]">): Promise<Metadata> {
  const { jobId } = await params;
  const { job, error } = await getJobListing(jobId);
  if (job) return { title: `${job.title} at ${job.company}` };
  const closed = error == null ? await getClosedApplication(jobId) : null;
  return { title: closed ? `${closed.job.title} at ${closed.job.company}` : "Application" };
}

/** The seeker's saved or applied application for a job posting that has
 *  closed, for its title (GET .../applications/{job_id}, unscored); null
 *  when there is none or it can't be read. */
async function getClosedApplication(jobId: string): Promise<Stored | null> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiGet(`/applicants/${id}/applications/${encodeURIComponent(jobId)}`, token);
    if (!res.ok) return null;
    const app = (await res.json()) as Stored;
    return app.stage === "saved" || hasApplied(app.stage) ? app : null;
  } catch {
    return null;
  }
}

/** What the application sent, as WorkIt Auto Apply kept it at the student's
 *  Submit (W11, GET .../applications/{job_id}/sent); null when none was
 *  kept (404: an application sent another way), "failed" when it can't be
 *  read, which the card says: shown as none, a slow API read as lost answers. */
async function getSentAnswers(jobId: string): Promise<SentAnswers> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiGet(
      `/applicants/${id}/applications/${encodeURIComponent(jobId)}/sent`,
      token,
    );
    if (res.status === 404) return null;
    return res.ok ? ((await res.json()) as { answers: SentAnswer[] }).answers : "failed";
  } catch {
    return "failed";
  }
}

/**
 * /applications/[jobId] — one application in full (KAN-256), opened from its
 * row or card on /applications. It replaced the side panel there: the panel
 * had room for a timeline but not for the job itself.
 *
 * THE APPLICATION'S OWN HEADER, WITH TWO TABS UNDER IT (KAN-1162). Which
 * job, its stage and the way to its posting (./application-header.tsx); the
 * role's facts, match and description are the job page's business. It drew
 * the job page's header card until then (KAN-824), so the page opened on
 * the posting and the application itself started half a screen down. Two
 * tabs, a URL each (`?tab=job` for the second), so a tab can be linked to
 * and survives a reload. Both panes are drawn here once and the tab moves
 * in place (./tab-panes.tsx), with no trip to the server:
 *
 *   Overview     the default: what is next, the timeline, and beside them
 *                what was sent and the posting's facts
 *                (./your-application.tsx)
 *   Job Details  About the Role alone (`descriptionOnly`): the job page's
 *                sent and applied notes and its Key Requirements card stay
 *                off, so the description reads as the posting, not as the
 *                seeker's record
 *
 * A SAVED JOB WITH AN OPEN POSTING STILL HAS SOMETHING TO DO, so it keeps
 * the job page's buttons, in the headline's card, and the bar's copy of
 * them once those scroll away; its Save and ⋯ end the header. Any other
 * application has no use for Apply, Tailor or Save.
 *
 * The application comes from the tracker's own read (`getTracker`, cached per
 * request), so the score, the resume and the stage match the list's row
 * exactly. The job's buttons take their stage and applied date from that row
 * too, not from the job page's own two reads for them. An id the seeker has
 * no saved or applied job for is not found.
 *
 * A CLOSED POSTING HAS NO JOB PAGE: `GET /jobs/{id}` answers 404 once it
 * closes. The header then has no View Posting, Job Posting says
 * Closed, the Job Details tab says the description is gone, and Overview
 * still works.
 */
export default async function ApplicationPage({ params }: PageProps<"/applications/[jobId]">) {
  const { jobId } = await params;
  // The tracker's row says the stage and when it was applied, so the job's
  // loader takes them from it rather than asking the API twice more. Handed
  // over as a promise, so the tracker and the job's reads run together.
  const tracker = getTracker();
  const known: Promise<KnownApplication> = tracker.then(({ applications }) => {
    const row = applications?.find((a) => a.id === jobId);
    if (!row) return null;
    return {
      // The job page's buttons know saved and applied only: a stage after
      // applied (KAN-413) is applied to them.
      stage: row.stage === "saved" ? "saved" : "applied",
      appliedAt: row.appliedOn,
    };
  });
  const [{ applications, error }, view, { emails }, answers] = await Promise.all([
    tracker,
    // About the Role alone on its tab, so no Key Requirements read.
    loadJobView(jobId, { descriptionOnly: true, application: known }),
    // No emails are read while the Inbox is archived (KAN-428).
    INBOX_LIVE ? getEmailsOnce() : { emails: null },
    getSentAnswers(jobId),
  ]);
  const { job } = view;

  if (applications == null) {
    return (
      <div className={cn(APPLICATION_PAGE_WIDTH, SEEKER_GUTTER)}>
        <BackToApplications />
        <LoadFailed
          title="This Application Isn't Loading Right Now"
          detail={process.env.NODE_ENV === "development" ? error : undefined}
        >
          We couldn&apos;t reach your saved and applied jobs. Try again in a few minutes.
        </LoadFailed>
      </div>
    );
  }

  const app = applications.find((a) => a.id === jobId);
  if (!app) notFound();
  const base = `/applications/${encodeURIComponent(jobId)}`;
  const actionable = job != null && app.stage === "saved";

  return (
    <div className={cn(APPLICATION_PAGE_WIDTH, SEEKER_GUTTER)}>
      <JobActionBar
        back={<BackToApplications className="group/back" />}
        condensed={actionable && <JobBarSummary view={view} job={job} />}
      />

      <ApplicationHeader
        app={app}
        job={job}
        actions={actionable && <JobCardActions view={view} job={job} />}
      />

      <ApplicationTabs base={base} className="mt-6" />

      {/* Both panes, drawn once; the tab shows one (./tab-panes.tsx). */}
      <TabPanes
        application={
          <YourApplication
            app={app}
            job={job}
            match={
              view.match ??
              (app.match == null ? null : { score: app.match, highlights: app.highlights ?? [] })
            }
            sent={view.sent}
            answers={answers}
            now={getNow()}
            apply={
              actionable && (
                // The bar's copy shows once this row has scrolled away
                // (JobActionBar looks for data-job-buttons).
                <div data-job-buttons className="flex flex-wrap items-center gap-2">
                  <JobViewActions view={view} job={job} />
                  <AlreadyApplied jobId={job.id} title={job.title} />
                </div>
              )
            }
          />
        }
        emails={
          INBOX_LIVE && (
            <EmailsTab
              emails={emails?.filter((email) => email.jobId === app.id) ?? null}
              job={{
                id: app.id,
                role: app.role,
                company: app.company,
                logoUrl: app.logoUrl,
                stage: app.stage,
                appliedOn: app.appliedOn,
              }}
            />
          )
        }
        job={
          job ? (
            <JobPanel className="mt-4 max-w-[59rem]">
              <JobViewBody view={view} job={job} descriptionOnly />
            </JobPanel>
          ) : (
            <Section title="Job Details">
              <p className="text-body text-ink-meta mt-3">
                This posting has closed, so its description is no longer on WorkIt.
              </p>
            </Section>
          )
        }
      />
    </div>
  );
}

/** Back to the page that opened this one, the Calendar or the tracker's
 *  list or board, else the tracker (../../back-link.tsx, KAN-363). It went
 *  to the tracker from everywhere. */
function BackToApplications({ className }: { className?: string }) {
  return (
    <BackLink
      parent={{ href: "/applications", name: "Application Tracker" }}
      named
      className={className}
    />
  );
}
