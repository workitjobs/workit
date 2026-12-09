import assert from "node:assert/strict";
import { test } from "node:test";

import {
  type AiUsage,
  busiestPool,
  compact,
  type FeatureToday,
  featureName,
  listed,
  perFeature,
  periodTotals,
  poolShare,
  reachableOnly,
  statusOf,
  tokensByDay,
  usesByDay,
} from "./ai-usage.ts";

const feature = (over: Partial<FeatureToday> = {}): FeatureToday => ({
  feature: "tailor",
  cap: 2,
  pool: 400,
  today: 0,
  ...over,
});

const usage = (over: Partial<AiUsage> = {}): AiUsage => ({
  read_at: "2026-12-09T15:00:00Z",
  daily_pool: 1000,
  features_kept: 30,
  features: [
    feature({ feature: "scout", cap: 3, pool: 200, today: 12 }),
    feature({ feature: "intake", cap: 15, pool: 300, today: 40 }),
    feature({ feature: "tailor", cap: 2, pool: 400, today: 84 }),
    feature({ feature: "parsing", cap: 1, pool: 100, today: 9 }),
    feature({ feature: "assistant", cap: 10, pool: 100, today: 0 }),
  ],
  feature_days: [
    { day: "2026-12-08", feature: "tailor", uses: 70 },
    { day: "2026-12-09", feature: "intake", uses: 40 },
    { day: "2026-12-09", feature: "tailor", uses: 84 },
  ],
  model_route: {
    cap: 80_000,
    at_cap_today: 0,
    days: [{ day: "2026-12-09", student_tokens: 120_000, developer_tokens: 900_000, calls: 61 }],
  },
  accounts: [],
  ...over,
});

test("a feature's name is the glossary's, and an unknown one shows as its key", () => {
  assert.equal(featureName("tailor"), "Job Posting Keywords");
  assert.equal(featureName("parsing"), "Resume Upload");
  assert.equal(featureName("summaries"), "summaries");
});

test("names read as a sentence", () => {
  assert.equal(listed([]), "");
  assert.equal(listed(["Scout"]), "Scout");
  assert.equal(listed(["Scout", "Intake"]), "Scout and Intake");
  assert.equal(listed(["Scout", "Intake", "Keyword Match"]), "Scout, Intake and Keyword Match");
});

test("large counts are short", () => {
  assert.equal(compact(950), "950");
  assert.equal(compact(80_000), "80K");
  assert.equal(compact(1_234_567), "1.2M");
});

test("a pool's share is its uses over its size, and a feature with no pool has none", () => {
  assert.equal(poolShare(feature({ today: 84 })), 0.21);
  assert.equal(poolShare(feature({ pool: 0, today: 5 })), 0);
});

test("the busiest pool is the most used share, not the most uses", () => {
  // Intake's 40 of 300 is 13%; Resume Upload's 9 of 100 is 9%; Job Posting Keywords' 84 of 400 is 21%
  assert.equal(busiestPool(usage().features)?.feature, "tailor");
  assert.equal(
    busiestPool([feature({ today: 100 }), feature({ feature: "parsing", pool: 100, today: 60 })])
      ?.feature,
    "parsing",
  );
  assert.equal(busiestPool([feature(), feature({ feature: "scout" })]), null);
});

test("the period's sums", () => {
  assert.deepEqual(periodTotals(usage()), {
    uses: 194,
    studentTokens: 120_000,
    developerTokens: 900_000,
    calls: 61,
  });
});

test("each feature's uses and busiest day", () => {
  const by = perFeature(usage().feature_days);
  assert.deepEqual(by.get("tailor"), { uses: 154, busiest: { day: "2026-12-09", uses: 84 } });
  assert.deepEqual(by.get("intake"), { uses: 40, busiest: { day: "2026-12-09", uses: 40 } });
  assert.equal(by.has("scout"), false);
});

test("each day's uses, as a total and by feature, most first", () => {
  const { totals, features } = usesByDay(usage().feature_days);
  assert.deepEqual(totals.get("2026-12-09"), [124]);
  assert.deepEqual(totals.get("2026-12-08"), [70]);
  assert.deepEqual(features.get("2026-12-09"), [
    { feature: "tailor", uses: 84 },
    { feature: "intake", uses: 40 },
  ]);
});

test("each day's tokens keep the students' apart from the developers'", () => {
  assert.deepEqual(tokensByDay(usage().model_route.days).get("2026-12-09"), [120_000, 900_000]);
});

test("a period with no use has nothing to judge", () => {
  const empty = usage({
    feature_days: [],
    model_route: { cap: 80_000, at_cap_today: 0, days: [] },
  });
  assert.equal(statusOf(empty).level, "none");
});

test("a developer's tokens alone are still use", () => {
  const developersOnly = usage({
    feature_days: [],
    model_route: {
      cap: 80_000,
      at_cap_today: 0,
      days: [{ day: "2026-12-09", student_tokens: 0, developer_tokens: 5_000, calls: 2 }],
    },
  });
  assert.equal(statusOf(developersOnly).level, "green");
});

test("every pool with room is green", () => {
  assert.deepEqual(statusOf(usage()), {
    level: "green",
    title: "Healthy",
    reason: "Every pool has room today.",
  });
});

test("a used-up pool is red and names the feature", () => {
  const status = statusOf(
    usage({
      features: [
        feature({ today: 400 }),
        feature({ feature: "parsing", pool: 100, today: 101 }),
        feature({ feature: "scout", pool: 200, today: 190 }),
      ],
    }),
  );
  assert.equal(status.level, "red");
  assert.equal(
    status.reason,
    "No student can use Job Posting Keywords and Resume Upload until midnight UTC.",
  );
});

test("a feature with no pool is never used up", () => {
  assert.equal(statusOf(usage({ features: [feature({ pool: 0, today: 0 })] })).level, "green");
});

test("a pool at 80% or more is amber", () => {
  const one = statusOf(usage({ features: [feature({ today: 336 })] }));
  assert.equal(one.level, "amber");
  assert.equal(one.reason, "Job Posting Keywords has used 84% of its pool today.");
  const two = statusOf(
    usage({
      features: [feature({ today: 320 }), feature({ feature: "intake", pool: 300, today: 299 })],
    }),
  );
  assert.equal(
    two.reason,
    "Job Posting Keywords and Intake have used 80% or more of their pools today.",
  );
  assert.equal(statusOf(usage({ features: [feature({ today: 319 })] })).level, "green");
});

test("a student at the Mac App AI cap is amber, said with the pools'", () => {
  const route = { ...usage().model_route, at_cap_today: 2 };
  const status = statusOf(usage({ model_route: route, features: [feature({ today: 336 })] }));
  assert.equal(status.level, "amber");
  assert.equal(
    status.reason,
    "Job Posting Keywords has used 84% of its pool today. 2 students reached the Mac App AI cap today.",
  );
  const one = statusOf(usage({ model_route: { ...route, at_cap_today: 1 } }));
  assert.equal(one.reason, "1 student reached the Mac App AI cap today.");
});

const HIDDEN = { scout: false, intake: false, tailor: false, parsing: true, assistant: false };

test("the page keeps only the features a student can reach, today and by day", () => {
  const cut = reachableOnly(
    usage({
      feature_days: [
        { day: "2026-12-09", feature: "intake", uses: 40 },
        { day: "2026-12-09", feature: "parsing", uses: 9 },
      ],
    }),
    HIDDEN,
  );
  assert.deepEqual(
    cut.features.map((f) => f.feature),
    ["parsing"],
  );
  assert.deepEqual(cut.feature_days, [{ day: "2026-12-09", feature: "parsing", uses: 9 }]);
});

test("a feature the page does not know yet stays", () => {
  const cut = reachableOnly(usage({ features: [feature({ feature: "summaries" })] }), HIDDEN);
  assert.deepEqual(
    cut.features.map((f) => f.feature),
    ["summaries"],
  );
});

test("a hidden feature's used-up pool never turns the page red", () => {
  const full = usage({ features: [feature({ feature: "intake", pool: 300, today: 300 })] });
  assert.equal(statusOf(full).level, "red");
  assert.equal(statusOf(reachableOnly(full, HIDDEN)).level, "green");
});
