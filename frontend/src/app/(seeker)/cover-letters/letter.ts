import type { CoverLetter } from "@/lib/cover-letter-actions";

/** How the list and a letter's page say a letter: pure, so Node can test it
 *  (tests/app/(seeker)/cover-letters/letter.test.ts). */
type Named = Pick<CoverLetter, "company" | "title">;
type Keyed = Pick<CoverLetter, "job_id" | "name">;

/** "Stripe Cover Letter". It has no name of its own to change yet
 *  (docs/cover_letters.md), so it takes its job's. */
export function letterName({ company, title }: Named) {
  const of = company ?? title;
  return of ? `${of} Cover Letter` : "Cover Letter";
}

/** The job's role, in Written Answers' words when the posting has no title. */
export const letterRole = ({ title }: Named) => title ?? "Untitled Job";

/** The job in one line, as a tailored resume's reads under its name. */
export function letterJob(letter: Named) {
  return letter.company ? `${letterRole(letter)} at ${letter.company}` : letterRole(letter);
}

/** A letter's own page. A form can ask for two, so the address names the
 *  question too; the question's key can hold any character, which a query
 *  carries and a path does not. */
export const letterHref = ({ job_id, name }: Keyed) =>
  `/cover-letters/${encodeURIComponent(job_id)}?${new URLSearchParams({ letter: name })}`;

/** The letter an address names. With no question, or one that is gone (a
 *  saved letter becomes the sent one once the student submits, under another
 *  key), the job's newest. */
export function findLetter<T extends Keyed>(letters: T[], jobId: string, name?: string) {
  const ofJob = letters.filter((l) => l.job_id === jobId);
  return ofJob.find((l) => l.name === name) ?? ofJob[0];
}
