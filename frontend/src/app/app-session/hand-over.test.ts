import assert from "node:assert/strict";
import { test } from "node:test";

import { CODE, HOME, inAppNext, postedByTheApp } from "./hand-over.ts";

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

test("only the app's own load posts a code", () => {
  const headers = (entries: Record<string, string>) => new Headers(entries);
  // The app's post, as WebKit sends it (apply-agent's tests/test_site_view_webkit.py).
  const app = {
    origin: "null",
    "sec-fetch-site": "none",
    "sec-fetch-mode": "navigate",
    "sec-fetch-dest": "document",
  };
  assert.equal(postedByTheApp(headers(app)), true);
  // A form on another site, on WorkIt itself (a page in the web view), or on a sibling site.
  for (const site of ["cross-site", "same-origin", "same-site"]) {
    assert.equal(postedByTheApp(headers({ ...app, "sec-fetch-site": site })), false, site);
  }
  // A script's fetch(), or a form in a frame: no page load of the window.
  assert.equal(
    postedByTheApp(headers({ ...app, "sec-fetch-mode": "cors", "sec-fetch-dest": "empty" })),
    false,
  );
  assert.equal(postedByTheApp(headers({ ...app, "sec-fetch-dest": "iframe" })), false);
  assert.equal(postedByTheApp(headers({ "sec-fetch-site": "none" })), false);
  // A browser with no fetch metadata: let through with no Origin or a null one, never another site's.
  assert.equal(postedByTheApp(headers({})), true);
  assert.equal(postedByTheApp(headers({ origin: "null" })), true);
  assert.equal(postedByTheApp(headers({ origin: "https://evil.example" })), false);
  assert.equal(postedByTheApp(headers({ origin: "https://workitjobs.ai" })), false);
});

test("a code is the API's shape and nothing else", () => {
  assert.equal(CODE.test("A".repeat(43)), true);
  assert.equal(CODE.test("A".repeat(42)), false);
  assert.equal(CODE.test("A".repeat(42) + "/"), false);
});
