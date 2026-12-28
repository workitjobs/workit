import assert from "node:assert/strict";
import { test } from "node:test";

import { needsAccountSetup } from "../../src/lib/account-setup.ts";

test("a session with no account type still needs its account", () => {
  assert.equal(needsAccountSetup({ accountType: null }), true);
});

test("an applicant or a company has an account", () => {
  assert.equal(needsAccountSetup({ accountType: "applicant" }), false);
  assert.equal(needsAccountSetup({ accountType: "company" }), false);
});

test("signed out is not a setup to finish: sign-in handles it", () => {
  assert.equal(needsAccountSetup(null), false);
});
