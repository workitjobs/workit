import { Card } from "@/components/ui/card";
import { LoadFailed } from "@/components/ui/load-failed";
import { SectionHeading } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";
import type { CoverLetter } from "@/lib/cover-letter-actions";
import type { SentResume } from "@/lib/sent-resume-actions";

import type { Application } from "../../tracker";
import { ChooseResume } from "./choose-resume";
import { SentAnswers as AnswersList } from "./sent-answers";
import { SentLetter } from "./sent-letter";
import { SentResumeRow } from "./sent-resume-row";
import { questionsOf, type SentAnswer } from "./written";

/** What GET .../applications/{job}/sent answers: null for an application
 *  WorkIt for Mac did not fill, "failed" when the read did not land. */
export type SentAnswers = SentAnswer[] | null | "failed";

/**
 * What You Sent: the documents and the answers this application went out
 * with, to read again before an interview. It is the tab that opens once
 * something was sent (2026-12-25, ./your-application.tsx).
 *
 * TWO CARDS, DOCUMENTS THEN QUESTIONS (the user's call, 2026-12-25). In one
 * card the resume stood under the answers and a cover letter among them, so
 * neither was easy to find. The documents are first and small, so the
 * questions start on the same screen.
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
  letters,
  answers,
}: {
  app: Application;
  sent: SentResume[];
  letters: CoverLetter[];
  answers: SentAnswers;
}) {
  const named = app.sentResume?.id;
  const filled = Array.isArray(answers) && answers.length > 0;
  const questions = filled
    ? questionsOf(
        answers,
        letters.map((letter) => letter.text),
      )
    : [];
  const documents = sent.length + letters.length;
  const alone = documents === 1 && sent.length === 1 && answers !== "failed" && !questions.length;
  return (
    <div className="flex flex-col gap-4">
      <Card as="section" padding="lg" aria-labelledby="application-documents">
        <SectionHeading id="application-documents">Documents</SectionHeading>
        {documents > 0 && (
          <div className="@container mt-4">
            <ul className={cn("grid gap-x-6 gap-y-5", !alone && "@xl:grid-cols-2")}>
              {sent.map((resume) => (
                <SentResumeRow
                  key={resume.id}
                  resume={resume}
                  appliedWith={named === resume.id}
                  alone={alone}
                  action={named === resume.id && !filled && <ChooseResume jobId={app.id} change />}
                />
              ))}
              {letters.map((letter) => (
                <SentLetter key={letter.name} letter={letter} />
              ))}
            </ul>
          </div>
        )}
        {!named && app.stage !== "saved" && (
          <div className={cn("mt-4", documents > 0 && "border-border-subtle border-t pt-4")}>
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
      </Card>
      {answers === "failed" ? (
        <LoadFailed title="Your Answers Aren't Loading Right Now" compact>
          We couldn&apos;t reach what this application sent. Try again in a few minutes.
        </LoadFailed>
      ) : (
        questions.length > 0 && (
          <Card as="section" padding="lg" aria-labelledby="application-questions">
            <SectionHeading id="application-questions">Questions and Answers</SectionHeading>
            <div className="mt-1">
              <AnswersList answers={questions} />
            </div>
          </Card>
        )
      )}
    </div>
  );
}
