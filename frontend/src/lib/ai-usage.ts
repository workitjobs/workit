/**
 * AI use for admins (KAN-439), the /admin/ai-usage page's pure half: the
 * shape GET /admin/ai-usage answers (backend app/routers/ai_usage.py), what
 * each feature is called, the page's status rule and its sums. The read is
 * in ./fill-report-queries.ts.
 */

import { ASK_SCOUT_LIVE, FILL_WITH_SCOUT_LIVE } from "../components/scout/live.ts";

/** One AI feature (backend services/usage.py's Feature) against its two daily limits. */
export type FeatureToday = {
  feature: string;
  /** Uses a student may make a day. */
  cap: number;
  /** Uses every student together may make a day: the feature's share of the daily pool. */
  pool: number;
  /** Every student's uses today (UTC). */
  today: number;
};

export type AccountUse = {
  /** The account id: the one thing on the page that names a student. */
  account: string;
  /** On DESKTOP_APP_DEVELOPERS: no Usage cap on the Model route. */
  developer: boolean;
  input_tokens: number;
  output_tokens: number;
  calls: number;
  feature_uses: number;
};

export type AiUsage = {
  read_at: string;
  /** Uses every student together may make a day, all features (AI_DAILY_POOL). */
  daily_pool: number;
  /** The days the feature counts are kept: a longer period's feature cards show these days only. */
  features_kept: number;
  features: FeatureToday[];
  /** Each day and feature with a use. */
  feature_days: { day: string; feature: string; uses: number }[];
  /** WorkIt Auto Apply's Model route. */
  model_route: {
    /** Tokens a student may use a day (the Usage cap). */
    cap: number;
    /** Students, developers aside, whose tokens today reached the cap. */
    at_cap_today: number;
    days: { day: string; student_tokens: number; developer_tokens: number; calls: number }[];
  };
  /** The period's heaviest accounts, most tokens first. */
  accounts: AccountUse[];
};

/**
 * What each feature is called on the page: the user's picks (2026-12-09),
 * each naming what a student does or what the AI makes. `parsing` is
 * Resume Upload, but counts only the uploads the AI read: one after the
 * day's AI use is read by the rule-based parser and is not in it. `tailor`
 * is Job Posting Keywords: it counts a posting's keywords read by the AI
 * (one read serves every student); Tailor's own runs are not counted
 * (KAN-319). "Keyword match" stays the glossary's name for the 12-of-18
 * count that plain code makes from them.
 */
const FEATURES: Record<string, string> = {
  scout: "Scout",
  intake: "Intake",
  tailor: "Job Posting Keywords",
  parsing: "Resume Upload",
  assistant: "Editor Assistant",
};

/**
 * Whether a student can reach each feature on the website today. The page
 * shows only these: the API counts all five, but a feature with no way in
 * can only ever show 0 (2026-12-09, the user's call). Read from the
 * switches that hide a feature, so a feature comes back on the page when
 * its switch turns on:
 *
 * - Scout and the Editor Assistant: `ASK_SCOUT_LIVE` (the assistant lives in
 *   Scout's panel and is off with it).
 * - Intake: `FILL_WITH_SCOUT_LIVE`.
 * - Job Posting Keywords: no switch. Only `GET .../built-resumes/{rid}/keyword-match`
 *   counts it, and no screen on main calls that route; the Tailor screen's
 *   match counts nothing (KAN-319). KAN-939's Report calls it, on its own
 *   branch: set `tailor` to true when that merges. When KAN-319's counting
 *   returns, `tailor` counts Tailor runs too: name it Tailor below then.
 * - Resume Upload: every upload reads with the AI first (ADR 0007).
 */
export const REACHABLE: Record<string, boolean> = {
  scout: ASK_SCOUT_LIVE,
  intake: FILL_WITH_SCOUT_LIVE,
  tailor: false,
  parsing: true,
  assistant: ASK_SCOUT_LIVE,
};

/**
 * The answer cut to the features a student can reach: their pools today and
 * their days. A feature the page does not know yet stays, since a new one is
 * more likely live than not. The accounts' feature uses stay whole, since
 * the API sums them per account; a hidden feature's use there came from a
 * call no screen makes.
 */
export function reachableOnly(usage: AiUsage, reachable = REACHABLE): AiUsage {
  const shown = (feature: string) => reachable[feature] ?? true;
  return {
    ...usage,
    features: usage.features.filter((f) => shown(f.feature)),
    feature_days: usage.feature_days.filter((d) => shown(d.feature)),
  };
}

/** A feature's name; one the page does not know yet shows as its key. */
export function featureName(feature: string): string {
  return FEATURES[feature] ?? feature;
}

/** Names in a sentence: "A", "A and B", "A, B and C". */
export function listed(names: string[]): string {
  return names.length < 2
    ? (names[0] ?? "")
    : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

const compactFormat = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 1,
});

/** A large count, short: "1.2M", "80K", "950". */
export const compact = (n: number) => compactFormat.format(n);

/** The share of a feature's pool used today, 0 to 1 and past it; 0 for a feature with no pool. */
export function poolShare(f: FeatureToday): number {
  return f.pool > 0 ? f.today / f.pool : 0;
}

/** The share of a pool used from which it needs a look. */
export const NEAR = 0.8;

/** The feature whose pool is most used today; null when no pool has a use. */
export function busiestPool(features: FeatureToday[]): FeatureToday | null {
  let top: FeatureToday | null = null;
  for (const f of features) if (poolShare(f) > (top ? poolShare(top) : 0)) top = f;
  return top;
}

/** The period's sums: feature uses, and the Model route's tokens by who used them and its calls. */
export function periodTotals(usage: AiUsage): {
  uses: number;
  studentTokens: number;
  developerTokens: number;
  calls: number;
} {
  const days = usage.model_route.days;
  return {
    uses: usage.feature_days.reduce((sum, d) => sum + d.uses, 0),
    studentTokens: days.reduce((sum, d) => sum + d.student_tokens, 0),
    developerTokens: days.reduce((sum, d) => sum + d.developer_tokens, 0),
    calls: days.reduce((sum, d) => sum + d.calls, 0),
  };
}

/** Each feature's uses in the period and its busiest day; a feature with no use is left out. */
export function perFeature(
  days: AiUsage["feature_days"],
): Map<string, { uses: number; busiest: { day: string; uses: number } }> {
  const by = new Map<string, { uses: number; busiest: { day: string; uses: number } }>();
  for (const d of days) {
    const seen = by.get(d.feature);
    if (!seen) by.set(d.feature, { uses: d.uses, busiest: { day: d.day, uses: d.uses } });
    else {
      seen.uses += d.uses;
      if (d.uses > seen.busiest.uses) seen.busiest = { day: d.day, uses: d.uses };
    }
  }
  return by;
}

/** Each day's feature uses, as the day's total and as the features that day, most first. */
export function usesByDay(days: AiUsage["feature_days"]): {
  totals: Map<string, number[]>;
  features: Map<string, { feature: string; uses: number }[]>;
} {
  const totals = new Map<string, number[]>();
  const features = new Map<string, { feature: string; uses: number }[]>();
  for (const d of days) {
    totals.set(d.day, [(totals.get(d.day)?.[0] ?? 0) + d.uses]);
    features.set(d.day, [...(features.get(d.day) ?? []), { feature: d.feature, uses: d.uses }]);
  }
  for (const list of features.values()) list.sort((a, b) => b.uses - a.uses);
  return { totals, features };
}

/** Each day's Model route tokens: the students', then the developers'. */
export function tokensByDay(days: AiUsage["model_route"]["days"]): Map<string, number[]> {
  return new Map(days.map((d) => [d.day, [d.student_tokens, d.developer_tokens]]));
}

export type Status = {
  /** `none`: no AI use in the period, so there is nothing to judge. */
  level: "green" | "amber" | "red" | "none";
  title: string;
  reason: string;
};

const percent = (share: number) => `${Math.round(share * 100)}%`;

/**
 * The page's one answer: is there AI left for students today?
 *
 * - RED when a feature's pool is used up today: no student can use that
 *   feature until midnight UTC, whatever their own cap says.
 * - AMBER when a pool is at `NEAR` or more, or a student (developers aside)
 *   reached the Mac App AI cap (the Model route's): that student's WorkIt
 *   Auto Apply answers no more until midnight UTC.
 * - GREEN otherwise.
 */
export function statusOf(usage: AiUsage): Status {
  const { uses, studentTokens, developerTokens } = periodTotals(usage);
  if (uses + studentTokens + developerTokens === 0) {
    return { level: "none", title: "No AI Use", reason: "No one used AI in this period." };
  }
  const withPool = usage.features.filter((f) => f.pool > 0);
  const full = withPool.filter((f) => f.today >= f.pool);
  if (full.length > 0) {
    return {
      level: "red",
      title: "Pool Used Up",
      reason: `No student can use ${listed(full.map((f) => featureName(f.feature)))} until midnight UTC.`,
    };
  }
  const reasons: string[] = [];
  const near = withPool.filter((f) => poolShare(f) >= NEAR);
  if (near.length === 1) {
    const [f] = near;
    reasons.push(`${featureName(f.feature)} has used ${percent(poolShare(f))} of its pool today.`);
  } else if (near.length > 1) {
    const names = listed(near.map((f) => featureName(f.feature)));
    reasons.push(`${names} have used ${percent(NEAR)} or more of their pools today.`);
  }
  const atCap = usage.model_route.at_cap_today;
  if (atCap > 0) {
    reasons.push(
      `${atCap} ${atCap === 1 ? "student" : "students"} reached the Mac App AI cap today.`,
    );
  }
  if (reasons.length > 0) {
    return { level: "amber", title: "Needs Attention", reason: reasons.join(" ") };
  }
  return { level: "green", title: "Healthy", reason: "Every pool has room today." };
}
