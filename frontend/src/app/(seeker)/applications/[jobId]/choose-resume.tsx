"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type RefObject } from "react";

import { leaveReasonOf } from "@/app/(seeker)/experiences/entry-dialog";
import { FileIcon } from "@/components/icons";
import {
  ReadingStep,
  useReadingReview,
  type ReadingLeave,
} from "@/components/resume-reading/reading-review";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";
import type { ResumeItem } from "@/lib/resume-actions";
import { applyWithResume } from "@/lib/sent-resume-actions";

import { markApplied } from "../../jobs/actions";
import {
  firstChoice,
  loadChoices,
  ResumeLists,
  ResumeListsSkeleton,
  type Choice,
} from "../../jobs/resume-picker";

/**
 * Which Resume Did You Send? (KAN-1162), for an application already sent
 * that names no resume, or the wrong one: one marked applied by hand has
 * none, and the student wants to read it again before an interview. The
 * same list and the same two writes as "Did You Apply?"
 * (../../jobs/apply-button.tsx), which only a job not yet applied to opens:
 * the pick is kept as a sent resume, then the application names it.
 * `mark_applied` on the API keeps a later stage and the first applied day,
 * so naming a resume never moves the application.
 *
 * WorkIt keeps the resume as it is today, not as it was on the day it went
 * out, so the dialog says so.
 */
export function ChooseResume({ jobId, change = false }: { jobId: string; change?: boolean }) {
  const [open, setOpen] = useState(false);
  // Escape, the × and a press outside, while an upload's review is a step
  // here: the review asks before its reading goes.
  const guard = useRef<ReadingLeave>(null);
  return (
    <>
      {change ? (
        <Button variant="ghost" size="sm" onClick={() => setOpen(true)}>
          Change
          <span className="sr-only"> the resume you sent</span>
        </Button>
      ) : (
        <Button variant="secondary" size="sm" onClick={() => setOpen(true)}>
          <FileIcon aria-hidden />
          Choose Resume
        </Button>
      )}
      <Dialog
        open={open}
        onOpenChange={(next, details) =>
          !next && guard.current ? guard.current(leaveReasonOf(details.reason)) : setOpen(next)
        }
      >
        <DialogContent className="sm:max-w-3xl">
          {open && <Pick jobId={jobId} guard={guard} onDone={() => setOpen(false)} />}
        </DialogContent>
      </Dialog>
    </>
  );
}

function Pick({
  jobId,
  guard,
  onDone,
}: {
  jobId: string;
  guard: RefObject<ReadingLeave | null>;
  onDone: () => void;
}) {
  const router = useRouter();
  const [choices, setChoices] = useState<Choice[] | null>(null);
  const [uploads, setUploads] = useState<ResumeItem[]>([]);
  const [picked, setPicked] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const onUploadBusy = useCallback((busy: boolean) => setUploading(busy), []);
  const review = useReadingReview();
  const checking = review.check != null;

  useEffect(() => {
    let live = true;
    void loadChoices(jobId).then(({ choices, uploads, error }) => {
      if (!live) return;
      setChoices(choices);
      setUploads(uploads);
      if (error) setError(error);
      setPicked(firstChoice(choices)?.key ?? null);
    });
    return () => {
      live = false;
    };
  }, [jobId]);

  // A file uploaded here (or the resume it duplicates) becomes the pick.
  async function uploaded(id: string) {
    const next = await loadChoices(jobId);
    setChoices(next.choices);
    setUploads(next.uploads);
    if (next.error) setError(next.error);
    setPicked(`uploaded:${id}`);
  }

  async function save() {
    const choice = choices?.find((c) => c.key === picked);
    if (!choice) return;
    setSaving(true);
    setError(null);
    const kept = await applyWithResume(choice.source, jobId);
    const failed = kept.data ? (await markApplied(jobId, kept.data.id)).error : kept.error;
    setSaving(false);
    if (failed) return setError(failed);
    onDone();
    router.refresh();
  }

  return (
    <>
      <ReadingStep review={review} guard={guard} />
      {!checking && (
        <DialogHeader>
          <DialogTitle>Which Resume Did You Send?</DialogTitle>
          <DialogDescription>
            WorkIt keeps a copy with this application, as the resume is today. Pick it even if you
            sent it somewhere else.
          </DialogDescription>
        </DialogHeader>
      )}
      <DialogBody frameClassName={cn(checking && "hidden")}>
        {choices == null ? (
          <ResumeListsSkeleton />
        ) : (
          <ResumeLists
            name="sent-with"
            choices={choices}
            empty={
              error
                ? "Your resumes aren't loading right now."
                : "None yet. Upload the file you sent."
            }
            picked={picked}
            onPick={setPicked}
            upload={{ uploads, onUploaded: uploaded, onBusyChange: onUploadBusy, review }}
          />
        )}
        {error && (
          <p role="alert" className="text-note text-danger">
            {error}
          </p>
        )}
      </DialogBody>
      {!checking && (
        <DialogFooter>
          <Button variant="secondary" onClick={onDone}>
            Cancel
          </Button>
          <Button onClick={save} disabled={saving || uploading || picked == null}>
            {saving ? "Saving…" : "Keep This Resume"}
          </Button>
        </DialogFooter>
      )}
    </>
  );
}
