"use client";

import {
  useCallback,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
  type Ref,
  type RefObject,
} from "react";

import {
  BankDialog,
  ConfirmBar,
  DialogHead,
  EntryPane,
  useFocusOnClose,
  type EntryPaneHandle,
  type LeaveReason,
} from "@/app/(seeker)/experiences/entry-dialog";
import { coursesOf, NOUNS } from "@/app/(seeker)/experiences/sections";
import { Button } from "@/components/ui/button";
import {
  previewResume,
  replaceResume,
  uploadResume,
  type PreviewEntry,
  type ResumePreview,
} from "@/lib/resume-actions";

import { draftOfPreview, previewOfDraft } from "./preview-entry";
import {
  focusAfterLeavingOut,
  foundNothing,
  nothingFound,
  pencilId,
  ReadingCards,
} from "./reading-cards";
import {
  afterPreview,
  afterSave,
  savedForm,
  withEntry,
  withoutEntry,
  type ReviewOutcome,
} from "./reading-state";

/**
 * The review on every upload screen but onboarding (KAN-895): the Resumes
 * page's Upload Resume, and the resume picker's Upload Resume and Import
 * Updated Resume (Did You Apply?, Tailor's Pick a Resume). The file is read
 * first (`previewResume`, which saves nothing but the day's AI reading), the
 * student checks the reading in `ReadingCards`, the cards onboarding shows,
 * and Save Resume sends the file with that reading, which the API saves
 * without reading the file again: one AI reading per upload (ADR 0007).
 * Import Updated Resume says first that the reading takes the place of the
 * old upload's entries, with the student's edits to them (ADR 0005).
 *
 * It is the experience bank's dialog (`BankDialog`, KAN-740): the file's
 * name over the reading, a foot with Cancel and Save Resume, and an entry's
 * pencil opening the bank's entry form as a step with Back, as a section's
 * list does, never a dialog over it. On a page it is a dialog of its own
 * (`ReadingDialog`); inside a dialog it is a step of that dialog
 * (`ReadingStep`, Did You Apply?).
 *
 * Escape, the × and a press outside ask "Discard This Reading?" across the
 * foot (`ConfirmBar`), since the reading may hold edits and a second
 * reading the same day is the parser's; Cancel discards at once, the one
 * way out that says so, as the entry form's Cancel does.
 */

/** The upload Import Updated Resume puts the new file in place of. */
export type Replacing = { id: string; name: string };

type Check = {
  file: File;
  /** The reading, as the student has edited it. */
  preview: ResumePreview;
  /** The skills the student took out (×). */
  removedSkills: string[];
  replacing: Replacing | null;
};

const OFFLINE = "Could not reach the server. Check your connection and try again.";

/**
 * The review's state, held by the screen that draws it. `start` reads a
 * file and, for a reading, opens the review; it answers once the review
 * ends, so a screen's upload reads as one call: saved, a duplicate (which
 * the preview catches before any AI reading), an error, or cancelled.
 */
export function useReadingReview() {
  const [check, setCheck] = useState<Check | null>(null);
  // The preview is in flight: the screens say "Reading" for this alone
  const [reading, setReading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const settle = useRef<((outcome: ReviewOutcome) => void) | null>(null);

  const finish = useCallback((outcome: ReviewOutcome) => {
    setCheck(null);
    setSaving(false);
    setError(null);
    const done = settle.current;
    settle.current = null;
    done?.(outcome);
  }, []);

  const start = useCallback(
    async (file: File, replacing: Replacing | null = null): Promise<ReviewOutcome> => {
      let answer: ReturnType<typeof afterPreview>;
      setReading(true);
      try {
        const form = new FormData();
        form.append("file", file);
        answer = afterPreview(await previewResume(form, { replacing: replacing?.id }));
      } catch {
        return { error: OFFLINE };
      } finally {
        setReading(false);
      }
      if (!("review" in answer)) return answer;
      settle.current?.({ cancelled: true });
      setError(null);
      setCheck({ file, preview: answer.review, removedSkills: [], replacing });
      return new Promise((resolve) => {
        settle.current = resolve;
      });
    },
    [],
  );

  async function save() {
    if (!check || saving) return;
    setSaving(true);
    setError(null);
    try {
      const form = savedForm(check.file, check.file.name, check.removedSkills);
      const answer = check.replacing
        ? await replaceResume(check.replacing.id, form, { reading: check.preview })
        : await uploadResume(form, { reading: check.preview });
      const outcome = afterSave(answer);
      if ("error" in outcome) {
        setSaving(false);
        return setError(outcome.error);
      }
      finish(outcome);
    } catch {
      setSaving(false);
      setError(OFFLINE);
    }
  }

  const change = (next: (preview: ResumePreview) => ResumePreview) =>
    setCheck((c) => c && { ...c, preview: next(c.preview) });

  return {
    /** The reading being checked, or null. */
    check,
    /** The file is being read (the preview), before the review opens. */
    reading,
    saving,
    error,
    start,
    save,
    cancel: () => finish({ cancelled: true }),
    saveEntry: (index: number, entry: PreviewEntry) => change((p) => withEntry(p, index, entry)),
    leaveOut: (index: number) => change((p) => withoutEntry(p, index)),
    removeSkill: (name: string) =>
      setCheck((c) => c && { ...c, removedSkills: [...c.removedSkills, name] }),
  };
}

export type ReadingReviewApi = ReturnType<typeof useReadingReview>;

/** The pencils' ids: apart from anything on the page behind. */
const IDS = "reading";
const SAVE_ID = "reading-save";

const HINT =
  "Check that every detail from your resume is here, and make any edits you want before you save.";

/** A step's way out, for the dialog that holds it. */
export type ReadingLeave = (reason: LeaveReason) => void;

/**
 * The review on a page (the Resumes page, Tailor's Pick a Resume): the
 * bank's dialog, open while a reading waits to be checked. Focus goes back
 * to what had it as the review opened (the Upload Resume button).
 */
export function ReadingDialog({ review }: { review: ReadingReviewApi }) {
  if (!review.check) return null;
  return <OpenReadingDialog review={review} />;
}

function OpenReadingDialog({ review }: { review: ReadingReviewApi }) {
  const handle = useRef<ReadingLeave>(null);
  const [opener] = useState(() =>
    typeof document === "undefined" ? null : document.activeElement,
  );
  const returnTo = useRef(() =>
    opener instanceof HTMLElement && opener.isConnected ? opener : null,
  );
  return (
    <BankDialog
      label={`Check ${review.check?.file.name ?? "your resume"}`}
      returnTo={returnTo}
      onLeave={(reason) => handle.current?.(reason)}
    >
      <ReadingSteps review={review} leaveRef={handle} />
    </BankDialog>
  );
}

/**
 * The review as a step of a dialog already open (Did You Apply?): the
 * dialog's body swaps to it, with the review's own head, and the dialog's
 * own close hides while it shows (globals.css, `dialog-step`). The dialog
 * routes Escape, its × and a press outside through `guard`, so they ask as
 * the review's own dialog does.
 */
export function ReadingStep({
  review,
  guard,
}: {
  review: ReadingReviewApi;
  guard: RefObject<ReadingLeave | null>;
}) {
  const handle = useRef<ReadingLeave>(null);
  const open = review.check != null;
  // Only while a reading shows: with none, the dialog's ways out are its own
  useImperativeHandle<ReadingLeave | null, ReadingLeave | null>(
    guard,
    () => (open ? (reason) => handle.current?.(reason) : null),
    [open],
  );
  if (!review.check) return null;
  return (
    // Over the dialog's own padding, as the bank's dialog has none: its
    // head, body and foot each bring their own.
    <div data-slot="dialog-step" className="-m-4 flex min-h-0 flex-1 flex-col">
      <ReadingSteps review={review} leaveRef={handle} />
    </div>
  );
}

/** The reading's list and its foot, or one entry's form as a step. */
function ReadingSteps({
  review,
  leaveRef,
}: {
  review: ReadingReviewApi;
  leaveRef: Ref<ReadingLeave>;
}) {
  const check = review.check!;
  const { preview, removedSkills, replacing, file } = check;
  // The entry open in the form, by its place in the reading.
  const [editing, setEditing] = useState<number | null>(null);
  const [asking, setAsking] = useState(false);
  const pane = useRef<EntryPaneHandle>(null);
  // Keep It puts the focus back on Save Resume
  const focusBackRef = useFocusOnClose(asking);
  // Where the focus lands as the list comes back: the pencil of the entry
  // just edited, or the one beside an entry left out.
  const land = useRef<string | null>(null);

  // A step takes the focus to its form's first field; the list takes it
  // back where it left. In the commit itself, as a section's list does: the
  // dialog puts a lost focus on itself a moment later.
  useLayoutEffect(() => {
    if (editing !== null) {
      document
        .querySelector<HTMLElement>(
          "[data-slot=dialog-content] [data-slot=dialog-scroller] :is(input, textarea)",
        )
        ?.focus();
      return;
    }
    if (!land.current) return;
    const id = land.current;
    land.current = null;
    (document.getElementById(id) ?? document.getElementById(SAVE_ID))?.focus();
  }, [editing]);

  function back(to: string | null) {
    land.current = to;
    setEditing(null);
  }

  function ask() {
    focusBackRef.current = () => document.getElementById(SAVE_ID);
    setAsking(true);
  }

  // Escape in a step goes Back; the × and a press outside go back to the
  // list and ask, since leaving would drop the whole reading.
  useImperativeHandle(leaveRef, () => (reason: LeaveReason) => {
    if (review.saving) return;
    if (editing !== null) {
      const to = pencilId(IDS, editing);
      return pane.current?.leave(() => {
        back(to);
        if (reason !== "escape") ask();
      });
    }
    if (asking) return setAsking(false);
    ask();
  });

  if (editing !== null) {
    const entry = preview.entries[editing];
    const toPencil = () => back(pencilId(IDS, editing));
    return (
      <EntryPane
        // Its own form per entry: a second one keeps nothing of the first
        key={editing}
        ref={pane}
        title={`Edit ${NOUNS[entry.section][0]}`}
        initial={draftOfPreview(entry)}
        // The reading's other schools' courses (KAN-894), as onboarding's form
        courses={coursesOf(preview.entries.filter((_, i) => i !== editing))}
        onBack={toPencil}
        onCancel={toPencil}
        onSaved={toPencil}
        // Nothing is saved yet: a save changes the reading in the browser
        save={(draft) => {
          review.saveEntry(editing, previewOfDraft(draft, entry));
          return { saved: true };
        }}
        remove={{
          question: `Delete ${entry.title || "this entry"}?`,
          detail: async () => ({
            detail: `${entry.bullets.length > 0 ? "Its bullets are deleted too. " : ""}It is not saved to your Experiences. Your file does not change.`,
          }),
          run: async () => {
            land.current = focusAfterLeavingOut(preview, editing, IDS);
            review.leaveOut(editing);
            return null;
          },
          onDeleted: () => setEditing(null),
        }}
      />
    );
  }

  return (
    <>
      <DialogHead title={file.name} description={HINT} />
      <div
        data-slot="dialog-scroller"
        className="min-h-0 flex-1 overflow-y-auto overscroll-none px-4 py-4 sm:px-6"
      >
        {foundNothing(preview, removedSkills) ? (
          <p className="text-body text-ink-muted">{nothingFound(file.name)}</p>
        ) : (
          <ReadingCards
            preview={preview}
            removedSkills={removedSkills}
            onRemoveSkill={review.removeSkill}
            onEdit={setEditing}
            ids={IDS}
          />
        )}
      </div>
      <div className="border-border-subtle shrink-0 border-t px-4 py-3 sm:px-6">
        {asking ? (
          <ConfirmBar
            question="Discard This Reading?"
            actLabel="Discard Reading"
            onKeep={() => setAsking(false)}
            onAct={review.cancel}
          >
            Nothing from {file.name} is saved, and your edits to its reading are lost.
          </ConfirmBar>
        ) : (
          <div className="flex flex-col gap-3">
            {replacing && (
              // Said before the save, never after (ADR 0005): the new reading
              // takes the old upload's place in the bank, edits and all
              <p className="text-body text-ink-muted">
                Saving replaces the entries and skills from{" "}
                <span className="text-ink font-medium">{replacing.name}</span> in your Experiences,
                with any edits you made to them.
              </p>
            )}
            {review.error && (
              <p role="alert" className="text-note text-danger">
                {review.error}
              </p>
            )}
            <div className="flex items-center justify-end gap-2">
              <Button variant="secondary" onClick={review.cancel} disabled={review.saving}>
                Cancel
              </Button>
              <Button id={SAVE_ID} onClick={() => void review.save()} disabled={review.saving}>
                {review.saving ? "Saving…" : "Save Resume"}
              </Button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
