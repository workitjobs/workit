import assert from "node:assert/strict";
import { test } from "node:test";

import { closedSummary } from "../../src/lib/closed-postings.ts";

const at = (...companies: string[]) =>
  companies.map((company) => ({ role: "Data Analyst Intern", company }));

test("one job is named by its title and company", () => {
  assert.equal(closedSummary(at("Contoso")), "Data Analyst Intern at Contoso");
});

test("a company with two jobs is named once", () => {
  assert.equal(closedSummary(at("Contoso", "Contoso", "Fabrikam")), "Contoso and Fabrikam");
});

test("the rest are counted from the fifth company", () => {
  assert.equal(closedSummary(at("A", "B", "C", "D")), "A, B, C, and D");
  assert.equal(closedSummary(at("A", "B", "C", "D", "E")), "A, B, C, and 2 more companies");
});
