import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";

import { LoadFailed } from "@/components/ui/load-failed";
import { apiGet } from "@/lib/api";
import { cn } from "@/lib/cn";
import { listCoverLetters } from "@/lib/cover-letter-actions";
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
  JobCardActions,
  JobViewCompany,
  loadJobView,
  type KnownApplication,
} from "../../jobs/[jobId]/job-view";
import { getJobListing, type JobListing } from "../../jobs/listings";
import { getEmailsOnce, getNow, getTracker } from "../data";
import { AlreadyApplied } from "./already-applied";
import { ApplicationHeader } from "./application-header";
import { EmailsTab } from "./emails-tab";
import { isLong, JobDetails } from "./job-details";
import { APPLICATION_PAGE_WIDTH } from "./page-width";
import type { SentAnswer } from "./written";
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
  const stored = error == null ? await getStored(jobId) : null;
  return { title: stored ? `${stored.job.title} at ${stored.job.company}` : "Application" };
}

/** The seeker's saved or applied application with its posting, description
 *  and all (GET .../applications/{job_id}, unscored), for a posting the Jobs
 *  page has none of: one that has closed, or one the seeker added by its
 *  link. Null when there is none or it can't be read. Kept for the request:
 *  the title and the page both ask. */
const getStored = cache(async (jobId: string): Promise<Stored | null> => {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiGet(`/applicants/${id}/applications/${encodeURIComponent(jobId)}`, token);
    if (!res.ok) return null;
    const app = (await res.json()) as Stored;
    return app.stage === "saved" || hasApplied(app.stage) ? app : null;
  } catch {
    return null;
  }
});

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
 * THE JOB'S OWN PAGE, WITH THE APPLICATION BESIDE IT (the user's call,
 * 2026-12-25). The large column is the job page's header card and tabs, drawn
 * by its own components (../../jobs/[jobId]/job-view.tsx) so the two cannot
 * drift apart, with What You Sent as a third tab; the small one is the status,
 * the timeline and the company's other jobs (./your-application.tsx). The
 * job page's sent and applied notes stay off (`tracked`): What You Sent and
 * the timeline say them.
 *
 * A SAVED JOB WITH AN OPEN POSTING STILL HAS SOMETHING TO DO, so it keeps
 * the job page's buttons, the bar's copy of them once those scroll away, and
 * its Save and ⋯. Any other application has no use for Apply, Tailor or Save,
 * and has View Posting in their place.
 *
 * The application comes from the tracker's own read (`getTracker`, cached per
 * request), so the score, the resume and the stage match the list's row
 * exactly. The job's buttons take their stage and applied date from that row
 * too, not from the job page's own two reads for them. An id the seeker has
 * no saved or applied job for is not found.
 *
 * A CLOSED POSTING HAS NO JOB PAGE: `GET /jobs/{id}` answers 404 once it
 * closes. The header then has no View Posting and says when it closed, but
 * its description stays (`getStored`, ./job-details.tsx).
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
  // Next shares this read of the job with loadJobView's own.
  const unlisted = getJobListing(jobId).then(({ job, error }) =>
    job || error != null ? null : getStored(jobId),
  );
  const [{ applications, error }, view, stored, { emails }, answers, { letters }] =
    await Promise.all([
      tracker,
      loadJobView(jobId, { application: known }),
      unlisted,
      // No emails are read while the Inbox is archived (KAN-428).
      INBOX_LIVE ? getEmailsOnce() : { emails: null },
      getSentAnswers(jobId),
      // A failed read leaves the letter where the form had it, in the questions.
      listCoverLetters(),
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
  // A closed posting's, from the student's own application.
  const posting = job ?? stored?.job ?? null;
  const actionable = job != null && app.stage === "saved";
  const match =
    view.match ??
    (app.match == null ? null : { score: app.match, highlights: app.highlights ?? [] });

  return (
    <div className={cn(APPLICATION_PAGE_WIDTH, SEEKER_GUTTER)}>
      <JobActionBar
        back={<BackToApplications className="group/back" />}
        condensed={actionable && <JobBarSummary view={view} job={job} />}
      />

      <YourApplication
        app={app}
        header={
          <ApplicationHeader
            app={app}
            job={posting}
            applyUrl={job?.apply_url ?? null}
            match={match}
            buttons={actionable && <JobViewActions view={view} job={job} />}
            actions={actionable && <JobCardActions view={view} job={job} />}
          />
        }
        sent={view.sent}
        letters={letters?.filter((letter) => letter.job_id === jobId) ?? []}
        answers={answers}
        now={getNow()}
        applied={actionable && <AlreadyApplied jobId={job.id} title={job.title} />}
        overview={{
          pane: <JobDetails view={view} app={app} stored={stored} />,
          long: isLong(posting?.description),
        }}
        company={
          <JobViewCompany
            name={app.company}
            company={view.company ?? closedCompany(posting)}
            description={posting?.description}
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
      />
    </div>
  );
}

/** A closed posting's employer: `GET /jobs/{id}/company` has none for it, and
 *  its website is on the posting. */
function closedCompany(job: JobListing | null) {
  if (!job?.company_domain) return null;
  return { company: job.company, website: `https://${job.company_domain}`, facts: [] };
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
