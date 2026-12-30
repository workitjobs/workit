import assert from "node:assert/strict";
import { test } from "node:test";

import { questionsOf } from "../../../../../src/app/(seeker)/applications/[jobId]/written.ts";

const sent = (question: string, answer: string | string[], ai = false) => ({
  question,
  answer,
  ai,
});
const ESSAY = "Your tools helped me plan my first group project, and I want to help build them.";

test("puts what the student wrote first, and keeps the form's order in each part", () => {
  const link = `https://example.com/${"a".repeat(200)}`;
  const picks = ["one two three four five six", "seven eight nine ten eleven twelve"];
  const form = [
    sent("Name", "Jordan Lee"),
    sent("Why us?", ESSAY, true),
    sent("Offices", picks),
    sent("Website", link),
    sent("A project", `${ESSAY} Again.`),
    sent("Notes", "  "),
  ];
  assert.deepEqual(
    questionsOf(form, []).map((a) => a.question),
    ["Why us?", "A project", "Name", "Offices", "Website", "Notes"],
  );
});

test("leaves the cover letter to the documents", () => {
  const letter = `Dear team, ${ESSAY}`;
  const form = [sent("Cover Letter", letter, true), sent("Why us?", ESSAY)];
  assert.deepEqual(questionsOf(form, [letter]), [form[1]]);
  // One the form took as the student's own file is only a name.
  const file = [sent("Cover Letter", "Jordan_Letter.pdf")];
  assert.deepEqual(questionsOf(file, []), file);
});
