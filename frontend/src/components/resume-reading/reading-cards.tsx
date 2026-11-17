"use client";

import { PencilSimpleIcon, WarningIcon } from "@phosphor-icons/react/ssr";
import { useState, type ReactNode } from "react";

import { EntryRow } from "@/app/(seeker)/experiences/entry-row";
import { SectionMark } from "@/app/(seeker)/experiences/section-icons";
import { SECTIONS } from "@/app/(seeker)/experiences/sections";
import { SkillGroups } from "@/app/(seeker)/experiences/skill-groups";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { IconButton } from "@/components/ui/icon-button";
import type { Section } from "@/lib/bank-actions";
import type { ResumePreview } from "@/lib/resume-actions";

import { rowOfPreview } from "./preview-entry";

/**
 * What WorkIt read in a resume, before anything is saved: the one review
 * every upload screen shows (KAN-895), onboarding's resume step (KAN-372,
 * ADR 0006) and the review dialog of the others (./reading-review.tsx). A
 * part the review gains goes here, so every screen gets it.
 *
 * IT LOOKS AND WORKS AS EXPERIENCES DOES (KAN-732): a card per section with
 * the page's own heading and rows (`EntryRow`), each entry's pencil in view,
 * which opens the page's entry form (the caller's: onboarding's
 * `EntryDialog`, or the review dialog's entry step), the page's warning for
 * what an entry lacks (`warn`), and the page's skills (`SkillGroups`),
 * purple and grouped, whose × shows in their edit mode. Edits change only
 * the reading in the browser: the save writes it as the student left it,
 * each entry checked again as an Add is.
 *
 * Differences, on purpose: every entry is open, with no chevron, and every
 * card shows all its entries, with no Show All and no section's list
 * (KAN-740), since the student checks all of a reading here and nothing
 * should wait behind a press. Add Entry stays on Experiences.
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
 * Never give it a row, editor, chips or controls of its own: its own row
 * hid the location, degree, GPA, coursework, issuer and link, and a pencil
 * and a × on every row brought back the controls side by side that
 * KAN-363 took off the bank's rows.
 */
export function ReadingCards({
  preview,
  removedSkills,
  onRemoveSkill,
  onEdit,
  markReplaced = false,
  ids = "preview",
}: {
  preview: ResumePreview;
  /** The skills the student took out of the reading (×). */
  removedSkills: readonly string[];
  onRemoveSkill: (name: string) => void;
  /** An entry's pencil, by its place in the reading. */
  onEdit: (index: number) => void;
  /** Onboarding's confirm replaces earlier copies (ADR 0006): each entry
   *  that would says so. Every other screen saves its own (ADR 0005). */
  markReplaced?: boolean;
  /** What the pencils' ids start with, for the focus to come back to. */
  ids?: string;
}) {
  // Skills' edit mode, as on Experiences: their × shows only in it.
  const [editingSkills, setEditingSkills] = useState(false);
  const { entries } = preview;
  const skills = preview.skills.filter((s) => !removedSkills.includes(s.name));
  const notSaved = preview.not_saved ?? [];
  const shown = shownOrder(preview);
  const skillsEdit = `${ids}-skills-edit`;
  const skillsDone = `${ids}-skills-done`;

  /** A card's heading: the group's mark and name, and its actions. There is
   *  no plus: Add Entry stays on Experiences. */
  const heading = (group: Section | "skills", label: string, actions?: ReactNode) => (
    <div className="flex items-center justify-between gap-3">
      <h3 className="text-subtitle text-ink flex min-w-0 items-center gap-2.5">
        <SectionMark id={group} />
        {label}
      </h3>
      {actions}
    </div>
  );

  return (
    // Named main, as the Experiences page's column is, so the row and the
    // editor lay out as they do there.
    <div className="@container/main flex flex-col gap-4">
      {SECTIONS.map((section) => {
        const found = shown.filter((index) => entries[index].section === section.id);
        if (!found.length) return null;
        return (
          <Card as="section" key={section.id} aria-label={section.label}>
            {heading(section.id, section.label)}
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
                          id={pencilId(ids, index)}
                          label={`Edit ${entry.title}`}
                          tooltip="Edit this entry"
                          onClick={() => onEdit(index)}
                        >
                          <PencilSimpleIcon aria-hidden />
                        </IconButton>
                      }
                      badges={
                        // Inert, not a status colour: replacing is no stage and
                        // owes nothing (frontend/docs/design.md, colour meanings).
                        markReplaced &&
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
            "skills",
            "Skills",
            editingSkills ? (
              <Button
                id={skillsDone}
                variant="section"
                onClick={() => {
                  setEditingSkills(false);
                  focusOn(skillsEdit);
                }}
              >
                Done
              </Button>
            ) : (
              <IconButton
                place="heading"
                id={skillsEdit}
                label="Edit Skills"
                tooltip="Edit this section"
                onClick={() => {
                  setEditingSkills(true);
                  focusOn(skillsDone);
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
          <h3 className="text-subtitle text-ink flex min-w-0 items-center gap-2.5">
            {NOT_SAVED_MARK}
            Not Saved
          </h3>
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
  );
}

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

/** Whether the reading holds anything to show. */
export function foundNothing(preview: ResumePreview, removedSkills: readonly string[]) {
  return (
    preview.entries.length === 0 &&
    preview.skills.every((skill) => removedSkills.includes(skill.name))
  );
}

/** What the review says when the reading found nothing. */
export const nothingFound = (name: string) =>
  `WorkIt couldn't find any entries in ${name}. You can still save it, and add your experiences later on the Experiences page.`;

/** One entry's pencil. */
export const pencilId = (ids: string, index: number) => `${ids}-entry-${index}-edit`;

/** The entries in the order the cards show them, by their place in the
 *  reading, which the pencils name. */
function shownOrder(preview: ResumePreview) {
  return SECTIONS.flatMap((section) =>
    preview.entries.flatMap((entry, index) => (entry.section === section.id ? [index] : [])),
  );
}

/** Where the focus goes once an entry is left out: the next row's pencil,
 *  or the one before, or Skills'. The rows after it move up one place. */
export function focusAfterLeavingOut(preview: ResumePreview, index: number, ids: string) {
  const shown = shownOrder(preview);
  const at = shown.indexOf(index);
  const next = shown[at + 1] ?? shown[at - 1];
  return next === undefined ? `${ids}-skills-edit` : pencilId(ids, next > index ? next - 1 : next);
}

/** Focus on a control once the list has drawn again: the pencil and Done
 *  each take away the control that had focus, which then fell to the page's
 *  top and lost a keyboard user's place. */
function focusOn(id: string) {
  setTimeout(() => document.getElementById(id)?.focus(), 0);
}
