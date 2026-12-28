import type { ReactNode } from "react";

import { ExternalLinkIcon } from "@/components/icons";
import type { JobPosting } from "@/components/job-detail/data";
import { buttonClasses } from "@/components/ui/button";

import { JobCard } from "../../jobs/[jobId]/job-card";
import { JobViewHeader, type JobMatch } from "../../jobs/[jobId]/job-view";
import type { JobListing } from "../../jobs/listings";
import { toPosting } from "../../jobs/to-posting";
import { LocalDate } from "../../local-time";
import type { Application } from "../../tracker";

/**
 * The job, in the header card its own page draws (`JobViewHeader`): who is
 * hiring, the title, the buttons, six facts and the match tile, so a student
 * finds each where they read it when they chose the job (the user's call,
 * 2026-12-25). From KAN-1162 it was two lines with no card, which made the
 * page look like no other in the app.
 *
 * THE STAGE IS NOT HERE: it is the student's, in the status card
 * (./status-card.tsx). A closed posting says when it closed in place of when
 * it was posted, and has no button, since its page is gone.
 */
export function ApplicationHeader({
  app,
  job,
  applyUrl,
  match,
  buttons,
  actions,
}: {
  app: Application;
  /** The posting, a closed one's too; null when it can't be read, and the
   *  card then shows what the tracker knows. */
  job: JobListing | null;
  /** The employer's own page, while the posting is open. */
  applyUrl: string | null;
  match: JobMatch;
  /** A saved, open job's Apply and Tailor (JobViewActions). */
  buttons?: ReactNode;
  /** Its Save and ⋯ (JobCardActions). */
  actions?: ReactNode;
}) {
  return (
    <JobCard as="div">
      <JobViewHeader
        posting={job ? toPosting(job) : trackedPosting(app)}
        logo={app.logoUrl}
        timing={
          app.open !== false ? undefined : app.closesAt ? (
            <>
              Closed <LocalDate at={app.closesAt} />
            </>
          ) : (
            "Posting closed"
          )
        }
        match={match}
        actions={actions}
        buttons={
          buttons ||
          (applyUrl && (
            <a
              href={applyUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonClasses({ variant: "secondary", size: "sm" })}
            >
              <ExternalLinkIcon className="size-4" />
              View Posting
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          ))
        }
      />
    </JobCard>
  );
}

/** What the tracker's row knows of a posting whose own read failed. */
function trackedPosting(app: Application): JobPosting {
  return {
    id: app.id,
    companyName: app.company,
    title: app.role,
    status: "Open",
    jobType: app.track ?? "",
    workStyle: app.workModel ?? "",
    level: "",
    starts: "",
    locationCity: app.location ?? "",
    places: app.places,
    salary: app.pay ?? "",
    postedAt: "",
    updatedAt: "",
    companyAbout: "",
    about: "",
    responsibilities: [],
    qualifications: [],
  };
}
