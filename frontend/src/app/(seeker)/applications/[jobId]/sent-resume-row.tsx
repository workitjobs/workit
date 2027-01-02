"use client";

import { useRef, type ReactNode } from "react";

import { FileIcon, PdfIcon } from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import type { SentResume } from "@/lib/sent-resume-actions";

import { ResumeThumbnail } from "../../jobs/[jobId]/tailor/resume-preview";
import { LocalDate } from "../../local-time";
import { useResumeViewer, ViewButton } from "../view-resume";
import { SentDocument } from "./sent-document";

/**
 * One sent resume in What You Sent's Documents card (KAN-317): its page, its
 * whole name, how it went out and View, which opens the snapshot, not the
 * editor or the file: what was sent may differ from the resume today.
 *
 * The one the application names (KAN-267) says it went with the
 * application and leaves its day out, since the timeline's Applied step
 * has it. It wore the Applied badge, which was the stage a second time.
 *
 * TWO SIZES (2026-12-25). Beside anything else that was sent it is a small
 * page (./sent-document.tsx), so the questions start on the first screen.
 * Alone (`alone`), as on most applications, it shows its first page whole
 * and as wide as it can be read: small, it left the tab a blank screen. A
 * press on either page opens the resume, as View does; View is the one a
 * keyboard or a screen reader meets.
 */
export function SentResumeRow({
  resume,
  appliedWith,
  alone,
  action,
}: {
  resume: SentResume;
  appliedWith: boolean;
  /** Nothing else was sent with it. */
  alone: boolean;
  /** A second control beside View. */
  action?: ReactNode;
}) {
  const viewer = useResumeViewer(resume);
  const view = useRef<HTMLButtonElement>(null);
  const open = () => {
    // The viewer gives focus back here on close, never to a hidden button.
    view.current?.focus();
    viewer.show();
  };
  const when = appliedWith ? (
    "Sent with your application"
  ) : (
    <>
      Sent <LocalDate at={resume.created_at} />
    </>
  );
  const buttons = (
    <>
      {resume.rebuilt && <Badge tone="inert">Rebuilt</Badge>}
      <ViewButton ref={view} resume={resume} onClick={viewer.show} />
      {action}
    </>
  );
  const pdf = resume.format === "pdf";

  if (!alone) {
    return (
      <>
        <SentDocument
          title="Resume"
          detail={
            <>
              <span className="text-ink-muted block">{resume.name}</span>
              {when}
            </>
          }
          page={
            pdf ? (
              <ResumeThumbnail source={{ sent_resume_id: resume.id }} whole />
            ) : (
              <span className="text-note text-ink-meta m-auto flex flex-col items-center gap-1.5">
                <FileIcon aria-hidden className="size-6" />
                {resume.format.toUpperCase()}
              </span>
            )
          }
          onOpen={open}
        >
          {buttons}
        </SentDocument>
        {viewer.dialog}
      </>
    );
  }
  return (
    <li className="@container">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2.5">
        <PdfIcon className="size-5 shrink-0 self-start @md:self-center" />
        <div className="min-w-0 flex-1 basis-48">
          <p className="text-body text-ink font-medium break-words">{resume.name}</p>
          <p className="text-note text-ink-meta mt-0.5">
            {when}
            {" · "}
            {resume.format.toUpperCase()}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 pl-8 @md:pl-0">{buttons}</div>
      </div>
      {pdf && (
        <button
          type="button"
          tabIndex={-1}
          aria-hidden="true"
          onClick={open}
          className="bg-well rounded-card mt-4 block w-full cursor-pointer p-3 *:mx-auto *:max-w-[46rem] empty:hidden @md:p-4"
        >
          <ResumeThumbnail source={{ sent_resume_id: resume.id }} whole />
        </button>
      )}
      {viewer.dialog}
    </li>
  );
}
