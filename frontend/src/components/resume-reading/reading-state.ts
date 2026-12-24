import type { PreviewEntry, ResumeItem, ResumePreview } from "@/lib/resume-actions";

/**
 * The review's rules, pure (KAN-895): what a preview's answer leads to,
 * the reading as the student edits it, the form its save sends, and what
 * the save's answer means. `useReadingReview` (./reading-review.tsx) runs
 * them for every upload screen but onboarding, which keeps its own state
 * (ADR 0006); types only from elsewhere, so the tests run without the
 * app's path aliases.
 */

/** A file already uploaded: that upload, and the line that says so. */
export type Duplicate = { id: string; name: string; message: string };

/** How a review ends: saved, refused as a duplicate, failed, or cancelled. */
export type ReviewOutcome =
  { saved: ResumeItem } | { duplicate: Duplicate } | { error: string } | { cancelled: true };

/** The line every screen shows for a duplicate (the API's own words). */
export const duplicateLine = (name: string) => `Duplicate Resume found: ${name}`;

/** What the preview answered: a reading to check, a duplicate (which the
 *  API never read, so it spent no AI reading), or a failure. */
export function afterPreview(answer: {
  preview: ResumePreview | null;
  error: string | null;
}): { review: ResumePreview } | { duplicate: Duplicate } | { error: string } {
  const { preview, error } = answer;
  if (!preview) return { error: error ?? "Could not read the resume." };
  const same = preview.duplicate_of;
  if (same)
    return {
      duplicate: { id: same.resume_id, name: same.name, message: duplicateLine(same.name) },
    };
  return { review: preview };
}

/** What the save answered. A duplicate here is a file sent twice (a retry
 *  after a dropped answer): the file is there, as the upload it matched. */
export function afterSave(answer: {
  resume: ResumeItem | null;
  error: string | null;
  duplicateOf?: string;
  duplicateName?: string;
}): ReviewOutcome {
  const { resume, error, duplicateOf, duplicateName } = answer;
  if (resume) return { saved: resume };
  if (duplicateOf) {
    const name = duplicateName ?? "Uploaded resume";
    return { duplicate: { id: duplicateOf, name, message: error ?? duplicateLine(name) } };
  }
  return { error: error ?? "Could not save the resume." };
}

/** The reading with one entry as the student left it in the form. */
export function withEntry(
  preview: ResumePreview,
  index: number,
  entry: PreviewEntry,
): ResumePreview {
  return { ...preview, entries: preview.entries.map((e, i) => (i === index ? entry : e)) };
}

/** The reading with one entry left out (the form's Delete). */
export function withoutEntry(preview: ResumePreview, index: number): ResumePreview {
  return { ...preview, entries: preview.entries.filter((_, i) => i !== index) };
}

/** The form a save sends beside the reading: the file, and the skills the
 *  student took out, which are not saved and stay removed (KAN-369). */
export function savedForm(file: Blob, name: string, removedSkills: readonly string[]): FormData {
  const form = new FormData();
  form.append("file", file, name);
  for (const skill of removedSkills) form.append("removed_skills", skill);
  return form;
}
