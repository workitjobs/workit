// node --test .github/scripts/actions-usage.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";
import { usage } from "./actions-usage.mjs";

const item = (repositoryName, grossAmount, product = "actions") => ({ repositoryName, grossAmount, product });

test("only private repos' Actions count, and it warns from 50%", () => {
  const items = [item("engine", 2), item("engine", 0.24), item("site", 300), item("engine", 50, "packages")];
  assert.equal(usage(items, ["engine"]), "GitHub Actions this month: $2.24 of the free $12 used (19%).");
  assert.match(usage([item("engine", 6)], ["engine"]), /^WARNING: .*\$6\.00 of the free \$12 used \(50%\)/);
  assert.equal(usage([], []), "GitHub Actions this month: $0.00 of the free $12 used (0%).");
});
