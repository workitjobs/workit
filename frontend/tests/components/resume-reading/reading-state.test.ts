import assert from "node:assert/strict";
import test from "node:test";

import type { PreviewEntry, ResumeItem, ResumePreview } from "@/lib/resume-actions";

import {
  afterPreview,
  afterSave,
  savedForm,
  withEntry,
  withoutEntry,
} from "../../../src/components/resume-reading/reading-state.ts";

const LAB: PreviewEntry = {
  section: "experience",
  title: "Lab Assistant",
  organization: "Lakeside Labs",
  location: null,
  start_month: "2025-01",
  end_month: null,
  end_kind: "present",
  degree: null,
  field_of_study: null,
  gpa: null,
  gpa_scale: null,
  coursework: [],
  link: null,
  bullets: ["Prepared tensile test samples"],
  replaces: [],
  section_name: null,
} as unknown as PreviewEntry;

const SIGNAL: PreviewEntry = { ...LAB, title: "Research Intern", organization: "Signal Lab" };

const READING: ResumePreview = {
  entries: [LAB, SIGNAL],
  skills: [{ name: "Python", group: null, replaces: [] }],
  duplicate_of: null,
  read_by: "model",
};

const SAVED = { id: "r1", original_filename: "jordan.pdf" } as ResumeItem;

test("a reading opens the review", () => {
  assert.deepEqual(afterPreview({ preview: READING, error: null }), { review: READING });
});

test("a file already uploaded is a duplicate, with the API's words", () => {
  const preview = {
    ...READING,
    entries: [],
    skills: [],
    duplicate_of: { resume_id: "r0", name: "Jordan 2026.pdf" },
  };
  assert.deepEqual(afterPreview({ preview, error: null }), {
    duplicate: {
      id: "r0",
      name: "Jordan 2026.pdf",
      message: "Duplicate Resume found: Jordan 2026.pdf",
    },
  });
});

test("a failed preview says why, or that it could not read", () => {
  assert.deepEqual(afterPreview({ preview: null, error: "File is too large." }), {
    error: "File is too large.",
  });
  assert.deepEqual(afterPreview({ preview: null, error: null }), {
    error: "Could not read the resume.",
  });
});

test("a save answers the resume, a duplicate it matched, or the error", () => {
  assert.deepEqual(afterSave({ resume: SAVED, error: null }), { saved: SAVED });
  assert.deepEqual(
    afterSave({
      resume: null,
      error: "Duplicate Resume found: a.pdf",
      duplicateOf: "r0",
      duplicateName: "a.pdf",
    }),
    { duplicate: { id: "r0", name: "a.pdf", message: "Duplicate Resume found: a.pdf" } },
  );
  assert.deepEqual(afterSave({ resume: null, error: "You can upload up to 5 resumes." }), {
    error: "You can upload up to 5 resumes.",
  });
  assert.deepEqual(afterSave({ resume: null, error: null }), {
    error: "Could not save the resume.",
  });
});

test("an edit changes one entry and a Delete leaves one out", () => {
  const edited = { ...SIGNAL, title: "Research Assistant" };
  assert.deepEqual(
    withEntry(READING, 1, edited).entries.map((e) => e.title),
    ["Lab Assistant", "Research Assistant"],
  );
  assert.deepEqual(
    withoutEntry(READING, 0).entries.map((e) => e.title),
    ["Research Intern"],
  );
  // The reading itself is left as it was
  assert.equal(READING.entries.length, 2);
});

test("the save's form holds the file and each skill taken out", () => {
  const form = savedForm(new Blob(["%PDF"]), "jordan.pdf", ["Excel", "MATLAB"]);
  assert.equal((form.get("file") as File).name, "jordan.pdf");
  assert.deepEqual(form.getAll("removed_skills"), ["Excel", "MATLAB"]);
  assert.deepEqual(savedForm(new Blob(["%PDF"]), "a.pdf", []).getAll("removed_skills"), []);
});
