"use client";

import { SignatureIcon } from "@phosphor-icons/react/ssr";
import { useState } from "react";

import { SearchIcon } from "@/components/icons";
import { matches, searchWords } from "@/components/resume-list";
import { useShallowParams, useShallowPush } from "@/components/shallow-routing";
import { SortMenu } from "@/components/sort-menu";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { SearchField } from "@/components/ui/search-field";
import type { CoverLetter } from "@/lib/cover-letter-actions";

import { RESUMES_SEARCH, ResumesHeader } from "../resumes/header";
import { ResumeList } from "../resumes/resume-list";
import { letterHref, letterJob, letterName, letterRole } from "./letter";
import { LetterRow } from "./letter-row";

export const LETTER_SORTS = [
  { value: "modified", label: "Date Modified" },
  { value: "oldest", label: "Oldest First" },
  { value: "name", label: "Name (A to Z)" },
] as const;
export type LetterSort = (typeof LETTER_SORTS)[number]["value"];

const written = (letter: CoverLetter) => (letter.answered_at ? Date.parse(letter.answered_at) : 0);

/**
 * Documents' Cover Letters tab (KAN-766, `docs/cover_letters.md`): every
 * cover letter on an application whose form asked for one, saved as a
 * written answer or sent by WorkIt for Mac. **It is the Resumes tab's table**
 * (`ResumeList`, the user's call, 2026-12-25), so the two tabs read as one
 * page, and a click opens the letter's own page (./[jobId]/page.tsx).
 *
 * **It has only what works today.** ./mock/ draws the whole design; its
 * Upload, Rename and Delete wait for the API, and with them the select boxes
 * and ⋮, which would hold only what a letter's page has (Open, Download). So does the Type filter:
 * every letter is Tailored until a student can upload one.
 */
export function CoverLetters({ letters }: { letters: CoverLetter[] }) {
  const [query, setQuery] = useState("");
  const params = useShallowParams();
  const push = useShallowPush();
  const sort = LETTER_SORTS.find((s) => s.value === params.get("sort"))?.value ?? "modified";

  // In the address, as on Resumes, so Back and a reload keep it.
  function order(next: LetterSort) {
    push(next === "modified" ? "/cover-letters" : `/cover-letters?sort=${next}`, undefined, {
      replace: true,
    });
  }

  const words = searchWords(query);
  const shown = letters
    // What the row shows and nothing more, or a row stays for a reason the
    // student can't see.
    .filter((l) => matches(`${letterName(l)} ${letterJob(l)}`, words))
    .sort((a, b) =>
      sort === "name"
        ? letterName(a).localeCompare(letterName(b), undefined, { numeric: true })
        : (written(b) - written(a)) * (sort === "oldest" ? -1 : 1),
    );

  return (
    <>
      <ResumesHeader
        view="cover-letters"
        search={
          letters.length > 0 && (
            <SearchField
              id="cover-letters-search"
              label="Search cover letters"
              placeholder="Search by name or job"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className={RESUMES_SEARCH}
            />
          )
        }
      />
      {letters.length === 0 ? (
        // A signed letter, not the envelope: that is Email's (the design
        // kit's Icons page, KAN-826).
        <EmptyState Icon={SignatureIcon} title="No Cover Letters Yet" className="mt-4">
          When a job form asks for a cover letter, WorkIt writes it with your answers, and it shows
          here with the job it went to.
        </EmptyState>
      ) : (
        <>
          <div className="mt-3 flex items-center">
            <SortMenu value={sort} options={[...LETTER_SORTS]} onChange={order} />
          </div>
          {shown.length === 0 ? (
            <EmptyState
              Icon={SearchIcon}
              title="No Matching Cover Letters"
              className="mt-4"
              action={
                <Button variant="secondary" size="sm" onClick={() => setQuery("")}>
                  Clear Search
                </Button>
              }
            >
              None of your cover letters match this search.
            </EmptyState>
          ) : (
            <ResumeList label="Your Cover Letters" actions={false}>
              {shown.map((letter) => (
                <LetterRow
                  key={`${letter.job_id}/${letter.name}`}
                  href={letterHref(letter)}
                  name={letterName(letter)}
                  job={{
                    role: letterRole(letter),
                    company: letter.company
                      ? {
                          name: letter.company,
                          logoUrl: letter.logo_url,
                          domain: letter.company_domain,
                        }
                      : null,
                    line: letterJob(letter),
                  }}
                  type="tailored"
                  modifiedAt={letter.answered_at}
                />
              ))}
            </ResumeList>
          )}
        </>
      )}
    </>
  );
}
