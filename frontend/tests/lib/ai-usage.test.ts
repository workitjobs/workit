import assert from "node:assert/strict";
import { test } from "node:test";

import {
  type AiUsage,
  callsByDay,
  compact,
  featureKeys,
  featureName,
  featureRows,
  type Limit,
  limitBy,
  limitOf,
  limitsReadAt,
  limitWords,
  listed,
  modelName,
  type ModelUse,
  paidCost,
  providerName,
  providerSite,
  statusOf,
  totals,
} from "../../src/lib/ai-usage.ts";

const limit = (over: Partial<Limit> = {}): Limit => ({
  unit: "requests",
  per: "day",
  limit: 1000,
  left: 900,
  full_at: "2026-12-10T08:00:00Z",
  read_at: "2026-12-09T15:00:00Z",
  source: "provider",
  ...over,
});

const model = (over: Partial<ModelUse> = {}): ModelUse => ({
  provider: "api.groq.com",
  model: "openai/gpt-oss-120b",
  features: ["tailor"],
  calls: 40,
  refused: 0,
  failed: 0,
  input_tokens: 30_000,
  output_tokens: 9000,
  cost: 0.01,
  calls_today: 4,
  refused_today: 0,
  refused_at: null,
  limits: [limit()],
  ...over,
});

const usage = (over: Partial<AiUsage> = {}): AiUsage => ({
  read_at: "2026-12-09T15:00:00Z",
  upload: { today: 9, pool: 100, cap: 1 },
  mac_cap: 80_000,
  days: [
    { day: "2026-12-08", feature: "tailor", calls: 30 },
    { day: "2026-12-09", feature: "tailor", calls: 10 },
    { day: "2026-12-09", feature: "parsing", calls: 9 },
    { day: "2026-12-09", feature: null, calls: 2 },
  ],
  features: [
    {
      feature: "tailor",
      calls: 40,
      input_tokens: 30_000,
      output_tokens: 9000,
      cost: 0.01,
      models: ["openai/gpt-oss-120b"],
    },
    {
      feature: "parsing",
      calls: 9,
      input_tokens: 20_000,
      output_tokens: 4000,
      cost: null,
      models: ["gemini-3.5-flash-lite"],
    },
    { feature: null, calls: 2, input_tokens: 100, output_tokens: 10, cost: 0.002, models: [] },
  ],
  models: [model()],
  accounts: [],
  ...over,
});

test("a feature's name, a call that named none, and one the page does not know", () => {
  assert.equal(featureName("parsing"), "Resume Upload");
  assert.equal(featureName("tailor"), "Tailor");
  assert.equal(featureName("keywords"), "Job Posting Keywords");
  assert.equal(featureName(null), "Other");
  assert.equal(featureName("summaries"), "summaries");
});

test("a provider is named by its host, and an unknown one shows its host", () => {
  assert.equal(providerName("api.groq.com"), "Groq");
  assert.equal(providerName("generativelanguage.googleapis.com"), "Google Gemini");
  assert.equal(providerName("api.example.com"), "api.example.com");
});

test("names read as a sentence", () => {
  assert.equal(listed([]), "");
  assert.equal(listed(["A"]), "A");
  assert.equal(listed(["A", "B"]), "A and B");
  assert.equal(listed(["A", "B", "C"]), "A, B and C");
});

test("large counts are short", () => {
  assert.equal(compact(950), "950");
  assert.equal(compact(80_000), "80K");
  assert.equal(compact(1_234_567), "1.2M");
});

test("the period's sums, and a cost only from the features that have one", () => {
  assert.deepEqual(totals(usage()), { calls: 51, tokens: 63_110, cost: 0.012 });
  const unpriced = usage().features.map((f) => ({ ...f, cost: null }));
  assert.equal(totals(usage({ features: unpriced })).cost, null);
});

test("the four features always show, then others by calls, a call that named none last", () => {
  const scout = { ...usage().features[0], feature: "scout", calls: 3 };
  const intake = { ...usage().features[0], feature: "intake", calls: 7 };
  const keys = featureKeys(usage({ features: [...usage().features, scout, intake] }));
  assert.deepEqual(keys, ["parsing", "tailor", "keywords", "mac", "intake", "scout", "other"]);
  assert.deepEqual(featureKeys(usage({ features: [] })), ["parsing", "tailor", "keywords", "mac"]);
});

test("a feature with no calls is a row of zeros", () => {
  const rows = featureRows(usage());
  assert.deepEqual(
    rows.map((r) => [r.key, r.calls]),
    [
      ["parsing", 9],
      ["tailor", 40],
      ["keywords", 0],
      ["mac", 0],
      ["other", 2],
    ],
  );
  assert.equal(rows[2].cost, null);
});

test("each day's calls line up with the chart's series", () => {
  const keys = ["parsing", "tailor", "other"];
  assert.deepEqual(callsByDay(usage().days, keys), {
    "2026-12-08": [0, 30, 0],
    "2026-12-09": [9, 10, 2],
  });
});

test("a feature's limit for one student comes from the answer", () => {
  assert.equal(limitOf("parsing", usage()), "1 reading a day");
  assert.equal(
    limitOf("parsing", usage({ upload: { today: 0, pool: 100, cap: 3 } })),
    "3 readings a day",
  );
  assert.equal(limitOf("mac", usage()), "80K tokens a day");
  assert.equal(limitOf("tailor", usage()), null);
});

test("a paid cost too small to show in cents says so", () => {
  assert.equal(paidCost(0.76), "$0.76");
  assert.equal(paidCost(0.004), "<$0.01");
  assert.equal(paidCost(0), "$0.00");
  assert.equal(paidCost(null), "–");
});

test("a model and its provider are named as people say them, or by id", () => {
  assert.equal(modelName("openai/gpt-oss-120b"), "GPT-OSS 120B");
  assert.equal(modelName("qwen3:4b"), "qwen3:4b");
  assert.equal(providerSite("api.groq.com"), "groq.com");
  assert.equal(providerSite("localhost"), null);
});

test("a model's limit is found by its unit and its window", () => {
  const m = model({
    limits: [
      limit({ unit: "requests", per: "day", left: 900 }),
      limit({ unit: "tokens", per: "minute", limit: 8000, left: 7000 }),
    ],
  });
  assert.equal(limitBy(m, "requests", "day")?.left, 900);
  assert.equal(limitBy(m, "tokens", "minute")?.left, 7000);
  assert.equal(limitBy(m, "tokens", "day"), undefined);
});

test("the limits are as of the newest time a provider sent them", () => {
  const read = (at: string | null) => model({ limits: [limit({ read_at: at })] });
  assert.equal(
    limitsReadAt(usage({ models: [read("2026-12-09T10:00:00Z"), read("2026-12-09T12:00:00Z")] })),
    "2026-12-09T12:00:00Z",
  );
  assert.equal(limitsReadAt(usage({ models: [read(null)] })), null);
});

test("a limit in words", () => {
  assert.equal(limitWords(limit({ left: 986 })), "986 of 1,000 requests a day");
  assert.equal(
    limitWords(limit({ unit: "tokens", per: "minute", limit: 8000, left: 7000 })),
    "7,000 of 8,000 tokens a minute",
  );
  assert.equal(limitWords(limit({ per: null, limit: 60, left: 59 })), "59 of 60 requests");
});

test("no call and no reading in the period is no status", () => {
  const quiet = usage({
    days: [],
    features: [],
    models: [],
    upload: { today: 0, pool: 100, cap: 1 },
  });
  assert.equal(statusOf(quiet).level, "none");
});

test("a used-up upload pool is red", () => {
  const status = statusOf(usage({ upload: { today: 100, pool: 100, cap: 1 } }));
  assert.equal(status.level, "red");
  assert.match(status.reason, /rule-based parser/);
  // The limits reset at UTC midnight, said as the team's clock (read in December)
  assert.match(status.reason, /until 7 PM ET\./);
});

test("a pool at 80%, a low daily limit or a refusal today is amber", () => {
  assert.equal(statusOf(usage({ upload: { today: 80, pool: 100, cap: 1 } })).level, "amber");

  const low = statusOf(usage({ models: [model({ limits: [limit({ left: 150 })] })] }));
  assert.equal(low.level, "amber");
  assert.equal(low.reason, "openai/gpt-oss-120b has 150 of 1,000 requests a day left.");

  const refused = statusOf(usage({ models: [model({ refused_today: 3 })] }));
  assert.equal(refused.reason, "Groq refused 3 calls to openai/gpt-oss-120b today.");

  const two = statusOf(
    usage({
      models: [
        model({ refused_today: 1 }),
        model({ model: "gemini-3.5-flash-lite", refused_today: 2 }),
      ],
    }),
  );
  assert.equal(
    two.reason,
    "Providers refused calls to openai/gpt-oss-120b and gemini-3.5-flash-lite today.",
  );
});

test("a minute's limit running low is not a status: it is full again within the minute", () => {
  const minute = limit({ unit: "tokens", per: "minute", limit: 8000, left: 100 });
  assert.equal(statusOf(usage({ models: [model({ limits: [minute] })] })).level, "green");
});

test("room everywhere is green", () => {
  assert.deepEqual(statusOf(usage()), {
    level: "green",
    title: "Healthy",
    reason: "Every limit has room today.",
  });
});
