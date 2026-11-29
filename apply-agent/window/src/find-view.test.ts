import assert from "node:assert/strict";
import { test } from "node:test";

import type { Match } from "./bridge.ts";
import { ago, facts, fromSaved, inRun, leaves, listKey, nextList, nextPage, NO_FILTERS, PAGE, pay, payUnits, picksOn, placesFrom, placesOf, seasonLabel, stageMark, ticksFrom, tier, topPicks, withPay, type List } from "./find-view.ts";
import { view } from "./view.ts";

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
  assert.deepEqual(topPicks(jobs, [job("z")], () => false).map((j) => j.id), ["d", "e", "f", "g", "h"]);
});

test("a saved or applied job leaves the list, and one the queue has says so", () => {
  assert.deepEqual(["saved", "applied", "interviewing", "offer", "rejected", "queued", "needs_you", "skipped", undefined].map(leaves), [true, true, true, true, true, false, false, false, false]);
  assert.deepEqual(["queued", "needs_you", "skipped", "applied", undefined].map(stageMark), ["In your queue", "Needs you", "Skipped", "", ""]);
});

// Fault: the same filters read again because a tick left an empty list behind, or were picked in another order.
test("the same order and filters are the same list", () => {
  const one = listKey("match", { auto_apply: ["true"], location: ["US-NY", "US-CA"], work_style: [] });
  assert.equal(one, listKey("match", { location: ["US-CA", "US-NY"], auto_apply: ["true"] }));
  assert.notEqual(one, listKey("newest", { location: ["US-CA", "US-NY"], auto_apply: ["true"] }));
});

test("a job this run has is told by the link the run was given, and one applied to is apart", () => {
  const v = view({
    tiles: [
      { tone: "filling", company: "A", posting_url: "https://form/1", link: "https://j/1" },
      { tone: "submitted", company: "B", posting_url: "https://j/2" },
    ],
    items: [],
    run: { mode: "rehearsal", waiting: [{ link: "https://j/3", company: "C" }] },
  });
  const { going, applied } = inRun(v);
  assert.deepEqual(["https://j/1", "https://j/2", "https://j/3"].map((l) => going.has(l)), [true, false, true]);
  assert.deepEqual([...applied], ["https://j/2"]);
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
