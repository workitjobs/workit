import type { ReactNode } from "react";

import { VideoCameraIcon } from "@phosphor-icons/react/ssr";

import { ButtonLink, buttonClasses } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { SentResume } from "@/lib/sent-resume-actions";

import type { JobMatch } from "../../jobs/[jobId]/job-view";
import type { JobListing } from "../../jobs/listings";
import type { Application } from "../../tracker";
import { ClosedSavedControl } from "../closed-saved";
import { ApplicationTimeline } from "./application-timeline";
import { ApplyBy } from "./apply-by";
import { Headline } from "./headline";
import { MatchSection, PostingSection } from "./posting-sections";
import { AddDeadline, ReplyButtons } from "./reply-buttons";
import { headlineOf, sentWith, stepsOf } from "./steps";
import { WhatYouSent, type SentAnswers } from "./what-you-sent";

/**
 * The application itself, the page's Overview tab (KAN-1162): one question answered
 * per card, in the order a student asks them. What is next, and what can I
 * do (Headline); what happened so far (Timeline); then, to look up rather
 * than to act on, what I sent and what the posting says, in one 21rem box
 * from 1024px of page and under the timeline below that.
 *
 * THE BOXES LINE UP WHATEVER THEY HOLD. The right column is one box with its
 * parts ruled apart, and the two columns are one height: the timeline grows
 * to the box's foot, or the box to the timeline's. As a box per part, each
 * as tall as its own words, the gaps and the feet of the two columns never
 * met and the page read as a broken grid (2026-12-25).
 *
 * EACH FACT SHOWS ONCE. The page said the stage four times (the tinted
 * card, the menu, the heading, a badge), the applied day three times and
 * "no resume" twice, all at one weight, so nothing led. The stage is the
 * header's pill now, a day is on the timeline, and the headline is the one
 * large line. It replaces the two fact tiles of KAN-286, the tinted card,
 * the horizontal timeline and Interviews & Dates.
 *
 * WHAT THE HEADLINE OFFERS CHANGES WITH THE STAGE: a saved job, the apply
 * buttons; one in progress, Join Meeting when the next event has a link,
 * and the four replies; an offer, a deadline to answer it by
 * (another reply is Create Event's); a rejection, the Jobs page. Only Apply
 * and Join Meeting are filled.
 */
export function YourApplication({
  app,
  job,
  match,
  sent,
  answers,
  now,
  apply,
}: {
  app: Application;
  job: JobListing | null;
  match: JobMatch;
  sent: SentResume[];
  answers: SentAnswers;
  now: Date;
  /** A saved, open job's buttons: Apply, Tailor and I Already Applied. */
  apply?: ReactNode;
}) {
  const { upcoming, past } = stepsOf(app, sent, now);
  const facts = headlineOf(app, now);
  const next = facts.kind === "event" ? upcoming.find((step) => step.id === facts.id) : undefined;
  const saved = app.stage === "saved";
  // Why it fits helps a student choose to apply, so only while they can.
  const choosing = saved && facts.kind !== "closed";

  return (
    <div className="mt-4 grid gap-5 @5xl/main:grid-cols-[minmax(0,1fr)_21rem] @5xl/main:gap-6">
      <div className="flex min-w-0 flex-col gap-5">
        <Headline
          facts={facts}
          stage={app.stage}
          now={now.toISOString()}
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
              apply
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
        </Headline>
        <ApplicationTimeline
          jobId={app.id}
          stage={app.stage}
          upcoming={upcoming}
          past={past}
          headlined={next?.id}
        />
      </div>

      <aside aria-label="About This Application" className="flex min-w-0 flex-col">
        <Card padding="none" className="divide-border-subtle flex-1 divide-y">
          {(!saved || sent.length > 0) && (
            <WhatYouSent app={app} sent={sentWith(app, sent)} answers={answers} />
          )}
          {choosing && match && <MatchSection match={match} />}
          <PostingSection app={app} job={job} match={choosing ? null : match} />
        </Card>
      </aside>
    </div>
  );
}
