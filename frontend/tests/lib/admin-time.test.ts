import assert from "node:assert/strict";
import { test } from "node:test";

import { easternClock, easternDay, limitReset } from "../../src/lib/admin-time.ts";

test("a moment's day and time are New York's", () => {
  // 10:30 PM on Dec 10 in New York is Dec 11 in UTC
  assert.equal(easternDay("2026-12-11T03:30:00Z"), "2026-12-10");
  assert.equal(easternClock("2026-12-11T03:30:00Z"), "22:30");
  // Midnight starts the day, on a 24-hour clock
  assert.equal(easternDay("2026-12-11T05:00:00Z"), "2026-12-11");
  assert.equal(easternClock("2026-12-11T05:00:00Z"), "00:00");
  // Summer time is an hour closer to UTC
  assert.equal(easternDay("2026-07-11T04:00:00Z"), "2026-07-11");
  assert.equal(easternClock(Date.parse("2026-07-11T16:05:00Z")), "12:05");
});

test("the students' limits reset at UTC midnight, said as New York's clock", () => {
  assert.equal(limitReset("2026-12-11T15:00:00Z"), "7 PM ET");
  assert.equal(limitReset("2026-07-11T15:00:00Z"), "8 PM ET");
  // Just after a reset, the next one is a day away
  assert.equal(limitReset("2026-12-11T00:00:00Z"), "7 PM ET");
});
