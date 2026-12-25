import { LoadFailed } from "@/components/ui/load-failed";
import { SectionHeading } from "@/components/ui/section-heading";
import type { SentResume } from "@/lib/sent-resume-actions";

import type { Application } from "../../tracker";
import { SentResumeRow } from "../view-resume";
import { ChooseResume } from "./choose-resume";
import { SentAnswersRow, type SentAnswer } from "./sent-answers";

/** What GET .../applications/{job}/sent answers: null for an application
 *  WorkIt for Mac did not fill, "failed" when the read did not land. */
export type SentAnswers = SentAnswer[] | null | "failed";

/**
 * What You Sent: the resume and the answers this application went out with,
 * to read again before an interview.
 *
 * AN EMPTY SLOT ASKS, IT DOES NOT REPORT (KAN-1162). An application marked
 * applied by hand names no resume, and the page said "No resume sent yet"
 * under an Applied badge, which was wrong. It asks which one instead
 * (./choose-resume.tsx). An application with no kept answers says nothing
 * about them: only WorkIt for Mac keeps them, so the line was an advert on
 * most pages.
 *
 * Change stands beside View only where the student named the resume: when
 * WorkIt filled the form (`answers`), what it attached is a fact.
 */
export function WhatYouSent({
  app,
  sent,
  answers,
}: {
  app: Application;
  sent: SentResume[];
  answers: SentAnswers;
}) {
  const named = app.sentResume?.id;
  const filled = answers !== "failed" && answers != null && answers.length > 0;
  return (
    <section aria-labelledby="application-sent" className="p-5">
      <SectionHeading id="application-sent">What You Sent</SectionHeading>
      {sent.length > 0 && (
        <ul className="mt-3 flex flex-col gap-4">
          {sent.map((resume) => (
            <SentResumeRow
              key={resume.id}
              resume={resume}
              appliedWith={named === resume.id}
              action={named === resume.id && !filled && <ChooseResume jobId={app.id} change />}
            />
          ))}
        </ul>
      )}
      {!named && app.stage !== "saved" && (
        <div className="mt-3">
          <p className="text-body text-ink-muted">
            Which resume did you send?{" "}
            {app.stage === "applied" || app.stage === "interviewing"
              ? "Pick it, and you can read it again before an interview."
              : "Pick it, and WorkIt keeps a copy here."}
          </p>
          <div className="mt-3">
            <ChooseResume jobId={app.id} />
          </div>
        </div>
      )}
      {answers === "failed" ? (
        <LoadFailed title="Your Answers Aren't Loading Right Now" compact className="mt-4">
          We couldn&apos;t reach what this application sent. Try again in a few minutes.
        </LoadFailed>
      ) : (
        filled && (
          <div className="border-border-subtle mt-4 border-t pt-4">
            <SentAnswersRow answers={answers} company={app.company} />
          </div>
        )
      )}
    </section>
  );
}
