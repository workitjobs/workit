import { ProhibitIcon } from "@phosphor-icons/react/ssr";

import { JobPanel, JobViewBody, type JobView } from "../../jobs/[jobId]/job-view";
import type { JobListing } from "../../jobs/listings";
import { LocalDate } from "../../local-time";
import type { Application } from "../../tracker";

/**
 * The Job Details tab: the posting's description, open or closed.
 *
 * A CLOSED POSTING KEEPS ITS DESCRIPTION (KAN-1163). It is the text WorkIt
 * last read, and once the company takes its page down it is the only copy a
 * student can prepare for an interview from. The tab said the description was
 * "no longer on WorkIt" until 2026-12-25, which was never true: closing a
 * posting changes its status alone, and the purge keeps each one an
 * application names (backend services/retention.py).
 *
 * WHEN THERE IS NONE, IT SAYS WHY. A failed read and a job the student added
 * by its link both read as "This posting has closed" before.
 */
export function JobDetails({
  view,
  app,
  stored,
}: {
  view: JobView;
  app: Application;
  /** The posting from the student's own application, read when the Jobs page
   *  has none; null when that read failed. */
  stored: JobListing | null;
}) {
  const panel = "mt-4 max-w-[59rem]";
  if (view.job) {
    return (
      <JobPanel className={panel}>
        <JobViewBody view={view} job={view.job} descriptionOnly />
      </JobPanel>
    );
  }

  const closed = app.open === false;
  const closedOn = app.closesAt ? (
    <>
      closed on <LocalDate at={app.closesAt} />
    </>
  ) : (
    "has closed"
  );
  if (stored?.description) {
    return (
      <JobPanel className={panel}>
        {closed && (
          <p className="text-body text-ink-meta flex items-start gap-2">
            <ProhibitIcon aria-hidden className="mt-0.5 size-4 shrink-0" />
            <span>This posting {closedOn}. This is the last version WorkIt read.</span>
          </p>
        )}
        <JobViewBody view={view} job={stored} descriptionOnly closed={closed} />
      </JobPanel>
    );
  }
  return (
    <p className="text-body text-ink-meta mt-4">
      {view.error != null || !stored ? (
        "The job description isn't loading right now. Try again in a few minutes."
      ) : closed ? (
        <>This posting {closedOn}, and WorkIt has no description saved for it.</>
      ) : (
        "WorkIt has no description for this job, because it was added by its link."
      )}
    </p>
  );
}
