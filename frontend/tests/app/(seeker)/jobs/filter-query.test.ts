import assert from "node:assert/strict";
import { test } from "node:test";

import {
  facetsOn,
  payUnits,
  filtersFromValues,
  filtersQuery,
  NO_FILTERS,
  filterValues,
  holdsSavedPicks,
  readFilters,
  roleOptions,
  sameSavedFilters,
  roleValues,
  splitRoleValues,
  tidyCustomRoles,
  withSavedPicks,
} from "../../../../src/app/(seeker)/jobs/filter-query.ts";

test("no picks count none", () => {
  assert.equal(facetsOn(NO_FILTERS), 0);
});

test("a facet counts once, whatever it holds", () => {
  assert.equal(facetsOn({ ...NO_FILTERS, places: ["US-CA", "US-NY"], roles: ["designer"] }), 2);
});

test("salary is one facet, either end of it", () => {
  assert.equal(facetsOn({ ...NO_FILTERS, minPay: 30 }), 1);
  assert.equal(facetsOn({ ...NO_FILTERS, minPay: 30, maxPay: 50 }), 1);
});

test("the panel's own facets count too", () => {
  assert.equal(
    facetsOn({
      ...NO_FILTERS,
      postedWithin: 7,
      startTerms: ["summer-2027"],
      visa: "sponsors",
      autoApply: true,
    }),
    4,
  );
});

test("a custom role is one Role filter with the picked roles", () => {
  assert.equal(facetsOn({ ...NO_FILTERS, roles: ["designer"], customRoles: ["UX Researcher"] }), 1);
  assert.equal(facetsOn({ ...NO_FILTERS, customRoles: ["UX Researcher"] }), 1);
});

test("custom roles are kept as the API takes them", () => {
  assert.deepEqual(
    tidyCustomRoles([
      " UX Researcher ",
      "ux researcher",
      "x",
      "--",
      "a".repeat(61),
      "Game Designer",
    ]),
    ["UX Researcher", "Game Designer"],
  );
  assert.equal(
    tidyCustomRoles(["Role A", "Role B", "Role C", "Role D", "Role E", "Role F"]).length,
    5,
  );
});

test("custom roles round-trip through the address and a saved filter", () => {
  const filters = { ...NO_FILTERS, roles: ["software_engineer"], customRoles: ["UX Researcher"] };
  const query = filtersQuery(filters);
  assert.equal(query, "?role=software_engineer&custom_role=UX+Researcher");
  const params: Record<string, string[]> = {};
  for (const [k, v] of new URLSearchParams(query)) (params[k] ??= []).push(v);
  assert.deepEqual(readFilters(params).customRoles, ["UX Researcher"]);
  assert.deepEqual(filterValues(filters).custom_role, ["UX Researcher"]);
  assert.deepEqual(filtersFromValues(filterValues(filters)).customRoles, ["UX Researcher"]);
  // None typed: the key is left out, so an older API still takes the body.
  assert.equal("custom_role" in filterValues(NO_FILTERS), false);
});

test("a Role picker holds custom roles beside the slugs and gives them back", () => {
  const values = roleValues({ roles: ["software_engineer"], customRoles: ["UX Researcher"] });
  assert.deepEqual(values, ["software_engineer", "custom:UX Researcher"]);
  assert.deepEqual(
    roleOptions(
      [{ value: "software_engineer", label: "Software Engineer" }],
      ["UX Researcher"],
    ).map((o) => o.label),
    ["UX Researcher", "Software Engineer"],
  );
  assert.deepEqual(splitRoleValues(values), {
    roles: ["software_engineer"],
    customRoles: ["UX Researcher"],
  });
});

test("each job type offers the pay units it is paid in, and a mix offers all of them", () => {
  assert.deepEqual(payUnits([]), ["hour", "year"]);
  assert.deepEqual(payUnits(["internship"]), ["hour"]);
  assert.deepEqual(payUnits(["part_time"]), ["hour"]);
  assert.deepEqual(payUnits(["internship", "part_time"]), ["hour"]);
  assert.deepEqual(payUnits(["full_time"]), ["year"]);
  assert.deepEqual(payUnits(["contract"]), ["hour", "year"]);
  assert.deepEqual(payUnits(["internship", "full_time"]), ["hour", "year"]);
  assert.deepEqual(payUnits(["full_time", "part_time"]), ["hour", "year"]);
});

test("a saved filter matches the filters it holds, whatever their order", () => {
  const filters = {
    ...NO_FILTERS,
    places: ["US-CA", "US-NY"],
    roles: ["data_scientist", "software_engineer"],
    customRoles: ["UX Researcher"],
    jobTypes: ["internship" as const],
    minPay: 45,
    payPer: "hour" as const,
  };
  const saved = filterValues(filters);
  assert.equal(sameSavedFilters(filters, saved), true);
  const shuffled = {
    ...filters,
    places: ["US-NY", "US-CA"],
    roles: ["software_engineer", "data_scientist"],
    customRoles: ["ux researcher"],
  };
  assert.equal(sameSavedFilters(shuffled, saved), true);
  // Date Posted and Auto Apply Supported are never saved, so they don't
  // stop a saved filter from matching.
  assert.equal(sameSavedFilters({ ...filters, postedWithin: 7, autoApply: true }, saved), true);
  // A state narrows its country, as the row reads them.
  assert.equal(sameSavedFilters({ ...filters, places: [...filters.places, "US"] }, saved), true);
  assert.equal(sameSavedFilters({ ...filters, roles: ["software_engineer"] }, saved), false);
  assert.equal(sameSavedFilters({ ...filters, minPay: 60 }, saved), false);
  assert.equal(sameSavedFilters(NO_FILTERS, filterValues(NO_FILTERS)), true);
});

test("date posted and auto apply alone hold nothing a saved filter keeps", () => {
  assert.equal(holdsSavedPicks({ ...NO_FILTERS, postedWithin: 7, autoApply: true }), false);
  assert.equal(holdsSavedPicks({ ...NO_FILTERS, roles: ["designer"] }), true);
});

test("picking a saved filter keeps the date and auto apply in force", () => {
  const saved = filterValues({ ...NO_FILTERS, roles: ["designer"] });
  const now = { ...NO_FILTERS, places: ["US-CA"], postedWithin: 7, autoApply: true };
  const picked = withSavedPicks(now, saved);
  assert.deepEqual(picked.roles, ["designer"]);
  assert.deepEqual(picked.places, []);
  assert.equal(picked.postedWithin, 7);
  assert.equal(picked.autoApply, true);
});
