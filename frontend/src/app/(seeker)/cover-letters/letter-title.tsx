"use client";

import { FileArrowDownIcon } from "@phosphor-icons/react/ssr";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { downloadCoverLetter, type CoverLetterFile } from "@/lib/cover-letter-actions";
import { saveFile } from "@/lib/save-file";

import { DownloadNotes } from "../resumes/download-menu";

const save = (file: CoverLetterFile) =>
  saveFile({ data: file.pdf, contentType: "application/pdf", fileName: file.file_name });

/**
 * One letter's Download, for its page and for an application's viewer
 * (../applications/[jobId]/sent-letter.tsx). The API makes the PDF, which
 * takes a few seconds, so `busy` is for the button to say so and take no
 * second click. One with characters its font can't draw waits for Download
 * Anyway, as a resume's does: `notes` holds that and any failure.
 */
export function useLetterDownload(
  /** What the API knows it by; null when the letter did not load. */
  letter: { jobId: string; name: string } | null,
) {
  const [busy, setBusy] = useState(false);
  const [held, setHeld] = useState<CoverLetterFile | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function download() {
    if (!letter) return;
    setBusy(true);
    setHeld(null);
    setError(null);
    const { data, error } = await downloadCoverLetter(letter.jobId, letter.name);
    setBusy(false);
    if (!data) return setError(error);
    if (data.missing_characters.length) return setHeld(data);
    save(data);
  }

  const notes = (
    <DownloadNotes
      download={{
        held,
        error,
        keep: () => {
          if (held) save(held);
          setHeld(null);
        },
        cancel: () => setHeld(null),
      }}
      fix="The rest of the letter prints as it is."
    />
  );
  return { download, busy, notes };
}

/**
 * A letter's title row, as an upload's (../resumes/uploaded/[id]/viewer.tsx):
 * its name, then Download, the page's one filled button, whose word folds
 * away under @md.
 */
export function LetterTitle({
  name,
  letter,
}: {
  name: string;
  letter: { jobId: string; name: string } | null;
}) {
  const { download, busy, notes } = useLetterDownload(letter);
  return (
    <>
      <div className="flex items-center gap-3">
        {/* The size and height `TitleName` draws an h1 at */}
        <h1
          title={name}
          className="text-title @3xl/main:text-heading text-ink min-w-0 flex-1 truncate py-1"
        >
          {name}
        </h1>
        {letter && (
          <Button size="sm" onClick={download} disabled={busy}>
            <FileArrowDownIcon aria-hidden className="size-4" />
            <span className="@max-md/main:sr-only">{busy ? "Making PDF…" : "Download"}</span>
          </Button>
        )}
      </div>
      {notes}
    </>
  );
}
