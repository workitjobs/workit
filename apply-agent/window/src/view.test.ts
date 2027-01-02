import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import type { Shown } from "./apply.ts";
import { type Job, AI_OFF, MAYBE_APPLIED, addsJobs, aiUp, aiReview, submitNotes, findsJobs, joinedWords, autoLeft, answerOf, appliedDay, appliedJobs, appliedRows, bar, checks, asking, chosen, classify, clip, filledIn, liveSays, SCREEN_LATE_MS, sourceOf, fileIn, flagged, openLabel, toCheck, ONE_ANSWER, headline, inProgress, fixes, HANDOFF, submittedLine, WAITING_FOR_SCREEN, PUTTING, TRYING, stopActions, limit, notStarted, queueNote, reuse, sends, shortcut, startWords, leftWords, usageWords, usedShare, view, wantedFields, ago, needsYou, placeOf, runLine, working, chromeMissing, passwordMissing, opensFor } from "./view.ts";

const job = (over: Partial<Shown>): Shown => ({ tone: "filling", company: "Stripe", role: "SWE Intern", posting_url: "https://s", ...over });

test("each tone verdict() gives lands where the student expects it", () => {
  const cases: [Shown["tone"], ReturnType<typeof classify>][] = [
    ["filling", { status: "filling" }],
    ["verifying", { status: "checking" }],
    ["ready", { status: "todo", ask: "submit" }],
    ["submitted", { status: "submitted" }],
    ["failed", { status: "stopped" }],
    ["ended", { status: "stopped" }],
  ];
  for (const [tone, seen] of cases) assert.deepEqual(classify(job({ tone })), seen, tone);
});

test("each kind of to-do verdict() gives gets its own card", () => {
  const cases: [string, string][] = [
    ["needs sign-in", "sign-in"],
    ["missing fact", "question"],
    ["needs code", "code"],
    ["captcha", "captcha"],
    ["check", "check"],
    ["held", "approve"],
    ["blocked", "finish"],
    ["handoff", "finish"],
  ];
  for (const [kind, ask] of cases) assert.deepEqual(classify(job({ tone: "needs", kind })), { status: "todo", ask }, kind);
});

test("a form with its code filled is one to submit", () => {
  assert.deepEqual(classify(job({ tone: "ready", kind: "code filled" })), { status: "todo", ask: "submit" });
});

test("a job shows once: its tile over its earlier item", () => {
  const v = view({ tiles: [job({ filled: 5, asked: 10 })], items: [job({ tone: "needs", kind: "missing fact" })] });
  assert.equal(v.todo.length, 0);
  assert.equal(v.working.length, 1);
  assert.equal(v.working[0].progress, 0.5);
});

test("stopped jobs are in neither the pile nor the working list", () => {
  const v = view({ tiles: [job({ tone: "failed" })], items: [job({ tone: "ended", posting_url: "https://e" })] });
  assert.equal(v.todo.length + v.working.length + v.applied.length, 0);
  assert.equal(v.stopped.length, 2);
});

test("a failed or skipped job didn't go through, with its reason in the student's words", () => {
  // Each label as verdict() in dashboard.py gives it, by the Application's status.
  const cases: [Partial<Shown>, string][] = [
    [{ tone: "failed", kind: "failed", status: "failed", label: "Couldn't finish: the page took too long to respond", error: "TimeoutError: Page.goto" }, "We couldn't finish filling this one: the page took too long to respond. Nothing was sent."],
    [{ tone: "ended", kind: "skipped", status: "not eligible", label: "Skipped: you don't qualify (needs US work authorization)" }, "You don't qualify (needs US work authorization)"],
    [{ tone: "ended", kind: "skipped", status: "closed", label: "Skipped: no longer taking applications" }, "This job was taken down. Nothing to do."],
    [{ tone: "ended", kind: "skipped", status: "already applied", label: "Already applied" }, "You already applied. Nothing to do."],
    [{ tone: "ended", kind: "skipped", status: "skipped", label: "Skipped: you already applied to this job" }, "You already applied. Nothing to do."],
    [{ tone: "ended", kind: "skipped", status: "paused", label: "Paused at Claude's usage limit; it goes on by itself" }, "Stopped at today's limit. Try again once it resets"],
    // A job that reached WorkIt's Usage cap and ended failed, in UsageLimitHit's words (KAN-837).
    [{ tone: "failed", kind: "failed", status: "failed", label: "Couldn't finish: UsageLimitHit: Usage limit reached; resets at 2026-11-17 19:00:00" }, "Stopped at today's limit. Try again once it resets"],
  ];
  for (const [over, reason] of cases) {
    const v = view({ tiles: [], items: [job({ id: 3, ...over })] });
    assert.deepEqual(
      v.stopped.map((j) => [j.company, j.reason]),
      [["Stripe", reason]],
      String(over.status),
    );
  }
});

test("a reason in Apply's developer words is said plainly, never as it is", () => {
  const cases: [Partial<Shown>, string][] = [
    [{ tone: "failed", status: "failed", label: "Couldn't finish: setup: ask_model: workit needs a WorkIt sign-in" }, "We couldn't finish filling this one. Nothing was sent."],
    [{ tone: "failed", status: "failed", label: "Couldn't finish: the rehearsal stopped" }, "We couldn't finish filling this one. Nothing was sent."],
    [{ tone: "failed", status: "failed", label: "Couldn't finish: Claude fill gave up on the page" }, "We couldn't finish filling this one. Nothing was sent."],
    [{ tone: "ended", kind: "skipped", status: "skipped", label: "Skipped: today's limit reached; 3 more go tomorrow" }, "Today's limit was reached before it started"],
    [{ tone: "ended", kind: "skipped", status: "skipped", label: "Skipped: OpenAI takes at most 5 applications in any 180 days" }, "OpenAI takes at most 5 applications in any 180 days"],
  ];
  for (const [over, reason] of cases) assert.equal(view({ tiles: [], items: [job({ id: 3, ...over })] }).stopped[0].reason, reason, String(over.label));
});

test("Try again is offered only where Apply still holds the job's page to fill again", () => {
  const v = view({
    tiles: [
      job({ tone: "failed", posting_url: "https://held", again: true }),
      job({ tone: "ended", status: "not eligible", posting_url: "https://ruled-out", again: true }),
      job({ tone: "ended", status: "already applied", posting_url: "https://before" }), // never opened: no page held
      job({ tone: "ended", status: "paused", posting_url: "https://paused" }), // goes on by itself
    ],
    items: [job({ tone: "failed", posting_url: "https://gone", id: 7 })], // its Worker moved on: no tile
  });
  assert.deepEqual(
    v.stopped.map((j) => [j.key, j.retry]),
    [
      ["https://held", "tile-0"],
      ["https://ruled-out", "tile-1"],
      ["https://before", undefined],
      ["https://paused", undefined],
      ["https://gone", undefined],
    ],
  );
});

test("a job tried again is back among those still being worked on", () => {
  // Its item still says how it failed; its tile fills it anew.
  const v = view({ tiles: [job({ tone: "filling", posting_url: "https://held" })], items: [job({ tone: "failed", posting_url: "https://held", id: 2 })] });
  assert.deepEqual([v.stopped.length, v.working.map((j) => j.key)], [0, ["https://held"]]);
});

test("a job with no posting is told apart by company and role, or by its own id when either is missing", () => {
  const bare = (over: Partial<Shown>): Shown => ({ tone: "needs", kind: "check", posting_url: undefined, ...over });
  const v = view({
    tiles: [],
    items: [
      bare({ id: 1, company: "Acme", role: undefined }),
      bare({ id: 2, company: "Acme", role: undefined }),
      bare({ id: 3, company: "Acme", role: "SWE" }),
      bare({ id: 4, company: "Acme", role: "SWE" }),
    ],
  });
  assert.deepEqual(v.todo.map((j) => j.id), ["1", "2", "3"]);
});

test("idle tiles and answered items are left out", () => {
  const v = view({ tiles: [job({ tone: "idle" })], items: [job({ tone: "needs", kind: "held", posting_url: "https://f", answered: true })] });
  assert.equal(v.todo.length + v.working.length, 0);
});

test("a sign-in comes first and a form to submit last", () => {
  const kinds = ["handoff", "held", "check", "captcha", "needs code", "missing fact", "needs sign-in"];
  const v = view({
    tiles: [],
    items: [job({ tone: "ready", posting_url: "r" }), ...kinds.map((kind) => job({ tone: "needs", kind, posting_url: kind }))],
  });
  assert.deepEqual(
    v.todo.map((j) => j.ask),
    ["sign-in", "question", "code", "captcha", "check", "approve", "finish", "submit"],
  );
  assert.equal(headline(v), "8 things for you to do");
});

test("the heading names the one kind of to-do there is, or that there is none", () => {
  const q = view({ tiles: [], items: [job({ tone: "needs", kind: "missing fact" })] });
  assert.equal(headline(q), "1 quick question for you");
  const s = view({ tiles: [], items: [job({ tone: "ready", posting_url: "a" }), job({ tone: "ready", posting_url: "b" })] });
  assert.equal(headline(s), "2 applications ready to submit");
  assert.equal(headline(view({ tiles: [job({})], items: [] })), "We're on it");
  assert.equal(headline(view({ tiles: [], items: [], run: { queued: 2 } })), "We're on it");
  assert.equal(headline(view({ tiles: [], items: [] })), "You're all caught up");
});

test("the heading counts the questions waiting, not the jobs that ask them", () => {
  const six = job({ tone: "needs", kind: "missing fact", questions: ["a", "b", "c", "d", "e", "f"] });
  assert.equal(headline(view({ tiles: [], items: [six] })), "6 quick questions for you");
  const one = job({ tone: "needs", kind: "missing fact", posting_url: "https://o", questions: ["a"] });
  assert.equal(headline(view({ tiles: [], items: [six, one] })), "7 quick questions for you");
});

test("with only jobs that didn't go through left, the heading says so", () => {
  const failed = (url: string) => job({ tone: "failed", posting_url: url });
  assert.equal(headline(view({ tiles: [], items: [failed("https://a"), failed("https://b")] })), "2 applications didn't go through");
  assert.equal(headline(view({ tiles: [], items: [failed("https://a")] })), "1 application didn't go through");
  const sent = job({ tone: "submitted", posting_url: "https://s" });
  assert.equal(headline(view({ tiles: [], items: [failed("https://a"), sent] })), "1 application didn't go through");
});

test("a tile's to-do is answered through its item and opened through its tile", () => {
  // A form still filling asks its Missing fact at once: the tile says so, and its live item carries the question.
  const tile = job({ tone: "needs", kind: "missing fact" });
  const live = job({ tone: "needs", kind: "missing fact", id: "live-1", worker: 1, questions: ["When can you start?"] });
  const [todo] = view({ tiles: [job({ tone: "idle", posting_url: "" }), tile], items: [live] }).todo;
  assert.equal(todo.id, "live-1");
  assert.equal(todo.worker, 1);
  assert.deepEqual(todo.source.questions, ["When can you start?"]);
});

test("a tile with no item is opened through its own place on the board", () => {
  const [todo] = view({ tiles: [job({ tone: "idle", posting_url: "" }), job({ tone: "ready" })], items: [] }).todo;
  assert.equal(todo.worker, 1);
});

test("a question answered in the window leaves the pile while its form fills it in", () => {
  const tile = job({ tone: "needs", kind: "missing fact" });
  const live = job({ tone: "needs", kind: "missing fact", id: "live-0", questions: ["When can you start?"], answered: true });
  assert.equal(view({ tiles: [tile], items: [live] }).todo.length, 0);
});

test("a job whose questions are answered stays in work while its answers go onto the form", () => {
  // Fault (a NixOS run, 2026-12-26): in none of the lists for 47 s, so the page said every application was done, and
  // the job was gone from the Queue.
  const tile = job({ tone: "needs", kind: "missing fact", again: true, putting: true });
  const item = job({ tone: "needs", kind: "missing fact", id: 3, questions: [], answered: true });
  const v = view({ tiles: [tile], items: [item], run: { mode: "rehearsal" } });
  assert.equal(v.todo.length, 0);
  assert.deepEqual(v.working.map((j) => [j.status, j.step, j.putting]), [["filling", PUTTING, true]]);
  assert.equal(headline(v), "We're on it");
  assert.equal(runLine(v), "0 of 1 done · 1 filling");
  assert.equal(inProgress(v, [], 0).filling.length, 1);
  assert.equal(v.working[0].letGo, "tile-0"); // it can still be stopped
  assert.equal(fixes(v.working[0]), false); // WorkIt has the form: Watch only watches
  // A form held with an answer that goes nowhere on it waits on no one, as before.
  assert.equal(view({ tiles: [{ ...tile, putting: undefined }], items: [item] }).working.length, 0);
});

test("a question whose answer the form wouldn't take is asked again, and says so", () => {
  // Fault: it stayed answered, so the job left the page with its field blank and no one told.
  const tile = job({ tone: "needs", kind: "missing fact", untaken: ["City"], planned: { City: "Acton" } });
  const [todo] = view({ tiles: [tile], items: [job({ tone: "needs", kind: "missing fact", id: 3, questions: ["City", "Pronouns"] })] }).todo;
  const first = asking(todo.source, [])!;
  assert.deepEqual([first.question, first.untaken, first.planned], ["City", true, "Acton"]);
  assert.equal(asking(todo.source, ["City"])!.untaken, undefined);
});

test("a form asked to fill again is in work at once, and no longer a failure", () => {
  // Fault: "didn't go through" stays for 4 s after Try again, with no word that a new try began (KAN-860).
  const tile = job({ tone: "failed", again: true, since: 1, why: "TimeoutError: x" });
  const v = view({ tiles: [{ ...tile, trying: true }], items: [] });
  assert.deepEqual([v.stopped.length, v.working.map((j) => [j.step, j.since, j.held, j.letGo])], [0, [[TRYING, undefined, false, undefined]]]);
  assert.equal(headline(v), "We're on it");
  assert.equal(view({ tiles: [tile], items: [] }).stopped.length, 1);
});

test("a run's jobs on their way and waiting at once show once, as Starting…", () => {
  // Fault: between a Start and the first Worker the row says Queued with no button, or shows twice (KAN-860).
  const links = [{ link: "https://q/1", company: "Acme" }];
  const v = view({ tiles: [], items: [], run: { mode: "rehearsal", queued: 1, waiting: links, starting: links } });
  assert.deepEqual([v.queued, v.waiting.length, v.starting.length], [0, 0, 1]);
  assert.deepEqual(inProgress(v, [], 0).queued.map((j) => j.note), ["Starting…"]);
});

test("a job is in view from Start to its tile, once, and nothing is all done meanwhile", () => {
  // Fault: about 1 s between Queued and Filling with the job in no list.
  const starting = { mode: "rehearsal", starting: [{ link: "https://jobs.lever.co/acme/1", company: "Acme" }] };
  const before = view({ tiles: [], items: [], run: starting });
  assert.deepEqual(inProgress(before, [], 0).queued.map((j) => [j.company, j.words]), [["Acme", "Starting…"]]);
  assert.equal(headline(before), "We're on it");
  const after = view({ tiles: [job({ posting_url: "https://jobs.lever.co/acme/1/" })], items: [], run: starting });
  assert.deepEqual([after.starting.length, after.working.length], [0, 1]);
  // One that failed and is sent in again opens beside its old row.
  const again = view({ tiles: [job({ tone: "failed", posting_url: "https://jobs.lever.co/acme/1" })], items: [], run: starting });
  assert.equal(again.starting.length, 1);
  for (const run of [{ waiting: [{ link: "https://q/1" }] }, { later: [{ link: "https://q/1" }] }]) {
    assert.equal(headline(view({ tiles: [], items: [], run })), "We're on it");
  }
});

test("the usage bar shows the share of today's limit used, never as tokens and never past full", () => {
  // Faults: the bar counting what is left, a share rounded up (100% and amber before `limit` says so), a share past
  // 100% at a cap a failed call went over, a cap of 0 as empty.
  const at = (d: Date) => d.toISOString().slice(11, 16);
  const usage = (used: number, cap = 80_000) => ({ used, cap, resets_at: "2026-11-16T05:00:00Z" });
  const shares = [0, 20_000, 52_400, 63_700, 79_700, 80_000, 86_000].map((used) => usedShare(usage(used)));
  assert.deepEqual(shares, [0, 25, 65, 79, 99, 100, 100]);
  assert.equal(usedShare(usage(0, 0)), 100);
  // The ring's words: what is left, never a number, and when it starts again.
  assert.deepEqual([0, 20_000, 40_000, 52_400, 64_100, 79_700, 80_000].map((used) => leftWords(usage(used))),
    ["nearly all of it left", "most of it left", "about half left", "less than half left", "a little left", "a little left", "none left today"]);
  assert.equal(usageWords(usage(52_400), at), "Less than half left. It starts again at 05:00.");
});

test("the daily limit is said in words only from 80%, never as tokens", () => {
  const at = (d: Date) => d.toISOString().slice(11, 16);
  const usage = (used: number) => ({ used, cap: 1000, resets_at: "2026-11-16T05:00:00Z" });
  assert.equal(limit(usage(799), at), "");
  assert.equal(limit(usage(800), at), "You're close to today's limit.");
  // At the cap forms fill on without AI, which the Queue tab says.
  assert.equal(limit(usage(1000), at), "");
  // Only while it is at the cap: a form filled at the cap kept it on after the reset, which read as a limit that never reset (KAN-977).
  assert.deepEqual([usage(0), usage(999), usage(1000), usage(1200), null].map(aiUp), [false, false, true, true, false]);
});

test("a run paused at Claude's own limit says so, with or without a usage reading", () => {
  const at = (d: Date) => d.toISOString().slice(11, 16);
  const paused = { paused: true, reason: "usage cap", paused_until: "2026-11-16T05:30:00Z" };
  const words = "You've reached today's limit, so applying is paused. It starts again at 05:30.";
  assert.equal(limit(null, at, paused), words);
  assert.equal(limit({ used: 100, cap: 1000, resets_at: "2026-11-16T05:00:00Z" }, at, paused), words);
  assert.equal(limit(null, at, { paused: false }), "");
  assert.equal(limit(null, at), "");
});

const QUEUE = [
  { url: "https://stripe/1", company: "Stripe", title: "SWE Intern" },
  { url: "https://ramp/1", company: "Ramp", title: "New Grad SWE" },
];

test("Start sends the ticked jobs and the pasted link, and counts them", () => {
  assert.deepEqual(chosen(QUEUE, [true, false], " https://figma/1 "), ["https://stripe/1", "https://figma/1"]);
  assert.equal(startWords(2), "Start applying to 2 jobs");
  assert.equal(startWords(1), "Start applying to 1 job");
  assert.equal(startWords(0), "Start applying");
});

test("a pasted job already ticked in the queue counts once, and text that isn't a link not at all", () => {
  assert.deepEqual(chosen(QUEUE, [true, true], "https://ramp/1"), ["https://stripe/1", "https://ramp/1"]);
  assert.deepEqual(chosen(QUEUE, [false, false], "ramp.com"), []);
});

test("an empty queue says so and points to WorkIt and the paste box; an unread one says Bridge.queue's error", () => {
  assert.equal(queueNote([]), "Your Auto Apply queue on WorkIt is empty. Add jobs to it on WorkIt, or paste a job's link below.");
  assert.equal(queueNote(new Error("The app couldn't read your queue (offline). Paste a link instead.")), "The app couldn't read your queue (offline). Paste a link instead.");
  assert.equal(queueNote(QUEUE), "");
  assert.equal(queueNote(null), ""); // still reading it
});

const fact = (over: Partial<Shown>): Shown => job({ tone: "needs", kind: "missing fact", id: "4", ...over });

test("a question with no options is a box, pre-filled with the answer the form refused", () => {
  const source = fact({ questions: ["When can you start?"], planned: { "When can you start?": "June 2027" } });
  assert.deepEqual(asking(source, []), { question: "When can you start?", form: "text", options: [], optional: false, planned: "June 2027" });
});

test("each kind of choice gets its own form: up to four buttons, a dropdown beyond, boxes to tick, a file picker", () => {
  const four = ["Yes", "No", "Maybe", "Later"];
  const six = ["LinkedIn", "Handshake", "A friend", "Career fair", "WorkIt", "Other"];
  const cases: [Shown["choices"], string, string[]][] = [
    [{ q: { kind: "single", options: four } }, "buttons", four],
    [{ q: { options: ["Yes", "No"] } }, "buttons", ["Yes", "No"]],
    [{ q: { kind: "single", options: six } }, "dropdown", six],
    [{ q: { kind: "multi_select", options: ["NYC", "SF"] } }, "checks", ["NYC", "SF"]],
    [{ q: { kind: "file", options: [] } }, "file", []],
    [{ q: { kind: "single", options: [] } }, "text", []],
  ];
  for (const [choices, form, options] of cases) {
    const asked = asking(fact({ questions: ["q"], choices }), []);
    assert.deepEqual([asked?.form, asked?.options], [form, options], form);
  }
});

test("a question is optional only when the form says so", () => {
  const source = fact({ questions: ["a", "b", "c"], required: { a: false, b: true } });
  assert.deepEqual(["a", "b", "c"].map((q) => asking(source, ["a", "b", "c"].filter((o) => o !== q))?.optional), [true, false, false]);
});

test("once a question is answered the job's next one is asked, and none once all are", () => {
  const source = fact({ questions: ["Authorized?", "Start date?"] });
  assert.equal(asking(source, ["Authorized?"])?.question, "Start date?");
  assert.equal(asking(source, ["Authorized?", "Start date?"]), undefined);
});

test("ticked boxes are sent as one answer, in the form's order, as today's window sends them", () => {
  const asked = asking(fact({ questions: ["q"], choices: { q: { kind: "multi_select", options: ["NYC", "SF", "Remote"] } } }), [])!;
  assert.equal(answerOf(asked, ["Remote", "NYC"]), "NYC; Remote");
  assert.equal(answerOf(asked, []), "");
});

const press = (key: string, over: Partial<Parameters<typeof shortcut>[0]> = {}) => shortcut({ key, tag: "BODY", ...over }, 3);

test("1 to 9 pick an option, Enter saves and S skips the to-do", () => {
  assert.deepEqual(press("1"), { pick: 0 });
  assert.deepEqual(press("3"), { pick: 2 });
  assert.equal(press("4"), null); // the question has three options
  assert.equal(press("0"), null);
  assert.equal(press("Enter"), "save");
  assert.equal(press("s"), "skip");
  assert.equal(press("S"), "skip");
  assert.equal(press("x"), null);
});

test("in the answer box Enter saves, and Shift+Enter or a composer's Enter doesn't", () => {
  assert.equal(sends({ key: "Enter", shiftKey: false }), true);
  assert.equal(sends({ key: "Enter", shiftKey: true }), false);
  assert.equal(sends({ key: "Enter", shiftKey: false, isComposing: true }), false);
  assert.equal(sends({ key: "Enter", shiftKey: false, keyCode: 229 }), false); // the Mac's WebKit, after the word is taken
  assert.equal(sends({ key: "a", shiftKey: false }), false);
});

test("no shortcut fires while the student types in a box, or with a modifier held", () => {
  for (const at of [{ tag: "INPUT", type: "text" }, { tag: "INPUT" }, { tag: "TEXTAREA" }, { tag: "SELECT" }, { tag: "DIV", editable: true }])
    for (const key of ["1", "Enter", "s"]) assert.equal(press(key, at), null, `${key} in ${at.tag}`);
  assert.equal(press("s", { mods: true }), null); // Cmd-S, Ctrl-1...
  assert.equal(press("1", { mods: true }), null);
});

test("a ticked box or a focused button still takes the shortcuts, but Enter there presses the button itself", () => {
  assert.deepEqual(press("2", { tag: "INPUT", type: "checkbox" }), { pick: 1 });
  assert.equal(press("s", { tag: "BUTTON" }), "skip");
  assert.equal(press("Enter", { tag: "BUTTON" }), null);
});

test("each job waiting to start is named as the queue named it, a pasted one by its site", () => {
  const v = view({
    tiles: [],
    items: [],
    run: {
      mode: "rehearsal",
      queued: 2,
      waiting: [
        { link: "https://jobs.lever.co/acme/2", company: "Acme", title: "Intern", company_domain: "acme.com" },
        { link: "https://www.careers.example.com/jobs/42" },
      ],
    },
  });
  assert.deepEqual(
    v.waiting.map((w) => [w.link, w.company, w.role]),
    [
      ["https://jobs.lever.co/acme/2", "Acme", "Intern"],
      ["https://www.careers.example.com/jobs/42", "careers.example.com", ""],
    ],
  );
  assert.equal(v.waiting[0].source.company_domain, "acme.com");
  assert.equal(v.running, true);
  assert.equal(headline(v), "We're on it");
});

test("the idle board has no run to stop and nothing waiting", () => {
  const v = view({ tiles: [], items: [], run: {} });
  assert.deepEqual([v.running, v.waiting, v.queued], [false, [], 0]);
});

test("a form open in a Worker can be stopped, and one sent, being sent or ended can't", () => {
  const stops = (over: Partial<Shown>) => {
    const v = view({ tiles: [job(over)], items: [] });
    return [...v.todo, ...v.working, ...v.applied, ...v.stopped][0].letGo;
  };
  for (const open of [{}, { tone: "verifying" }, { tone: "needs", kind: "captcha", resume: { ok: true } }, { tone: "ready", again: true }, { tone: "needs", kind: "missing fact", again: true }] as Partial<Shown>[])
    assert.equal(stops(open), "tile-0", JSON.stringify(open));
  // A captcha whose window the student closed has no form; one whose Submit the job site may still confirm is waited for.
  for (const shut of [{ tone: "needs", kind: "captcha" }, { tone: "ready", again: true, sending: true }, { tone: "submitted", again: true }, { tone: "failed" }, { tone: "ready" }, { tone: "ready", again: true, submitting: true }, { tone: "needs", kind: "needs code", again: true, coding: true }] as Partial<Shown>[])
    assert.equal(stops(shut), undefined, JSON.stringify(shut));
  // An item alone (an earlier run's, or a Worker that moved on) has no form open.
  assert.equal(view({ tiles: [], items: [job({ tone: "needs", kind: "captcha", worker: 0 })] }).todo[0].letGo, undefined);
});

test("a job the student stopped comes back in no list while its run goes", () => {
  // Fault: stopped, it showed at once as one of the WorkIt queue's, as if Stop had only put it back.
  const v = view({ tiles: [job({ let_go: true, posting_url: "https://form", link: "https://q/1" })], items: [], run: { mode: "rehearsal" } });
  assert.deepEqual(inProgress(v, [{ url: "https://q/1", company: "Acme" }, { url: "https://q/2", company: "Beta" }], 0).queued.map((j) => j.company), ["Beta"]);
});

test("a form held for the student is fixed here, a captcha's or one still filling is only watched", () => {
  const open = (over: Partial<Shown>) => {
    const v = view({ tiles: [job(over)], items: [] });
    const { filling, needs, ready } = inProgress(v, [], 0);
    const row = [...filling, ...needs, ...ready][0].job!;
    return fixes(row);
  };
  assert.equal(open({ tone: "ready", again: true }), true);
  assert.equal(open({ tone: "needs", kind: "handoff", again: true }), true);
  assert.equal(open({ tone: "needs", kind: "captcha", again: true, resume: { ok: true } }), false);
  assert.equal(open({}), false);
  // No form open: no live view.
  assert.equal(inProgress(view({ tiles: [job({ tone: "ready" })], items: [] }), [], 0).ready[0].job, undefined);
});

test("a job stopped after a Submit nothing confirmed says it may have gone in, and opens its posting", () => {
  const v = view({ tiles: [job({ tone: "ended", status: "already applied", label: "Already applied on an unknown day", why: "Already applied on an unknown day (you pressed Submit, and the job site never confirmed it)" })], items: [] });
  assert.equal(v.stopped[0].reason, MAYBE_APPLIED);
  assert.equal(stopActions(v.stopped[0], true).site, true);
  assert.equal(stopActions(view({ tiles: [job({ tone: "ended", status: "already applied", label: "Already applied" })], items: [] }).stopped[0], true).site, false);
});

test("a form the student isn't applying to leaves the pile, with its earlier item", () => {
  const v = view({
    tiles: [job({ tone: "ready", again: false, let_go: true, posting_url: "https://a" }), job({ tone: "ready", again: true, posting_url: "https://b" })],
    items: [job({ tone: "ready", id: 3, posting_url: "https://a" })],
  });
  assert.deepEqual(v.todo.map((j) => j.source.posting_url), ["https://b"]);
  // Its tile on to the next job: the let-go form's item stays gone.
  const after = view({ tiles: [job({ tone: "filling", posting_url: "https://c" })], items: [job({ tone: "ready", id: 3, let_go: true, posting_url: "https://a" })] });
  assert.deepEqual(after.todo, []);
  assert.deepEqual(after.working.map((j) => j.source.posting_url), ["https://c"]);
});

test("+ Add jobs shows whenever no run is going and the window can start one, never during a run", () => {
  const idle = view({ tiles: [], items: [], run: {} });
  const run = view({ tiles: [job({})], items: [], run: { mode: "rehearsal", queued: 0 } });
  assert.equal(addsJobs(idle, true), true);
  assert.equal(addsJobs(run, true), false); // the queue screen starts runs; Find jobs adds to one
  assert.equal(addsJobs(idle, false), false); // a Developer checkout's window has no queue or Start
});

test("Find jobs stays reachable during a run, whose picks join it", () => {
  // Fault: a run started from `apply app <link>` hid Find jobs till its last form closed (live, 2026-11-26).
  assert.equal(findsJobs(true, true), true);
  assert.equal(findsJobs(false, true), false); // a window that can't start a run can't take a pick
  assert.equal(findsJobs(true, false), false); // nor one that can't read matches
});

test("Find jobs says which picks joined the run and which wait for it to end", () => {
  // Fault: it said "Added" of jobs the run couldn't take, which waited unseen and started by themselves after it.
  assert.equal(joinedWords({ added: 1, later: 0 }), "Added 1 job to this run.");
  assert.equal(joinedWords({ added: 0, later: 1 }), "1 job starts when this run ends. See Auto Apply's Queue.");
  assert.equal(joinedWords({ added: 3, later: 2 }), "Added 3 jobs to this run. 2 jobs start when this run ends. See Auto Apply's Queue.");
});

test("Applied lists this run's submitted jobs, then what WorkIt has from before, each once", () => {
  const sent = view({
    tiles: [job({ tone: "submitted", company: "Stripe", posting_url: "https://boards.greenhouse.io/stripe/1", link: "https://stripe.com/jobs/1" })],
    items: [],
  }).applied;
  const earlier = [
    { url: "https://stripe.com/jobs/1", company: "Stripe", title: "SWE Intern", applied_at: "2026-11-15T10:00:00Z" }, // this run's, already on WorkIt
    { url: "https://jobs.lever.co/acme/3", company: "Acme", title: "Intern", company_domain: "acme.com", applied_at: "2026-11-02T10:00:00Z" },
    { url: "https://jobs.lever.co/acme/3", company: "Acme", title: "Intern", applied_at: null }, // WorkIt listing it twice
  ];
  const all = appliedJobs(sent, earlier);
  assert.deepEqual(all.map((j) => [j.company, j.status]), [["Stripe", "submitted"], ["Acme", "submitted"]]);
  assert.equal(all[1].source.company_domain, "acme.com");
  assert.deepEqual(appliedJobs(sent, null).map((j) => j.company), ["Stripe"]); // WorkIt not read (yet)
});

test("Applied lists the latest applied first, and a job of this run takes WorkIt's logo for it", () => {
  const sent = view({
    tiles: [
      job({ tone: "submitted", company: "Stripe", posting_url: "https://job-boards.greenhouse.io/stripe/jobs/1", since: 100 }),
      job({ tone: "submitted", company: "Figma", role: "Intern", posting_url: "https://job-boards.greenhouse.io/figma/jobs/2", since: 200 }),
    ],
    items: [],
  }).applied;
  const earlier = [
    { url: "https://jobs.lever.co/old/1", company: "Old", title: "Intern", applied_at: "2026-11-01T10:00:00Z" },
    { url: "https://job-boards.greenhouse.io/figma/jobs/2", company: "Figma", title: "Intern", company_domain: "figma.com", applied_at: "2026-11-26T10:00:00Z" },
    { url: "https://jobs.lever.co/new/1", company: "New", title: "Intern", applied_at: "2026-11-20T10:00:00Z" },
  ];
  const all = appliedJobs(sent, earlier);
  assert.deepEqual(all.map((j) => j.company), ["Figma", "Stripe", "New", "Old"]);
  assert.equal(all[0].source.company_domain, "figma.com");
  assert.equal(all[1].source.company_domain, undefined);
  assert.equal(all[2].since, Date.parse("2026-11-20T10:00:00Z")); // WorkIt's applied_at is its Date Applied
});

test("the Applied page's search finds a role or a company, and its sorts order by date or by company", () => {
  const row = (company: string, role: string, since?: number): Job => ({ key: company + role, company, role, status: "submitted", since, source: job({ company, role }) });
  const jobs = [row("Stripe", "SWE Intern", 300), row("acme", "Designer"), row("Figma", "Intern", 500), row("Acme", "Analyst", 100)];
  assert.deepEqual(appliedRows(jobs, "", "applied").map((j) => j.company + j.role), ["FigmaIntern", "StripeSWE Intern", "AcmeAnalyst", "acmeDesigner"]); // no date last
  assert.deepEqual(appliedRows(jobs, "", "company").map((j) => j.role), ["Analyst", "Designer", "Intern", "SWE Intern"]);
  assert.deepEqual(appliedRows(jobs, "  INTERN ", "applied").map((j) => j.company), ["Figma", "Stripe"]);
  assert.deepEqual(appliedRows(jobs, "acme", "company").map((j) => j.role), ["Analyst", "Designer"]);
  const now = Date.parse("2026-11-30T12:00:00");
  assert.equal(appliedDay(Date.parse("2026-11-15T12:00:00"), now), "Nov 15");
  assert.equal(appliedDay(Date.parse("2025-03-02T12:00:00"), now), "Mar 2, 2025");
  assert.equal(appliedDay(undefined, now), "");
});

test("the Submit card lists only what Apply says it did: checked against the profile, a resume attached", () => {
  const resume = [{ label: "Resume/CV", name: "Resume.pdf" }];
  assert.deepEqual(checks(job({ tone: "ready", asked: 22, verified: true, files: resume })), [
    "All 22 questions answered",
    "Checked against your WorkIt profile",
    "Resume attached",
  ]);
  assert.deepEqual(checks(job({ tone: "ready", asked: 22, verified: true, no_ai: true })), ["All 22 questions answered"]); // no AI checked it
  assert.deepEqual(checks(job({ tone: "ready", files: [{ label: "Unofficial transcript", name: "t.pdf" }] })), ["Every question answered"]);
  assert.deepEqual(checks(job({ tone: "ready", files: [{ label: "Upload your résumé", name: "r.pdf" }] })), ["Every question answered", "Resume attached"]);
});

test("a form filling with no count yet shows a bar that moves, never a made-up share", () => {
  const [counted] = view({ tiles: [job({ filled: 14, asked: 22 })], items: [] }).working;
  const [uncounted] = view({ tiles: [job({})], items: [] }).working;
  const [checking] = view({ tiles: [job({ tone: "verifying" })], items: [] }).working;
  assert.equal(bar(counted), 14 / 22);
  assert.equal(bar(uncounted), "unknown");
  assert.equal(bar(checking), "unknown");
});

test("a run whose board never showed brings the queue back, saying why it didn't start", () => {
  assert.equal(notStarted({ running: true, said: "" }), ""); // still starting: keep waiting
  assert.equal(notStarted({ running: false, said: "" }), "Your applications didn't start. Press Start to try again.");
  assert.equal(
    notStarted({ running: false, said: "Google Chrome isn't installed. Install it." }),
    "Google Chrome isn't installed. Get it from google.com/chrome, then press Start again.",
  );
  assert.equal(notStarted({ running: false, said: "The run stopped: KeyError: 'x'" }), "Applying stopped because something went wrong. Press Start to try again.");
  assert.equal(notStarted(new Error("Apply didn't take that.")), "Your applications didn't start. Press Start to try again."); // status() itself failed
});

test("only a run stopped for want of Google Chrome brings the Download Chrome notice", () => {
  // Fault: Chrome missing shows as a plain line with no way to get it, or another refusal gets the Chrome notice.
  assert.ok(chromeMissing(notStarted({ running: false, said: "Google Chrome isn't installed. Install it." })));
  assert.ok(!chromeMissing(notStarted({ running: false, said: "The run stopped: KeyError: 'x'" })));
  assert.ok(!chromeMissing(""));
});

test("only a run refused for want of the general job-site password brings Set Password", () => {
  // Fault: the refusal names a tab and a part with no button to them (KAN-860). The line is accounts_tab.NO_GENERAL_YET.
  const line = readFileSync(new URL("../../src/apply/accounts_tab.py", import.meta.url), "utf8").match(/^NO_GENERAL_YET = \("([^"]+)"/m)![1];
  assert.ok(passwordMissing(line));
  assert.ok(!passwordMissing("Google Chrome isn't installed. Install it.") && !passwordMissing(""));
});

test("an Essay fact's card never says its answer is used on every application", () => {
  // Fault: the card promised to reuse an answer the app keeps for one application's essay and never saves.
  assert.equal(reuse("Essay fact: What made you pick YOLOv8-OBB?"), "We use this for this application's essay only.");
  assert.match(reuse("Which shift can you work?"), /every application that asks/);
  // Nor one only this form takes: what AI would have written but for the usage limit, or a bare date.
  assert.equal(reuse("Why Acme?", ["Why Acme?"]), "We use this for this application only.");
  assert.match(reuse("Which shift can you work?", ["Why Acme?"]), /every application that asks/);
});

test("the Submit card says how many answers the AI wrote for the student to review, and nothing when it wrote none", () => {
  // Fault: an AI answer went on a form with no word of it before the student submits.
  const essay = { name: "why", label: "Why us?" };
  assert.equal(aiReview({ tone: "ready", written: [essay] }), "1 answer was written by WorkIt AI and needs your review. It has a mark beside it on the form.");
  assert.match(aiReview({ tone: "ready", written: [essay, { name: "city", label: "Why this city?" }] }) ?? "", /^2 answers were written by WorkIt AI/);
  assert.equal(aiReview({ tone: "ready" }), undefined);
  // Fault: a form filled while AI was off (at the Usage cap) said nothing of it once the cap reset (KAN-977).
  assert.deepEqual(submitNotes({ tone: "ready", no_ai: true, written: [essay] }), [AI_OFF, aiReview({ tone: "ready", written: [essay] })]);
  assert.deepEqual(submitNotes({ tone: "ready" }), []);
});

// "What we filled" on the held card. Its fault: an answer worth a glance (one WorkIt wrote, work authorization, EEO,
// school, pay, a file) buried among the name and phone, one marked that needs no glance, or one reason's answers split
// into two groups.
test("what we filled groups the answers worth a glance first, in their order, then the rest in the form's", () => {
  const answers: NonNullable<Shown["answers"]> = [
    { question: "First Name", answer: "Test", from: "profile", kind: "text", topic: "" },
    { question: "Resume", answer: "r.pdf", from: "profile", kind: "file", topic: "file" },
    { question: "Gender", answer: "Decline", from: "profile", kind: "select", topic: "eeo" },
    { question: "Why us?", answer: "Because.", from: "written", kind: "textarea", topic: "" },
    { question: "Sponsorship?", answer: "No", from: "profile", kind: "select", topic: "legal" },
    { question: "Heard from?", answer: "WorkIt", from: "saved", kind: "select", topic: "" },
    { question: "Veteran?", answer: "No", from: "profile", kind: "select", topic: "eeo" },
    // Fault: a value the form put in itself read as one of WorkIt's answers, or sat behind "Show the other" (KAN-860).
    // Fault: a No that can end the application sat behind "Show the other 7 answers" (KAN-860).
    { question: "Able to work from our office?", answer: "No", from: "guessed", kind: "select", topic: "work" },
    { question: "Other website", answer: "https://sam.example", from: "form", kind: "text", topic: "" },
  ];
  const { look, rest } = filledIn(job({ tone: "ready", answers }));
  assert.deepEqual(look.map((g) => [g.name, g.rows.map((r) => r.question)]), [
    ["Not filled by WorkIt", ["Other website"]],
    ["Written answers", ["Why us?"]],
    ["Work authorization", ["Sponsorship?"]],
    ["Location and availability", ["Able to work from our office?"]],
    ["Demographics", ["Gender", "Veteran?"]],
    ["Files", ["Resume"]],
  ]);
  assert.deepEqual(rest.map((r) => r.question), ["First Name", "Heard from?"]);
  assert.deepEqual(filledIn(job({ tone: "ready" })), { look: [], rest: [] });
});

test("the live view says what waits on the student, and that no picture can come", () => {
  // Fault: a form stopped for a question read "Click and type in the form" over a view that stayed blank for 89 s, with
  // no word of the question and no way to it (KAN-860).
  const live = (more: Partial<Job>, seen: boolean, late: boolean) => liveSays({ ...base, source: { tone: "ready" }, ...more } as Job, seen, late);
  const base = { key: "k", company: "Acme", role: "Intern", worker: 0 };
  const asked = live({ held: true, ask: "question", source: { tone: "ready", questions: ["City?"] } as Job["source"] }, false, true);
  assert.equal(asked.line, "Acme needs an answer from you.");
  assert.equal(asked.answer, "Answer 1 Question");
  assert.match(asked.blank, /can't show a picture.*Open it in Chrome/);
  assert.match(live({ status: "filling" }, false, false).blank, /^Waiting for the form's screen/);
  const filling = live({ status: "filling" }, false, true);
  assert.match(filling.blank, /can't show a picture.*still filling/);
  assert.doesNotMatch(filling.blank, /Chrome/); // no button opens one that is still filling
  assert.equal(filling.line, "Just watching. WorkIt is filling this form.");
  assert.doesNotMatch(live({ held: true, ask: "submit" }, false, false).line, /Click and type/);
  assert.match(live({ held: true, ask: "submit" }, true, true).line, /^Click and type in the form/);
  assert.equal(live({ held: true, ask: "submit" }, true, true).answer, undefined);
  assert.ok(SCREEN_LATE_MS <= 10_000);
});

test("only an answer that can end an application says where it came from", () => {
  // Fault: a No the profile never gave read as the student's own; or every answer had a source under it again.
  const row = { question: "Able to work from our office?", answer: "No", kind: "select", topic: "work" } as const;
  assert.match(sourceOf({ ...row, from: "guessed" }) ?? "", /profile doesn't say/);
  assert.equal(sourceOf({ ...row, from: "profile" }), "From your WorkIt profile");
  assert.equal(sourceOf({ ...row, topic: "legal", from: "saved" }), "Your own answer");
  assert.equal(sourceOf({ ...row, topic: "", from: "guessed" }), undefined);
  assert.equal(sourceOf({ ...row, topic: "school", from: "profile" }), undefined);
});

test("a long answer is cut at a word with Show more, and a short one is left whole", () => {
  assert.deepEqual(clip("Short."), { text: "Short.", cut: false });
  const cut = clip("word ".repeat(100).trim(), 50);
  assert.ok(cut.cut && cut.text.endsWith("word…") && cut.text.length <= 51, cut.text);
});

test("each flag is said with its question and in WorkIt's words, never Apply's", () => {
  const flags = [{ field: "Pay", why: "Pre-submit review: Claude wrote $90, more than the posting's range" }, { field: "", why: "Verify: a file is empty" }];
  assert.deepEqual(flagged(job({ tone: "needs", kind: "check", flags })), ["Pay: WorkIt wrote $90, more than the posting's range", "A file is empty"]);
});

test("a form with no flags lists its reason's checks, never Something went wrong", () => {
  // Fault: a Review card whose reason named the Pre-submit review said "Something went wrong. Try again."
  const why = "Pre-submit review: Claude wrote May 2027 for the graduation date; Verify: a file is empty";
  assert.deepEqual(toCheck(job({ tone: "needs", kind: "check", why })), ["WorkIt wrote May 2027 for the graduation date", "A file is empty"]);
  assert.deepEqual(toCheck(job({ tone: "needs", kind: "check", why: "Pre-submit check failed. Handoff: Browser 2" })), [ONE_ANSWER]);
  assert.deepEqual(toCheck(job({ tone: "needs", kind: "check" })), [ONE_ANSWER]);
});

test("a handoff's fields are named once each, from the reason's Error- lines", () => {
  const why = "Workday won't leave its 'Application Questions 1 of 2' step: Error-Are you currently employed? The field Are you currently employed? is required and must have a value. Error-Do you have IP? The field Do you have IP? is required. Error-Are you currently employed? The field Are you currently employed? is required.";
  assert.deepEqual(wantedFields(why), ["Are you currently employed?", "Do you have IP?"]);
  assert.deepEqual(wantedFields("Needs your iCIMS account"), []);
  assert.deepEqual(wantedFields(undefined), []);
});

test("each handoff says how to hand back, and never that the app solves, reads or submits", () => {
  assert.match(HANDOFF["sign-in"], /Sign in yourself.*come back here/);
  assert.match(HANDOFF.code, /We don't read your email/);
  assert.match(HANDOFF.captcha, /^Finish the check/);
  assert.match(HANDOFF.fields, /press Next there/);
  for (const line of Object.values(HANDOFF)) assert.doesNotMatch(line, /we (solve|read your|submit)/i);
});

test("a raw failure is never shown, whatever the label carries", () => {
  const raw = ["PortTimeoutError: Locator.click: Timeout 30000ms exceeded.", "TimeoutError: Oracle page didn't get there in 30 s", "Workday won't leave its step"];
  for (const why of raw) {
    const [j] = view({ tiles: [], items: [job({ id: 3, tone: "failed", status: "failed", label: `Couldn't finish: ${why}` })] }).stopped;
    assert.equal(j.reason, "We couldn't finish filling this one. Nothing was sent.", why);
    assert.equal(j.stop, "failed");
  }
});

test("a failure says what stopped it in plain words, and that nothing was sent unless a Submit was pressed", () => {
  // Fault: a form stopped by a busy AI said only "We couldn't finish filling this one." (KAN-860); or a raw error shows.
  const failed = (over: Partial<Shown>) => view({ tiles: [job({ tone: "failed", status: "failed", ...over })], items: [] }).stopped[0].reason;
  const busy = { label: "Couldn't finish: WorkIt's AI is too busy to answer right now", error: "AIModelError: WorkIt's Model route: api.example.com: 503" };
  assert.equal(failed(busy), "We couldn't finish filling this one: WorkIt's AI is too busy to answer right now. Nothing was sent. Try again in a few minutes.");
  assert.equal(failed({ label: "Couldn't finish: Not a job posting: a careers home page" }), "We couldn't finish filling this one: the link doesn't open a job posting. Nothing was sent.");
  assert.equal(failed({ label: "Couldn't finish: something on the page went wrong", error: "KeyError: 'x'" }), "We couldn't finish filling this one. Nothing was sent.");
  assert.doesNotMatch(failed({ ...busy, maybe_sent: true })!, /Nothing was sent/);
});

test("a job that didn't go through stays in the Queue with its reason, and an earlier run's doesn't", () => {
  // Fault: the one job of a run failed, and the Queue said "Nothing Queued Yet" (KAN-860).
  const v = view({ tiles: [job({ tone: "failed", status: "failed" })], items: [job({ tone: "failed", from: "tracker", posting_url: "https://old", id: 4 })], run: { mode: "rehearsal" } });
  const { stopped, queued } = inProgress(v, [{ url: "https://s", company: "Stripe" }], 0);
  assert.deepEqual(stopped.map((j) => [j.key, j.note, j.opens]), [["https://s", v.stopped[0].reason, "See Why"]]);
  assert.deepEqual(queued, []);
});

test("a form that waits for WorkIt's AI says so, as it fills or is checked, and no other does", () => {
  const at = (over: Partial<Shown>) => inProgress(view({ tiles: [job({ doing: "Filling 'My Experience'", ...over })], items: [] }), [], 0).filling[0].note;
  assert.match(at({ ai_wait: "busy" })!, /^WorkIt's AI is busy/);
  assert.match(at({ tone: "verifying", ai_wait: "unreachable" })!, /^We can't reach WorkIt's AI/);
  assert.equal(at({ ai_wait: "" }), undefined);
});

test("a closed posting, by its status or its Closed: label, has nothing to do and no retry", () => {
  for (const over of [{ status: "closed", label: "Skipped: no longer taking applications" }, { tone: "failed" as const, status: "failed", label: "Closed: the page doesn't exist, so it was skipped" }]) {
    const v = view({ tiles: [job({ tone: "ended", again: true, ...over })], items: [] });
    const [j] = v.stopped;
    assert.equal(j.reason, "This job was taken down. Nothing to do.");
    assert.deepEqual(stopActions(j, true), { finish: false, site: false });
  }
});

test("a failure offers the company's site and, while its form is held, finishing it yourself", () => {
  const held = view({ tiles: [job({ tone: "failed", status: "failed", posting_url: "https://held", again: true })], items: [] }).stopped[0];
  assert.deepEqual(stopActions(held, true), { finish: true, site: true });
  assert.deepEqual(stopActions(held, false), { finish: true, site: false }); // a window that can't open links
  const gone = view({ tiles: [], items: [job({ tone: "failed", status: "failed", posting_url: "https://gone", id: 7 })] }).stopped[0];
  assert.deepEqual(stopActions(gone, true), { finish: false, site: true });
  const applied = view({ tiles: [], items: [job({ tone: "ended", status: "already applied", id: 8 })] }).stopped[0];
  assert.deepEqual(stopActions(applied, true), { finish: false, site: false });
});

test("the done line counts this run's submitted jobs, not the student's earlier ones", () => {
  const v = view({ tiles: [job({ tone: "submitted", posting_url: "https://a" }), job({ tone: "submitted", posting_url: "https://b" })], items: [job({ tone: "submitted", from: "tracker", posting_url: "https://old", id: 9 })] });
  assert.equal(submittedLine(v), "2 applications submitted this run.");
  assert.equal(submittedLine(view({ tiles: [job({ tone: "submitted" })], items: [] })), "1 application submitted this run.");
  assert.equal(submittedLine(view({ tiles: [], items: [job({ tone: "submitted", from: "tracker", id: 9 })] })), "");
});

test("the live wait says what happens next", () => {
  assert.match(WAITING_FOR_SCREEN, /It can take a minute the first time\./);
});

const NOW = Date.parse("2026-11-25T12:00:00");
const waiting = (over: Partial<Shown>): Shown => job({ tone: "needs", kind: "needs sign-in", ...over });

test("the Needs you list puts forms ready to submit first and says how long each waited", () => {
  const v = view({
    tiles: [
      waiting({ company: "Amazon", posting_url: "https://a", worker: 0, since: NOW / 1000 - 180 }),
      job({ tone: "ready", company: "Stripe", posting_url: "https://s2", worker: 1, since: NOW / 1000 - 720 }),
    ],
    items: [],
  });
  assert.deepEqual(
    needsYou(v.todo, NOW).map((n) => [n.company, n.words, n.at]),
    [
      ["Stripe", "Ready to submit · 12 min", 1],
      ["Amazon", "Sign in needed · 3 min", 0],
    ],
  );
});

test("a to-do with no start time says what it asks and nothing more, and an ended item's time is when it ended", () => {
  const v = view({ tiles: [], items: [fact({ at: "2026-11-25T11:50:00" }), waiting({ id: "5", posting_url: "https://x", company: "Ramp" })] });
  assert.deepEqual(needsYou(v.todo, NOW).map((n) => n.words), ["Sign in needed", "Question for you · 10 min"]);
});

test("a wait reads in minutes, then hours", () => {
  assert.equal(ago(NOW - 20_000, NOW), "just now");
  assert.equal(ago(NOW - 59 * 60_000, NOW), "59 min");
  assert.equal(ago(NOW - 125 * 60_000, NOW), "2 h 5 min");
  assert.equal(ago(NOW - 120 * 60_000, NOW), "2 h");
  assert.equal(ago(undefined, NOW), "");
});

test("the run's line counts every job of this run, and none of an earlier run's", () => {
  const v = view({
    tiles: [job({ posting_url: "https://f1" }), job({ posting_url: "https://f2" }), waiting({ posting_url: "https://w", worker: 2 })],
    items: [job({ tone: "submitted", posting_url: "https://d" }), job({ tone: "submitted", posting_url: "https://old", from: "tracker" })],
    run: { mode: "rehearsal", queued: 1 },
  });
  assert.equal(runLine(v), "1 of 5 done · 1 needs you · 2 filling · 1 waiting");
  assert.equal(runLine(view({ tiles: [], items: [] })), "");
  assert.equal(runLine(view({ tiles: [job({ tone: "failed", posting_url: "https://p" })], items: [], run: { mode: "rehearsal" } })), "0 of 1 done · 1 didn't go through");
});

test("a form being worked on says how long, and the step only when Apply's line is one the student knows", () => {
  const filling = view({ tiles: [job({ doing: "Writing answers for page 2", since: NOW / 1000 - 360 })], items: [] }).working[0];
  assert.equal(working(filling, NOW), "Filling · 6 min");
  assert.equal(filling.step, "Writing answers");
  const other = view({ tiles: [job({ doing: "Claude is rehearsing", tone: "verifying", since: NOW / 1000 - 60 })], items: [] }).working[0];
  assert.equal(working(other, NOW), "Checking · 1 min");
  assert.equal(other.step, undefined);
  assert.equal(view({ tiles: [job({ doing: "Handoff to Browser 2" })], items: [] }).working[0].step, undefined);
});

test("a filling form lists the questions WorkIt writes now, and a held one none", () => {
  // Fault: the rows never reach the job, so Write It Myself shows nowhere (KAN-1055).
  const rows = [{ name: "why", label: "Why Stripe?", stage: "writing" as const, used: true }];
  assert.deepEqual(view({ tiles: [job({ writing: rows })], items: [] }).working[0].writing, rows);
  assert.equal(view({ tiles: [job({ writing: [] })], items: [] }).working[0].writing, undefined);
  assert.equal(view({ tiles: [job({ tone: "ready", again: true, writing: rows })], items: [] }).todo[0].writing, undefined);
});

test("the window says jobs wait because the open-form cap is full, and only then", () => {
  const held = (url: string) => job({ tone: "ready", again: true, posting_url: url });
  const full = view({ tiles: [held("https://a"), held("https://b")], items: [], run: { mode: "rehearsal", queued: 3, open_forms: 2 } });
  assert.equal(full.full, 2);
  const filling = view({ tiles: [held("https://a"), job({ tone: "filling", posting_url: "https://b" })], items: [], run: { mode: "rehearsal", queued: 3, open_forms: 2 } });
  assert.equal(filling.full, undefined); // a job still fills: nothing waits on the cap yet
  const none = view({ tiles: [held("https://a"), held("https://b")], items: [], run: { mode: "rehearsal", queued: 0, open_forms: 2 } });
  assert.equal(none.full, undefined);
});

test("Auto-submit's countdown reads minutes and seconds, and never goes below zero", () => {
  assert.equal(autoLeft(1000 + 582, 1000_000), "9:42");
  assert.equal(autoLeft(1000 + 5.2, 1000_000), "0:06");
  assert.equal(autoLeft(1000 - 30, 1000_000), "0:00");
});

test("a held form's flag on its cover letter opens the very file the form was given", () => {
  const files = [
    { label: "Resume", name: "Lisul_Resume.pdf" },
    { label: "Cover Letter", name: "Lisul_Cover_Letter.pdf" },
  ];
  const flags = [{ field: "Cover Letter", why: "names Rippling, another company, unlike your resume" }];
  const held = job({ tone: "needs", kind: "check", again: true, flags, files });
  const [onTile] = view({ tiles: [job({ tone: "idle" }), held], items: [] }).todo;
  const line = toCheck(onTile.source)[0];
  const file = fileIn(onTile.files, line)!;
  assert.equal(file.link, "/file/1/1"); // tile 1's second file: named by its question, though the line says "resume" too
  assert.equal(openLabel(file), "Open cover letter");
  assert.equal(openLabel(fileIn(onTile.files, "Resume: Lisul_Resume.pdf")!), "Open resume");
  assert.equal(fileIn(onTile.files, "Graduation date: 2027 is not on your profile"), undefined);
  // An ended Application Apply keeps opens by its item's id; a live item's id names no file.
  const [ended] = view({ tiles: [], items: [{ ...held, tone: "needs", id: 7 }] }).todo;
  assert.equal(fileIn(ended.files, line)!.link, "/file/item/7/1");
  assert.equal(view({ tiles: [], items: [{ ...held, id: "live-0" }] }).todo[0].files, undefined);
  // A file named only by its name: "Open" and the name.
  assert.equal(openLabel({ label: "Portfolio", name: "work.pdf", link: "/file/0/0" }), "Open work.pdf");
});

test("the Queue tab lists the forms filling, needing the student and ready to submit apart, each with its posting's link", () => {
  const now = Date.parse("2026-11-29T12:00:00Z");
  const since = now / 1000 - 360;
  const v = view({
    tiles: [job({ tone: "ready", again: true, company: "Beta", posting_url: "https://b", since }), job({ posting_url: "https://s", since }), job({ tone: "submitted", posting_url: "https://sent" })],
    items: [],
  });
  const { filling, needs, ready } = inProgress(v, [], now);
  assert.deepEqual(
    [filling, needs, ready].map((list) => list.map((j) => [j.company, j.words, j.link, j.letGo])),
    [[["Stripe", "Filling · 6 min", "https://s", "tile-1"]], [], [["Beta", "Ready to submit · 6 min", "https://b", "tile-0"]]],
  );
});

test("the queue is the run's jobs not started, then the WorkIt queue's that this run hasn't had, each once", () => {
  const v = view({
    tiles: [job({ posting_url: "https://form.example/1", link: "https://q/filling" }), job({ tone: "failed", posting_url: "https://q/failed" })],
    items: [],
    run: { mode: "rehearsal", queued: 1, waiting: [{ link: "https://q/waiting", company: "Acme", title: "Intern" }], later: [{ link: "https://q/next", company: "Acme", title: "Next" }] },
  });
  const queue = ["filling", "failed", "waiting", "next", "later"].map((n) => ({ url: `https://q/${n}`, company: "Acme", title: n }));
  assert.deepEqual(
    inProgress(v, queue, 0).queued.map((j) => [j.role, j.words, j.link, j.remove]),
    [["Intern", "Waiting to start", "https://q/waiting", "https://q/waiting"], ["Next", "Starts when this run ends", "https://q/next", "https://q/next"], ["later", "In your WorkIt queue", "https://q/later", undefined]],
  );
});

test("a job the run was given by another form of its link isn't in the queue too", () => {
  // Fault: a posting pasted as its embed's link shows in Filling Now, and again in the queue, to be started twice.
  const v = view({ tiles: [job({ posting_url: "https://boards.greenhouse.io/embed/job_app?for=acme&token=4001", link: "https://jobs.lever.co/acme/1/" })], items: [] });
  const queue = ["https://job-boards.greenhouse.io/acme/jobs/4001", "https://jobs.lever.co/acme/1", "https://jobs.lever.co/acme/2"].map((url) => ({ url, company: "Acme" }));
  assert.deepEqual(inProgress(v, queue, 0).queued.map((j) => j.link), ["https://jobs.lever.co/acme/2"]);
  // A Start just pressed: its jobs show at once, one of the WorkIt queue's once, with no Remove (no run takes it yet).
  const starts = view({ tiles: [], items: [], run: { starting: [{ link: "https://q/1", company: "Acme", title: "Intern" }] } });
  assert.equal(starts.running, false);
  assert.deepEqual(
    inProgress(starts, [{ url: "https://q/1", company: "Acme" }, { url: "https://q/2", company: "Beta" }], 0).queued.map((j) => [j.company, j.words, j.remove]),
    [["Acme", "Starting…", undefined], ["Beta", "In your WorkIt queue", undefined]],
  );
});

test("a job sent in again after it failed is still in the queue", () => {
  const v = view({ tiles: [], items: [job({ tone: "failed", posting_url: "https://q/1" })], run: { waiting: [{ link: "https://q/1", company: "Acme" }] } });
  assert.equal(inProgress(v, [], 0).queued.length, 1);
});

test("only a web address is a posting's link", () => {
  for (const url of ["javascript:alert(1)", "file:///etc/passwd", "not a link", ""]) {
    const v = view({ tiles: [job({ posting_url: url, link: url })], items: [] });
    assert.equal(inProgress(v, [], 0).filling[0].link, undefined, url);
    assert.equal(inProgress(view({ tiles: [], items: [] }), [{ url, company: "Acme" }], 0).queued[0].link, undefined, url);
  }
});

// Fault: the to-do being read gives way to another job's as the list moves, so its button acts on the wrong application.
test("the to-do on top stays the same job while the list moves around it", () => {
  const todos = (...ns: number[]) => view({ tiles: ns.map((n) => ({ tone: "ready" as const, company: `C${n}`, role: "Intern", posting_url: `https://j/${n}` })), items: [] }).todo;
  const top = { key: "https://j/2", at: 1 };
  assert.equal(placeOf(todos(1, 2), top), 1);
  assert.equal(placeOf(todos(3, 1, 2), top), 2);
  assert.equal(placeOf(todos(2), top), 0);
  // It left: the one in its place, or the first when it was last. None: nothing to show.
  assert.equal(placeOf(todos(1, 3), top), 1);
  assert.equal(placeOf(todos(1), top), 0);
  assert.equal(placeOf([], top), 0);
});

test("a held form's button names the act, and the number of questions", () => {
  // Fault: every held form read Fix or Answer, so a captcha and a field looked alike before opening (2026-12-03).
  const ask = (kind: string, over: Partial<Shown> = {}) => view({ tiles: [], items: [job({ tone: "needs", kind, ...over })] }).todo[0];
  assert.equal(opensFor(ask("missing fact", { questions: ["a", "b"] })), "Answer 2 Questions");
  assert.equal(opensFor(ask("missing fact")), "Answer 1 Question");
  assert.equal(opensFor(ask("captcha")), "Solve the Captcha");
  assert.equal(opensFor(ask("needs sign-in")), "Sign In");
  assert.equal(opensFor(ask("held")), "Fix");
});
