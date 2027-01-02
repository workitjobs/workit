import type { Application as Stored } from "../../auto-apply/applications";
import { JobCard } from "../../jobs/[jobId]/job-card";
import { JobPanel, JobViewBody, type JobView } from "../../jobs/[jobId]/job-view";
import type { Application } from "../../tracker";

/** From this many characters a description is taller than a laptop screen, so
 *  the small column stays in view beside it (./views.tsx). */
const LONG = 2500;

export const isLong = (text: string | null | undefined) => (text?.length ?? 0) > LONG;

/**
 * The Overview tab: the posting's Key Requirements and its description, as
 * the job's own page draws them (`JobViewBody`), open or closed.
 *
 * A CLOSED POSTING KEEPS BOTH (KAN-1163). It is the text WorkIt last read,
 * and once the company takes its page down it is the only copy a student can
 * prepare for an interview from. The page said the description was "no longer
 * on WorkIt" until 2026-12-25, which was never true: closing a posting
 * changes its status alone, and the purge keeps each one an application names
 * (backend services/retention.py).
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
  /** The student's own application, read when the Jobs page has no posting;
   *  null when that read failed. */
  stored: Stored | null;
}) {
  const closed = app.open === false;
  const job = view.job ?? stored?.job ?? null;
  if (!job?.description) {
    return (
      <JobCard aria-labelledby="application-role">
        <h2 id="application-role" className="text-title text-ink">
          About the Role
        </h2>
        <p className="text-body text-ink-meta mt-2">
          {view.job ? (
            <>
              WorkIt has no description for this job. View Posting opens it on {app.company}
              &apos;s site.
            </>
          ) : view.error != null || !stored ? (
            "The job description isn't loading right now. Try again in a few minutes."
          ) : closed ? (
            "WorkIt has no description saved for this posting."
          ) : (
            "WorkIt has no description for this job, because it was added by its link."
          )}
        </p>
      </JobCard>
    );
  }
  // `data-measure`: the cards fill the column, the description keeps a
  // readable line (jobs/[jobId]/description.tsx).
  return (
    <div data-measure>
      <JobPanel>
        {closed && (
          <JobCard as="div">
            <p className="text-body text-ink-meta">
              This posting is closed. This is the last version WorkIt read.
            </p>
          </JobCard>
        )}
        <JobViewBody
          view={view}
          job={job}
          requirements={view.job ? undefined : (stored?.requirements ?? [])}
          tracked
          closed={closed}
        />
      </JobPanel>
    </div>
  );
}
