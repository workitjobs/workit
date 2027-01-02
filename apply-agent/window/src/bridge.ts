// How the window talks to Apply (the bridge contract in spec KAN-867).
// - routes: the Apply window's existing routes, through plain fetch with the window's token. In WorkIt Auto Apply's
//   window, app_window.SHIM carries each fetch to Dashboard.respond, with no port; a window
//   dashboard.py serves gets the same calls over its own address.
// - app methods: app_window.Bridge's js_api methods (queue, applied, matches and its filters, start, status, update, usage, account, settings_state and what
//   Settings changes, legal, open_workit, review_report, send_report, and the developer to-do tracker's todos, scan_todos, mark_todo), used only when the window has them.
//   A Developer checkout's window has none, so the page shows the run as it is.
// There is no pretend Apply: the page runs only in Apply's window, and is tested there (`uv run apply app`). A mock
// gave a second way to test that never met the real Apply, and its fixtures shipped in every app's page (2026-11-28).
import type { NotificationList } from "../../../frontend/src/shared-ui/notification-items.ts";
import type { ApplyState, QueuedJob } from "./apply.ts";
import type { BankView } from "./bank.ts";
import type { List } from "./find-view.ts";
import { said } from "./words.ts";

export type Upload = { name: string; data: string }; // a file's name and its bytes in base64
export type Queued = QueuedJob & { url: string }; // a job in the student's Auto Apply queue on WorkIt
export type AppliedJob = Queued & { applied_at?: string | null }; // one the student applied to, on WorkIt
// One job of the Queue tab (app_window.Bridge.up_next): its WorkIt id, its match score, when it was queued, whether its
// posting is open, and the sent resume the student picked for it (null: the run picks).
// It carries the Jobs page card's details too (Match), for the Queue's card to show them.
export type UpNext = Match & { match: number | null; added_at: string | null; open: boolean; resume: string | null };
// One of Find jobs' jobs (app_window.Bridge.matches): a job as the queue names it, with what its card shows.
export type Match = Queued & {
  id: string;
  page: string; // its page on WorkIt's website
  auto_apply: boolean; // Auto Apply fills its form
  applied?: boolean; // sent, though WorkIt hasn't taken the record of it yet
  match?: number | null;
  highlights?: { text: string; detail?: string | null; met: boolean }[] | null;
  location?: string | null;
  location_label?: string | null;
  work_style?: "onsite" | "hybrid" | "remote" | null;
  job_type?: string | null;
  experience_level?: "student" | "new_grad" | "experienced" | null;
  salary?: number | null;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_period?: string | null;
  min_years_experience?: number | null;
  start_term?: string | null;
  posted_at?: string | null;
};
// One job's page, for Find jobs' Split View (app_window.Bridge.job): the website's job page's text, what the job asks
// for (Key Requirements) and WorkIt's notes on its company (the Company tab), each empty when WorkIt has none.
export type Requirement = { kind: string; summary: string | null; evidence: string; importance: "required" | "preferred" | "stated" };
export type JobDetail = {
  description: string | null;
  min_years_experience: number | null;
  requirements: Requirement[];
  company: { website: string | null; facts: { category: string; fact: string; url: string }[] } | null;
};
// A page of Find jobs. `empty_bank`: nothing to score against, so Best Match is the newest first.
export type MatchPage = { jobs: Match[]; more: boolean; empty_bank: boolean };
// The Jobs page's filters Find jobs passes on, each a list of the values the website's own URL carries.
export type FilterName =
  | "q" | "location" | "work_style" | "role" | "custom_role" | "experience" | "job_type" | "posted_within"
  | "min_pay" | "max_pay" | "pay_per" | "start_term" | "visa" | "auto_apply";
export type Filters = Partial<Record<FilterName, string[]>>;
export type Sort = "match" | "newest";
// What Find jobs keeps when the window loads its page again, as a run starts or ends: what narrows its list, the picks
// and the ids of the jobs hidden. find_kept gives `lists` too: the lists keep_list kept, each by its key, oldest first.
export type FindKept = { filters: Filters; sort: Sort; picked: Match[]; hidden: string[] };
// The student's default saved filter, as WorkIt holds it (backend/app/schemas/saved_filters.py, KAN-1104).
export type SavedFilters = Partial<Record<"location" | "work_style" | "role" | "custom_role" | "experience" | "job_type" | "start_term", string[]>> & {
  min_pay?: number | null;
  max_pay?: number | null;
  pay_per?: "hour" | "year";
  visa?: string | null;
};
// What the filters that WorkIt fills offer: places by code, roles and seasons by value.
export type FilterOptions = { locations: { code: string; label: string }[]; roles: { value: string; label: string }[]; start_terms: { value: string }[] };
// A press, a key, text, a pick or files over a form's live view (dashboard.Frames.input), and what its page answers: the
// choices of a list it opened, or the text selected on it.
type At = { x: number; y: number; w: number; h: number };
export type Input =
  | ({ type: "down" | "up"; button: string; clicks: number } & At)
  | ({ type: "move" } & At)
  | ({ type: "wheel"; dx: number; dy: number } & At)
  | { type: "key"; key: string; modifiers?: string[] }
  | { type: "text"; text: string }
  | { type: "choose"; index: number }
  | { type: "copy" }
  | { type: "front" } // its tab comes forward in its Worker, so its screen is live
  | { type: "files"; files: Upload[] };
export type Replied = { menu?: { options: { label: string; disabled?: boolean }[]; selected: number }; text?: string };
export type Frame = { tile: number; number: number; jpeg: string }; // one screen of a form being filled
export type Who = { name: string; email: string }; // who is signed in (app_window.Bridge.account)
// Auto Apply's Job-Site Accounts tab (app_window.Bridge.accounts, KAN-1005): each account, with the email it signs in with and
// no password, whether the student chose a password for new accounts, the rule that password keeps (accounts.RULE),
// and the email they chose for new accounts (null: the profile's).
export type JobSiteAccount = { company: string; site: string; login: string; created: string };
export type JobSiteAccounts = { accounts: JobSiteAccount[]; chosen: boolean; rule: string; email?: string | null };
// Settings (app_window.Bridge.settings_state): the Worker count (0 is Automatic, which is `automatic` here), the Safety
// level, and what each level does: `differences`' rows are what a form asks, its examples, then each level's cell.
export type SettingsState = {
  workers: number;
  automatic: number;
  safety: string;
  levels: Record<string, string>;
  summaries?: Record<string, string>; // each level in one line (safety.SUMMARIES), for the rail's Mode menu
  differences: string[][];
  always: string[];
  claude?: { best: boolean; login: string; dropped?: string | null }; // `apply app --max-plan` only
};
// The Privacy Notice (HTML), the license's text, and whether this copy holds the third-party notices.
export type Legal = { privacy: string; license: string; notices: boolean };
// Linux's app, which the package manager updates (apply.version_check): what to do in words, and the command they name.
export type Update = { kind?: "ready" | "required" | "restart"; words?: string; command?: string };
export type Usage = { used: number; cap: number; resets_at: string }; // model tokens today, and when the count resets

// The application to-do tracker (developer only, apply.todos): one thing the student's mail asks them to do for an
// application, by its mail thread (`id`), and what the last scan of their mail did.
export type Todo = {
  id: string;
  kind: "assessment" | "form" | "questionnaire" | "interview" | "account" | "documents" | "offer";
  kind_label: string;
  company: string;
  role: string;
  due: string | null; // YYYY-MM-DD
  link: string | null; // listed only: the page never opens it by itself
  status: "open" | "done" | "dismissed";
  by: "rules" | "model";
  source: { sender: string; subject: string; arrived: string; url: string | null };
};
export type TodoScan = { read: number; added: number; updated: number; by_model: number; model: string; errors: string[]; at?: string };
// todos(): {enabled: false} (thrown as its error) while the developer flag is off.
export type Todos = { enabled: boolean; todos: Todo[]; scan: TodoScan | null; scanning: boolean };

// app_window.Bridge's app methods. Each is there only when the window gives it.
export type App = Partial<{
  queue(): Promise<Queued[]>;
  up_next(): Promise<UpNext[]>; // the Queue tab's jobs, as the website's Up Next reads them
  dequeue(jobId: string, queued?: boolean): Promise<unknown>; // Remove From Queue; `queued`: its Undo
  applied(): Promise<AppliedJob[]>;
  matches(filters: Filters, sort: Sort, offset: number, size: number): Promise<MatchPage>; // a page of Find jobs
  find_kept(): Promise<Partial<FindKept & { lists: [string, List][] }>>; // what Find jobs last kept, over a load of the window's page
  keep_find(kept: FindKept): Promise<unknown>;
  keep_list(key: string, list: List | null): Promise<unknown>; // one of Find jobs' lists, by its listKey; null takes it out
  stages(): Promise<Record<string, string>>; // each of the student's applications on WorkIt: its stage, by job id
  // Save a job on WorkIt, or take it out of saved (the website's bookmark): {stage}, {}, or {error}.
  save_job(jobId: string, saved: boolean): Promise<{ stage?: string; error?: string }>;
  job(jobId: string): Promise<JobDetail>; // one job's page, for Split View
  saved_filters(): Promise<SavedFilters>;
  filter_options(): Promise<FilterOptions>;
  count_matches(filters: Filters): Promise<{ jobs: number }>;
  // Each form's screen newer than the number `seen` has for its tile, as a JPEG: what a Worker's Chrome shows.
  frames(seen: Record<number, number>, tile?: number): Promise<Frame[]>; // `tile`: only that one's
  // During a run the links join it instead (Find jobs beside a run): how many did, and how many wait for it to end.
  start(links: string[]): Promise<{ added?: number; later?: number }>;
  status(): Promise<{ running: boolean; said: string; unready?: string }>; // `unready`: why no run can start yet
  update(): Promise<Update>; // {} off Linux, and when there is nothing to do
  usage(): Promise<Usage>;
  account(): Promise<Who>;
  // The top bar's bell, as the website's: WorkIt's notifications as they come (rows by the shared notificationItems),
  // and those rows read (`ids`), or every one.
  notifications(): Promise<NotificationList>;
  read_notifications(ids?: string[]): Promise<unknown>;
  photo(): Promise<string | null>; // their photo as a data: URI, or null for initials
  // Settings (settings.tsx): what it shows, each change as it is made, and what its buttons do.
  settings_state(): Promise<SettingsState>;
  set_workers(count: number): Promise<unknown>; // 0: Automatic
  set_safety_level(level: string): Promise<unknown>;
  set_best_model(on: boolean): Promise<unknown>;
  // Write optional cover letters (KAN-1075): kept on WorkIt, not with the rest, so the website's Settings shows the same.
  cover_letters(): Promise<{ on: boolean }>;
  set_cover_letters(on: boolean): Promise<{ on: boolean }>;
  legal(): Promise<Legal>;
  open_legal(page: "terms" | "privacy" | "notices"): Promise<boolean>;
  // A page of WorkIt's website in the student's own browser: its home (Open WorkIt), or where an empty experience bank
  // fills (Find jobs). False: it opened nothing.
  // A page of WorkIt's website in the browser: one the window has no page for (app_window.WORKIT_PAGES); any other opens
  // nothing (false).
  open_workit(page: string): Promise<boolean>;
  // The website's own page at `path` in the page area, in a web view of its own that can't reach this bridge (D36,
  // apply/site_view.py). False: the window has none (a Developer checkout's APPLY_SITE_VIEW), so open it in the browser.
  show_site(path: string): Promise<boolean>;
  // Fetch the website's page at `path` ahead of a press of its rail row (the pointer rests on it), through the page's own
  // router (site_view.py's HOOK). False: no website page is in the web view yet, or `path` is no path. Nothing shows.
  prefetch_site(path: string): Promise<boolean>;
  hide_site(): Promise<unknown>; // the page area shows the window's own page again
  cover_site(on: boolean): Promise<unknown>; // the window's page over the website's while a menu or popover of its is open
  // The Job-Site Accounts tab (KAN-1005): the passwords are in an encrypted file on this Mac, so this is the student's
  // one way to see one, copy it, or put in one they changed on the site. A password comes only to this page. No Open
  // sign-in page: the app's window knows no posting of the account, and a Workday site's front page is blank. Each
  // account signs in with its own email; new ones with the profile's, or the one chosen here (choose_email, "": the
  // profile's again). add_account lists one the student has already, from a link to a job on its site.
  accounts(): Promise<JobSiteAccounts>;
  account_password(site: string): Promise<{ password: string }>;
  change_password(site: string, password: string): Promise<{ said: string }>;
  general_password(): Promise<{ password: string }>; // the general job-site password, for Job-Site Sign-Up's Show
  choose_password(password: string): Promise<{ said: string }>;
  change_email(site: string, email: string): Promise<{ said: string }>;
  choose_email(email: string): Promise<{ said: string }>;
  add_account(link: string, email: string, password: string): Promise<{ said: string }>;
  sign_out(): Promise<{ said?: string }>; // the window then shows the sign-in page
  remove_data(): Promise<{ said?: string }>;
  // A job's posting in the student's own browser: only a link a tile or item of this run lists. False: it opened nothing.
  open_posting(url: string): Promise<boolean>;
  // Report a problem, with one Application or none (its id "") (D26): what the report holds, a line each; then Send Report sends that
  // same report, named by the same id.
  review_report(category: string, note: string, contact_ok: boolean, application_id: string, include: boolean): Promise<{ parts: string[] }>;
  send_report(application_id: string): Promise<{ said: string }>;
  // The application to-do tracker: refused (thrown) while its developer flag is off.
  todos(): Promise<Todos>;
  scan_todos(): Promise<{ scanning: boolean }>;
  mark_todo(id: string, status: Todo["status"]): Promise<{ todo: Todo }>;
}>;

export type Bridge = {
  watch(on: (state: ApplyState) => void, lost?: () => void): () => void; // lost: /state got no answer this time
  answer(id: string, question: string, answer: string | Upload): Promise<void>;
  approve(id: string, essays?: string[]): Promise<void>;
  open(worker: number): Promise<void>; // bring that form's Chrome window forward
  input(worker: number, event: Input): Promise<Replied | null>; // the student's own press or key, on that form's page
  fillAgain(id: string): Promise<void>;
  letGo(id: string): Promise<void>; // Stop, or Not applying to this one: its form, filling or held, closes unsubmitted
  // Write It Myself: WorkIt stops writing one question of a filling form ("tile-<k>"), and it waits for the student.
  writeMyself(id: string, question: string): Promise<void>;
  // Approve and submit: Apply presses the held form's Submit, once. `override`: Send anyway, past the Pre-submit
  // review's holds, for this reason (kept in the Record).
  submit(id: string, override?: string): Promise<void>;
  code(id: string, code: string): Promise<void>; // the code the job site emailed: Apply enters it and presses Submit
  cancelAuto(id: string): Promise<void>; // Cancel an Auto-submit countdown: the form waits for the student
  remove(link: string): Promise<void>; // take a job that hasn't started out of the run
  bank(): Promise<BankView>; // the Answer bank, as the Answers tab shows it (GET /answers)
  // One change to the Answer bank, sent to WorkIt (answers_tab.AnswersTab): the new view, or why WorkIt didn't save it.
  changeBank(edit: "save" | "add" | "review" | "delete", body: { question: string; answer?: string | string[] }): Promise<BankView>;
  // One change to a Needs you answer in the profile, sent to WorkIt (AnswersTab.save_answered, remove_answered).
  changeAnswered(edit: "save" | "delete", body: { question: string; answer?: string }): Promise<BankView>;
  app: Promise<App>; // never settles in a window with no app methods
};

declare global {
  interface Window {
    pywebview?: { api?: Record<string, (...args: unknown[]) => Promise<unknown>> };
    APPLY_TOKEN?: string; // the window's token, put in the page when it is served
    APPLY_WAITING?: "sign-in" | "sign-up"; // the connect screen starts at its wait: the browser's page is open already
    APPLY_OPENS?: "sign-up"; // the Apply window opens on Application Info's Job-Site Sign-Up (Bridge.go_on)
    APPLY_SCREEN?: "sign-in" | "first-run"; // the screen to draw in place of the Apply window (app_window.sign_in_page, first_run_page)
    REPORT_CATEGORIES?: Record<string, string>; // what a report can be about (apply.report.CATEGORIES), put in with it
  }
}

// Apply's refusal, in the student's words (words.ts).
const failed = (raw: unknown) => new Error(typeof raw === "string" && raw ? said(raw) : "Apply didn't take that.");
const UNANSWERED = "Apply didn't take that. Is it still running?";

// The app's answer, or its {error} as a thrown Error. A method that broke (a Python exception) says only that
// Apply didn't take it: its own words are for the log, not the student.
async function called<T>(method: (...args: unknown[]) => Promise<unknown>, ...args: unknown[]): Promise<T> {
  const got = (await method(...args).catch(() => {
    throw failed("");
  })) as { error?: string } | T;
  if (got && typeof got === "object" && "error" in got) throw failed(got.error);
  return got as T;
}

export const NAMES = ["queue", "up_next", "dequeue", "applied", "matches", "find_kept", "keep_find", "keep_list", "stages", "save_job", "job", "saved_filters", "filter_options", "count_matches", "frames", "start", "status", "update", "usage", "account", "notifications", "read_notifications", "photo", "settings_state", "set_workers", "set_safety_level", "set_best_model", "cover_letters", "set_cover_letters", "legal", "open_legal", "open_workit", "show_site", "prefetch_site", "hide_site", "cover_site", "accounts", "account_password", "change_password", "general_password", "choose_password", "change_email", "choose_email", "add_account", "sign_out", "remove_data", "open_posting", "review_report", "send_report", "todos", "scan_todos", "mark_todo"] as const;

// On GTK pywebview makes an empty `api` in one script and fills it in a second one, and the page can run between the
// two (KAN-1092): an empty one is no answer yet, so the window waits for the event. Before, it stayed with no Jobs, no
// Settings and no account menu.
function appMethods(): Promise<App> {
  return new Promise((done) => {
    const found = () => {
      const api = window.pywebview?.api;
      const app: App = {};
      for (const name of NAMES) if (typeof api?.[name] === "function") Object.assign(app, { [name]: (...args: unknown[]) => called(api[name], ...args) });
      const any = Object.keys(app).length > 0;
      if (any) done(app);
      return any;
    };
    if (!found()) window.addEventListener("pywebviewready", found, { once: true });
  });
}

export function routes(token: string, app: Promise<App> = appMethods()): Bridge {
  const post = async <T = unknown>(path: string, body: unknown): Promise<T> => {
    const reply = await fetch(path, {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "Content-Type": "application/json", "X-Apply-Token": token },
    }).catch(() => {
      throw new Error(UNANSWERED); // no answer at all: Apply stopped, or is restarting
    });
    if (!reply.ok) throw failed(((await reply.json().catch(() => ({}))) as { error?: string }).error);
    return reply.json().catch(() => null) as Promise<T>;
  };
  return {
    watch(on, lost) {
      let stop = false;
      const tick = async () => {
        try {
          // front=1: the student is looking, so Apply sends no notice of what the window already shows.
          const reply = await fetch(`/state${document.hasFocus() ? "?front=1" : ""}`);
          if (!reply.ok) throw new Error(`/state: ${reply.status}`);
          const state = await reply.json();
          if (!stop) on(state);
        } catch {
          if (!stop) lost?.(); // Apply stopped or restarting: the next tick tries again
        }
        if (!stop) setTimeout(tick, 1000);
      };
      tick();
      return () => void (stop = true);
    },
    answer: (id, question, answer) => post("/answer", typeof answer === "string" ? { id, question, answer } : { id, question, answer: "", file: answer }),
    approve: (id, essays) => post("/approve", essays ? { id, essays } : { id }),
    open: (worker) => post(`/show/${worker}`, {}),
    input: (worker, event) => post<Replied | null>(`/input/${worker}`, event),
    fillAgain: (id) => post("/fill-again", { id }),
    letGo: (id) => post("/let-go", { id }),
    writeMyself: (id, question) => post("/write-myself", { id, question }),
    submit: (id, override) => post("/submit", override ? { id, override } : { id }),
    code: (id, code) => post("/code", { id, code }),
    cancelAuto: (id) => post("/auto-cancel", { id }),
    remove: (link) => post("/remove", { link }),
    bank: async () => {
      const reply = await fetch("/answers").catch(() => {
        throw new Error(UNANSWERED);
      });
      if (!reply.ok) throw failed(((await reply.json().catch(() => ({}))) as { error?: string }).error);
      return reply.json();
    },
    changeBank: (edit, body) => post<BankView>(`/answers/bank/${edit}`, body),
    changeAnswered: (edit, body) => post<BankView>(`/answers/answered/${edit}`, body),
    app,
  };
}

export async function connect(): Promise<Bridge> {
  if (window.APPLY_TOKEN) return routes(window.APPLY_TOKEN);
  throw new Error("This page runs only in the app's window. Start it with `uv run apply app`.");
}
