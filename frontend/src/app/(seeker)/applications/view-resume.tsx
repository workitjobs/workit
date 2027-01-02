"use client";

import { EyeIcon } from "@phosphor-icons/react/ssr";
import { useEffect, useState, type Ref } from "react";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Skeleton } from "@/components/shadcn/skeleton";
import { Button, ButtonLink } from "@/components/ui/button";
import { LoadFailed } from "@/components/ui/load-failed";
import { cn } from "@/lib/cn";
import { openSentResume, type SentResumeFile } from "@/lib/sent-resume-actions";

type Viewed = { id: string; name: string; format: string };

/**
 * View Resume (KAN-267): the resume an application went out with, shown in
 * a dialog over the tracker, so looking at it never leaves the list. It is
 * rebuilt on the API, whichever kind it is: a built resume's snapshot is
 * rendered again and comes as the PDF itself (`data`); an uploaded resume's
 * file comes as a short-lived link signed to open in the browser; an upload
 * replaced or deleted since was rebuilt from its text (`rebuilt`), which the
 * dialog says, with Show Original Text for every word of the file. A Word
 * file cannot be shown in a browser, so the dialog sends the student to
 * Resumes & Experiences, where files download. Nothing downloads here.
 *
 * THE BUTTON READS "View" (2026-11-05), a full sm button, so it is a target
 * that reads as its own action, not as part of the row or card it sits on.
 * It named the resume until the user found the cut name ("The Allen
 * Institut…") read as a label, not a button; the name stays in its tooltip
 * and its accessible name ("View resume <name>"), so nothing is lost.
 * The callers keep a near miss from opening the application too (the list
 * cell, the card's strip), and a click inside the dialog stops at it.
 */
export function ViewResumeButton({
  resume,
  className,
  quiet = false,
}: {
  resume: Viewed;
  className?: string;
  /** Text, not a bordered button: a table's cell, where a bordered View
   *  beside a dash was the heaviest thing in its column (2026-11-10). */
  quiet?: boolean;
}) {
  const viewer = useResumeViewer(resume);
  return (
    <>
      <ViewButton resume={resume} onClick={viewer.show} className={className} quiet={quiet} />
      {viewer.dialog}
    </>
  );
}

/** The button alone, for a caller that opens the viewer from elsewhere too
 *  (./[jobId]/sent-resume-row.tsx). */
export function ViewButton({
  ref,
  resume,
  onClick,
  className,
  quiet = false,
}: {
  ref?: Ref<HTMLButtonElement>;
  resume: Viewed;
  onClick: () => void;
  className?: string;
  quiet?: boolean;
}) {
  return (
    <Button
      ref={ref}
      variant={quiet ? "ghost" : "secondary"}
      size="sm"
      onClick={onClick}
      title={`View ${resume.name}`}
      aria-label={`View resume ${resume.name}`}
      className={cn("max-w-full min-w-0", className)}
    >
      <EyeIcon aria-hidden />
      View
    </Button>
  );
}

/** View Resume's dialog and what opens it, for a button or a row. */
export function useResumeViewer(resume: Viewed) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<SentResumeFile | null>(null);
  // What the frame shows: the signed link as it is, or the PDF's bytes as a
  // Blob URL, made when the file arrives and freed when this unmounts.
  const [src, setSrc] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showText, setShowText] = useState(false);
  const word = resume.format === "docx";

  async function show() {
    setOpen(true);
    // A snapshot's PDF is kept for the next open; a stored file's link lasts
    // 5 minutes, so each open asks for a new one.
    if (word || (file && !file.url)) return;
    setError(null);
    const { data, error } = await openSentResume(resume.id);
    if (!data) return setError(error ?? "Could not open the resume.");
    setFile(data);
    setSrc(data.url ?? (data.data ? blobUrl(data.data, data.content_type) : null));
  }

  useEffect(() => {
    if (src?.startsWith("blob:")) return () => URL.revokeObjectURL(src);
  }, [src]);

  const dialog = (
    <Dialog open={open} onOpenChange={setOpen}>
      {/* React passes a click inside the dialog up to the row or card it
            was opened from, portal or not: stop it here, so reading the
            resume never opens the application. */}
      {/* 92% of the window each way, whatever its size (vw and vh follow
            a resize): a resume needs the room. A fixed width left it a
            narrow strip on a wide screen, and 80% still looked squished. A flex column, so the frame takes
            whatever the title leaves. */}
      <DialogContent
        className="flex h-[92vh] w-[92vw] max-w-none flex-col sm:max-w-none"
        onClick={(event) => event.stopPropagation()}
      >
        <DialogHeader>
          <DialogTitle className="truncate">{resume.name}</DialogTitle>
          {/* The title says which resume; a visible line saying it was sent
                repeated the page around it. Kept for screen readers, which
                announce a dialog by its description. */}
          <DialogDescription className="sr-only">
            The resume you sent with this application.
          </DialogDescription>
        </DialogHeader>
        {word ? (
          <div className="flex flex-col items-start gap-3">
            <p className="text-body text-ink-muted">
              A Word file cannot be shown here. Open it from Resumes.
            </p>
            <ButtonLink href="/resumes" variant="secondary">
              Go to Resumes
            </ButtonLink>
          </div>
        ) : error ? (
          <LoadFailed
            compact
            title="This Resume Isn't Loading Right Now"
            onRetry={show}
            detail={process.env.NODE_ENV === "development" ? error : undefined}
          >
            We couldn&apos;t open the file. Try again in a few minutes.
          </LoadFailed>
        ) : file == null ? (
          // The frame's place while the file comes (KAN-819), never a
          // "Loading…" line: a page-sized bar where the resume will show.
          <div role="status" className="flex min-h-0 flex-1">
            <span className="sr-only">Loading the resume</span>
            <Skeleton aria-hidden="true" className="rounded-card h-full w-full" />
          </div>
        ) : (
          <ResumeFile
            file={file}
            src={src}
            showText={showText}
            onToggleText={() => setShowText((s) => !s)}
          />
        )}
      </DialogContent>
    </Dialog>
  );
  return { show, dialog };
}

function ResumeFile({
  file,
  src,
  showText,
  onToggleText,
}: {
  file: SentResumeFile;
  src: string | null;
  showText: boolean;
  onToggleText: () => void;
}) {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      {file.rebuilt && (
        <div className="text-note text-ink-muted flex flex-wrap items-center gap-x-3 gap-y-1">
          <p>
            Rebuilt from your uploaded file. The layout and some sections may differ from what you
            sent.
          </p>
          {file.original_text && (
            <Button variant="ghost" onClick={onToggleText}>
              {showText ? "Show the Resume" : "Show Original Text"}
            </Button>
          )}
        </div>
      )}
      {showText && file.original_text ? (
        <pre className="text-note text-ink bg-well rounded-card min-h-0 flex-1 overflow-auto p-4 font-sans whitespace-pre-wrap">
          {file.original_text}
        </pre>
      ) : (
        src && (
          <iframe
            src={src}
            title={file.file_name}
            className="border-border rounded-card min-h-0 w-full flex-1 border bg-white"
          />
        )
      )}
    </div>
  );
}

/** The PDF's bytes, from base64, as a URL the frame can show. */
function blobUrl(data: string, contentType: string) {
  const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
  return URL.createObjectURL(new Blob([bytes], { type: contentType }));
}
