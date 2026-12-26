import assert from "node:assert/strict";
import { test } from "node:test";

import { formatSalary, placesOf } from "../../../../src/app/(seeker)/jobs/format.ts";

test("a US place loses its country prefix and an HQ tag", () => {
  assert.deepEqual(placesOf("USA Wilmington, MA - HQ"), ["Wilmington, MA"]);
  assert.deepEqual(placesOf("US - Pittsburgh, PA"), ["Pittsburgh, PA"]);
  assert.deepEqual(placesOf("United States: Austin, TX (HQ)"), ["Austin, TX"]);
});

test("a remote place and a place abroad keep their words", () => {
  assert.deepEqual(placesOf("US Remote"), ["US Remote"]);
  assert.deepEqual(placesOf("Remote, US"), ["Remote, US"]);
  assert.deepEqual(placesOf("Canada - Richmond Hill, ON"), ["Canada - Richmond Hill, ON"]);
  assert.deepEqual(placesOf("USA"), ["USA"]);
});

test("a salary range is short: a bare dash and three figures", () => {
  const usd = { salaryCurrency: "USD", salaryPeriod: "year" } as const;
  assert.equal(formatSalary({ ...usd, salaryMin: 105400, salaryMax: 155000 }), "$105K–$155K/yr");
  assert.equal(formatSalary({ ...usd, salaryMin: 55250, salaryMax: 60000 }), "$55.3K–$60K/yr");
  assert.equal(formatSalary({ ...usd, salaryMin: 90000, salaryMax: 90000 }), "$90K/yr");
});

test("an hourly rate keeps its cents, and a monthly one its figures", () => {
  assert.equal(
    formatSalary({ salary: 27.5, salaryCurrency: "USD", salaryPeriod: "hour" }),
    "$27.5/hr",
  );
  assert.equal(
    formatSalary({ salaryMin: 33, salaryMax: 51, salaryCurrency: "USD", salaryPeriod: "hour" }),
    "$33–$51/hr",
  );
  assert.equal(
    formatSalary({
      salaryMin: 1250,
      salaryMax: 2345,
      salaryCurrency: "USD",
      salaryPeriod: "month",
    }),
    "$1.25K–$2.35K/mo",
  );
});
