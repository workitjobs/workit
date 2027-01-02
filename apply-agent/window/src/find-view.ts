// Find jobs' filters and words (find.tsx, find-filters.tsx), kept apart from React so they can be tested. The website's
// Jobs page's own (frontend/src/app/(seeker)/jobs: filter-query.ts, format.ts, filters.tsx; frontend/src/lib/match.ts):
// a change there changes this too.
import type { FilterName, Filters, Match, SavedFilters, Sort } from "./bridge.ts";
import { ASKS_IN_WORDS, jobKey, opensFor, type Ask, type Job, type View } from "./view.ts";

export type Option = { value: string; label: string };

export const WORKPLACE: Option[] = [
  { value: "onsite", label: "On-Site" },
  { value: "hybrid", label: "Hybrid" },
  { value: "remote", label: "Remote" },
];
export const JOB_TYPE: Option[] = [
  { value: "internship", label: "Internship" },
  { value: "full_time", label: "Full-Time" },
  { value: "part_time", label: "Part-Time" },
  { value: "contract", label: "Contract" },
];
export const EXPERIENCE: Option[] = [
  { value: "new_grad", label: "Entry Level / New Grad" },
  { value: "experienced", label: "Experienced" },
];
export const DATE_POSTED: Option[] = [
  { value: "1", label: "Past 24 Hours" },
  { value: "7", label: "Past Week" },
  { value: "30", label: "Past Month" },
];
export const VISA: Option[] = [{ value: "sponsors", label: "Sponsors Visas" }];
export type PayPer = "hour" | "year";
export const PAY: Record<PayPer, Option[]> = {
  hour: [
    { value: "25", label: "$25+/hr" },
    { value: "35", label: "$35+/hr" },
    { value: "45", label: "$45+/hr" },
    { value: "60", label: "$60+/hr" },
  ],
  year: [
    { value: "80000", label: "$80k+/yr" },
    { value: "100000", label: "$100k+/yr" },
    { value: "120000", label: "$120k+/yr" },
    { value: "150000", label: "$150k+/yr" },
  ],
};
export const SORTS = [
  { value: "match", label: "Best Match" },
  { value: "newest", label: "Newest" },
] as const;

// What Find jobs shows with nothing picked: the jobs Auto Apply fills, since this window applies to what it lists. The
// website's "Auto Apply Supported", off there; taken off here, the list is the website's whole one.
export const NO_FILTERS: Filters = { auto_apply: ["true"] };

const on = (f: Filters, name: FilterName) => !!f[name]?.length;

// How many filters hold a pick: All Filters' count, and whether Clear shows. The search is not one of them.
export const picksOn = (f: Filters): number =>
  [
    on(f, "location"),
    on(f, "work_style"),
    on(f, "role") || on(f, "custom_role"),
    on(f, "experience"),
    on(f, "job_type"),
    on(f, "posted_within"),
    on(f, "min_pay") || on(f, "max_pay"),
    on(f, "start_term"),
    on(f, "visa"),
    !on(f, "auto_apply"),
  ].filter(Boolean).length;

// The student's saved preferences as the filters Find jobs opens with. A legacy "student" level meant the internships
// (KAN-284): it joins the job types, or stands for them alone.
export function fromSaved(saved: SavedFilters): Filters {
  const filters: Filters = { ...NO_FILTERS };
  for (const name of ["location", "work_style", "role", "custom_role", "job_type", "start_term"] as const)
    if (saved[name]?.length) filters[name] = [...saved[name]];
  const levels = saved.experience ?? [];
  const others = levels.filter((l) => l !== "student");
  if (others.length) filters.experience = others;
  if (levels.includes("student") && !filters.job_type?.includes("internship") && (filters.job_type || !others.length))
    filters.job_type = ["internship", ...(filters.job_type ?? [])];
  if (saved.visa) filters.visa = [saved.visa];
  return withPay(filters, saved.min_pay ?? null, saved.max_pay ?? null, saved.pay_per ?? "year");
}

// `filters` with this pay range: a backwards one is still the range meant, and no range names no unit.
export function withPay(filters: Filters, min: number | null, max: number | null, per: PayPer): Filters {
  const [low, high] = min != null && max != null && min > max ? [max, min] : [min, max];
  const { min_pay: _min, max_pay: _max, pay_per: _per, ...rest } = filters;
  return {
    ...rest,
    ...(low != null && { min_pay: [String(low)] }),
    ...(high != null && { max_pay: [String(high)] }),
    ...((low != null || high != null) && { pay_per: [per] }),
  };
}

// A pay figure as typed ("80,000", "$45"), or none: WorkIt takes one past 0 and up to 10 million.
export function payTyped(text: string): number | null {
  const n = Number(text.replace(/[$,\s]/g, ""));
  return n > 0 && n <= 10_000_000 ? n : null;
}

// Which pay units these job types are paid in, hourly first; both when none is picked.
export function payUnits(jobTypes: string[]): PayPer[] {
  const paid: Record<string, PayPer[]> = { internship: ["hour"], part_time: ["hour"], contract: ["hour", "year"], full_time: ["year"] };
  const units = new Set(jobTypes.flatMap((t) => paid[t] ?? []));
  return (["hour", "year"] as const).filter((unit) => !jobTypes.length || units.has(unit));
}

// `values` with `value` added or taken off.
export const toggled = (values: string[], value: string) => (values.includes(value) ? values.filter((v) => v !== value) : [...values, value]);

export const isState = (code: string) => code.includes("-");
export const countryOf = (code: string) => code.split("-")[0];

// Location's picks as its popup's ticks: a state ticks its country too.
export const ticksFrom = (places: string[]) => [...new Set(places.flatMap((code) => (isState(code) ? [countryOf(code), code] : [code])))];

// The ticks as the picks: a country alone means all of it, one with states ticked just those states.
export const placesFrom = (ticks: string[]) =>
  ticks
    .filter((code) => !isState(code))
    .flatMap((country) => {
      const states = ticks.filter((code) => isState(code) && countryOf(code) === country);
      return states.length ? states : [country];
    });

// A typed role as WorkIt takes one: 2 to 60 characters with a letter or digit, and 5 at most.
export const CUSTOM_ROLES = 5;
export const isRole = (typed: string) => typed.length >= 2 && typed.length <= 60 && /[A-Za-z0-9]/.test(typed);

// "summer-2027" is "Summer 2027"; a bare year names no season.
export function seasonLabel(key: string): string {
  const [season, year] = key.includes("-") ? key.split("-") : [null, key];
  return season ? `${season[0].toUpperCase()}${season.slice(1)} ${year}` : `${year} (Season Not Stated)`;
}

// The match ring's words and colour.
const TIERS = [
  { min: 80, label: "Excellent Match", color: "var(--color-match-excellent)" },
  { min: 65, label: "Good Match", color: "var(--color-match-good)" },
  { min: 40, label: "Fair Match", color: "var(--color-match-fair)" },
  { min: 0, label: "Weak Match", color: "var(--color-match-weak)" },
];
export const tier = (score: number) => TIERS.find((t) => score >= t.min) ?? TIERS[TIERS.length - 1];

// When a job was posted: "5 minutes ago", "3 days ago", "2 months ago" (date-fns' formatDistanceToNowStrict).
export function ago(posted: string, now = Date.now()): string {
  const minutes = Math.max(0, now - Date.parse(posted)) / 60_000;
  const DAY = 1440;
  const months = Math.round(minutes / (30 * DAY));
  const [n, unit] =
    minutes < 1
      ? [Math.round(minutes * 60), "second"]
      : minutes < 60
        ? [Math.round(minutes), "minute"]
        : minutes < DAY
          ? [Math.round(minutes / 60), "hour"]
          : minutes < 30 * DAY
            ? [Math.round(minutes / DAY), "day"]
            : months < 12
              ? [months, "month"]
              : [Math.max(1, Math.round(minutes / (365 * DAY))), "year"];
  return `${n} ${unit}${n === 1 ? "" : "s"} ago`;
}

const PERIOD: Record<string, string> = { hour: "hr", week: "wk", month: "mo", year: "yr" };

// Pay as the card shows it: $40/hr, $40 - $50/hr, $150K - $180K/yr. "" where the posting states none.
export function pay(job: Pick<Match, "salary" | "salary_min" | "salary_max" | "salary_currency" | "salary_period">): string {
  const one = job.salary ?? job.salary_min ?? job.salary_max;
  if (!job.salary_currency || !job.salary_period || one == null) return "";
  let money: Intl.NumberFormat;
  try {
    money = new Intl.NumberFormat("en-US", { style: "currency", currency: job.salary_currency, minimumFractionDigits: 0, maximumFractionDigits: 2, notation: "compact" });
  } catch {
    return ""; // no currency code ("US$", as a job board wrote it): one posting's must not take the page down
  }
  const range =
    job.salary_min != null && job.salary_max != null && job.salary_min !== job.salary_max
      ? `${money.format(job.salary_min)} - ${money.format(job.salary_max)}`
      : money.format(one);
  return `${range}/${PERIOD[job.salary_period] ?? job.salary_period}`;
}

const STATES = new Map(
  (
    "Alabama AL,Alaska AK,Arizona AZ,Arkansas AR,California CA,Colorado CO,Connecticut CT,Delaware DE,District of Columbia DC," +
    "Florida FL,Georgia GA,Hawaii HI,Idaho ID,Illinois IL,Indiana IN,Iowa IA,Kansas KS,Kentucky KY,Louisiana LA,Maine ME," +
    "Maryland MD,Massachusetts MA,Michigan MI,Minnesota MN,Mississippi MS,Missouri MO,Montana MT,Nebraska NE,Nevada NV," +
    "New Hampshire NH,New Jersey NJ,New Mexico NM,New York NY,North Carolina NC,North Dakota ND,Ohio OH,Oklahoma OK,Oregon OR," +
    "Pennsylvania PA,Puerto Rico PR,Rhode Island RI,South Carolina SC,South Dakota SD,Tennessee TN,Texas TX,Utah UT,Vermont VT," +
    "Virginia VA,Washington WA,West Virginia WV,Wisconsin WI,Wyoming WY"
  )
    .split(",")
    .map((state) => [state.slice(0, -3).toLowerCase(), state.slice(-2)]),
);
const US = new Set(["united states", "united states of america", "usa", "us"]);

// One place, tidied: "Philadelphia, Pennsylvania, United States" is "Philadelphia, PA". A remote place keeps its
// country, which says who may apply.
function tidyPlace(place: string): string {
  const parts = place
    .replace(/\s*(?:[-–]\s*HQ|\(HQ\)|\bHQ)\s*$/i, "")
    .replace(/^(?:U\.?S\.?A?\.?|United States(?: of America)?)\s*[-–:]?\s+(?!remote\b)(?=\S)/i, "")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
  const remote = parts.some((part) => /\bremote\b/i.test(part));
  const left = parts.filter((part, i) => remote || i === 0 || !US.has(part.toLowerCase().replaceAll(".", "")));
  return left.map((part, i) => (i === 1 && left.length === 2 ? (STATES.get(part.toLowerCase()) ?? part) : part)).join(", ");
}

// A posting's places, each once, in its own order.
export const placesOf = (location: string | null | undefined) => [...new Set((location ?? "").split(/\s*(?:;|\||•)\s*/).map(tidyPlace).filter(Boolean))];

const labelOf = (options: Option[], value: string | null | undefined) => options.find((o) => o.value === value)?.label ?? "";
const LEVEL = { student: "Student", new_grad: "New Grad", experienced: "Experienced" };

// The six facts under a card's title, in the website's two rows of three; "" for one the posting doesn't state, whose
// place stays empty. An internship shows when it starts, any other job its years.
export const facts = (job: Match) => ({
  places: placesOf(job.location_label ?? job.location),
  type: labelOf(JOB_TYPE, job.job_type),
  pay: pay(job),
  style: labelOf(WORKPLACE, job.work_style),
  level: job.experience_level ? LEVEL[job.experience_level] : "",
  start: job.job_type === "internship" ? (job.start_term ? `Start in ${job.start_term}` : "") : job.min_years_experience != null ? `${job.min_years_experience}+ yrs exp` : "",
});

// Find jobs' list so far, and how many jobs WorkIt has handed over for it (the next page's offset).
export type List = { jobs: Match[]; next: number; more: boolean; emptyBank: boolean; at: number };

// How long a list read is shown again without reading it: jobs close, so an older one is read anew. The website's
// LIST_FRESH_FOR (jobs/list-pages.ts): the two change together.
export const FRESH_FOR = 60 * 60_000;

// How many lists Find jobs keeps, each by its listKey: both orders under the filters in use and a few more, so going back
// to one shows it with no read. app_window.FIND_LISTS keeps as many over a load of the window's page.
export const LISTS = 6;

// The kept lists with `list` put in under `key`, newest last, or with `key` taken out when `list` is null: LISTS at most,
// the oldest going first. Each keeps its first page only, which Load More goes on from: every page a student loaded,
// in six lists of 500 jobs, was 4 MB here and 8 MB in the Bridge (2026-12-08); six first pages are a tenth of that.
// The list shown keeps every page while this page lives (find.tsx's kept.list).
export function keptLists(lists: Map<string, List>, key: string, list: List | null): Map<string, List> {
  const next = new Map([...lists].filter(([at]) => at !== key));
  if (list) next.set(key, list.jobs.length > PAGE ? { ...list, jobs: list.jobs.slice(0, PAGE), next: PAGE, more: true } : list);
  return new Map([...next].slice(-LISTS));
}

// A kept list that may be shown again: one read less than FRESH_FOR ago.
export const freshList = (list: List | undefined, now = Date.now()): List | null => (list && now - list.at < FRESH_FOR ? list : null);

// A list's own name: its order and what narrows it, whatever order the picks were made in. A filter ticked and unticked
// is no filter.
export const listKey = (sort: Sort, filters: Filters): string =>
  JSON.stringify([
    sort,
    Object.entries(filters)
      .filter(([, values]) => values?.length) // Clear leaves a search that was never typed as no list at all
      .map(([name, values]) => [name, [...values].sort()])
      .sort(),
  ]);

// The stages of an application whose job stays on the Jobs page (backend dto.ON_THE_JOBS_PAGE), as its card says it. A
// saved job, and one applied to or past it, is the Tracker's: WorkIt lists it no more.
const ON_PAGE: Record<string, string> = { queued: "In your queue", needs_you: "Needs you", skipped: "Skipped" };
export const stageMark = (stage?: string) => ON_PAGE[stage ?? ""] ?? "";
export const leaves = (stage?: string) => !!stage && !(stage in ON_PAGE);

// What Add my top 5 adds: the best five that Auto Apply fills and `skip` doesn't leave out, one for each company and
// title, less those `picked` already (so a second press adds no more). Some roles are listed once per office, and five
// offices of one role are not five jobs.
export function topPicks(jobs: Match[], picked: Match[], skip: (job: Match) => boolean): Match[] {
  const role = (job: Match) => `${job.company}\n${job.title}`.toLowerCase();
  const seen = new Set<string>();
  const top = jobs.filter((job) => job.auto_apply && !skip(job) && !seen.has(role(job)) && seen.add(role(job))).slice(0, 5);
  const had = new Set(picked.map(role));
  return top.filter((job) => !had.has(role(job)));
}

// Where Apply is with a job, as its card says it. `step`: how far along STEPS it is. `tone`: it waits its turn, Apply is at
// work on it, it waits on the student, its form is filled and theirs to send, or it didn't go through (`why`). `key`: its
// place on home, when there is something to see there.
// `opens` is the button's words for a stage the student acts on, as the Queue's card says them (view.ts, opensFor), and
// `ask` picks its glyph (acts.tsx).
export type RunStage = { words: string; step: number; tone: "waiting" | "working" | "needs" | "ready" | "stopped"; key?: string; why?: string; ask?: Ask; opens?: string };
export const STEPS = ["Waiting", "Filling", "Checking", "Filled"];

// A to-do on a form that is filled already; any other stopped the filling.
const FILLED: Partial<Record<Ask, string>> = { submit: "Filled, ready to submit", approve: "Filled, needs your OK", check: "Filled, an answer to check", code: "Filled, code needed" };

function stageOf(job: Job): RunStage {
  if (job.status === "stopped") return { words: "Didn't go through", step: 2, tone: "stopped", key: job.key, why: job.reason, opens: "See Why" };
  if (job.source.submitting || job.source.coding) return { words: "Submitting", step: 4, tone: "working" };
  if (job.status === "checking") return { words: "Checking the answers", step: 3, tone: "working" };
  if (job.status === "filling") return { words: job.step ?? "Filling it out", step: 2, tone: "working" };
  const filled = FILLED[job.ask!];
  const ready = job.ask === "submit";
  return { words: filled ?? ASKS_IN_WORDS[job.ask!], step: filled ? 4 : 2, tone: ready ? "ready" : "needs", key: job.key, ask: job.ask, opens: ready ? "Review and Submit" : opensFor(job) };
}

// What the window's run has of the jobs on the page, by jobKey of its link (the one the run was given, or its form's):
// where each is now, and those that are over, which leave the list (sent, already applied to, taken down). One that
// didn't go through stays the run's, which takes no posting twice (rehearsal's `posted`): its Try again is on home.
export function inRun(v: View): { stages: Map<string, RunStage>; over: Set<string> } {
  const links = (job: Job) => [job.source.link, job.source.posting_url].filter((link): link is string => !!link).map(jobKey);
  const by = <T>(jobs: Job[], of: (job: Job) => T) => jobs.flatMap((job) => links(job).map((link): [string, T] => [link, of(job)]));
  const ended = (job: Job) => job.stop === "applied" || job.stop === "closed";
  return {
    stages: new Map([
      ...v.later.map((w): [string, RunStage] => [jobKey(w.link), { words: "Starts when this run ends", step: 1, tone: "waiting" }]),
      ...v.starting.map((w): [string, RunStage] => [jobKey(w.link), { words: "Starting…", step: 1, tone: "waiting" }]),
      ...v.waiting.map((w): [string, RunStage] => [jobKey(w.link), { words: "Waiting to start", step: 1, tone: "waiting" }]),
      ...by(v.running ? v.stopped.filter((job) => !ended(job) && job.source.from !== "tracker") : [], stageOf),
      ...by([...v.working, ...v.todo], stageOf),
    ]),
    over: new Set([...v.applied, ...v.stopped.filter(ended)].flatMap(links)),
  };
}

// A page's jobs, and how many of the last page's are asked for again with it.
export const PAGE = 50;
const OVERLAP = 10;

// What to ask for next. A job that left WorkIt's list since moved the rest up by one, and a page asked for from where the
// last one ended would skip one for each: `gone` are those this page knows of, and OVERLAP covers the ones it doesn't (a
// job that closed). A repeat is dropped by nextList.
export function nextPage(list: List, gone: number): { offset: number; size: number } {
  const ended = Math.max(0, list.next - gone);
  const offset = Math.max(0, ended - OVERLAP);
  return { offset, size: ended - offset + PAGE };
}

// The list with the page nextPage asked for added.
export function nextList(list: List, page: { jobs: Match[]; more: boolean }, offset: number, gone: number): List {
  const seen = new Set(list.jobs.map((job) => job.id));
  return { ...list, jobs: [...list.jobs, ...page.jobs.filter((job) => !seen.has(job.id))], next: offset + page.jobs.length + gone, more: page.more };
}

// Find jobs' two views, as the website's Jobs page's (its view.ts): the large cards, or Split View, the list beside the
// open job. The choice stays with this computer, as the website keeps it in a cookie of the same name. Storage can be
// off or throw (WebKit with site data blocked); then the window opens on Card View, and still draws.
export type JobsView = "cards" | "split";
export const VIEW_KEY = "workit-jobs-view";
type Store = () => Pick<Storage, "getItem" | "setItem">;
export function readView(store: Store): JobsView {
  try {
    return store().getItem(VIEW_KEY) === "split" ? "split" : "cards";
  } catch {
    return "cards";
  }
}
export function saveView(store: Store, view: JobsView) {
  try {
    store().setItem(VIEW_KEY, view);
  } catch {
    // Not kept: the next window opens on Card View.
  }
}
