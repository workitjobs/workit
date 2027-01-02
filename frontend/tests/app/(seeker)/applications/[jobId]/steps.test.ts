import assert from "node:assert/strict";
import { test } from "node:test";

import type { SentResume } from "@/lib/sent-resume-actions";

import type { Application, ApplicationEvent } from "../../../../../src/app/(seeker)/tracker.ts";
import {
  headlineOf,
  headlineWords,
  isAhead,
  sentWith,
  stepsOf,
} from "../../../../../src/app/(seeker)/applications/[jobId]/steps.ts";

/** Local noon on 25 December 2026, so a day count holds in any zone. */
const NOW = new Date(2026, 11, 25, 12);
const at = (day: number, hour = 12, minute = 0) =>
  new Date(2026, 11, day, hour, minute).toISOString();

const app = (over: Partial<Application> = {}): Application => ({
  id: "job",
  role: "Data Analyst Intern",
  company: "Northwind",
  logoUrl: null as unknown as Application["logoUrl"],
  open: true,
  stage: "applied",
  match: null,
  savedOn: at(1),
  appliedOn: at(5),
  events: [],
  ...over,
});
const event = (over: Partial<ApplicationEvent>): ApplicationEvent => ({
  id: "e1",
  kind: "interview",
  title: "Interview",
  at: at(10),
  source: "manual",
  ...over,
});
const sent = (id: string, created_at: string) => ({ id, created_at }) as SentResume;

const words = (over: Partial<Application>, now = NOW) =>
  headlineWords(headlineOf(app(over), now), now);
const titles = (steps: { kind: string; title: string }[]) =>
  steps.map((step) => step.title || step.kind);

test("what one click wrote is one step", () => {
  const { past } = stepsOf(app({ savedOn: at(5) }), [sent("r1", at(5, 12, 1))], NOW);
  assert.deepEqual(titles(past), ["Applied"]);
});

test("a resume sent on its own day is a step, latest first", () => {
  const { past } = stepsOf(app(), [sent("r1", at(3))], NOW);
  assert.deepEqual(titles(past), ["Applied", "Sent a Resume", "Saved"]);
});

test("a resume picked after applying is no step, and shows only while it is named", () => {
  const first = sent("r1", at(20));
  const second = sent("r2", at(21));
  const early = sent("r0", at(3));
  const sentResume = { id: "r2", name: "B", format: "pdf" };
  const { past } = stepsOf(app({ sentResume }), [first, second], NOW);
  assert.deepEqual(titles(past), ["Applied", "Saved"]);
  assert.deepEqual(sentWith(app({ sentResume }), [early, first, second]), [early, second]);
});

test("a stage picked by hand leads the past with no day", () => {
  const { past } = stepsOf(app({ stage: "interviewing" }), [], NOW);
  assert.deepEqual(titles(past), ["stage", "Applied", "Saved"]);
  assert.equal(past[0].at, null);
});

test("a dated step that says the stage stands for it", () => {
  const events = [event({}), event({ id: "e2", kind: "assessment", title: "SQL", at: at(12) })];
  const { past } = stepsOf(app({ stage: "interviewing", events }), [], NOW);
  assert.deepEqual(titles(past), ["SQL", "Interview", "Applied", "Saved"]);
});

test("a stage moved back leads over the later step it contradicts", () => {
  const { past } = stepsOf(app({ stage: "applied", events: [event({})] }), [], NOW);
  assert.deepEqual(titles(past), ["stage", "Interview", "Applied", "Saved"]);
});

test("upcoming is soonest first, and never Apply By or the closing day", () => {
  const events = [event({ id: "b", title: "B", at: at(30) }), event({ title: "A", at: at(27) })];
  const { upcoming } = stepsOf(app({ stage: "interviewing", events }), [], NOW);
  assert.deepEqual(titles(upcoming), ["A", "B"]);
  const saved = app({ stage: "saved", appliedOn: null, applyBy: "2026-12-31", closesAt: at(31) });
  assert.deepEqual(stepsOf(saved, [], NOW).upcoming, []);
});

test("only the student's own event can be deleted", () => {
  const events = [event({}), event({ id: "mail", source: "gmail", at: at(11) })];
  const { past } = stepsOf(app({ stage: "interviewing", events }), [], NOW);
  assert.equal(past.find((step) => step.id === "e1")?.event?.id, "e1");
  assert.equal(past.find((step) => step.id === "mail")?.event, undefined);
});

test("an interview stays ahead until it ends", () => {
  const started = { kind: "interview" as const, at: at(25, 11, 30) };
  assert.equal(isAhead(started, NOW), true);
  assert.equal(isAhead({ ...started, endsAt: at(25, 11, 45) }, NOW), false);
  assert.equal(isAhead({ ...started, at: at(25, 10) }, NOW), false);
});

test("an offer dated today has arrived; an assessment due today is ahead", () => {
  const today = "2026-12-25";
  assert.equal(isAhead({ kind: "offer", at: today }, NOW), false);
  assert.equal(isAhead({ kind: "rejection", at: today }, NOW), false);
  assert.equal(isAhead({ kind: "assessment", at: today }, NOW), true);
});

test("the headline counts down to the next event", () => {
  const events = [event({ title: "Technical Interview", at: at(30, 14), endsAt: at(30, 14, 45) })];
  assert.deepEqual(words({ stage: "interviewing", events }), {
    title: "Technical Interview in 5 Days",
    line: "Wednesday, Dec 30, 2:00 to 2:45 PM",
    tile: { big: "30", small: "Dec" },
  });
  const on = (day: number, hour: number) =>
    words({ stage: "interviewing", events: [event({ at: at(day, hour) })] }).title;
  assert.equal(on(26, 9), "Interview Tomorrow");
  assert.equal(on(25, 15), "Interview Today");
  assert.equal(on(25, 12), "Interview Is On Now");
});

test("across noon both halves are named", () => {
  const events = [event({ at: at(30, 11, 30), endsAt: at(30, 12, 15) })];
  assert.equal(
    words({ stage: "interviewing", events }).line,
    "Wednesday, Dec 30, 11:30 AM to 12:15 PM",
  );
});

test("with nothing ahead it counts the days since the last thing", () => {
  assert.deepEqual(words({}), {
    title: "Waiting to Hear Back",
    line: "No reply added since you applied.",
    tile: { big: "20", small: "days" },
  });
  assert.equal(words({ appliedOn: at(25, 9) }).line, "You applied today.");
  assert.equal(words({ appliedOn: at(25, 9) }).tile, null);
  const later = words({ stage: "interviewing", events: [event({ title: "Recruiter Call" })] });
  assert.equal(later.line, "Nothing added since Recruiter Call on Dec 10.");
  assert.deepEqual(later.tile, { big: "15", small: "days" });
  assert.equal(words({ stage: "interviewing" }).title, "In Interviews");
});

test("a saved job counts down to its own day, else the closing day", () => {
  const saved = { stage: "saved", appliedOn: null } as const;
  const both = words({
    ...saved,
    applyBy: "2026-12-31",
    closesAt: new Date(2027, 0, 5, 12).toISOString(),
  });
  assert.equal(both.title, "6 Days Left to Apply");
  assert.equal(both.line, "Your Apply By day is Thursday, Dec 31.");
  assert.equal(both.more, "The posting closes Tuesday, Jan 5, 2027.");
  assert.equal(words({ ...saved, closesAt: at(26) }).title, "1 Day Left to Apply");
  assert.equal(words({ ...saved, applyBy: "2026-12-25" }).title, "Apply Today");
  assert.equal(words({ ...saved, applyBy: "2026-12-20" }).title, "Your Apply By Day Has Passed");
  assert.equal(words(saved).title, "Not Applied Yet");
  assert.equal(words({ ...saved, open: false }).title, "This Posting Has Closed");
});

test("an offer leads until something is ahead; a rejection always does", () => {
  assert.equal(words({ stage: "offer" }).title, "You Have an Offer");
  const due = [event({ kind: "follow-up", title: "Respond By", at: "2026-12-28" })];
  assert.equal(words({ stage: "offer", events: due }).title, "Respond By in 3 Days");
  assert.equal(words({ stage: "rejected", events: due }).title, "Not Moving Forward");
});

test("the server's words read days in UTC and leave the hour out", () => {
  const now = new Date("2026-12-25T17:00:00Z");
  const events = [event({ at: "2026-12-30T19:00:00.000Z" })];
  const facts = headlineOf(app({ stage: "interviewing", events }), now);
  assert.equal(headlineWords(facts, now, true).line, "Wednesday, Dec 30");
  assert.equal(headlineWords(facts, now, true).title, "Interview in 5 Days");
});
