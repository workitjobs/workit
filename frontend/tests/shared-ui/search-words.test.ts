import assert from "node:assert/strict";
import { test } from "node:test";

import { matches, searchWords } from "../../src/shared-ui/search-words.ts";

// Fault: the Tracker's and Auto Apply's search matched the whole string, so a
// role at a company ("stripe intern") found nothing once the Company filter
// went.
test("every word must be in the text, in any order and any case", () => {
  const text = "Software Engineer Intern Stripe";
  assert.equal(matches(text, searchWords("stripe intern")), true);
  assert.equal(matches(text, searchWords("  Intern   STRIPE ")), true);
  assert.equal(matches(text, searchWords("stripe designer")), false);
  assert.equal(matches(text, searchWords("")), true);
});
