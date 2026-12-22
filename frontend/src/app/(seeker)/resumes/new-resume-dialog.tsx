"use client";

import { FileTextIcon } from "@phosphor-icons/react/ssr";
import { useState } from "react";

import { TABLE_HEAD_ROW, tableRow, UNDER_HEADINGS } from "@/components/dialog-rows";
import { ArrowLeftIcon, UploadIcon } from "@/components/icons";
import { ScrollEdges } from "@/components/scroll-edges";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { matches, searchWords } from "@/components/resume-list";
import {
  PrimaryBadge,
  RESUME_TD,
  RESUME_TH,
  TargetJob,
  type GridCompany,
} from "@/components/resume-row";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/shadcn/table";
import { Button } from "@/components/ui/button";
import { IconButton } from "@/components/ui/icon-button";
import { Missing } from "@/components/ui/missing";
import { STICKY_HEAD, STICKY_TH } from "@/components/fill-page";
import { OptionRow } from "@/components/ui/option-row";
import { Radio } from "@/components/ui/radio-row";
import { SearchField } from "@/components/ui/search-field";
import { NoMatches } from "@/components/ui/no-matches";
import { cn } from "@/lib/cn";
import type { BuiltResume } from "@/lib/built-resume-actions";
import type { ResumeItem } from "@/lib/resume-actions";

import { LocalDate } from "../local-time";
import { ResumePreviewPane, sourceOfKey, ViewButton } from "../jobs/[jobId]/tailor/resume-preview";
import type { Source } from "../jobs/resume-picker";

/**
 * The New Resume dialog, which Generate Resume opens on the Resumes page
 * (2026-11-11, after Simplify's "How would you like to create this
 * resume?"): the three ways to start a resume in one place. Upload Resume
 * was its own button beside Generate Resume until then; the user wanted
 * one button, named for the main way. The dialog was titled "Generate a
 * Resume" until KAN-825, which named it for all three, Upload among them;
 * the button keeps its name.
 *
 *   Start From Your Experiences  Generate as it was: every bank entry, the
 *                                duplicate check, then the editor
 *                                (./built-resumes.tsx, `generate`)
 *   Upload a Resume              the page's file picker (./upload-resume.tsx,
 *                                `pick`); its experiences join the bank
 *   Start With a Resume You Have  a small Documents table (`StartTable`):
 *                                a radio per row, the name with the
 *                                Primary badge, Target Job, Date Modified
 *                                and View, always shown, which shows the
 *                                resume in this dialog's place, with Back
 *                                (no second dialog over this one); then Start From
 *                                This Resume: a built resume copied, or one
 *                                upload's own entries as a new resume
 *                                (POST .../built-resumes/copy), opened in
 *                                the editor
 *
 * The first two are the shared option rows (components/ui/option-row.tsx,
 * Auto Apply's old setup row), and act at once; the third needs a pick, so it
 * ends with the footer's filled button, as every resume picker does.
 *
 * The table scrolls inside itself and nothing else moves (2026-11-11, the
 * user's call): the header, the ways to start, the search and the footer
 * stay put. The whole dialog scrolled as one at first, with the footer's
 * buttons below the window, and then its body scrolled. The third way was "Copy a Resume You Have", over
 * Tailor's picker cards (a star at the right end, the type's badge on
 * every card, View on hover) until then; the user wanted a table's few
 * columns, the badge by the name, and no type.
 */
export function NewResumeDialog({
  open,
  onOpenChange,
  built,
  uploaded,
  onGenerate,
  onUpload,
  uploadDisabled,
  onCopy,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  built: BuiltResume[];
  uploaded: ResumeItem[];
  onGenerate: () => void;
  /** Opens the file picker. Called in the click, as a browser requires. */
  onUpload: () => void;
  /** Why Upload is off (the five-upload limit), or null. */
  uploadDisabled: string | null;
  /** Makes the new resume and opens it; its error, if any, shows here. */
  onCopy: (source: Source) => Promise<string | null>;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[min(52rem,calc(100dvh-2rem))] overflow-hidden sm:max-w-4xl">
        {open && (
          <Body
            built={built}
            uploaded={uploaded}
            onClose={() => onOpenChange(false)}
            onGenerate={onGenerate}
            onUpload={onUpload}
            uploadDisabled={uploadDisabled}
            onCopy={onCopy}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

/** One resume to start from, as the table draws it. */
type StartRow = {
  key: string;
  name: string;
  primary: boolean;
  /** The Documents table's Date Modified: the last edit, else when made. */
  modified: string | null;
  /** A tailored resume's posting title. */
  role: string | null;
  company: GridCompany | null;
  source: Source;
};

/** Every resume, the primary first, then the newest. */
function rowsOf(built: BuiltResume[], uploaded: ResumeItem[]): StartRow[] {
  return [
    ...built.map((r) => ({
      key: `built:${r.id}`,
      name: r.name,
      primary: r.is_default,
      modified: r.edited_at ?? r.created_at,
      role: r.job_posting_id ? (r.posting_title ?? "A job posting") : null,
      company:
        r.job_posting_id && r.posting_company
          ? {
              name: r.posting_company,
              logoUrl: r.posting_logo_url,
              domain: r.posting_company_domain,
            }
          : null,
      source: { builtResumeId: r.id } as Source,
    })),
    ...uploaded
      .filter((r) => r.storage_path)
      .map((r) => ({
        key: `uploaded:${r.id}`,
        name: r.original_filename ?? "Uploaded resume",
        primary: r.is_default,
        modified: r.created_at,
        role: null,
        company: null,
        source: { uploadedResumeId: r.id } as Source,
      })),
  ].sort(
    (a, b) =>
      Number(b.primary) - Number(a.primary) ||
      Date.parse(b.modified ?? "0") - Date.parse(a.modified ?? "0"),
  );
}

function Body({
  built,
  uploaded,
  onClose,
  onGenerate,
  onUpload,
  uploadDisabled,
  onCopy,
}: {
  built: BuiltResume[];
  uploaded: ResumeItem[];
  onClose: () => void;
  onGenerate: () => void;
  onUpload: () => void;
  uploadDisabled: string | null;
  onCopy: (source: Source) => Promise<string | null>;
}) {
  const rows = rowsOf(built, uploaded);
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const words = searchWords(query);
  const shown = rows.filter((r) =>
    matches(`${r.name} ${r.role ?? ""} ${r.company?.name ?? ""}`, words),
  );
  // The resume View shows in place of the list (2026-11-11): View opened
  // the preview as a second dialog over this one, the user's "weird".
  const [viewing, setViewing] = useState<StartRow | null>(null);
  const row = viewing ?? rows.find((r) => r.key === picked) ?? null;

  async function start() {
    if (!row) return;
    setBusy(true);
    setError(null);
    const failed = await onCopy(row.source);
    // On success the editor's page takes over; the dialog stays until then.
    if (failed) {
      setBusy(false);
      setError(failed);
    }
  }

  return (
    <>
      {viewing ? (
        // The resume, with the way back to the list in the title's place.
        <DialogHeader className="flex-row items-center">
          <IconButton
            place="row"
            className="-my-1 -ml-2"
            label="Back to your resumes"
            tooltip={false}
            onClick={() => setViewing(null)}
          >
            <ArrowLeftIcon />
          </IconButton>
          <DialogTitle className="min-w-0 truncate">{viewing.name}</DialogTitle>
          <DialogDescription className="sr-only">A preview of this resume.</DialogDescription>
        </DialogHeader>
      ) : (
        <DialogHeader>
          <DialogTitle>New Resume</DialogTitle>
          <DialogDescription>
            Start from your experiences, upload a resume, or start with one you already have.
          </DialogDescription>
        </DialogHeader>
      )}

      {viewing && (
        <div className="flex min-h-[min(40rem,60dvh)] flex-auto flex-col">
          <ResumePreviewPane source={sourceOfKey(viewing.key)} label={viewing.name} />
        </div>
      )}

      {/* The table scrolls, not this (2026-11-11, the user's call): the ways
          to start and the search stay put and the table takes the rest. On
          a window too short for the table's 14rem, this scrolls instead. */}
      {/* Kept while a resume shows, hidden, so Back finds the search and
          the pick as they were. */}
      <DialogBody frameClassName={cn(viewing && "hidden")} className="gap-5 *:shrink">
        <div className="-mx-3 shrink-0!">
          <OptionRow
            className="rounded-control px-3"
            icon={<FileTextIcon aria-hidden className="text-ink size-5" />}
            title="Start From Your Experiences"
            line="Every experience in your bank, ready to edit."
            onClick={() => {
              onClose();
              onGenerate();
            }}
          />
          <OptionRow
            className="rounded-control px-3"
            icon={<UploadIcon className="text-ink size-5" />}
            title="Upload a Resume"
            line={uploadDisabled ?? "A PDF or Word file. Its experiences join your bank."}
            disabled={uploadDisabled != null}
            onClick={() => {
              onUpload();
              onClose();
            }}
          />
        </div>

        <section
          aria-labelledby="start-with"
          className="flex min-h-0 min-w-0 flex-auto flex-col gap-3"
        >
          <div>
            <h3 id="start-with" className="text-body text-ink font-semibold">
              Start With a Resume You Have
            </h3>
            <p className="text-note text-ink-meta mt-0.5">
              A new resume starts as the one you pick prints, so you can change it and keep the
              original.
            </p>
          </div>
          {rows.length === 0 ? (
            <p className="text-note text-ink-meta py-2">
              You have no resumes yet. Start from your experiences or upload one.
            </p>
          ) : (
            <>
              <SearchField
                className="shrink-0"
                id="start-with-search"
                label="Search resumes"
                placeholder="Search by name or job"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
              {shown.length === 0 ? (
                <NoMatches>None of your resumes match.</NoMatches>
              ) : (
                <StartTable rows={shown} picked={picked} onPick={setPicked} onView={setViewing} />
              )}
            </>
          )}
        </section>
      </DialogBody>

      <DialogFooter>
        {error && (
          <p role="alert" className="text-note text-danger sm:mr-auto">
            {error}
          </p>
        )}
        {viewing ? (
          <Button variant="secondary" onClick={() => setViewing(null)}>
            Back
          </Button>
        ) : (
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
        )}
        <Button onClick={() => void start()} disabled={!row || busy}>
          {busy ? "Starting…" : "Start From This Resume"}
        </Button>
      </DialogFooter>
    </>
  );
}

/** A pinned heading without the page table's rule: `ScrollEdges` draws the
 *  line, and only while rows have scrolled under it. */
const HEADING = cn(STICKY_TH, "shadow-none");

/**
 * The resumes to start from as a small Documents table
 * (resumes/resume-list.tsx, components/resume-row.tsx): a radio, Name with
 * the Primary badge beside it, Target Job (a dash for none), Date Modified,
 * and View, always shown. No Type: the user found it took room a choice
 * did not need. A click anywhere on a row picks it; the radios are one
 * group, so the arrow keys move the pick. Below `@2xl` of the table Target
 * Job folds under the name, as the Documents table's does, and below `@md`
 * so does Date Modified, for a resume with no job: on a phone the fixed
 * columns left the name about 40px, and the primary's did not show at all
 * (KAN-1138).
 */
function StartTable({
  rows,
  picked,
  onPick,
  onView,
}: {
  rows: StartRow[];
  picked: string | null;
  onPick: (key: string) => void;
  /** Shows the resume in the dialog's place. */
  onView: (row: StartRow) => void;
}) {
  return (
    // Fills what the dialog leaves it, at least 14rem, and scrolls inside
    // itself under its pinned headings (components/fill-page.ts).
    <ScrollEdges className={cn("@container -mx-3 min-h-56 flex-auto", UNDER_HEADINGS)}>
      <Table
        aria-label="Your resumes"
        className="table-fixed"
        containerClassName="min-h-0 flex-auto overflow-y-auto overscroll-none"
      >
        <TableHeader className={STICKY_HEAD}>
          <TableRow className={TABLE_HEAD_ROW}>
            <TableHead className={cn(HEADING, "w-10 pr-0")}>
              <span className="sr-only">Pick</span>
            </TableHead>
            <TableHead className={cn(RESUME_TH, HEADING)}>Name</TableHead>
            <TableHead className={cn(RESUME_TH, HEADING, "hidden w-64 @2xl:table-cell")}>
              Target Job
            </TableHead>
            <TableHead className={cn(RESUME_TH, HEADING, "hidden w-32 @md:table-cell")}>
              Date Modified
            </TableHead>
            <TableHead className={cn(HEADING, "w-24")}>
              <span className="sr-only">View</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => {
            const on = row.key === picked;
            return (
              <TableRow
                key={row.key}
                onClick={() => onPick(row.key)}
                className={cn("h-14 cursor-pointer", tableRow(on))}
              >
                <TableCell className="pr-0">
                  <Radio
                    name="start-with"
                    value={row.key}
                    checked={on}
                    onChange={() => onPick(row.key)}
                    aria-label={`Start with ${row.name}`}
                  />
                </TableCell>
                <TableCell className={cn(RESUME_TD, "overflow-hidden py-2")}>
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="text-label text-ink truncate font-medium" title={row.name}>
                      {row.name}
                    </span>
                    {row.primary && <PrimaryBadge />}
                  </div>
                  {row.role ? (
                    <p className="text-ink-meta truncate @2xl:hidden">
                      {row.company ? `${row.role} at ${row.company.name}` : row.role}
                    </p>
                  ) : (
                    row.modified && (
                      <p className="text-ink-meta truncate @md:hidden">
                        <LocalDate at={row.modified} />
                      </p>
                    )
                  )}
                </TableCell>
                <TableCell className={cn(RESUME_TD, "hidden @2xl:table-cell")}>
                  {row.role ? (
                    <TargetJob role={row.role} company={row.company} />
                  ) : (
                    <Missing word="No target job" />
                  )}
                </TableCell>
                <TableCell className={cn(RESUME_TD, "hidden @md:table-cell")}>
                  {row.modified && <LocalDate at={row.modified} />}
                </TableCell>
                {/* Its own click: View opens the resume, not a pick. */}
                <TableCell className="pl-0 text-center" onClick={(e) => e.stopPropagation()}>
                  <ViewButton name={row.name} onClick={() => onView(row)} />
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </ScrollEdges>
  );
}
