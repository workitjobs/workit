import { Fragment, type ReactNode } from "react";

import { CompanyLogo } from "@/components/company-logo";
import { ExternalLinkIcon } from "@/components/icons";
import { PlacesValue } from "@/components/places-value";
import { buttonClasses } from "@/components/ui/button";

import type { JobListing } from "../../jobs/listings";
import { STAGE_LABEL } from "../../stage-colors";
import type { Application } from "../../tracker";
import { StageMenu } from "./tracker-controls";

/**
 * An application's header (KAN-1162): which job this is on two lines, then
 * its stage and the employer's own posting at the right end. No card round
 * it: the page's first card is the headline under it, which says what to do
 * next, and a boxed header the size of a job's own drew the eye first
 * instead. It was the job page's header card (KAN-824), whose six facts,
 * match rail and dashes repeated the Job Details tab.
 *
 * ONLY THE FACTS THE POSTING STATES: an unstated one is left out, never a
 * dash. The stage is the Tracker table's own pill, and the one place the
 * stage is named above the fold.
 */
export function ApplicationHeader({
  app,
  job,
  actions,
}: {
  app: Application;
  /** The live posting; null once it has closed, which leaves no link to it. */
  job: JobListing | null;
  /** A saved job's Save and ⋯ (JobCardActions). */
  actions?: ReactNode;
}) {
  const places = app.places ?? [];
  const facts: ReactNode[] = [
    places.length > 1 ? <PlacesValue places={places} wrap /> : app.location,
    app.workModel,
    app.track,
    app.pay,
  ].filter(Boolean);

  return (
    <header className="flex flex-wrap items-center gap-x-6 gap-y-4">
      <div className="flex min-w-0 flex-1 basis-80 items-start gap-4 sm:items-center">
        <CompanyLogo
          name={app.company}
          src={app.logoUrl}
          className="text-title rounded-card size-14 shrink-0"
        />
        <div className="min-w-0">
          <h1 className="text-heading text-ink text-balance break-words">{app.role}</h1>
          <p className="text-body text-ink-muted mt-0.5">
            <span className="text-ink font-medium">{app.company}</span>
            {facts.map((fact, i) => (
              <Fragment key={i}>
                <span aria-hidden="true"> · </span>
                <span className="sr-only">, </span>
                {fact}
              </Fragment>
            ))}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <StageMenu
          jobId={app.id}
          stage={app.stage}
          placeholder={STAGE_LABEL.saved}
          className="w-fit"
          compact
        />
        {job && (
          <a
            href={job.apply_url}
            target="_blank"
            rel="noopener noreferrer"
            className={buttonClasses({ variant: "secondary", size: "sm" })}
          >
            <ExternalLinkIcon className="size-4" />
            View Posting
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        )}
        {actions}
      </div>
    </header>
  );
}
