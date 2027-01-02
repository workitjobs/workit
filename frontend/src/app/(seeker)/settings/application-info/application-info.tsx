import { Suspense } from "react";

import { Skeleton } from "@/components/shadcn/skeleton";
import { Card } from "@/components/ui/card";
import { LoadFailed } from "@/components/ui/load-failed";
import { SectionHeadingSkeleton } from "@/components/ui/section-heading";
import { OutsideApp } from "@/components/workit-app";
import { getAutofillAnswers } from "@/lib/autofill-answers-actions";
import { getBank } from "@/lib/bank-actions";

import { FIELD_GRID } from "../../field-styles";
import { AnswerBank } from "./answer-bank";
import { AppAnswers } from "./app-answers";
import { INFO_CARD } from "./card-head";
import { InfoPart, InfoParts } from "./info-part";
import { AnswerCards } from "./info-screen";
import { Transcript } from "./transcript";
import { WorkdaySignup } from "./workday-signup";
import { WritingSamples } from "./writing-samples";
import { WrittenAnswersLink } from "./written-answers-link";

/**
 * Application Info (KAN-550): everything the extension and the student's
 * Claude fill into a form that is not on a resume, as Settings sections
 * since 2026-12-21 (./sections.ts says why). Settings draws this once, in
 * its own box beside the other sections (../settings-modal.tsx), and each
 * part shows by the address (./info-part.tsx): the three answer parts share
 * one copy of the answer bank (./info-screen.tsx), so they are not three
 * separate sections. Every part stays mounted, as every section does, so
 * the menu switches them with no read and an unsaved edit in one survives
 * a look at another; Settings' own guard asks before the modal closes on
 * one (../unsaved-changes.tsx).
 *
 * Work Authorization, Voluntary Self-Identification (closed until Show)
 * and Application Answers read the answer bank here, on the server, with
 * the experience bank, whose education entries give Application Answers'
 * School Year (a failed bank read leaves School Year unknown, not the
 * part). They stream in their own boundary, so Settings never waits on
 * them. Transcript (./transcript.tsx), Writing Samples
 * (./writing-samples.tsx) and Workday Sign-Up (./workday-signup.tsx, which
 * opens the extension's own page) read their own, as Answer Bank
 * (./answer-bank.tsx, W11) does. A failed answers read shows the failed
 * read's card with Try Again (KAN-819), never a form of "Not Answered"
 * that would pass for the student's real answers.
 *
 * In WorkIt Auto Apply's window (D36) the two Chrome extension cards go
 * (`OutsideApp`): Written Answers, the extension's essays, and Workday
 * Sign-Up, which opens the extension's own page.
 */
export function ApplicationInfo() {
  return (
    <InfoParts>
      <Suspense fallback={<AnswersLoading />}>
        <Answers />
      </Suspense>
      <InfoPart name="answer-bank">
        <AnswerBank />
        <AppAnswers />
        <OutsideApp>
          <WrittenAnswersLink />
        </OutsideApp>
      </InfoPart>
      <InfoPart name="files">
        <Transcript />
        <WritingSamples />
        <OutsideApp>
          <WorkdaySignup />
        </OutsideApp>
      </InfoPart>
    </InfoParts>
  );
}

async function Answers() {
  const [answers, bank] = await Promise.all([getAutofillAnswers(), getBank()]);
  if (answers.error != null) {
    const failed = (
      <LoadFailed
        title="Your Answers Aren't Loading Right Now"
        detail={process.env.NODE_ENV === "development" ? answers.error : undefined}
      >
        We couldn&apos;t reach your application answers. Try again in a few minutes.
      </LoadFailed>
    );
    return (
      <>
        <InfoPart name="work-authorization">{failed}</InfoPart>
        <InfoPart name="self-identification">{failed}</InfoPart>
        <InfoPart name="application-answers">{failed}</InfoPart>
      </>
    );
  }
  return <AnswerCards initial={answers.answers} education={bank.data?.entries ?? []} />;
}

/** The open answers part as bars while the bank is read: the card's head,
 *  then its fields, a label over a field's box. */
function AnswersLoading() {
  return (
    <>
      {(["work-authorization", "self-identification", "application-answers"] as const).map(
        (part, i) => (
          <InfoPart key={part} name={part}>
            <Card role="status" padding="none" className={INFO_CARD}>
              {/* The head's shape (./card-head.tsx), first, as the head is:
                  the card indents what follows it. */}
              <div aria-hidden="true" className="flex items-start gap-3">
                <Skeleton className="rounded-control size-10 shrink-0" />
                <div className="min-w-0 flex-1">
                  <SectionHeadingSkeleton />
                  <Skeleton className="mt-1.5 h-3.5 w-80 max-w-full" />
                  <Skeleton className="mt-2.5 h-3 w-24" />
                </div>
              </div>
              {i !== 1 && (
                <div aria-hidden="true" className={FIELD_GRID}>
                  {Array.from({ length: i === 0 ? 4 : 8 }, (_, j) => (
                    <div key={j} className="flex flex-col gap-2">
                      <Skeleton className="h-4 w-32" />
                      <Skeleton className="h-10 w-full" />
                    </div>
                  ))}
                </div>
              )}
              <span className="sr-only">Loading your application info</span>
            </Card>
          </InfoPart>
        ),
      )}
    </>
  );
}
