import assert from "node:assert/strict";
import { test } from "node:test";

import type { Shown } from "./apply.ts";
import type { Match } from "./bridge.ts";
import { ago, facts, FRESH_FOR, freshList, fromSaved, inRun, keptLists, leaves, listKey, LISTS, nextList, nextPage, NO_FILTERS, PAGE, pay, payTyped, payUnits, picksOn, placesFrom, placesOf, seasonLabel, stageMark, ticksFrom, tier, topPicks, withPay, type List } from "./find-view.ts";
import { jobKey, view } from "./view.ts";

const job = (id: string, over: Partial<Match> = {}): Match => ({ id, url: `https://j/${id}`, page: `https://w/jobs/${id}`, company: "Acme", title: "Intern", auto_apply: true, ...over });
const list = (ids: string[], over: Partial<List> = {}): List => ({ jobs: ids.map((id) => job(id)), next: ids.length, more: true, emptyBank: false, at: 0, ...over });

// Fault: a page read shows a job twice, or the next page starts in the wrong place. WorkIt's list here is a real one
// that jobs leave between pages, so every job still on it must be shown, once and in order.
test("every page together is WorkIt's list, whichever jobs left it in between", () => {
  let live = Array.from({ length: 173 }, (_, n) => `j${n}`);
  const ask = (offset: number, size: number) => ({ jobs: live.slice(offset, offset + size).map((id) => job(id)), more: offset + size < live.length });
  const first = ask(0, PAGE);
  let got = list([], { jobs: first.jobs, next: first.jobs.length, more: first.more });
  // Between the first two pages 3 jobs the page knows of leave (applied to, saved) and 4 it doesn't (closed).
  const known = new Set(["j1", "j20", "j49"]);
  const closed = new Set(["j3", "j4", "j30", "j44"]);
  live = live.filter((id) => !known.has(id) && !closed.has(id));
  for (let pages = 0; got.more; pages++) {
    assert.ok(pages < 5, "Load More never ends");
    const gone = got.jobs.filter((j) => known.has(j.id)).length;
    const { offset, size } = nextPage(got, gone);
    const before = got.jobs.length;
    got = nextList(got, ask(offset, size), offset, gone);
    assert.ok(got.jobs.length > before, "a press that added nothing");
  }
  assert.deepEqual(got.jobs.map((j) => j.id).filter((id) => live.includes(id)), live);
});

// Fault: five offices of one role are five applications, or a job WorkIt has already is picked again.
test("Add my top 5 takes each role once, of the jobs Auto Apply fills and nothing has yet", () => {
  const jobs = [job("a"), job("b", { company: "ACME" }), job("c", { title: "Analyst", auto_apply: false }), job("d", { title: "Designer" }), job("e", { title: "Editor" }), ...["f", "g", "h", "i"].map((id) => job(id, { title: id }))];
  assert.deepEqual(topPicks(jobs, [], (j) => j.id === "d").map((j) => j.id), ["a", "e", "f", "g", "h"]);
  // One of them picked already, at this office or another, is one of the five; pressed again, it adds no more.
  assert.deepEqual(topPicks(jobs, [job("z")], () => false).map((j) => j.id), ["d", "e", "f", "g"]);
  assert.deepEqual(topPicks(jobs, topPicks(jobs, [], () => false), () => false), []);
});

test("a saved or applied job leaves the list, and one the queue has says so", () => {
  assert.deepEqual(["saved", "applied", "interviewing", "offer", "rejected", "queued", "needs_you", "skipped", undefined].map(leaves), [true, true, true, true, true, false, false, false, false]);
  assert.deepEqual(["queued", "needs_you", "skipped", "applied", undefined].map(stageMark), ["In your queue", "Needs you", "Skipped", "", ""]);
});

// Fault: the same filters read again because a tick left an empty list behind, or were picked in another order.
test("the same order and filters are the same list", () => {
  const one = listKey("match", { auto_apply: ["true"], location: ["US-NY", "US-CA"], work_style: [] });
  assert.equal(one, listKey("match", { location: ["US-CA", "US-NY"], auto_apply: ["true"] }));
  // Fault: Clear, with no search typed, threw here and the window went blank.
  assert.equal(listKey("match", { auto_apply: ["true"], q: undefined }), listKey("match", NO_FILTERS));
  assert.notEqual(one, listKey("newest", { location: ["US-CA", "US-NY"], auto_apply: ["true"] }));
});

// Fault: the lists kept grow with each filter tried, the one just read is the first to go, a list put back keeps its old
// place and goes early, a list taken out stays, or one an hour old is shown with closed jobs in it. Or a list keeps every
// page loaded, or its Load More goes on from where the pages it dropped ended, or offers none.
test("the last LISTS lists read are kept, each its first page, the oldest going first, and each for an hour", () => {
  let lists = new Map<string, List>();
  for (let n = 0; n <= LISTS; n++) lists = keptLists(lists, `k${n}`, list([`j${n}`]));
  assert.deepEqual([...lists.keys()], Array.from({ length: LISTS }, (_, n) => `k${n + 1}`));
  lists = keptLists(lists, "k1", list(["j1", "j9"]));
  assert.deepEqual([...lists.keys()].at(-1), "k1");
  assert.deepEqual(lists.get("k1")!.jobs.map((j) => j.id), ["j1", "j9"]);
  assert.ok(!keptLists(lists, "k2", null).has("k2"));
  const ids = Array.from({ length: 3 * PAGE }, (_, n) => `j${n}`);
  const first = keptLists(lists, "k3", list(ids, { next: 3 * PAGE + 2, more: false, at: 7 })).get("k3")!;
  assert.deepEqual(first, list(ids.slice(0, PAGE), { at: 7 }));
  assert.equal(freshList(list([], { at: 1000 }), 1000 + FRESH_FOR - 1)?.at, 1000);
  assert.equal(freshList(list([], { at: 1000 }), 1000 + FRESH_FOR), null);
  assert.equal(freshList(undefined), null);
});

// Fault: a card says nothing, or the wrong thing, of where Apply is with its job; or one that is over stays listed.
test("a card follows its job through the run, by the link the run was given or its form's, and leaves once it is over", () => {
  const tile = (n: number, over: Partial<Shown>): Shown => ({ tone: "filling", company: `C${n}`, role: "Intern", posting_url: `https://form/${n}`, link: `https://j/${n}`, ...over });
  const run = inRun(
    view({
      tiles: [
        tile(1, {}),
        tile(2, { doing: "Writing answers: 2 of 3" }),
        tile(3, { tone: "verifying" }),
        tile(4, { tone: "needs", kind: "missing fact" }),
        tile(5, { tone: "needs", kind: "check" }),
        tile(6, { tone: "ready" }),
        tile(7, { tone: "ready", submitting: true }),
        tile(8, { tone: "submitted" }),
        tile(9, { tone: "failed", status: "failed" }),
        tile(10, { tone: "failed", status: "closed" }),
        tile(11, { tone: "failed", status: "already applied" }),
        tile(12, { tone: "ready", let_go: true }),
      ],
      items: [],
      run: { mode: "rehearsal", waiting: [{ link: "https://j/13" }], later: [{ link: "https://j/14" }] },
    }),
  );
  const said = (n: number) => {
    const s = run.stages.get(`j/${n}`);
    return s && [s.words, s.step, s.tone, s.key !== undefined];
  };
  assert.deepEqual([1, 2, 3].map(said), [
    ["Filling it out", 2, "working", false],
    ["Writing answers", 2, "working", false],
    ["Checking the answers", 3, "working", false],
  ]);
  assert.deepEqual([4, 5, 6, 7].map(said), [
    ["Question for you", 2, "needs", true],
    ["Filled, an answer to check", 4, "needs", true],
    ["Filled, ready to submit", 4, "ready", true],
    ["Submitting", 4, "working", false],
  ]);
  assert.deepEqual([13, 14].map(said), [["Waiting to start", 1, "waiting", false], ["Starts when this run ends", 1, "waiting", false]]);
  // The run takes no posting twice: one that failed is not offered again, and says why.
  assert.deepEqual(said(9), ["Didn't go through", 2, "stopped", true]);
  assert.ok(run.stages.get("j/9")!.why);
  assert.deepEqual([8, 10, 11, 12].map(said), [undefined, undefined, undefined, undefined]);
  assert.deepEqual(run.stages.get("form/6"), run.stages.get("j/6"));
  // Sent, taken down and already applied to are over; one that failed stays, and one let go is new.
  assert.deepEqual([6, 8, 9, 10, 11, 12].map((n) => run.over.has(`j/${n}`)), [false, true, false, true, true, false]);
  // With no run going, or from an earlier one, a job that failed can be added to the next.
  const failed = (over: Partial<Shown>) => ({ tone: "failed" as const, company: "C", role: "Intern", posting_url: "https://j/1", status: "failed", ...over });
  assert.equal(inRun(view({ tiles: [], items: [failed({})] })).stages.size, 0);
  assert.equal(inRun(view({ tiles: [], items: [failed({ from: "tracker" })], run: { mode: "rehearsal" } })).stages.size, 0);
});

// Fault: a job pasted in another form of its link looks new on its card, where adding it does nothing. As workit.job_key.
test("a job is the same in any form of its link", () => {
  const one = "greenhouse:4001";
  for (const link of ["https://boards.greenhouse.io/acme/jobs/4001", "https://job-boards.greenhouse.io/acme/jobs/4001?gh_src=x#app", "https://boards.greenhouse.io/embed/job_app?for=acme&token=4001", "https://acme.com/careers?gh_jid=4001"])
    assert.equal(jobKey(link), one, link);
  assert.equal(jobKey("https://www.Lever.co/Acme/1/?x=1#y"), jobKey("http://lever.co/acme/1"));
  assert.notEqual(jobKey("https://jobs.lever.co/acme/1"), jobKey("https://jobs.lever.co/acme/2"));
  assert.equal(jobKey("not a link"), "not a link");
  const run = inRun(view({ tiles: [], items: [], run: { mode: "rehearsal", waiting: [{ link: "https://job-boards.greenhouse.io/acme/jobs/4001" }] } }));
  assert.ok(run.stages.has(jobKey("https://boards.greenhouse.io/acme/jobs/4001")));
});

test("Find jobs opens under the student's saved preferences, on the jobs Auto Apply fills", () => {
  assert.deepEqual(fromSaved({}), NO_FILTERS);
  assert.deepEqual(fromSaved({ location: ["US-NY"], role: [], job_type: ["internship"], min_pay: 40, max_pay: null, pay_per: "hour", visa: null }), {
    auto_apply: ["true"],
    location: ["US-NY"],
    job_type: ["internship"],
    min_pay: ["40"],
    pay_per: ["hour"],
  });
  // A saved "student" level meant the internships: it joins the job types, or stands for them alone.
  assert.deepEqual(fromSaved({ experience: ["student"], job_type: ["full_time"] }).job_type, ["internship", "full_time"]);
  assert.deepEqual(fromSaved({ experience: ["student", "new_grad"] }), { auto_apply: ["true"], experience: ["new_grad"] });
});

test("a pay range goes with its unit, the right way round, and none sends none", () => {
  assert.deepEqual(withPay({ q: ["x"] }, 50, 40, "hour"), { q: ["x"], min_pay: ["40"], max_pay: ["50"], pay_per: ["hour"] });
  assert.deepEqual(withPay({ min_pay: ["40"], pay_per: ["hour"] }, null, null, "hour"), {});
  assert.deepEqual([payUnits([]), payUnits(["internship"]), payUnits(["full_time"]), payUnits(["internship", "full_time"])], [["hour", "year"], ["hour"], ["year"], ["hour", "year"]]);
});

// Fault: "80,000" was no number, so the filter was left off with no word said.
test("a pay figure is read as a person types it", () => {
  assert.deepEqual(["80,000", "$45", " 1 000 ", "45.5", "", "0", "-5", "lots", "99999999"].map(payTyped), [80000, 45, 1000, 45.5, null, null, null, null, null]);
});

test("All Filters counts each filter with a pick, pay and role once, and the search never", () => {
  assert.equal(picksOn({ ...NO_FILTERS, q: ["intern"], location: [] }), 0);
  assert.equal(picksOn({ ...NO_FILTERS, location: ["US-NY", "US-CA"], role: ["x"], custom_role: ["y"], min_pay: ["1"], max_pay: ["2"] }), 3);
  assert.equal(picksOn({}), 1); // every job, not only those Auto Apply fills
});

test("a country's states narrow it, and the country alone is all of it", () => {
  assert.deepEqual(ticksFrom(["US-CA"]), ["US", "US-CA"]);
  assert.deepEqual(placesFrom(["US", "US-CA", "CA"]), ["US-CA", "CA"]);
  assert.deepEqual(placesFrom(["US"]), ["US"]);
});

test("the match ring says what the website's does", () => {
  assert.deepEqual(
    [90, 80, 79, 65, 64, 40, 39].map((m) => tier(m).label),
    ["Excellent Match", "Excellent Match", "Good Match", "Good Match", "Fair Match", "Fair Match", "Weak Match"],
  );
});

test("pay reads as the website's card has it", () => {
  const of = (min: number | null, max: number | null, period = "hour", salary: number | null = null) => pay({ salary, salary_min: min, salary_max: max, salary_currency: "USD", salary_period: period });
  assert.equal(of(40, 50), "$40 - $50/hr");
  assert.equal(of(27.5, 27.5), "$27.5/hr");
  assert.equal(of(150000, 180000, "year"), "$150K - $180K/yr");
  assert.equal(of(null, null, "month", 6000), "$6K/mo");
  assert.equal(of(null, null), "");
  // Fault: one posting's odd currency threw, and the whole page went blank.
  assert.equal(pay({ salary: 5, salary_currency: "US$", salary_period: "hour" }), "");
});

test("a place is tidied as the website's is", () => {
  assert.deepEqual(placesOf("Philadelphia, Pennsylvania, United States; USA Wilmington, MA - HQ; Remote, US; Philadelphia, PA"), ["Philadelphia, PA", "Wilmington, MA", "Remote, US"]);
  assert.deepEqual(placesOf(null), []);
});

test("an internship shows when it starts, any other job its years, and what isn't stated stays empty", () => {
  assert.equal(facts(job("a", { job_type: "internship", start_term: "Summer 2027", min_years_experience: 2 })).start, "Start in Summer 2027");
  assert.equal(facts(job("a", { job_type: "full_time", min_years_experience: 0 })).start, "0+ yrs exp");
  assert.deepEqual(facts(job("a")), { places: [], type: "", pay: "", style: "", level: "", start: "" });
  assert.deepEqual([seasonLabel("summer-2027"), seasonLabel("2027")], ["Summer 2027", "2027 (Season Not Stated)"]);
});

test("a posting's age is in its largest whole unit", () => {
  const now = Date.parse("2026-11-16T12:00:00Z");
  assert.deepEqual(
    ["2026-11-16T11:59:30Z", "2026-11-16T11:01:00Z", "2026-11-15T15:00:00Z", "2026-11-15T12:00:00Z", "2026-11-02T12:00:00Z", "2026-09-01T12:00:00Z", "2025-11-16T12:00:00Z"].map((at) => ago(at, now)),
    ["30 seconds ago", "59 minutes ago", "21 hours ago", "1 day ago", "14 days ago", "3 months ago", "1 year ago"],
  );
});
