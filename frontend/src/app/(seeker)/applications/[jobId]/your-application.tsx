import { Suspense, type ReactNode } from "react";

import { VideoCameraIcon } from "@phosphor-icons/react/ssr";

import { ButtonLink, buttonClasses } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { CoverLetter } from "@/lib/cover-letter-actions";
import type { SentResume } from "@/lib/sent-resume-actions";

import { STAGE_LABEL } from "../../stage-colors";
import type { Application } from "../../tracker";
import { ClosedSavedControl } from "../closed-saved";
import { ApplicationTimeline } from "./application-timeline";
import { ApplyBy } from "./apply-by";
import { MoreJobs } from "./more-jobs";
import { AddDeadline, ReplyButtons } from "./reply-buttons";
import { StatusCard } from "./status-card";
import { headlineOf, sentWith, stepsOf } from "./steps";
import { StageMenu } from "./tracker-controls";
import { ApplicationViews, type View } from "./views";
import { WhatYouSent, type SentAnswers } from "./what-you-sent";

/**
 * The application (KAN-1162): the job as its own page draws it, its header
 * card (`header`) over Overview and Company, with What You Sent as a third
 * tab (./views.tsx). Beside it what is the student's own: the status card,
 * the timeline, then the company's other jobs.
 *
 * WHICH TAB OPENS CHANGES WHEN THE STUDENT APPLIES (2026-12-25). A saved job
 * is a choice to make, so it opens on the job, and has no What You Sent until
 * something was sent. After that the job is chosen, and what a student comes
 * back for is what the company has of theirs. Where WorkIt keeps nothing of
 * it (about a quarter of the applications sent), the page opens on the
 * posting: What You Sent then holds one question, over a blank screen.
 *
 * WHAT THE STATUS CARD OFFERS CHANGES WITH THE STAGE: a saved job, I Already
 * Applied (its Apply is the job's, in the header card); one in progress, Join
 * Meeting when the next event has a link, and the four replies; an offer, a
 * deadline to answer it by (another reply is Create Event's); a rejection,
 * the Jobs page.
 */
export function YourApplication({
  app,
  header,
  sent,
  letters,
  answers,
  now,
  applied: markApplied,
  overview,
  company,
  emails,
}: {
  app: Application;
  /** The job's header card (./application-header.tsx). */
  header: ReactNode;
  sent: SentResume[];
  /** The cover letters WorkIt has for this job. */
  letters: CoverLetter[];
  answers: SentAnswers;
  now: Date;
  /** A saved, open job's I Already Applied. */
  applied?: ReactNode;
  /** The posting's requirements and description (./job-details.tsx), and
   *  whether they run past a screen. */
  overview: { pane: ReactNode; long: boolean };
  /** The job page's Company tab. */
  company: ReactNode;
  /** The application's emails, once the Inbox is live (../../inbox/live.ts). */
  emails?: ReactNode;
}) {
  const { upcoming, past } = stepsOf(app, sent, now);
  const facts = headlineOf(app, now);
  const next = facts.kind === "event" ? upcoming.find((step) => step.id === facts.id) : undefined;
  const applied = app.stage !== "saved";
  const kept = sentWith(app, sent);
  // A saved job's letter is a draft: nothing went out yet.
  const written = applied ? letters : [];
  const answered = Array.isArray(answers) ? answers.length : 0;
  const hasSent = kept.length + written.length + answered > 0;

  const views: View[] = [
    { value: "overview", label: "Overview", ...overview },
    { value: "company", label: "Company", long: false, pane: company },
  ];
  if (applied || hasSent) {
    views.push({
      value: "sent",
      label: "What You Sent",
      // A lone resume's page stands a screen tall, and so do ten questions.
      long: answered >= 10 || (kept.some((resume) => resume.format === "pdf") && !answered),
      pane: <WhatYouSent app={app} sent={kept} letters={written} answers={answers} />,
    });
  }
  if (emails) views.push({ value: "emails", label: "Emails", long: false, pane: emails });

  return (
    <ApplicationViews
      base={`/applications/${encodeURIComponent(app.id)}`}
      lead={applied && hasSent ? "sent" : "overview"}
      views={views}
      header={header}
      status={
        <StatusCard
          facts={facts}
          stage={app.stage}
          now={now.toISOString()}
          menu={
            <StageMenu
              jobId={app.id}
              stage={app.stage}
              placeholder={STAGE_LABEL.saved}
              className="w-fit"
              compact
            />
          }
          change={
            facts.kind === "apply" && <ApplyBy jobId={app.id} applyBy={app.applyBy ?? null} />
          }
          note={next?.note}
          actions={
            facts.kind === "closed" ? (
              <ClosedSavedControl app={app} onPage />
            ) : facts.kind === "rejected" ? (
              <ButtonLink href="/jobs" variant="secondary" size="sm">
                Find Jobs
              </ButtonLink>
            ) : facts.kind === "offer" ? (
              <AddDeadline jobId={app.id} />
            ) : next?.meetingUrl ? (
              <a
                href={next.meetingUrl}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClasses({ size: "sm" })}
              >
                <VideoCameraIcon aria-hidden />
                Join Meeting
                <span className="sr-only"> (opens in a new tab)</span>
              </a>
            ) : (
              markApplied
            )
          }
        >
          {(app.stage === "applied" || app.stage === "interviewing") && (
            <ReplyButtons
              jobId={app.id}
              question={
                app.stage === "applied"
                  ? "Heard back? Add it here."
                  : "Heard back again? Add it here."
              }
            />
          )}
        </StatusCard>
      }
      rest={
        <>
          <Card as="div" padding="none">
            <ApplicationTimeline
              jobId={app.id}
              stage={app.stage}
              upcoming={upcoming}
              past={past}
              headlined={next?.id}
            />
          </Card>
          {/* Its own read, after the page: a quarter of applications have none. */}
          <Suspense>
            <MoreJobs company={app.company} jobId={app.id} />
          </Suspense>
        </>
      }
    />
  );
}
