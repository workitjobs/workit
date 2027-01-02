// Apply's state, as the student sees it: a pile of things to do, one at a
// time, and the jobs WorkIt is still working on. A job is in one or the other.
import type { ApplyState, Filled, Run, Shown, Waiting, Writing } from "./apply.ts";
import type { AppliedJob, Queued, Usage } from "./bridge.ts";
import type { LogoFields } from "./logo.ts";
import { aiWait, DEVELOPER, said, step } from "./words.ts";

export type Status = "filling" | "checking" | "todo" | "submitted" | "stopped";

// What a to-do asks of the student. Each kind gets its own card. Submitting is one too.
export type Ask = "sign-in" | "question" | "code" | "captcha" | "check" | "approve" | "submit" | "finish";

export type Job = {
  key: string;
  company: string;
  role: string;
  status: Status;
  ask?: Ask;
  progress?: number; // 0..1 while filling
  id?: string; // what /answer and /approve name it by: its item's id
  worker?: number; // what /show/<k> names its form's Chrome window by: its tile's place on the board
  reason?: string; // why it didn't go through, in the student's words
  stop?: Stop; // what kind of end it was, which says the next step
  retry?: string; // what /fill-again names it by, when Apply holds its page to fill again: Try again
  step?: string; // what it is doing now, in the student's words, when Apply says
  waits?: boolean; // it waits for WorkIt's AI, which its step says: a row says so too, where it says no other step
  putting?: boolean; // the student answered its questions, and WorkIt puts the answers on its form now
  writing?: Writing[]; // each question WorkIt writes for it now, while it fills: Write It Myself names it by `name`
  since?: number; // when it took its status (ms since 1970), when Apply says: how long it has filled or waited
  held?: boolean; // its form is open and waiting for the student: Stop or quitting closes it
  letGo?: string; // what /let-go names it by while its form is open, filling or held: Stop. None as it's submitted
  source: Shown; // the tile over its item, so a tile's to-do keeps the item's questions
  files?: Sent[]; // each file its form was given, with the link that opens it (none for an earlier run's)
};

// A file the form was given (a résumé, a cover letter WorkIt wrote), by the form's question for it, and the link
// app_window.SHIM hands Bridge.open: /file/<tile>/<i> for a tile's, /file/item/<id>/<i> for an ended Application's.
export type Sent = { label: string; name: string; link: string };

export type View = {
  todo: Job[]; // what waits on the student, most blocking first
  working: Job[]; // filling or checking: nothing to do
  applied: Job[];
  stopped: Job[]; // failed or skipped: "Didn't go through"
  queued: number; // waiting to start
  full?: number; // the open-form cap, when every slot holds a form waiting on the student and jobs wait for one
  waiting: Waits[]; // those of them Apply names: Remove takes one out
  starting: Waits[]; // what a Start pressed now is about to run, and each job opening whose tile doesn't show it yet
  later: Waits[]; // what waits for this run to end, and starts the next one: Remove takes one out too
  over: string[]; // the links of the jobs the student stopped: this run's, shown nowhere
  running: boolean; // a run's board; not the idle board
};

// A job waiting to start, as a row shows it. `link` is what /remove names it by.
export type Waits = { link: string; company: string; role: string; source: Waiting };

const waits = (w: Waiting): Waits => ({ link: w.link, company: w.company || site(w.link), role: w.title || "", source: w });

// A pasted link has no WorkIt job to name it: its site does.
const site = (link: string) => {
  try {
    return new URL(link).hostname.replace(/^www\./, "");
  } catch {
    return link;
  }
};

const ASKS: Record<string, Ask> = {
  "needs sign-in": "sign-in",
  "missing fact": "question",
  "needs code": "code",
  captcha: "captcha",
  check: "check",
  held: "approve",
  blocked: "finish",
  handoff: "finish",
};

// A sign-in blocks every job on its site, so it comes first; a form to submit is done, so it comes last.
const ORDER: Ask[] = ["sign-in", "question", "code", "captcha", "check", "approve", "finish", "submit"];

export function classify(shown: Shown): { status: Status; ask?: Ask } {
  switch (shown.tone) {
    case "filling":
      return { status: "filling" };
    case "verifying":
      return { status: "checking" };
    case "ready":
      return { status: "todo", ask: "submit" };
    case "submitted":
      return { status: "submitted" };
    case "needs":
      return { status: "todo", ask: ASKS[shown.kind ?? ""] ?? "finish" };
    default:
      return { status: "stopped" };
  }
}

// A form open in a Worker now: being filled or checked, at a captcha its fill waits at, or held for the student.
const openForm = (tile: Shown, c: ReturnType<typeof classify>) => c.status === "filling" || c.status === "checking" || (c.ask === "captcha" && !!tile.resume?.ok) || (!!tile.again && c.status !== "submitted");

// How a job that didn't go through ended, which decides what the student can do next: a closed posting and one
// already applied to have nothing to do; a failure can be tried again, or done on the company's own site; the rest
// (not eligible, an employer's limit, today's usage limit) say their own reason.
export type Stop = "closed" | "applied" | "failed" | "limit" | "other";

export const CLOSED = "This job was taken down. Nothing to do.";
export const APPLIED = "You already applied. Nothing to do.";
// already_applied.NEVER_CONFIRMED: a Submit pressed before, whose form was then stopped.
export const MAYBE_APPLIED = "You pressed Submit on this one before, and it may have gone in. Check your email before you apply again.";
export const COULDNT = "We couldn't finish filling this one.";

export function stopOf(shown: Shown): Stop {
  const label = (shown.label ?? "").replace(/^Skipped: /, "");
  // A job that reached the Usage cap mid-form ends there; the run waits for the reset before the next one
  // (rehearsal._after_the_limit). "Usage limit reached" since KAN-837 (adapters.UsageLimitHit); "hit" before.
  if (shown.status === "paused" || /usage limit (hit|reached)/i.test(label) || /^today's limit reached/.test(label)) return "limit";
  if (shown.status === "closed" || /^closed\b|no longer taking applications|taken down|page doesn't exist/i.test(label)) return "closed";
  if (shown.status === "already applied" || /\balready applied\b/i.test(label)) return "applied";
  if (shown.tone === "failed" || shown.status === "failed") return "failed";
  return "other";
}

// Why a job didn't go through, from verdict()'s label: "Skipped: " said by the list's own heading, and no
// developer words (words.ts): a cause in Apply's own words is said plainly instead. A failure says what stopped it, when
// Apply knows it in plain words (dashboard.CAUSES, which an `error` comes with), and that nothing was sent: "We couldn't
// finish filling this one." alone left the student to guess both (KAN-860). Its raw error is never shown.
const causeOf = (shown: Shown) => {
  const cause = (shown.label ?? "").replace(/^Couldn't finish: /, "");
  if (/^Not a job posting/.test(cause)) return "the link doesn't open a job posting";
  return shown.error && !/^something on the page/.test(cause) && !DEVELOPER.test(cause) ? cause : "";
};
export const NOTHING_SENT = "Nothing was sent.";
export const failedWords = (shown: Shown) => {
  const cause = causeOf(shown);
  const again = /^WorkIt\b/.test(cause) ? " Try again in a few minutes." : ""; // WorkIt's own trouble passes; a page's may not
  return `${cause ? `${COULDNT.slice(0, -1)}: ${cause}.` : COULDNT} ${shown.maybe_sent ? MAYBE_APPLIED : NOTHING_SENT + again}`;
};
export const reason = (shown: Shown) => {
  const label = (shown.label ?? "").replace(/^Skipped: /, "");
  const stop = stopOf(shown);
  if (stop === "closed") return CLOSED;
  if (stop === "applied") return /never confirmed/.test(shown.why ?? label) ? MAYBE_APPLIED : APPLIED;
  if (/^today's limit reached/.test(label)) return "Today's limit was reached before it started";
  if (stop === "limit") return "Stopped at today's limit. Try again once it resets";
  if (stop === "failed") return failedWords(shown);
  if (DEVELOPER.test(label)) return COULDNT;
  return label ? label[0].toUpperCase() + label.slice(1) : "Something went wrong";
};

// What a stopped row offers besides Try again. `finish`: its form is still held, so the student can open it and finish
// it. `site`: the job's own posting in their browser, for a failure when the window can open it. A closed or applied
// job offers nothing: there is nothing to do.
export const stopActions = (job: Job, canOpenSite: boolean) => ({
  finish: job.stop === "failed" && !!job.held && job.worker !== undefined,
  site: (job.stop === "failed" || job.reason === MAYBE_APPLIED) && canOpenSite && !!job.source.posting_url,
});

// One job by its link, as WorkIt and the run match links (workit.job_key): a Greenhouse job by its id, else the link
// without its scheme, www., query, fragment and last slash. A link pasted in another form is the same job.
export function jobKey(link: string): string {
  try {
    const url = new URL(link);
    const id = /(^|\.)greenhouse\.io$/i.test(url.hostname)
      ? (/^\/[\w-]+\/jobs\/(\d+)(\/|$)/.exec(url.pathname)?.[1] ?? (url.pathname.startsWith("/embed/job_app") ? url.searchParams.get("token") : null))
      : null;
    const job = [id, url.searchParams.get("gh_jid")].find((n) => n && /^\d+$/.test(n));
    if (job) return `greenhouse:${job}`;
  } catch {
    // no web address: told by its own words
  }
  return link.replace(/^[a-z][a-z0-9+.-]*:\/\/(www\.)?/i, "").split("#")[0].split("?")[0].replace(/\/+$/, "").toLowerCase();
}

// One job, one key: its posting, else its company and role when it has both, else its own id.
const keyOf = (s: Shown) => String(s.posting_url || (s.company && s.role ? `${s.company}|${s.role}` : s.id));

// When a job took its status, in ms: the tile's own stamp, else when its item ended. None when Apply gave neither.
const sinceOf = (s: Shown): number | undefined => {
  const at = typeof s.since === "number" ? s.since * 1000 : s.at ? Date.parse(s.at) : NaN;
  return Number.isFinite(at) ? at : undefined;
};

// The step of a form whose questions are all answered, while WorkIt puts the answers on it: it stays in view as a job in
// work. Left out, the page said "Every application is done" for 47 s, and the job was gone from the Queue (2026-12-26).
export const PUTTING = "Putting your answer on the form";
export const TRYING = "Trying again…";
export const SAVED = "Saved. We'll carry on with this application.";

export function view(state: ApplyState): View {
  // A tile is the form as it is now; an item is how an earlier pass ended, or a live form's questions. The tile
  // says where the job is; the item keeps what the student answers it through.
  const tiles = new Map<string, Shown>();
  const items = new Map<string, Shown>();
  state.tiles.forEach((tile, k) => {
    if (tile.tone !== "idle" && !tiles.has(keyOf(tile))) tiles.set(keyOf(tile), { ...tile, worker: k });
  });
  for (const item of state.items) if (!items.has(keyOf(item))) items.set(keyOf(item), item);
  const jobs: Job[] = [];
  const over: string[] = [];
  for (const key of new Set([...tiles.keys(), ...items.keys()])) {
    const tile = tiles.get(key);
    const item = items.get(key);
    const shown = tile ? { ...item, ...tile } : item!;
    if (!tile && item!.tone === "idle") continue;
    if (tile ? tile.let_go : item!.let_go) over.push(...[shown.link, shown.posting_url].filter((link) => link !== undefined));
    if (tile ? tile.let_go : item!.let_go) continue; // not applying to it: its card goes, with its item once its tile moves on
    let c = classify(shown);
    const putting = !!item?.answered && !!tile?.putting && c.status === "todo";
    if (putting) c = { status: "filling" };
    // Try again was pressed: the old failure says nothing true any more, though its tile keeps it till the form opens.
    const trying = !!tile?.trying && (c.status === "todo" || c.status === "stopped");
    if (trying) c = { status: "filling" };
    if (item?.answered && (!tile || c.status === "todo")) continue; // answered in the window: it waits on the student no more
    jobs.push({
      key,
      company: shown.company || "A job",
      role: shown.role || "",
      ...c,
      progress: c.status === "filling" && shown.asked ? (shown.filled ?? 0) / shown.asked : undefined,
      id: item?.id === undefined ? undefined : String(item.id),
      worker: tile ? tile.worker : item?.worker,
      reason: c.status === "stopped" ? reason(shown) : undefined,
      stop: c.status === "stopped" ? stopOf(shown) : undefined,
      retry: c.status === "stopped" && tile && (tile.again || tile.askable || tile.refill) ? `tile-${tile.worker}` : undefined,
      step: putting ? PUTTING : trying ? TRYING : c.status === "filling" || c.status === "checking" ? (aiWait(shown.ai_wait) ?? (c.status === "filling" ? step(shown.doing) : undefined)) : undefined,
      waits: (c.status === "filling" || c.status === "checking") && !!shown.ai_wait ? true : undefined,
      putting: putting || undefined,
      writing: c.status === "filling" && tile?.writing?.length ? tile.writing : undefined,
      since: trying ? undefined : sinceOf(shown), // the old try's
      held: !!tile?.again && c.status !== "submitted" && !putting && !trying, // putting: WorkIt has the form, so Watch only watches
      letGo: tile && !trying && openForm(tile, c) && !tile.submitting && !tile.coding && !tile.sending ? `tile-${tile.worker}` : undefined,
      source: { ...shown, questions: item?.questions ?? tile?.questions },
      files: sentOf(tile, item),
    });
  }
  // A run starts with its links both on their way and waiting for a Worker: on their way, each once.
  const starts = new Set((state.run?.starting ?? []).map((w) => jobKey(w.link)));
  const stillWaiting = (state.run?.waiting ?? []).filter((w) => !starts.has(jobKey(w.link)));
  const shownNow = new Set(jobs.filter((j) => j.status !== "stopped").flatMap((j) => [j.source.link ?? "", j.source.posting_url ?? ""]).filter(Boolean).map(jobKey));
  return {
    todo: jobs.filter((j) => j.ask).sort((a, b) => ORDER.indexOf(a.ask!) - ORDER.indexOf(b.ask!)),
    working: jobs.filter((j) => j.status === "filling" || j.status === "checking"),
    applied: jobs.filter((j) => j.status === "submitted"),
    stopped: jobs.filter((j) => j.status === "stopped"),
    queued: Math.max(0, (state.run?.queued ?? 0) - ((state.run?.waiting?.length ?? 0) - stillWaiting.length)),
    waiting: stillWaiting.map(waits),
    starting: (state.run?.starting ?? []).filter((w) => !shownNow.has(jobKey(w.link))).map(waits),
    later: (state.run?.later ?? []).map(waits),
    over,
    running: !!state.run?.mode,
    full: fullAt(state, jobs),
  };
}

// The files a job's form was given, each with its link: the tile's while it has them, else its item's when the item
// is one Apply keeps (a whole-number id). A file with no link isn't listed: Open would open nothing.
function sentOf(tile: Shown | undefined, item: Shown | undefined): Sent[] | undefined {
  const at = tile?.files?.length ? `/file/${tile.worker}` : item?.files?.length && /^\d+$/.test(String(item.id ?? "")) ? `/file/item/${item.id}` : "";
  if (!at) return undefined;
  const files = (tile?.files?.length ? tile.files : item!.files)!;
  return files.map((f, i) => ({ label: f.label ?? "", name: f.name ?? "", link: `${at}/${i}` }));
}

const COVER = /cover[\s_-]*letter/i;
const RESUME = /r[eé]sum[eé]|\bcv\b/i;

// What the button that opens a file says: "Open cover letter", "Open resume", else the file's own name.
export function openLabel(f: Sent): string {
  const named = `${f.label} ${f.name}`;
  if (COVER.test(named)) return "Open cover letter";
  if (RESUME.test(named)) return "Open resume";
  return `Open ${f.name || f.label || "file"}`;
}

// The file a line on a card is about, if any: a flag ("Cover Letter: names Rippling, another company") or an answer
// that names the file's question or its name, or says "cover letter" or "resume" of a file that is one.
export function fileIn(files: Sent[] | undefined, text: string): Sent | undefined {
  const said = text.toLowerCase();
  const all = files ?? [];
  const named = (f: Sent) => `${f.label} ${f.name}`;
  // The file the line names first by its question or its name: a cover letter's flag ("Cover Letter: ...") may name
  // the résumé later on.
  const at = (f: Sent) => Math.min(...[f.label, f.name].filter(Boolean).map((n) => said.indexOf(n.toLowerCase())).map((i) => (i < 0 ? Infinity : i)), Infinity);
  const first = all.reduce<Sent | undefined>((best, f) => (at(f) < (best ? at(best) : Infinity) ? f : best), undefined);
  return first ?? all.find((f) => (COVER.test(said) && COVER.test(named(f))) || (RESUME.test(said) && RESUME.test(named(f))));
}

// The Applied page, latest applied first: this run's submitted jobs (by when each was sent), then what the student
// applied to on WorkIt before (Bridge.applied, by its applied_at), each once. A job is the same by its link or its
// form's address, or by its company and role; one of this run's that has no logo takes WorkIt's for it. Each one's
// `since` is when it was applied to: this run's when it was sent, WorkIt's its applied_at.
export function appliedJobs(thisRun: Job[], earlier: AppliedJob[] | null): Job[] {
  const before = [...(earlier ?? [])].sort((a, b) => at(b.applied_at) - at(a.applied_at));
  const keys = (j: Job) => [j.source.link, j.source.posting_url, `${j.company}|${j.role}`].filter(Boolean);
  const jobs = [...thisRun].sort((a, b) => (b.since ?? 0) - (a.since ?? 0)).map((j) => {
    if (j.source.company_domain || j.source.logo_url) return j;
    const own = new Set(keys(j));
    const on = before.find((a) => own.has(a.url) || own.has(`${a.company || site(a.url)}|${a.title ?? ""}`));
    return on && (on.company_domain || on.logo_url)
      ? { ...j, source: { ...j.source, company_domain: on.company_domain ?? undefined, logo_url: on.logo_url ?? undefined } }
      : j;
  });
  const seen = new Set(jobs.flatMap(keys));
  for (const a of before) {
    const company = a.company || site(a.url);
    const role = a.title ?? "";
    if (seen.has(a.url) || (role && seen.has(`${company}|${role}`))) continue;
    seen.add(a.url).add(`${company}|${role}`);
    const source: Shown = { tone: "submitted", company, role, posting_url: a.url, logo_url: a.logo_url ?? undefined, company_domain: a.company_domain ?? undefined };
    jobs.push({ key: a.url, company, role, status: "submitted", source, since: at(a.applied_at) || undefined }); // its Date Applied
  }
  return jobs;
}

// The Applied page's two orders (the website Tracker's query.ts, cut to the columns the window has): the latest
// applied first, what has no date last; or companies A to Z, a company's roles together.
export type AppliedSort = "applied" | "company";
export const APPLIED_SORTS: { value: AppliedSort; label: string }[] = [
  { value: "applied", label: "Date Applied" },
  { value: "company", label: "Company (A to Z)" },
];

// The Applied page's rows: those whose role or company has the search's words (any case), in the order picked. Ties
// keep the order they came in.
export function appliedRows(jobs: Job[], q: string, sort: AppliedSort): Job[] {
  const words = q.trim().toLowerCase();
  const found = words ? jobs.filter((j) => `${j.role} ${j.company}`.toLowerCase().includes(words)) : jobs;
  const name = (j: Job) => `${j.company}\u0000${j.role}`.toLowerCase();
  return [...found].sort(sort === "company" ? (a, b) => name(a).localeCompare(name(b)) : (a, b) => (b.since ?? 0) - (a.since ?? 0));
}

// A Date Applied as the website's Tracker writes it, on the student's own clock: "Nov 15", with the year only when it
// isn't this one. Empty when it isn't known.
export function appliedDay(since: number | undefined, now: number): string {
  if (!since) return "";
  const date = new Date(since);
  const year = date.getFullYear() === new Date(now).getFullYear() ? undefined : "numeric";
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year });
}

// An ISO instant as ms, or 0 (sorts last) when there is none.
function at(iso: string | null | undefined): number {
  const ms = iso ? Date.parse(iso) : NaN;
  return Number.isNaN(ms) ? 0 : ms;
}

// What the Submit card says WorkIt checked: only what Apply says it did. A resume went in when a file the form was
// given answers its resume question.
export function checks(s: Shown): string[] {
  return [
    s.asked ? `All ${s.asked} questions answered` : "Every question answered",
    s.verified && !s.no_ai && "Checked against your WorkIt profile",
    s.files?.some((f) => /r[eé]sum[eé]|\bcv\b/i.test(f.label ?? "")) && "Resume attached",
  ].filter((line): line is string => !!line);
}

// The Submit card's line for the answers the AI wrote on the form (regenerate.form_of: its essays and drafts, and an
// Answer bank draft not reviewed yet), each marked there for the student's review. None when the AI wrote none.
export function aiReview(s: Shown): string | undefined {
  const n = s.written?.length ?? 0;
  if (!n) return undefined;
  return n === 1
    ? "1 answer was written by WorkIt AI and needs your review. It has a mark beside it on the form."
    : `${n} answers were written by WorkIt AI and need your review. Each has a mark beside it on the form.`;
}

// The Submit card's notes under its checks: a form filled at the Usage cap (`no_ai`: AI wrote and checked none of it,
// or only some), then what the AI wrote (aiReview).
export const AI_OFF = "Filled while WorkIt AI was off. Check these answers.";
export const submitNotes = (s: Shown) => [s.no_ai && AI_OFF, aiReview(s)].filter((line): line is string => !!line);

// Why an answer is worth a glance before Submit, most first, each the name of its group: a value the form holds that
// WorkIt never put there (Lever fills some from the resume it reads: KAN-860), what WorkIt wrote, then work
// authorization and sponsorship, where and when the student can work, demographics, school and graduation, pay, and the files attached. A wrong one of these
// is what an employer reads first; the rest (a name, a phone number) comes straight from the student's profile. A name
// says what the answers are, never where they came from (the user's call, 2026-12-16), but for the first: no one showed
// the student that value.
const GLANCE: [(a: Filled) => boolean, string][] = [
  [(a) => a.from === "form", "Not filled by WorkIt"],
  [(a) => a.from === "written", "Written answers"],
  [(a) => a.topic === "legal", "Work authorization"],
  [(a) => a.topic === "work", "Location and availability"],
  [(a) => a.topic === "eeo", "Demographics"],
  [(a) => a.topic === "school", "Education"],
  [(a) => a.topic === "pay", "Pay"],
  [(a) => a.topic === "file" || a.kind === "file", "Files"],
];

// Where an answer that can end an application came from (work authorization, a move, on-site days): said under it, as
// the student must know whether it is theirs (KAN-860). Every other answer stays without one (the user's call,
// 2026-12-16), and one under a group that names its source already says it.
const SOURCES: Partial<Record<Filled["from"], string>> = {
  profile: "From your WorkIt profile",
  saved: "Your own answer",
  guessed: "Your WorkIt profile doesn't say, so WorkIt picked this. Check it.",
};
export const sourceOf = (a: Filled) => (a.topic === "legal" || a.topic === "work" ? SOURCES[a.from] : undefined);

export type Group = { name: string; rows: Filled[] }; // the answers worth a glance for one reason, under its name

// "What we filled": the answers worth a glance first, grouped in GLANCE's order and each group in the form's, then the
// rest in the form's order. Only what Apply sent in the state: nothing the window reads or guesses itself.
export function filledIn(s: Shown): { look: Group[]; rest: Filled[] } {
  const look: Group[] = GLANCE.map(([, name]) => ({ name, rows: [] }));
  const rest: Filled[] = [];
  for (const a of s.answers ?? []) {
    const at = GLANCE.findIndex(([test]) => test(a));
    (at < 0 ? rest : look[at].rows).push(a);
  }
  return { look: look.filter((g) => g.rows.length), rest };
}

// A long answer (an essay) cut at a word to `max` characters, with whether it was cut: "Show more" shows the rest.
export function clip(text: string, max = 220): { text: string; cut: boolean } {
  if (text.length <= max) return { text, cut: false };
  const at = text.lastIndexOf(" ", max);
  return { text: `${text.slice(0, at > max / 2 ? at : max).trimEnd()}…`, cut: true };
}

// Each answer verifying says needs the student, in plain words: its question, then why. Apply's own names for itself
// and its checks (words.ts' DEVELOPER) are said as WorkIt's.
const checkWords = (why: string) =>
  why.replace(/^(Verify|Pre-submit (review|check failed\.?)):?\s*/i, "").replace(/\bClaude\b/g, "WorkIt");
const capital = (line: string) => line.charAt(0).toUpperCase() + line.slice(1);

export function flagged(s: Shown): string[] {
  return (s.flags ?? []).map((f) => {
    const why = checkWords(f.why);
    return f.field ? `${f.field}: ${why}` : capital(why);
  });
}

export const ONE_ANSWER = "One answer doesn't match your WorkIt profile.";

// What a Check card lists: each flag, else each part of the form's reason ("; " between), in the same words. The
// reason said whole named the Pre-submit review, so the card said "Something went wrong" over a form that only
// needed a look (KAN-839). A part still in Apply's own words is left out; with none left, ONE_ANSWER.
export function toCheck(s: Shown): string[] {
  const lines = flagged(s);
  if (lines.length) return lines;
  const parts = (s.why ?? "").split("; ").map((part) => capital(checkWords(part.trim()))).filter((part) => part && !DEVELOPER.test(part));
  return parts.length ? parts.map(said) : [ONE_ANSWER];
}

// What to do about a flagged answer: fix it on the form, or submit it as it is (ADR 0006).
// What is left of Auto-submit's wait, as "9:42"; "0:00" once it is over (Apply presses Submit any moment).
export const autoLeft = (at: number, now = Date.now()): string => {
  const left = Math.max(0, Math.ceil(at - now / 1000));
  return `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
};

export const FIX_IN_FORM = "Fix it in the form, or submit it as it is if it's right.";

// What each handoff card says to do, in the student's voice: how to hand the form back, since on these the app never presses Submit,
// types into an employer's sign-in, solves a captcha or reads email.
export const WAITING_IN_CHROME = "Waiting for you in Chrome…";

// Send anyway: why the student sent a form past the Pre-submit review's hold, as its Record keeps it.
export const SENT_ANYWAY = "The student chose Send anyway in the window and confirmed the flagged answers.";
// The run's words when the review's hold kept it from pressing Submit (rehearsal.HELD_FIRST).
export const isHeld = (said?: string) => !!said?.startsWith("Submit is held on the form");

export const HANDOFF = {
  "sign-in": "Sign in yourself in the window that opens, then come back here. We'll carry on.",
  code: "Check your email for the code and type it into the form. We don't read your email.",
  captcha: "Finish the check in the window that opens.",
  finish: "We got as far as we could. The rest of the form needs you.",
  fields: "Fill these in the form, then press Next there.",
} as const;

// The fields an ATS (Workday) won't go past a step without, from the Worker's reason ("... Error-<field> The field <field>
// is required ..."), each once and in the form's order. None when the reason names none.
export function wantedFields(why: string | undefined): string[] {
  const found = [...(why ?? "").matchAll(/Error-(.+?)\s+The field\b/g)].map((m) => m[1].trim());
  return [...new Set(found)];
}

// How far a job still being worked on has got, for its bar: the share of questions filled, or "unknown" while Apply
// hasn't counted them (it counts them when a fill pauses or ends) or checks the answers. Never a made-up share.
export const bar = (job: Job): number | "unknown" => (job.progress === undefined ? "unknown" : job.progress);

// + Add jobs (the queue screen again): whenever no run is going, in a window that can start one. Never during a run:
// the queue screen starts runs, and Find jobs is the way to add to one (findsJobs).
export const addsJobs = (v: View, canStart: boolean) => canStart && !v.running;

// Find jobs: in a window that can start a run and read the student's matches, during a run too. A pick then joins
// the run going (app_window.Bridge.start), as `apply app <link>` does: a run started from links lasts till its last
// form closes, often hours, and Find jobs was out of reach all that time.
export const findsJobs = (canStart: boolean, canMatch: boolean) => canStart && canMatch;

// What Find jobs says of its picks once a run is going: how many joined it, and how many it couldn't take, which wait
// for it to end (they are on the Queue tab, with their Remove).
export const joinedWords = ({ added = 0, later = 0 }: { added?: number; later?: number }) =>
  [added > 0 && `Added ${plural(added, "job")} to this run.`, later > 0 && `${plural(later, "job starts", "jobs start")} when this run ends. See Auto Apply's Queue.`].filter(Boolean).join(" ");

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

// The open-form cap reached (rehearsal.OPEN_FORMS): nothing fills, jobs wait, and the to-dos fill every slot.
function fullAt(state: ApplyState, jobs: Job[]): number | undefined {
  const cap = state.run?.open_forms;
  const working = jobs.some((j) => j.status === "filling" || j.status === "checking");
  return cap && (state.run?.queued ?? 0) > 0 && !working && jobs.filter((j) => j.ask).length >= cap ? cap : undefined;
}

// The run's count under the heading: "3 of 10 done · 2 need you · 4 filling · 1 waiting". Only this run's jobs count:
// the applications from earlier runs (Tracker rows) aren't in it. Empty when no run goes or it has no jobs.
export function runLine(v: View): string {
  const done = v.applied.filter((j) => j.source.from !== "tracker").length;
  const total = done + v.todo.length + v.working.length + v.stopped.length + v.starting.length + v.queued;
  if (!v.running || !total) return "";
  return [
    `${done} of ${total} done`,
    v.todo.length && `${v.todo.length} ${v.todo.length === 1 ? "needs" : "need"} you`,
    v.working.length && `${v.working.length} filling`,
    v.starting.length && `${v.starting.length} starting`,
    v.queued && `${v.queued} waiting`,
    v.stopped.length && `${v.stopped.length} didn't go through`,
  ]
    .filter(Boolean)
    .join(" · ");
}

// A form being worked on, as its row says: "Filling · 6 min", or "Checking · 6 min".
export const working = (job: Job, now: number) => [job.status === "checking" ? "Checking" : "Filling", ago(job.since, now)].filter(Boolean).join(" · ");

// What each to-do asks, in a few plain words, for the "Needs you" list.
export const ASKS_IN_WORDS: Record<Ask, string> = {
  "sign-in": "Sign in needed",
  question: "Question for you",
  code: "Code needed",
  captcha: "Captcha to do",
  check: "Answer to check",
  approve: "Needs your OK",
  submit: "Ready to submit",
  finish: "Finish it yourself",
};

// How long ago `since` was, short: "just now", "12 min", "2 h 5 min". Empty when it isn't known.
export function ago(since: number | undefined, now: number): string {
  if (since === undefined) return "";
  const min = Math.max(0, Math.floor((now - since) / 60_000));
  if (min < 1) return "just now";
  return min < 60 ? `${min} min` : min % 60 ? `${Math.floor(min / 60)} h ${min % 60} min` : `${min / 60} h`;
}

// The to-do on top, told by its key: a new one that comes before it, or one that leaves, never puts another job's card
// under the student. Once it leaves itself, the one that took its place (`at`) shows.
export type Place = { key: string; at: number };
export function placeOf(todo: Job[], top: Place): number {
  const found = todo.findIndex((j) => j.key === top.key);
  return found >= 0 ? found : todo.length ? top.at % todo.length : 0;
}

export type Need = { key: string; company: string; role: string; words: string; at: number }; // at: its place in `todo`

// The "Needs you" list over the card: one row per to-do, forms ready to submit first, then the order of `todo`.
// Each says what it asks and how long it has waited: "Ready to submit · 12 min".
export function needsYou(todo: Job[], now: number): Need[] {
  const rows = todo.map((j, at) => {
    const waited = ago(j.since, now);
    return { key: j.key, company: j.company, role: j.role, words: ASKS_IN_WORDS[j.ask!] + (waited ? ` · ${waited}` : ""), at, ready: j.ask === "submit" };
  });
  return [...rows.filter((r) => r.ready), ...rows.filter((r) => !r.ready)].map(({ ready: _, ...row }) => row);
}

// One job on the Queue tab: what it is doing, and its posting's address when that is a web link.
// `letGo` and `remove` are what its Stop and its Remove name it by, when it has one; `job` is one with a form open, whose
// live view it opens.
// `opens` is what its button that opens its to-do on home says, for one that waits on the student. `note` is a line under
// its company: why it didn't go through, or that it waits for WorkIt's AI.
export type Listed = { note?: string; key: string; company: string; role: string; words: string; link?: string; letGo?: string; remove?: string; job?: Job; opens?: string; source: LogoFields };

// A link the page may show: a web address only, since a run takes whatever link it is given.
const web = (...links: (string | undefined)[]) => links.find((link) => /^https?:\/\/\S+$/i.test(link ?? ""));

// The Queue tab's groups (progress.tsx). Filling: the forms being filled or checked. Needs You: those waiting on the student for an answer
// or a fix, as home orders them. Ready to Submit: those filled and checked, which only want a look and Submit. Queued: the jobs a Start just took, then the run's jobs not started yet, which start by themselves, then
// those that wait for the run to end, then the rest of the student's Auto Apply queue on WorkIt (`queue`), which they start. A queued job this
// run has had already is told by its jobKey, so it never shows twice, whatever form of its link the run was given; one
// that was sent shows on Applied instead.
// Stopped: this run's jobs that didn't go through, each with why. With none of them here, the Queue said "Nothing Queued
// Yet" over a failure, as if the job were gone (KAN-860).
export function inProgress(v: View, queue: Queued[], now: number): { filling: Listed[]; needs: Listed[]; ready: Listed[]; stopped: Listed[]; queued: Listed[] } {
  const row = (j: Job, words: string): Listed => ({ key: j.key, company: j.company, role: j.role, words, link: web(j.source.posting_url, j.source.link), letGo: j.letGo, job: j.letGo || j.held ? j : undefined, source: j.source });
  const asks = (j: Job) => [ASKS_IN_WORDS[j.ask!], ago(j.since, now)].filter(Boolean).join(" · ");
  // A form Apply is sending, or typing the emailed code into, offers no button: the next step is Apply's (the review).
  const busy = (j: Job) => !!(j.source.submitting || j.source.sending || j.source.coding);
  const had = new Set([...[...v.working, ...v.todo, ...v.applied, ...v.stopped].flatMap((j) => [j.source.link ?? "", j.source.posting_url ?? ""]), ...v.over, ...[...v.starting, ...v.waiting, ...v.later].map((w) => w.link)].map(jobKey));
  const waiting = (w: Waits, words: string): Listed => ({ key: w.link, company: w.company, role: w.role, words, link: web(w.link), remove: w.link, source: w.source });
  return {
    filling: v.working.map((j) => ({ ...row(j, working(j, now)), note: j.waits ? j.step : undefined })),
    stopped: v.stopped.filter((j) => j.source.from !== "tracker").map((j) => ({ ...row(j, j.reason ?? ""), note: j.reason, opens: "See Why" })),
    // A question shows itself on its card, so the student sees what is asked before opening it. The button's words
    // (2026-12-02, the user's picks): Fix for anything else held for the student, Review and Submit for a form ready
    // to send; "See what it needs" said nothing a student could act on.
    needs: v.todo.filter((j) => j.ask !== "submit").map((j) => ({ ...row(j, (j.ask === "question" && j.source.questions?.[0]) || asks(j)), opens: busy(j) ? undefined : opensFor(j) })),
    ready: v.todo.filter((j) => j.ask === "submit").map((j) => ({ ...row(j, asks(j)), opens: busy(j) ? undefined : "Review and Submit" })),
    queued: [
      ...v.starting.map((w) => ({ ...waiting(w, "Starting…"), remove: undefined, note: "Starting…" })),
      ...v.waiting.map((w) => waiting(w, "Waiting to start")),
      ...v.later.map((w) => waiting(w, "Starts when this run ends")),
      ...queue
        .filter((q) => !had.has(jobKey(q.url)))
        .map((q) => ({ key: `queue ${q.url}`, company: q.company || site(q.url), role: q.title ?? "", words: "In your WorkIt queue", link: web(q.url), source: q })),
    ],
  };
}

// A held form's button says what the student does, and how much where the page knows it (2026-12-03, the user's
// call): "Needs You" is the group's and the step's to say, never the button's, which names an act. Before, every one
// read Fix or Answer, and a student could not tell a captcha from a field before opening it.
export function opensFor(j: Job): string {
  const n = Math.max(1, j.source.questions?.length ?? 0);
  switch (j.ask) {
    case "question":
      return `Answer ${n} ${n === 1 ? "Question" : "Questions"}`;
    case "captcha":
      return "Solve the Captcha";
    case "sign-in":
      return "Sign In";
    case "code":
      return "Enter the Code";
    case "check":
      return "Check an Answer";
    default:
      return "Fix";
  }
}

// Whether any job is in work or still to start: the page never says all is done while one is.
export const inWork = (v: View) => v.working.length + v.starting.length + v.waiting.length + v.later.length + v.queued > 0;

// The page's heading: what the student should do now, in a few words. Questions count one by one, since a job
// asks each on its own card.
export function headline(v: View): string {
  const n = v.todo.length;
  if (!n && inWork(v)) return "We're on it";
  if (!n) return v.stopped.length ? `${plural(v.stopped.length, "application")} didn't go through` : "You're all caught up";
  if (v.todo.every((j) => j.ask === "question")) {
    const asked = v.todo.reduce((sum, j) => sum + Math.max(1, j.source.questions?.length ?? 0), 0);
    return `${plural(asked, "quick question")} for you`;
  }
  if (v.todo.every((j) => j.ask === "submit")) return `${plural(n, "application")} ready to submit`;
  return `${plural(n, "thing")} for you to do`;
}

// The share of the run's submitted jobs worth a line once nothing is left to do: those this run submitted, not the
// student's earlier ones from WorkIt's tracker. "" when there are none.
export function submittedLine(v: Pick<View, "applied">): string {
  const n = v.applied.filter((j) => j.source.from !== "tracker").length;
  return n ? `${plural(n, "application")} submitted this run.` : "";
}

// Whether a form's live view takes the student's clicks and keys (Fix here): one held for them, but for a captcha, which
// takes no relayed click. Any other is only watched.
export const fixes = (job: Job) => !!job.held && job.ask !== "captcha";

// The live view's lines (live.tsx).
export const LIVE_OPENING = "Opening the form…";
export const NO_FORM_OPEN = "No form is open for this one.";
export const LIVE_WATCH = "Just watching. WorkIt is filling this form.";
export const LIVE_CAPTCHA = "This form has a captcha. Open it in Chrome and do it there: only you can.";
export const LIVE_FIX = "Click and type in the form. Nothing is sent unless you press the form's own Submit.";
export const LIVE_NOT_SENT = "Nothing is sent unless you press the form's own Submit.";
// How long the live view waits for a form's first screen before it says none came (KAN-860). Chrome draws no picture of
// a window the desktop doesn't show, as Sway does to one on another workspace, and WorkIt can't tell that from a slow
// start: the line says what the student can do, and a screen that comes later still shows.
export const SCREEN_LATE_MS = 5000;
const NO_SCREEN = "WorkIt can't show a picture of this form right now. On some computers it never can.";

// A to-do the student answers on its own card, not on the form, as the live view says it.
const WAITS: Partial<Record<Ask, string>> = {
  question: "needs an answer from you.",
  "sign-in": "needs you to sign in.",
  code: "needs the code it sent you.",
};

// What the live view says over a form (live.tsx): its line, the button that leads to what waits on the student, if any,
// and what stands in place of a picture that hasn't come (`late`: SCREEN_LATE_MS passed). It said "Click and type in the
// form" over a blank view, of a form that had stopped for a question (KAN-860).
export function liveSays(job: Job, seen: boolean, late: boolean): { line: string; answer?: string; blank: string } {
  const control = fixes(job);
  const waits = job.ask && WAITS[job.ask];
  const line = waits ? `${job.company || "This form"} ${waits}`
    : job.ask === "captcha" ? LIVE_CAPTCHA
    : !control ? LIVE_WATCH
    : seen ? LIVE_FIX : LIVE_NOT_SENT;
  const next = job.held || job.ask === "captcha" ? "Open it in Chrome to see it." : "WorkIt is still filling it, and will ask here if it needs you.";
  return { line, answer: waits ? opensFor(job) : undefined, blank: late ? `${NO_SCREEN} ${next}` : WAITING_FOR_SCREEN };
}

export const LIVE_SLOW = "This view is slow. For a smooth one, turn on WorkIt in System Settings, Privacy & Security, Screen & System Audio Recording. Then open the app again.";
// Asked before a form is closed whose Submit the job site never confirmed.
export const MAYBE_SENT = "You pressed Submit on this one, and the job site never confirmed it. It may have been sent. Close its form?";

export const WAITING_FOR_SCREEN = "Waiting for the form's screen… It can take a minute the first time.";

const clock = (d: Date) => d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });

const pausedAt = (resets: Date, at: (resets: Date) => string) => `You've reached today's limit, so applying is paused. It starts again at ${at(resets)}.`;

// The share of today's Usage cap used, 0 to 100, for the usage bar (Usage): never a token count, which means nothing
// to a student. Rounded down, so it says 100% and turns amber at 80% only once `limit` says so too: rounded, 79,700
// of 80,000 read "100% used" while forms still filled. A cap of 0 is a cap reached.
export const usedShare = (usage: Usage) => (usage.cap > 0 ? Math.min(100, Math.floor((usage.used / usage.cap) * 100)) : 100);

// What is left of today's AI, in words (2026-12-02). The Usage popover shows the share used as a number since
// 2026-12-03 (the user's call); these words stay for the places that say it in a sentence.
export function leftWords(usage: Usage): string {
  const left = 100 - usedShare(usage);
  if (left <= 0) return "none left today";
  if (left <= 20) return "a little left"; // from 80% used, where the ring turns amber and `limit` speaks
  if (left < 40) return "less than half left";
  if (left < 60) return "about half left";
  if (left < 90) return "most of it left";
  return "nearly all of it left";
}
// When today's usage starts again, for the Usage popover's top right (app.tsx's UsageMeter), in the student's own time.
export const resetWords = (usage: Usage, at: (resets: Date) => string = clock) => `Resets at ${at(new Date(usage.resets_at))}`;

// What the Usage popover says happens at the limit (the user's words, 2026-12-03: "forms still fill" meant little; the
// point is that WorkIt still autofills).
export const AT_THE_LIMIT = "At the limit, WorkIt still autofills your forms, but WorkIt AI stops writing and checking your answers.";

export const usageWords = (usage: Usage, at: (resets: Date) => string = clock) => {
  const left = leftWords(usage);
  return `${left[0].toUpperCase()}${left.slice(1)}. It starts again at ${at(new Date(usage.resets_at))}.`;
};

// Today's model use against the Usage cap, in words beside the bar: from 80% of it, and nothing at the cap, where forms
// fill on without AI (`aiUp`). A developer's run paused at Claude's own limit says so, and when it goes on.
export function limit(usage: Usage | null, at: (resets: Date) => string = clock, run?: Run): string {
  if (run?.paused && run.paused_until) return pausedAt(new Date(run.paused_until), at);
  return usage && usage.used < usage.cap && usage.used >= usage.cap * 0.8 ? "You're close to today's limit." : "";
}

// The Queue tab's warning: today's use is at the Usage cap, so forms fill without AI now. Only while it is: it went on
// after the reset while a form filled so waited, which read as a limit that never reset (KAN-977). That form says so
// on its own Submit card (AI_OFF).
export const AI_UP = "Your WorkIt AI usage is up. Form answers are not checked or filled by WorkIt AI, you should review them for accuracy.";
export const aiUp = (usage: Usage | null) => !!usage && usage.used >= usage.cap;

// What Start runs: the queue's ticked jobs, then the pasted link if it is one and isn't ticked already.
export function chosen(queue: Queued[], ticked: boolean[], pasted: string): string[] {
  const links = queue.filter((_, i) => ticked[i]).map((q) => q.url);
  const link = pasted.trim();
  return /^https?:\/\/\S+$/.test(link) && !links.includes(link) ? [...links, link] : links;
}

export const startWords = (n: number) => (n ? `Start applying to ${plural(n, "job")}` : "Start applying");

// How long "Starting N applications…" waits for the run's board before it asks Apply whether the run is going.
export const STARTING_WAIT = 30_000;

// Why a run whose board never showed didn't start, from app_window.Bridge.status() (or its failure): "" while it
// is still going, so the page keeps waiting; else the line under Start, with the queue back.
export function notStarted(status: { running: boolean; said: string } | Error): string {
  if (status instanceof Error) return "Your applications didn't start. Press Start to try again.";
  if (status.running) return "";
  return status.said ? said(status.said) : "Your applications didn't start. Press Start to try again.";
}

// Whether a refused or stopped run's line (`said`) says Google Chrome is missing: the one thing a run can't go without,
// so the page asks for it in a notice with Download Chrome (ui.tsx's ChromeNotice), not in a plain line.
export const chromeMissing = (line: string) => /^Google Chrome isn't installed/.test(line);
// Whether it says the general job-site password is missing (accounts_tab.NO_GENERAL_YET): Set Password goes beside it.
export const passwordMissing = (line: string) => /^Auto Apply needs your general job-site password/.test(line);
export const CHROME_DOWNLOAD = "https://www.google.com/chrome/";

// The line over the paste box: why there is no queue to tick. Nothing while it is read, or once it lists jobs.
export function queueNote(queue: Queued[] | Error | null): string {
  if (queue instanceof Error) return queue.message;
  return queue?.length === 0 ? "Your Auto Apply queue on WorkIt is empty. Add jobs to it on WorkIt, or paste a job's link below." : "";
}

// How a question is answered on the card: buttons for a few options, a dropdown beyond, boxes to tick for
// pick-all-that-apply, a file picker, or a box to type in.
export type Form = "buttons" | "dropdown" | "checks" | "file" | "text";

export type Asked = { question: string; form: Form; options: string[]; optional: boolean; planned: string; untaken?: boolean };

// The job's next question, skipping those the student answered already (`done`), which Apply drops a moment later.
export function asking(source: Shown, done: string[]): Asked | undefined {
  const question = source.questions?.find((q) => !done.includes(q));
  if (question === undefined) return undefined;
  const choice = source.choices?.[question];
  const options = choice?.kind === "file" ? [] : (choice?.options ?? []);
  const form: Form =
    choice?.kind === "file" ? "file" : !options.length ? "text" : choice?.kind === "multi_select" ? "checks" : options.length > 4 ? "dropdown" : "buttons";
  return { question, form, options, optional: source.required?.[question] === false, planned: source.planned?.[question] ?? "", ...(source.untaken?.includes(question) && { untaken: true }) };
}

// Over a question asked again because the form wouldn't take its answer.
export const UNTAKEN = "The form didn't take this answer. Change it and save again, or type it on the form yourself.";

// What the card says becomes of an answer: an Essay fact's (apply.essays.ASK) is kept for that application's essay
// alone and never saved, so it is never "every application that asks" (2026-11-26); nor is one in `here`, kept for this
// form alone (what AI would have written but for the usage limit, a bare date).
export const ESSAY_FACT = "Essay fact: ";
export const reuse = (question: string, here: string[] = []) =>
  question.startsWith(ESSAY_FACT)
    ? "We use this for this application's essay only."
    : here.includes(question)
      ? "We use this for this application only."
      : "You answer this once. We'll use it on every application that asks.";

// What /answer gets for the options picked: several joined by "; " in the form's order, as the Answer cell holds them.
export const answerOf = (asked: Asked, picks: string[]) => asked.options.filter((o) => picks.includes(o)).join("; ");

// The to-do card's keys: 1 to 9 pick an option, Enter saves, S skips the to-do. None while the student types in a
// box, or with Cmd, Ctrl or Alt held (the window's own shortcuts). Enter on a focused button is that button's.
export type Key = { pick: number } | "save" | "skip" | null;

const TICKS = ["checkbox", "radio", "button", "submit", "file"];

export function shortcut(e: { key: string; tag: string; type?: string; editable?: boolean; mods?: boolean }, options: number): Key {
  const typing = e.editable || e.tag === "TEXTAREA" || e.tag === "SELECT" || (e.tag === "INPUT" && !TICKS.includes(e.type ?? "text"));
  if (typing || e.mods) return null;
  if (/^[1-9]$/.test(e.key)) return Number(e.key) <= options ? { pick: Number(e.key) - 1 } : null;
  if (e.key === "Enter") return e.tag === "BUTTON" ? null : "save";
  return e.key.toLowerCase() === "s" ? "skip" : null;
}

// In the to-do card's answer box, Enter saves and Shift+Enter starts a new line (KAN-1064), as a chat box does. An
// Enter that picks a word while the student composes one (an IME) is the composer's: the Mac's WebKit sends it after
// the word is taken, with isComposing false and keyCode 229 (as live-view.ts's `typed` reads it).
export const sends = (e: { key: string; shiftKey: boolean; isComposing?: boolean; keyCode?: number }) =>
  e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229;
