"use client";

import { CopySimpleIcon, EyeIcon, FileArrowDownIcon } from "@phosphor-icons/react/ssr";
import { useRef, useState } from "react";

import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import type { CoverLetter } from "@/lib/cover-letter-actions";
import { cn } from "@/lib/cn";

import { useLetterDownload } from "../../cover-letters/letter-title";
import { SentDocument } from "./sent-document";

/**
 * The cover letter an application went out with, beside its resume (the
 * user's call, 2026-12-25). It was one more answer among the form's
 * questions, two hundred words long.
 *
 * WorkIt keeps a letter as its words, so the page is drawn here as the
 * letter's own page draws it (../../cover-letters/letter-paper.tsx): 8.5 by
 * 11 with 1in margins and 11pt words, all in the page's own width (`cqw`),
 * so the small one is the large one, smaller. Download is that page's too.
 */
export function SentLetter({ letter }: { letter: CoverLetter }) {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const view = useRef<HTMLButtonElement>(null);
  const { download, busy, notes } = useLetterDownload({ jobId: letter.job_id, name: letter.name });

  async function copy() {
    try {
      await navigator.clipboard.writeText(letter.text);
      toast.show({ message: "Cover letter copied." });
    } catch {
      toast.show({ message: "Couldn't copy the cover letter." });
    }
  }

  return (
    <>
      <SentDocument
        title="Cover Letter"
        // The API names a letter that went out by its place on the form; any
        // other was saved for the form, which the student may have changed.
        detail={
          <>
            {letter.name.startsWith("sent-")
              ? "Sent with your application"
              : "Written for this application"}
            {!letter.own && (
              <span className="mt-1.5 block">
                <Badge tone="neutral">Written by AI</Badge>
              </span>
            )}
          </>
        }
        page={<Page text={letter.text} />}
        onOpen={() => {
          // The dialog gives focus back here on close, never to a hidden button.
          view.current?.focus();
          setOpen(true);
        }}
      >
        <Button
          ref={view}
          variant="secondary"
          size="sm"
          aria-label="View cover letter"
          onClick={() => setOpen(true)}
        >
          <EyeIcon aria-hidden />
          View
        </Button>
      </SentDocument>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-4xl">
          <DialogHeader>
            <DialogTitle>Cover Letter</DialogTitle>
            <DialogDescription className="sr-only">
              The cover letter for this application.
            </DialogDescription>
          </DialogHeader>
          <DialogBody className="flex flex-col gap-3">
            {notes}
            <div className="bg-well rounded-card p-3 sm:p-6">
              <div className="border-border-subtle mx-auto max-w-[46rem] border shadow-sm">
                <Page text={letter.text} readable />
              </div>
            </div>
          </DialogBody>
          <DialogFooter>
            <Button variant="secondary" onClick={() => void copy()}>
              <CopySimpleIcon aria-hidden />
              Copy
            </Button>
            <Button onClick={() => void download()} disabled={busy}>
              <FileArrowDownIcon aria-hidden />
              {busy ? "Making PDF…" : "Download"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** `readable`: on a phone the words keep a size to read, not the page's. */
function Page({ text, readable = false }: { text: string; readable?: boolean }) {
  return (
    <div className="@container w-full text-left">
      <div
        className={cn(
          "bg-panel text-ink aspect-[8.5/11] w-full leading-relaxed break-words whitespace-pre-wrap",
          readable
            ? "text-body px-6 py-8 @lg:p-[11.76cqw] @lg:text-[1.8cqw]"
            : "p-[11.76cqw] text-[1.8cqw]",
        )}
      >
        {text}
      </div>
    </div>
  );
}
