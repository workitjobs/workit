"use client";

import { PencilSimpleIcon, WarningIcon } from "@phosphor-icons/react/ssr";
import { useRef, useState, type ReactNode } from "react";

import { EntryDialog } from "@/app/(seeker)/experiences/entry-dialog";
import { EntryRow } from "@/app/(seeker)/experiences/entry-row";
import { SectionMark } from "@/app/(seeker)/experiences/section-icons";
import { NOUNS, SECTIONS } from "@/app/(seeker)/experiences/sections";
import { SkillGroups } from "@/app/(seeker)/experiences/skill-groups";
import { CheckIcon, FileIcon } from "@/components/icons";
import { ResumeUpload } from "@/components/resume-upload";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { IconButton } from "@/components/ui/icon-button";
import type { PreviewEntry, ResumePreview } from "@/lib/resume-actions";

import { draftOfPreview, previewOfDraft, rowOfPreview } from "./preview-entry";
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
 * THE READING LOOKS AND WORKS AS EXPERIENCES DOES (KAN-732): a card per
 * section with the page's own heading and rows (`EntryRow`), each entry's
 * pencil in view, which opens the page's entry form (`EntryDialog`, KAN-740:
 * "Edit Project", Save, Cancel, and Delete, which asks across the form's
 * foot, to leave the entry out), the page's warning for what an entry lacks
 * (`MissingFacts`), and the page's skills (`SkillGroups`), purple and
 * grouped, whose × shows in their edit mode. Edits change only the reading
 * in the browser: Save Resume writes it as the student left it, each entry
 * checked again as an Add is.
 *
 * Differences, on purpose: every entry is open, with no chevron, and every
 * card shows all its entries, with no Show All and no section's list
 * (KAN-740), since the student checks all of a reading here and nothing
 * should wait behind a press. Add Entry stays on Experiences, to keep
 * onboarding short.
 *
 * NOT SAVED (KAN-897) is the last card: the resume's lines no field of the
 * reading holds (the preview's `not_saved`, `backend/app/services/not_saved.py`),
 * in resume order, so a line neither reader kept is not lost without a
 * sign. Its line says how to keep one: in an entry, through its pencil,
 * before the save, or as a new entry on Experiences after it, since Add
 * Entry is not here. The list is the reading's, from the API: an edit here
 * does not take a line off it. Its mark is amber, as the editor's Cut From
 * Resume mark is, beside the cards' brand marks: it is what WorkIt lacks,
 * as an entry's amber badges are.
 *
 * The step had a row of its own until then, which hid the location, degree,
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
      <Field
        Icon={FileIcon}
        label="Resume"
        hint={
          savedName
            ? "Have a newer version? Read it the same way."
            : "Nothing is saved until you check what WorkIt found."
        }
      >
        <ResumeUpload file={file} onFileChange={onFileChange} onRemove={onRemove} busy={reading} />
      </Field>
    </>
  );
}

/** The controls focus goes back to. */
const editId = (index: number) => `preview-entry-${index}-edit`;
const SKILLS_EDIT = "preview-skills-edit";
const SKILLS_DONE = "preview-skills-done";
/** Not Saved's mark: a card mark's shape in amber, as the editor's Cut From
 *  Resume mark is (resumes/[resumeId]/editor.tsx). */
const NOT_SAVED_MARK = (
  <span
    aria-hidden
    className="bg-warning-tint text-warning rounded-control flex size-8 shrink-0 items-center justify-center"
  >
    <WarningIcon className="size-4.5" weight="duotone" />
  </span>
);

/** Focus on a control once the list has drawn again: the pencil and Done
 *  each take away the control that had focus, which then fell to the page's
 *  top and lost a keyboard user's place. */
function focusOn(id: string) {
  setTimeout(() => document.getElementById(id)?.focus(), 0);
}

/**
 * What WorkIt read, before anything is saved, drawn as the Experiences page
 * draws a bank (KAN-732): a card per section, each entry with its pencil,
 * which opens the page's entry form (KAN-740), whose Delete leaves the entry
 * out once the student says yes. Skills keep the page's edit mode: the
 * heading's pencil shows each skill's ×. Every entry is open, unlike the
 * page's, so the whole reading is in view while the student checks it.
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
  // Skills' edit mode, as on Experiences: their × shows only in it.
  const [editingSkills, setEditingSkills] = useState(false);
  // Where the focus goes as the form closes: the entry's pencil, or, once
  // it is left out, the pencil of the entry beside it.
  const returnTo = useRef<() => HTMLElement | null>(() => null);
  const { entries, duplicate_of: duplicate } = preview;
  const skills = preview.skills.filter((s) => !removedSkills.includes(s.name));
  const notSaved = preview.not_saved ?? [];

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

  if (entries.length === 0 && skills.length === 0) {
    return (
      <Field Icon={FileIcon} label="What WorkIt Found">
        <p className="text-subtitle text-ink font-normal">
          WorkIt couldn&apos;t find any entries in {name}. You can still save it, and add your
          experiences later on the Experiences page.
        </p>
      </Field>
    );
  }

  // The entries in the order the cards show them, by their place in the
  // reading, which the editor's calls name.
  const shown = SECTIONS.flatMap((section) =>
    entries.flatMap((entry, index) => (entry.section === section.id ? [index] : [])),
  );

  /** After a delete, focus goes to the next row's pencil, or the one
   *  before, or Skills'. The rows after the deleted one move up one place. */
  function afterDelete(index: number) {
    const at = shown.indexOf(index);
    const next = shown[at + 1] ?? shown[at - 1];
    return next === undefined ? SKILLS_EDIT : editId(next > index ? next - 1 : next);
  }

  function edit(index: number) {
    returnTo.current = () => document.getElementById(editId(index));
    onEditEntry(index);
  }

  const open = editing === null ? undefined : entries[editing];

  /** A card's heading: the group's mark and name, and its actions. There is
   *  no plus: Add Entry stays on Experiences, to keep onboarding short. */
  const heading = (mark: ReactNode, label: string, actions?: ReactNode) => (
    <div className="flex items-center justify-between gap-3">
      <h3 className="text-subtitle text-ink flex min-w-0 items-center gap-2.5">
        {mark}
        {label}
      </h3>
      {actions}
    </div>
  );

  return (
    // One note for the whole reading, never a mark on each field: the student
    // looks it over once, not field by field.
    <Field
      Icon={FileIcon}
      label={name}
      tag={false}
      hint="Check that every detail from your resume is here, and make any edits you want before you save."
    >
      {/* Named main, as the Experiences page's column is, so the row and
          the editor lay out as they do there. */}
      <div className="@container/main flex flex-col gap-4">
        {SECTIONS.map((section) => {
          const found = shown.filter((index) => entries[index].section === section.id);
          if (!found.length) return null;
          return (
            <Card as="section" key={section.id} aria-label={section.label}>
              {heading(<SectionMark id={section.id} />, section.label)}
              <ul role="list" className="divide-border-subtle mt-2 flex flex-col divide-y">
                {found.map((index) => {
                  const entry = entries[index];
                  return (
                    <li key={index} className="py-3">
                      <EntryRow
                        entry={rowOfPreview(entry)}
                        open
                        warn
                        actions={
                          <IconButton
                            place="row"
                            id={editId(index)}
                            label={`Edit ${entry.title}`}
                            tooltip="Edit this entry"
                            onClick={() => edit(index)}
                          >
                            <PencilSimpleIcon aria-hidden />
                          </IconButton>
                        }
                        badges={
                          // Inert, not a status colour: replacing is no stage and
                          // owes nothing (frontend/docs/design.md, colour meanings).
                          entry.replaces.length > 0 && (
                            <Badge variant="tag" tone="inert">
                              Replaces Earlier Copy
                            </Badge>
                          )
                        }
                      />
                    </li>
                  );
                })}
              </ul>
            </Card>
          );
        })}
        {/* The headings the bank has no section for (KAN-498): each saves as
            a section of its own, as plain lines */}
        {entries
          .filter((e) => e.section === "custom")
          .map((entry, i) => (
            <section key={`custom-${i}`} aria-label={entry.section_name ?? entry.title}>
              <h3 className="text-caption text-ink-muted mb-2 uppercase">
                {entry.section_name ?? entry.title}
              </h3>
              <ul className="text-body text-ink flex flex-col gap-1">
                {entry.bullets.map((line, j) => (
                  <li key={j}>{line}</li>
                ))}
              </ul>
            </section>
          ))}
        {skills.length > 0 && (
          <Card as="section" aria-label="Skills">
            {heading(
              <SectionMark id="skills" />,
              "Skills",
              editingSkills ? (
                <Button
                  id={SKILLS_DONE}
                  variant="section"
                  onClick={() => {
                    setEditingSkills(false);
                    focusOn(SKILLS_EDIT);
                  }}
                >
                  Done
                </Button>
              ) : (
                <IconButton
                  place="heading"
                  id={SKILLS_EDIT}
                  label="Edit Skills"
                  tooltip="Edit this section"
                  onClick={() => {
                    setEditingSkills(true);
                    focusOn(SKILLS_DONE);
                  }}
                >
                  <PencilSimpleIcon aria-hidden />
                </IconButton>
              ),
            )}
            <SkillGroups
              skills={skills}
              keyOf={(skill) => skill.name}
              editable={editingSkills}
              onRemove={(skill) => onRemoveSkill(skill.name)}
            />
          </Card>
        )}
        {notSaved.length > 0 && (
          <Card as="section" aria-label="Not Saved">
            {heading(NOT_SAVED_MARK, "Not Saved")}
            <p className="text-body text-ink-muted mt-2">
              WorkIt didn&apos;t save these lines from your resume. Add one to an entry with its
              pencil before you save, or as a new entry on Experiences after.
            </p>
            <ul role="list" className="divide-border-subtle mt-2 flex flex-col divide-y">
              {notSaved.map((line, i) => (
                <li key={i} className="text-body text-ink py-2.5">
                  {line}
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
      {open && editing !== null && (
        <EntryDialog
          // Its own form per entry: a second one keeps nothing of the first
          key={editing}
          title={`Edit ${NOUNS[open.section][0]}`}
          initial={draftOfPreview(open)}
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
              const next = afterDelete(editing);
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
