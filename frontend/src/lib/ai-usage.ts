/**
 * AI use for admins (KAN-439), the /admin/ai-usage page's pure half: the
 * shape GET /admin/ai-usage answers (backend app/routers/ai_usage.py), what
 * each feature and provider is called, the page's status rule and its sums.
 * The read is in ./fill-report-queries.ts; each feature's icon and colour
 * are in app/admin/ai-usage/features.ts.
 *
 * Every number but Resume Upload's pool comes from the AI call log
 * (`ai_calls`): each try at a model, by hour, feature, model and account. A
 * call a model refused and the next model then answered is two calls.
 */

import { limitReset } from "./admin-time.ts";

/** Resume Upload's AI readings today (the limits' UTC day, `admin-time.ts`), against the pool every student shares and one student's cap. */
export type Upload = { today: number; pool: number; cap: number };

/** One feature's calls on one Eastern day. A null feature is a call that named none. */
export type CallDay = { day: string; feature: string | null; calls: number };

export type FeatureUse = {
  feature: string | null;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  /** The tokens at each model's paid price (MODEL_PRICES), in dollars; null when no model it used has one. */
  cost: number | null;
  /** The models it called, most calls first. */
  models: string[];
};

/** One of a model's limits now. */
export type Limit = {
  unit: "requests" | "tokens";
  /** The limit's window ("day", "minute"); null when the provider does not say. */
  per: string | null;
  limit: number;
  left: number;
  /** When the limit is full again; null when it is full now or the provider does not say. */
  full_at: string | null;
  /** When the provider sent it, with its last answer; null for a limit from MODEL_LIMITS. */
  read_at: string | null;
  /** `provider`: from its rate-limit headers (Groq). `settings`: MODEL_LIMITS, counted from today's calls (Gemini). */
  source: "provider" | "settings";
};

export type ModelUse = {
  /** The endpoint's host: "api.groq.com". */
  provider: string;
  model: string;
  /** The features that called it. */
  features: (string | null)[];
  calls: number;
  /** Calls the provider turned away for a limit (a 429). */
  refused: number;
  failed: number;
  input_tokens: number;
  output_tokens: number;
  cost: number | null;
  calls_today: number;
  refused_today: number;
  /** The newest refusal, at any time. */
  refused_at: string | null;
  limits: Limit[];
};

export type AccountUse = {
  /** The account id: the one thing on the page that names a student. */
  account: string;
  /** On DESKTOP_APP_DEVELOPERS: the Desktop App AI cap never stops it. */
  developer: boolean;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  /** The feature it called most. */
  top_feature: string | null;
};

export type AiUsage = {
  read_at: string;
  upload: Upload;
  /** Tokens one student may use a day through the Mac app (APPLY_APP_DAILY_TOKENS). */
  mac_cap: number;
  days: CallDay[];
  /** Most calls first. */
  features: FeatureUse[];
  /** Most calls first. */
  models: ModelUse[];
  /** The period's heaviest accounts, most tokens first. */
  accounts: AccountUse[];
};

/** The key the page gives a call that named no feature. */
export const OTHER = "other";

/** A feature's key on the page: its own, or OTHER for none. */
export const keyOf = (feature: string | null) => feature ?? OTHER;

/**
 * Every feature a student can use, then the Mac app, in the order a student
 * meets them: the page always lists these, with or without calls. The
 * backend's keys (each call site's `feature=`): `tailor` is Tailor's
 * rewrite, `keywords` every reading of a posting's keywords (Tailor's and
 * the feed import's alike), `parsing` the AI reading of an upload.
 */
export const KNOWN = ["parsing", "tailor", "keywords", "mac"] as const;

/** What each feature is called. Scout, Intake and the Editor Assistant are hidden on the website, so they show only when called. */
const NAMES: Record<string, string> = {
  parsing: "Resume Upload",
  tailor: "Tailor",
  keywords: "Job Posting Keywords",
  mac: "Desktop App AI",
  scout: "Scout",
  intake: "Intake",
  assistant: "Editor Assistant",
  [OTHER]: "Other",
};

/** A feature's name; one the page does not know yet shows as its key. */
export function featureName(feature: string | null): string {
  const key = keyOf(feature);
  return NAMES[key] ?? key;
}

/** Each provider's name, by its host. */
const PROVIDERS: Record<string, string> = {
  "api.groq.com": "Groq",
  "generativelanguage.googleapis.com": "Google Gemini",
  localhost: "Ollama on This Computer",
  "127.0.0.1": "Ollama on This Computer",
};

/** A provider's name; one the page does not know shows as its host. */
export function providerName(host: string): string {
  return PROVIDERS[host] ?? host;
}

/** Each provider's own site, whose logo stands for it. */
const PROVIDER_SITES: Record<string, string> = {
  "api.groq.com": "groq.com",
  "generativelanguage.googleapis.com": "gemini.google.com",
};

/** The site whose logo stands for a provider; null for one with none (Ollama), which shows its initial. */
export const providerSite = (host: string): string | null => PROVIDER_SITES[host] ?? null;

/** Each model as people say it. The model's id stays on the page, on hover. */
const MODEL_NAMES: Record<string, string> = {
  "openai/gpt-oss-120b": "GPT-OSS 120B",
  "openai/gpt-oss-20b": "GPT-OSS 20B",
  "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
};

/** A model's name; one the page does not know shows as its id. */
export const modelName = (model: string): string => MODEL_NAMES[model] ?? model;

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

const whole = (n: number) => n.toLocaleString("en-US");

/** The period's sums. `cost` is null when no feature has one: no model it used has a price. */
export function totals(usage: AiUsage): { calls: number; tokens: number; cost: number | null } {
  let calls = 0;
  let tokens = 0;
  let cost: number | null = null;
  for (const f of usage.features) {
    calls += f.calls;
    tokens += f.input_tokens + f.output_tokens;
    if (f.cost !== null) cost = (cost ?? 0) + f.cost;
  }
  return { calls, tokens, cost };
}

/**
 * The features the page shows, in order: every one of KNOWN, then any
 * other the period called, by most calls, a call that named none last.
 */
export function featureKeys(usage: AiUsage): string[] {
  const keys: string[] = [...KNOWN];
  const others = [...usage.features]
    .sort((a, b) => b.calls - a.calls)
    .map((f) => keyOf(f.feature))
    .filter((k) => !keys.includes(k) && k !== OTHER);
  keys.push(...others);
  if (usage.features.some((f) => f.feature === null)) keys.push(OTHER);
  return keys;
}

/** Each feature's row, in `featureKeys`' order; a feature with no calls is a row of zeros. */
export function featureRows(usage: AiUsage): (FeatureUse & { key: string })[] {
  const by = new Map(usage.features.map((f) => [keyOf(f.feature), f]));
  return featureKeys(usage).map((key) => {
    const found = by.get(key);
    return found
      ? { ...found, key }
      : {
          key,
          feature: key === OTHER ? null : key,
          calls: 0,
          input_tokens: 0,
          output_tokens: 0,
          cost: null,
          models: [],
        };
  });
}

/** Each day's calls, in the order of `keys` (the chart's series). */
export function callsByDay(days: CallDay[], keys: string[]): Record<string, number[]> {
  const by: Record<string, number[]> = {};
  for (const d of days) {
    const at = keys.indexOf(keyOf(d.feature));
    if (at < 0) continue;
    by[d.day] ??= keys.map(() => 0);
    by[d.day][at] += d.calls;
  }
  return by;
}

/** The most one student can use of a feature in a day (a UTC day), in words; null for a feature with no limit. */
export function limitOf(key: string, usage: AiUsage): string | null {
  const { cap } = usage.upload;
  if (key === "parsing") return `${whole(cap)} ${cap === 1 ? "reading" : "readings"} a day`;
  if (key === "mac") return `${compact(usage.mac_cap)} tokens a day`;
  return null;
}

/** A cost at the paid price: "$0.76", "<$0.01" for a cost that rounds to nothing, "–" for none. */
export function paidCost(cost: number | null): string {
  if (cost === null) return "–";
  return cost > 0 && cost < 0.01 ? "<$0.01" : `$${cost.toFixed(2)}`;
}

/** A model's limit of one kind ("requests" a "day"), if the provider sent one. */
export const limitBy = (m: ModelUse, unit: Limit["unit"], per: string): Limit | undefined =>
  m.limits.find((l) => l.unit === unit && l.per === per);

/** When the providers last sent their limits: the newest time any limit was read. */
export function limitsReadAt(usage: AiUsage): string | null {
  const times = usage.models.flatMap((m) => m.limits.map((l) => l.read_at ?? ""));
  return times.reduce((a, b) => (b > a ? b : a), "") || null;
}

/** A limit in words: "986 of 1,000 requests a day". */
export function limitWords(l: Limit): string {
  return `${whole(l.left)} of ${whole(l.limit)} ${l.unit}${l.per ? ` a ${l.per}` : ""}`;
}

/** The share of a limit left, 0 to 1. */
export function leftShare(l: Limit): number {
  return l.limit > 0 ? Math.max(l.left, 0) / l.limit : 1;
}

/** The share used from which a limit needs a look. */
export const NEAR = 0.8;

/** A limit that needs a look: one counted by the day with a fifth or less left. A minute's limit is full again within the minute. */
export const isLow = (l: Limit) => l.per === "day" && leftShare(l) <= 1 - NEAR;

export type Status = {
  /** `none`: no AI use in the period, so there is nothing to judge. */
  level: "green" | "amber" | "red" | "none";
  title: string;
  reason: string;
};

/**
 * The page's one answer: is there AI left today?
 *
 * - RED when Resume Upload's pool is used up: no upload gets an AI reading
 *   until the limits reset, at UTC midnight, said as 7 PM ET (`limitReset`).
 * - AMBER when that pool is at `NEAR` or more, a model's daily limit has a
 *   fifth or less left, or a provider refused a call today (WorkIt then
 *   asks the next model, so no student saw it fail, but a limit was hit).
 * - GREEN otherwise.
 */
export function statusOf(usage: AiUsage): Status {
  const { upload } = usage;
  if (totals(usage).calls === 0 && upload.today === 0) {
    return { level: "none", title: "No AI Use", reason: "No one used AI in this period." };
  }
  if (upload.pool > 0 && upload.today >= upload.pool) {
    return {
      level: "red",
      title: "AI Readings Used Up",
      reason: `No upload gets an AI reading until ${limitReset(usage.read_at)}. The rule-based parser reads them.`,
    };
  }
  const reasons: string[] = [];
  if (upload.pool > 0 && upload.today / upload.pool >= NEAR) {
    reasons.push(
      `Resume Upload has used ${whole(upload.today)} of its ${whole(upload.pool)} AI readings today.`,
    );
  }
  for (const m of usage.models) {
    for (const l of m.limits.filter(isLow)) {
      reasons.push(`${m.model} has ${limitWords(l)} left.`);
    }
  }
  const refused = usage.models.filter((m) => m.refused_today > 0);
  if (refused.length === 1) {
    const [m] = refused;
    const calls = m.refused_today === 1 ? "1 call" : `${whole(m.refused_today)} calls`;
    reasons.push(`${providerName(m.provider)} refused ${calls} to ${m.model} today.`);
  } else if (refused.length > 1) {
    reasons.push(`Providers refused calls to ${listed(refused.map((m) => m.model))} today.`);
  }
  if (reasons.length > 0) {
    return { level: "amber", title: "Near a Limit", reason: reasons.join(" ") };
  }
  return { level: "green", title: "Healthy", reason: "Every limit has room today." };
}
