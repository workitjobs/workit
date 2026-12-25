import type { ReactNode } from "react";

import { MatchGlyph } from "@/components/match-badge";
import { SectionHeading } from "@/components/ui/section-heading";
import { matchBand } from "@/lib/match";

import type { JobListing } from "../../jobs/listings";
import type { JobMatch } from "../../jobs/[jobId]/job-view";
import { MatchReasons } from "../../jobs/match-rail";
import { LocalDate } from "../../local-time";
import { isClosedSaved, type Application } from "../../tracker";

/** "86% Excellent" beside its ring: a match in one line. */
function MatchLine({ score }: { score: number }) {
  return (
    <span className="flex items-center gap-1.5">
      <MatchGlyph score={score} />
      {score}% {matchBand(score)}
    </span>
  );
}

/**
 * Why the job fits, on a saved, open job's page alone (KAN-1162): it helps a
 * student choose to apply. Once they have, the score is a line of Job Posting
 * and the reasons have done their work.
 */
export function MatchSection({ match }: { match: NonNullable<JobMatch> }) {
  return (
    <section aria-labelledby="application-match" className="p-5">
      <SectionHeading
        id="application-match"
        action={
          <p className="text-label text-ink">
            <MatchLine score={match.score} />
          </p>
        }
      >
        Your Match
      </SectionHeading>
      {match.highlights.length > 0 && (
        <MatchReasons highlights={match.highlights} className="mt-3" />
      )}
    </section>
  );
}

/**
 * The posting itself in a few lines: still open or not, its match, the
 * hiring system it is on and its dates. Only what is known: a fact WorkIt
 * does not have is left out, never a dash.
 */
export function PostingSection({
  app,
  job,
  match,
}: {
  app: Application;
  /** The posting, a closed one's too; null when it can't be read. */
  job: JobListing | null;
  /** None on a saved job still open, which says more of it (`MatchSection`). */
  match: JobMatch;
}) {
  return (
    <section aria-labelledby="application-posting" className="p-5">
      <SectionHeading id="application-posting">Job Posting</SectionHeading>
      <dl className="mt-3 flex flex-col gap-2.5">
        {/* A saved job's headline already says its posting closed. */}
        {!isClosedSaved(app) && (
          <Fact label="Status">{app.open === false ? "Closed" : "Open"}</Fact>
        )}
        {match && (
          <Fact label="Match">
            <MatchLine score={match.score} />
          </Fact>
        )}
        {app.source && <Fact label="Hiring System">{app.source}</Fact>}
        {job?.posted_at && (
          <Fact label="Posted">
            <LocalDate at={job.posted_at} />
          </Fact>
        )}
        {app.closesAt && app.stage !== "saved" && (
          <Fact label={app.open === false ? "Closed On" : "Closes"}>
            <LocalDate at={app.closesAt} />
          </Fact>
        )}
      </dl>
    </section>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <dt className="text-label text-ink-meta font-normal">{label}</dt>
      <dd className="text-label text-ink text-right">{children}</dd>
    </div>
  );
}
