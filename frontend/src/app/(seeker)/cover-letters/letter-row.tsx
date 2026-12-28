"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { ClickableRow } from "@/components/clickable-row";
import { rowFill } from "@/components/fill-page";
import {
  RESUME_TARGET_COL,
  RESUME_TD,
  RESUME_TYPE_COL,
  RESUME_TYPE_ICON,
  TargetJob,
  type GridCompany,
} from "@/components/resume-row";
import { PickBox } from "@/components/selection-bar";
import { Checkbox } from "@/components/shadcn/checkbox";
import { TableCell } from "@/components/shadcn/table";
import { cn } from "@/lib/cn";

import { LocalDate } from "../local-time";

/** Written for one job, or the student's own file: the Resumes tab's words.
 *  A letter the student pasted for a job is Tailored too: how its text came
 *  in is nothing to sort by, and WorkIt can't always tell (a letter WorkIt
 *  for Mac sent keeps only whether AI wrote it). */
export type LetterType = "tailored" | "uploaded";

/** The types' words, with the Resumes tab's glyphs. */
export const LETTER_TYPES = [
  { value: "tailored", label: "Tailored", Icon: RESUME_TYPE_ICON.tailored },
  { value: "uploaded", label: "Uploaded", Icon: RESUME_TYPE_ICON.uploaded },
] as const;

/** One letter in the Resumes tab's table (../resumes/resume-list.tsx), cell
 *  for cell as a resume's row (`ResumeCard`). The real list draws it
 *  (./cover-letters.tsx) and so does the design's (./mock/). */
export function LetterRow({
  id,
  href,
  name,
  job,
  type,
  modifiedAt,
  pick,
  menu,
}: {
  /** The name link's id, for the focus to come back to. */
  id?: string;
  href: string;
  name: string;
  /** Null for an upload, which belongs to no one job. `line` is the job
   *  under the name, where the table has no room for its column. */
  job: { role: string; company: GridCompany | null; line: string } | null;
  type: LetterType;
  modifiedAt: string | null;
  /** The select box; none while nothing can be done with a pick. */
  pick?: { picked: boolean; onPick: (on: boolean) => void };
  /** The actions' cell; none when the list has no such column. */
  menu?: ReactNode;
}) {
  const { Icon, label } = LETTER_TYPES.find((t) => t.value === type)!;
  return (
    <ClickableRow href={href} className={cn("h-14", rowFill(pick?.picked ?? false))}>
      <TableCell className={cn(RESUME_TD, "overflow-hidden py-2")}>
        <div className="flex min-w-0 items-center gap-2">
          {pick && (
            <PickBox>
              <Checkbox
                className="border-ink-meta"
                checked={pick.picked}
                onCheckedChange={(on) => pick.onPick(on === true)}
                aria-label={`Select ${name}`}
              />
            </PickBox>
          )}
          <Link
            id={id}
            href={href}
            title={name}
            className="text-label text-ink hover:text-brand focus-visible:ring-brand-ring -my-1 min-w-0 truncate rounded-xs py-1 font-medium transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none"
          >
            {name}
          </Link>
        </div>
        {job && (
          <p className={cn("text-note text-ink-meta truncate @4xl:hidden", pick && "pl-6")}>
            {job.line}
          </p>
        )}
      </TableCell>
      <TableCell className={cn(RESUME_TD, RESUME_TARGET_COL)}>
        {job ? (
          <TargetJob role={job.role} company={job.company} className="hidden @4xl:flex" />
        ) : (
          <span className="hidden @4xl:inline">
            <span aria-hidden="true" className="text-ink-faint">
              —
            </span>
            <span className="sr-only">No target job</span>
          </span>
        )}
      </TableCell>
      <TableCell className={cn(RESUME_TD, RESUME_TYPE_COL)}>
        {/* A kind, not a status: its grey glyph and its word, no colour
            (docs/design.md, "A kind is not a status"). */}
        <span className="text-ink-muted hidden items-center gap-1.5 @2xl:flex">
          <Icon aria-hidden className="text-ink-meta size-4 shrink-0" />
          {label}
        </span>
      </TableCell>
      <TableCell className={cn(RESUME_TD, "overflow-hidden")}>
        {modifiedAt && <LocalDate at={modifiedAt} />}
      </TableCell>
      {menu && (
        <TableCell className="pr-2 pl-0">
          <div className="flex items-center justify-end">{menu}</div>
        </TableCell>
      )}
    </ClickableRow>
  );
}
