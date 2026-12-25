import { CloudSlashIcon } from "@phosphor-icons/react/ssr";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { connection } from "next/server";

import { buttonClasses } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/cn";
import { listCoverLetters } from "@/lib/cover-letter-actions";

import { BackLink } from "../../back-link";
import { SEEKER_GUTTER } from "../../gutter";
import { findLetter, letterName } from "../letter";
import { LetterPaper } from "../letter-paper";
import { LetterTitle } from "../letter-title";

export const metadata: Metadata = { title: "Cover Letter" };

/**
 * /cover-letters/[jobId]?letter=, a cover letter's own page (KAN-766), laid
 * out as the resume editor's (the user's call, 2026-12-25): Back, the name,
 * then the letter as a page on the editor's desk. What the editor leaves out
 * on purpose stays out: the job is in the list, and its application in the
 * Application Tracker. The name is a plain heading until the API can rename
 * a letter (docs/cover_letters.md); the design's page
 * (../mock/letter-page.tsx) draws that.
 *
 * The API has no route for one letter, so this reads the list: a student has
 * a letter per application at most, with rare exceptions.
 */
export default async function CoverLetterPage({
  params,
  searchParams,
}: PageProps<"/cover-letters/[jobId]">) {
  await connection();
  const [{ jobId }, { letter: name }] = await Promise.all([params, searchParams]);
  const { letters, error } = await listCoverLetters();
  const letter = letters && findLetter(letters, jobId, typeof name === "string" ? name : undefined);
  if (letters && !letter) notFound();

  return (
    <div className={cn("max-w-dashboard mx-auto w-full flex-1 py-6", SEEKER_GUTTER)}>
      <BackLink parent={{ href: "/cover-letters", name: "Cover Letters" }} />
      <div className="mt-4 flex flex-col gap-3">
        <LetterTitle
          name={letter ? letterName(letter) : "Cover Letter"}
          letter={letter ? { jobId: letter.job_id, name: letter.name } : null}
        />
        {letter ? (
          <LetterPaper>{letter.text}</LetterPaper>
        ) : (
          <EmptyState
            Icon={CloudSlashIcon}
            title="This Cover Letter Isn't Loading Right Now"
            action={
              // A plain link, not <Link>: a full reload is what re-runs the fetch.
              <a href="" className={buttonClasses({ variant: "secondary", size: "sm" })}>
                Try Again
              </a>
            }
            detail={process.env.NODE_ENV === "development" ? error : undefined}
          >
            We couldn&apos;t reach your cover letters. Try again in a few minutes.
          </EmptyState>
        )}
      </div>
    </div>
  );
}
