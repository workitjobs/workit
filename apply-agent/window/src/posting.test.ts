import assert from "node:assert/strict";
import { test } from "node:test";

import { readView, saveView, VIEW_KEY } from "./find-view.ts";
import { companyFromPosting, description, requirementGroups } from "./posting.ts";

// Fault: Split View's job page draws a sectioned posting as one run of text, shows About the Company twice (it is the
// Company tab's), drops the sections the posting lacks without saying so, or hides that the text was cut short.
test("a posting reads in the website's sections", () => {
  const text = "We build robots.\nResponsibilities\n- Write code\n- Test it\nBenefits\nFree lunch\nAbout the Company\nAcme makes things. …";
  const d = description(text, "$40/hr");
  const headings = d.blocks.flatMap((b) => (b.kind === "heading" ? [b.text] : []));
  assert.deepEqual(headings, ["Overview", "Responsibilities", "Requirements", "Pay"]);
  assert.deepEqual(d.blocks.find((b) => b.kind === "list"), { kind: "list", items: ["Write code", "Test it"] });
  assert.deepEqual(d.blocks.at(-1), { kind: "listed-pay", pay: "$40/hr" });
  assert.ok(d.cut && d.sectioned);
  assert.deepEqual(d.extraNames, ["Benefits"]);
  assert.deepEqual(companyFromPosting(text), [{ kind: "paragraph", text: "Acme makes things." }]);
});

// Fault: Key Requirements lists a preferred line first, repeats one, or loses the posting's minimum years.
test("Key Requirements groups what a job asks for, required first", () => {
  const groups = requirementGroups(
    [
      { kind: "gpa", summary: "3.5 GPA", evidence: "", importance: "preferred" },
      { kind: "gpa", summary: "3.0 GPA", evidence: "", importance: "required" },
      { kind: "gpa", summary: "3.0 GPA", evidence: "", importance: "stated" },
    ],
    2,
  );
  assert.deepEqual(groups, [
    { kind: "experience", label: "Experience", line: "2+ years" },
    { kind: "gpa", label: "GPA", line: "3.0 GPA · 3.5 GPA (preferred)" },
  ]);
});

// Fault: the view picked is lost, or storage that throws takes Find jobs down instead of opening it on Card View.
test("the view picked is kept, and storage that throws opens Card View", () => {
  const kept = new Map<string, string>();
  const store = () => ({ getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => void kept.set(k, v) });
  assert.equal(readView(store), "cards");
  saveView(store, "split");
  assert.equal(kept.get(VIEW_KEY), "split");
  assert.equal(readView(store), "split");
  const off = () => {
    throw new Error("SecurityError");
  };
  assert.equal(readView(off), "cards");
  saveView(off, "split"); // no throw
});
