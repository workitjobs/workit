import assert from "node:assert/strict";
import { test } from "node:test";

import {
  CODE,
  HOME,
  PAGE,
  PAGE_SCRIPT,
  REFERRER_POLICY,
  inAppNext,
  loadNoPageStarted,
  pagePolicy,
  postedByThePage,
} from "./hand-over.ts";

test("a hand-over goes to the page the app names on this site", () => {
  assert.equal(inAppNext("/home"), "/home");
  assert.equal(inAppNext("/jobs?q=data&page=2"), "/jobs?q=data&page=2");
  assert.equal(inAppNext("/applications/42#notes"), "/applications/42#notes");
  assert.equal(inAppNext(undefined), HOME);
  assert.equal(inAppNext(""), HOME);
});

test("a next that would leave the site goes home", () => {
  for (const next of [
    "https://evil.example/home",
    "//evil.example/home",
    "/\\evil.example/home",
    "/\t/evil.example",
    "/%0a/evil.example",
    "javascript:alert(1)",
    "/.//evil.example",
    "/..//evil.example",
    "/%2e//evil.example",
    "/%2E%2E//evil.example",
    "home",
    "/" + "a".repeat(2048),
  ]) {
    const to = inAppNext(next);
    assert.ok(to === HOME || new URL(to, "https://workitjobs.ai").host === "workitjobs.ai", next);
    assert.ok(!to.startsWith("//"), next);
  }
  assert.equal(inAppNext("//evil.example/home"), HOME);
  assert.equal(inAppNext("/\\evil.example/home"), HOME);
  assert.equal(inAppNext("/.//evil.example"), HOME); // dot segments that fold to "//host"
});

test("a hand-over never lands on a page that signs in or out", () => {
  for (const next of [
    "/login",
    "/login?next=/home",
    "/LOGIN",
    "/signup",
    "/auth/callback",
    "/app-sign-in?challenge=x",
    "/app-session",
    "/jobs/../login",
    "/jobs/%2e%2e/login",
  ]) {
    assert.equal(inAppNext(next), HOME, next);
  }
  // A page whose name only starts like one is not one.
  assert.equal(inAppNext("/login-help"), "/login-help");
});

test("the page runs only for a load no page started", () => {
  const headers = (entries: Record<string, string>) => new Headers(entries);
  // The app's own load of its web view, and a browser that sends no fetch metadata.
  assert.equal(
    loadNoPageStarted(headers({ "sec-fetch-site": "none", "sec-fetch-dest": "document" })),
    true,
  );
  assert.equal(loadNoPageStarted(headers({})), true);
  // A link or script on another site, on WorkIt itself, or a frame.
  assert.equal(loadNoPageStarted(headers({ "sec-fetch-site": "cross-site" })), false);
  assert.equal(loadNoPageStarted(headers({ "sec-fetch-site": "same-origin" })), false);
  assert.equal(loadNoPageStarted(headers({ "sec-fetch-site": "same-site" })), false);
  assert.equal(
    loadNoPageStarted(headers({ "sec-fetch-site": "none", "sec-fetch-dest": "iframe" })),
    false,
  );
});

test("only the page itself posts a code", () => {
  const origin = "https://workitjobs.ai";
  const headers = (entries: Record<string, string>) => new Headers(entries);
  assert.equal(postedByThePage(headers({ origin, "sec-fetch-site": "same-origin" }), origin), true);
  assert.equal(postedByThePage(headers({ origin }), origin), true);
  assert.equal(postedByThePage(headers({ origin: "https://evil.example" }), origin), false);
  assert.equal(postedByThePage(headers({ origin: "null" }), origin), false);
  assert.equal(postedByThePage(headers({}), origin), false);
  assert.equal(postedByThePage(headers({ origin, "sec-fetch-site": "cross-site" }), origin), false);
  // The page's form post loads the next page; a script's fetch() on this site's own page does not.
  const form = { origin, "sec-fetch-site": "same-origin" };
  assert.equal(
    postedByThePage(
      headers({ ...form, "sec-fetch-mode": "navigate", "sec-fetch-dest": "document" }),
      origin,
    ),
    true,
  );
  assert.equal(
    postedByThePage(
      headers({ ...form, "sec-fetch-mode": "cors", "sec-fetch-dest": "empty" }),
      origin,
    ),
    false,
  );
  assert.equal(postedByThePage(headers({ ...form, "sec-fetch-mode": "no-cors" }), origin), false);
  assert.equal(
    postedByThePage(
      headers({ ...form, "sec-fetch-mode": "navigate", "sec-fetch-dest": "iframe" }),
      origin,
    ),
    false,
  );
});

test("a code is the API's shape and nothing else", () => {
  assert.equal(CODE.test("A".repeat(43)), true);
  assert.equal(CODE.test("A".repeat(42)), false);
  assert.equal(CODE.test("A".repeat(42) + "/"), false);
});

test("the page writes no given value into itself and runs only its own script", async () => {
  // The fragment's values go only into the form's fields, never into the page's markup.
  assert.doesNotMatch(
    PAGE_SCRIPT,
    /innerHTML|outerHTML|document\.write|insertAdjacentHTML|location\s*=|href\s*=/,
  );
  // It takes the code off the address before anything else.
  assert.ok(PAGE_SCRIPT.indexOf("replaceState") < PAGE_SCRIPT.indexOf("submit"));
  assert.ok(PAGE.includes(`<script>${PAGE_SCRIPT}</script>`));
  const policy = await pagePolicy();
  assert.match(policy, /default-src 'none'/);
  assert.match(policy, /script-src 'sha256-[A-Za-z0-9+/]+=*'/);
  assert.match(policy, /frame-ancestors 'none'/);
  assert.match(policy, /form-action 'self'/);
});

test("the page's own post keeps its Origin", () => {
  // Under no-referrer a browser sends "Origin: null" on a form's POST, and postedByThePage refuses it.
  assert.notEqual(REFERRER_POLICY, "no-referrer");
  assert.doesNotMatch(PAGE, /name="referrer"/);
});
