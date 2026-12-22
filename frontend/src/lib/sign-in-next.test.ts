import assert from "node:assert/strict";
import { test } from "node:test";

import { appSignInPath, signInNext, withNext } from "./sign-in-next.ts";

test("a sign-in goes back only to the pages that send one there", () => {
  assert.equal(signInNext("/app-sign-in?challenge=abc"), "/app-sign-in?challenge=abc");
  assert.equal(signInNext("/connect/claude?request=1"), "/connect/claude?request=1");
  assert.equal(
    signInNext("/onboarding/applicant?step=extension"),
    "/onboarding/applicant?step=extension",
  );
  assert.equal(signInNext("/home"), null);
  assert.equal(signInNext(undefined), null);
});

test("a next that would leave the site is refused", () => {
  assert.equal(signInNext("//evil.example/app-sign-in?x"), null);
  assert.equal(signInNext("/app-sign-in?x=//evil.example"), null);
  assert.equal(signInNext("https://evil.example/app-sign-in?x"), null);
});

test("the other auth card keeps an allowed next, and drops any other", () => {
  assert.equal(
    withNext("/signup", "/app-sign-in?challenge=abc"),
    "/signup?next=%2Fapp-sign-in%3Fchallenge%3Dabc",
  );
  assert.equal(
    withNext("/login", "/app-sign-in?challenge=abc"),
    "/login?next=%2Fapp-sign-in%3Fchallenge%3Dabc",
  );
  assert.equal(withNext("/signup", "/home"), "/signup");
  assert.equal(withNext("/signup", "//evil.example/app-sign-in?x"), "/signup");
  assert.equal(withNext("/login", undefined), "/login");
});

test("the app's request for a code to paste survives the sign-in", () => {
  assert.equal(appSignInPath("abc", false), "/app-sign-in?challenge=abc");
  const back = appSignInPath("abc", true);
  assert.equal(back, "/app-sign-in?challenge=abc&code=1");
  assert.equal(signInNext(back), back);
});
