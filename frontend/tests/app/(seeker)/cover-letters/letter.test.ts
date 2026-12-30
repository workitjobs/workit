import assert from "node:assert/strict";
import { test } from "node:test";

import {
  findLetter,
  letterHref,
  letterJob,
  letterName,
} from "../../../../src/app/(seeker)/cover-letters/letter.ts";

const stripe = { company: "Stripe", title: "Software Engineer" };

test("a letter is named by its company, then its role", () => {
  assert.equal(letterName(stripe), "Stripe Cover Letter");
  assert.equal(letterName({ ...stripe, company: null }), "Software Engineer Cover Letter");
  assert.equal(letterName({ ...stripe, company: null, title: null }), "Cover Letter");
});

test("the job line says so when the posting has no company or title", () => {
  assert.equal(letterJob(stripe), "Software Engineer at Stripe");
  assert.equal(letterJob({ ...stripe, company: null }), "Software Engineer");
  assert.equal(letterJob({ ...stripe, title: null }), "Untitled Job at Stripe");
});

const saved = { job_id: "a", name: "job[answers][0]/cover & letter?" };
const second = { job_id: "a", name: "sent-3" };
const other = { job_id: "b", name: "sent-3" };

test("a letter's address finds it again, whatever its question's key holds", () => {
  for (const letter of [saved, second, other]) {
    const url = new URL(letterHref(letter), "https://workitjobs.ai");
    const jobId = decodeURIComponent(url.pathname.split("/")[2]);
    const name = url.searchParams.get("letter") ?? undefined;
    assert.equal(findLetter([saved, second, other], jobId, name), letter);
  }
});

test("a question that is gone falls back to the job's newest letter, never another job's", () => {
  assert.equal(findLetter([saved, second, other], "a", "gone"), saved);
  assert.equal(findLetter([saved, second, other], "a"), saved);
  assert.equal(findLetter([other], "a", "sent-3"), undefined);
});
