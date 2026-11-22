"use client";

import { useRef } from "react";

import { EntryDialog } from "@/app/(seeker)/experiences/entry-dialog";
import { coursesOf, NOUNS } from "@/app/(seeker)/experiences/sections";
import { CheckIcon, FileIcon } from "@/components/icons";
import { draftOfPreview, previewOfDraft } from "@/components/resume-reading/preview-entry";
import {
  focusAfterLeavingOut,
  foundNothing,
  nothingFound,
  pencilId,
  ReadingCards,
} from "@/components/resume-reading/reading-cards";
import { ResumeUpload } from "@/components/resume-upload";
import type { PreviewEntry, ResumePreview } from "@/lib/resume-actions";

import { Field } from "./role-step";

/**
 * Onboarding's resume step (KAN-372, ADR 0006). The student picks a file and
 * Read Resume shows what WorkIt read in it (AI first, the parser behind it,
 * KAN-732), with nothing saved yet (POST .../resumes/preview). Save Resume
 * then uploads the same file with `replace=matching` and that reading, so
 * the reading lands in the experience bank and
 * replaces, rather than copies, what an earlier upload holds of the same
 * entries. Each entry and skill that would replace one says so here, before
 * the student agrees. Each skill has a × (KAN-369): a skill taken out is not
 * saved, and no later reading adds it again. The footer's buttons live in
 * ./onboarding-form, which owns the step's state.
 *
 * THE READING IS THE ONE REVIEW EVERY UPLOAD SCREEN SHOWS (KAN-895,
 * `ReadingCards` in components/resume-reading): it looks and works as
 * Experiences does (KAN-732), each entry's pencil opening the page's entry
 * form (`EntryDialog`, KAN-740: "Edit Project", Save, Cancel, and Delete,
 * which asks across the form's foot, to leave the entry out). Edits change
 * only the reading in the browser: Save Resume writes it as the student
 * left it, each entry checked again as an Add is. Only onboarding marks
 * Replaces Earlier Copy, since only its confirm replaces them.
 *
 * The step had a row of its own until KAN-732, which hid the location, degree,
 * GPA, coursework, issuer and link; then a pencil and a × on every row,
 * which Experiences does not have: it moved Delete into the editor because
 * controls side by side on every row did not say which acted on what
 * (KAN-363); then the section edit mode Experiences had, a press before each
 * edit, which both screens dropped.
 */
export function ResumeStep({
  file,
  onFileChange,
  onRemove,
  reading,
  preview,
  removedSkills,
  onRemoveSkill,
  editing,
  onEditEntry,
  onSaveEntry,
  onLeaveOutEntry,
  savedName,
}: {
  file: File | null;
  onFileChange: (file: File) => void;
  onRemove: () => void;
  /** Read Resume is in flight. */
  reading: boolean;
  /** The picked file's reading, once Read Resume answered, with the student's edits. */
  preview: ResumePreview | null;
  /** The skills the student took out of the reading (×). */
  removedSkills: readonly string[];
  onRemoveSkill: (name: string) => void;
  /** The entry open in the editor, by its place in the reading. */
  editing: number | null;
  onEditEntry: (index: number | null) => void;
  /** Done in the editor: the entry as the student left it. */
  onSaveEntry: (index: number, entry: PreviewEntry) => void;
  onLeaveOutEntry: (index: number) => void;
  /** The file this visit saved, if any. */
  savedName: string | null;
}) {
  if (file && preview)
    return (
      <Reading
        name={file.name}
        preview={preview}
        removedSkills={removedSkills}
        onRemoveSkill={onRemoveSkill}
        editing={editing}
        onEditEntry={onEditEntry}
        onSaveEntry={onSaveEntry}
        onLeaveOutEntry={onLeaveOutEntry}
      />
    );
  return (
    <>
      {savedName && (
        <p className="text-body text-positive-ink bg-positive-tint rounded-control mb-6 flex items-center gap-2 px-3.5 py-2.5">
          <CheckIcon className="size-4 shrink-0" />
          Saved {savedName}. Its entries are in your Experiences.
        </p>
      )}
      {/* No heading of its own: the page's h1 asks for the resume
          (./onboarding-form), and a "Resume" heading under it said it twice. */}
      <ResumeUpload file={file} onFileChange={onFileChange} onRemove={onRemove} busy={reading} />
      {/* "Nothing is saved until…" is the page's own line now. */}
      {savedName && (
        <p className="text-body text-ink-meta mt-3">Have a newer version? Read it the same way.</p>
      )}
    </>
  );
}

/** The pencils' ids here, as they were before the review was shared. */
const IDS = "preview";

/**
 * What WorkIt read, before anything is saved: the shared review
 * (`ReadingCards`, KAN-895), under the file's name. An entry's pencil opens
 * the page's entry form (`EntryDialog`, KAN-740), whose Delete leaves the
 * entry out once the student says yes. A dialog of its own here, since
 * onboarding is a page; the other upload screens show the same cards in a
 * dialog whose entry form is a step (`ReadingDialog`).
 */
function Reading({
  name,
  preview,
  removedSkills,
  onRemoveSkill,
  editing,
  onEditEntry,
  onSaveEntry,
  onLeaveOutEntry,
}: {
  name: string;
  preview: ResumePreview;
  removedSkills: readonly string[];
  onRemoveSkill: (name: string) => void;
  editing: number | null;
  onEditEntry: (index: number | null) => void;
  onSaveEntry: (index: number, entry: PreviewEntry) => void;
  onLeaveOutEntry: (index: number) => void;
}) {
  // Where the focus goes as the form closes: the entry's pencil, or, once
  // it is left out, the pencil of the entry beside it.
  const returnTo = useRef<() => HTMLElement | null>(() => null);
  const { entries, duplicate_of: duplicate } = preview;

  if (duplicate) {
    return (
      <Field Icon={FileIcon} label="Already Uploaded">
        <p className="text-subtitle text-ink font-normal">
          You uploaded this resume before, as {duplicate.name}. Its entries are already in your
          Experiences, so there is nothing new to save.
        </p>
      </Field>
    );
  }

  if (foundNothing(preview, removedSkills)) {
    return (
      <Field Icon={FileIcon} label="What WorkIt Found">
        <p className="text-subtitle text-ink font-normal">{nothingFound(name)}</p>
      </Field>
    );
  }

  function edit(index: number) {
    returnTo.current = () => document.getElementById(pencilId(IDS, index));
    onEditEntry(index);
  }

  const open = editing === null ? undefined : entries[editing];

  return (
    // One note for the whole reading, never a mark on each field: the student
    // looks it over once, not field by field.
    <Field
      Icon={FileIcon}
      label={name}
      tag={false}
      hint="Check that every detail from your resume is here, and make any edits you want before you save."
    >
      <ReadingCards
        preview={preview}
        removedSkills={removedSkills}
        onRemoveSkill={onRemoveSkill}
        onEdit={edit}
        markReplaced
        ids={IDS}
      />
      {open && editing !== null && (
        <EntryDialog
          // Its own form per entry: a second one keeps nothing of the first
          key={editing}
          title={`Edit ${NOUNS[open.section][0]}`}
          initial={draftOfPreview(open)}
          // The reading's other schools' courses
          courses={coursesOf(entries.filter((_, i) => i !== editing))}
          returnTo={returnTo}
          onClose={() => onEditEntry(null)}
          // Nothing is saved yet: a save changes the reading in the browser
          save={(draft) => {
            onSaveEntry(editing, previewOfDraft(draft, open));
            return { saved: true };
          }}
          remove={{
            question: `Delete ${open.title || "this entry"}?`,
            detail: async () => ({
              detail: `${open.bullets.length > 0 ? "Its bullets are deleted too. " : ""}It is not saved to your Experiences. Your file does not change.`,
            }),
            run: async () => {
              const next = focusAfterLeavingOut(preview, editing, IDS);
              returnTo.current = () => document.getElementById(next);
              onLeaveOutEntry(editing);
              return null;
            },
            onDeleted: () => onEditEntry(null),
          }}
        />
      )}
    </Field>
  );
}
