// The window: one screen that answers "what do I do now?".
import { ArrowClockwiseIcon, ArrowSquareOutIcon, BriefcaseIcon, CheckCircleIcon, CheckIcon, CheckSquareIcon, CursorClickIcon, type Icon, LightningIcon, ListChecksIcon, NotebookIcon, PlusIcon, XIcon } from "@phosphor-icons/react";
import { type ReactNode, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

import { AccountMenu } from "./account.tsx";
import type { ApplyState, Run } from "./apply.ts";
import { AnswersPage } from "./answers.tsx";
import type { App as AppMethods, Bridge, Queued, Usage, AppliedJob } from "./bridge.ts";
import { TodoCard, FocusFollows } from "./cards.tsx";
import { Find } from "./find.tsx";
import { LiveForm } from "./live.tsx";
import { Progress } from "./progress.tsx";
import { Report } from "./report.tsx";
import { topOnSwitch } from "./scroll.ts";
import { Mode, Settings, useSettings } from "./settings.tsx";
import { Todos } from "./todos.tsx";
import { Applied } from "./tracker.tsx";
import { Button, GLYPH, Logo, cx, pressed, useNow, ChromeNotice } from "./ui.tsx";
import { type Job, type Place, type View, type Waits, addsJobs, aiUp, fixes, findsJobs, joinedWords, bar, chosen, headline, limit, notStarted, queueNote, STARTING_WAIT, HOW_IT_WORKS, startWords, stopActions, submittedLine, usageLine, usedShare, view, needsYou, placeOf, runLine, working, appliedJobs, chromeMissing } from "./view.ts";
import { said } from "./words.ts";
import { WorkItLogo, WorkItMark } from "./workit-logo.tsx";

type Fail = (message: string) => void;
type Page = "home" | "progress" | "applied" | "add" | "find" | "answers" | "todos" | "settings";

export function App({ bridge }: { bridge: Bridge }) {
  const [state, setState] = useState<ApplyState | null>(null);
  const [app, setApp] = useState<AppMethods>({});
  const [picked, setPage] = useState<Page | null>(null); // none yet: the first page
  const [openAt, setOpenAt] = useState(""); // the to-do Find jobs opened home at, by its key
  const [todosOn, setTodosOn] = useState(false); // the developer to-do tracker's flag is on (apply.todos)
  const [toast, setToast] = useState("");
  const [lost, setLost] = useState(false); // /state's last ask got no answer: Apply stopped, or is restarting
  useEffect(
    () =>
      bridge.watch(
        (s) => (setState(s), setLost(false)),
        () => setLost(true),
      ),
    [bridge],
  );
  useEffect(() => void bridge.app.then(setApp), [bridge]);
  // Its methods are always there; a window with the flag off refuses them, and shows no To-dos.
  useEffect(() => void app.todos?.().then((t) => setTodosOn(t.enabled), () => setTodosOn(false)), [app]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 5000);
    return () => clearTimeout(t);
  }, [toast]);
  const settings = useSettings(app, setToast, picked === "settings");
  const v = useMemo(() => state && view(state), [state]);
  const usage = useUsage(app, (v?.working ?? []).map((j) => j.key).join("\n"));
  // The form whose live view is open, by its job: kept here, not on its card, so a new to-do that takes the card's place
  // never closes it under the student's hands.
  const [looking, setLooking] = useState("");
  const looked = v && [...v.todo, ...v.working, ...v.stopped].find((j) => j.key === looking && (j.held || j.letGo)); // its form is open: filling, at a captcha, or held
  const look = app.frames && ((job: Job) => setLooking(job.key));
  useEffect(() => {
    if (!v || !looking || looked) return;
    const sent = v.applied.find((j) => j.key === looking);
    if (sent) setToast(`${sent.company}: submitted.`);
    setLooking(""); // sent, stopped, or its form closed
  }, [v, looking, looked]);
  // The live view brought its form's tab forward: the one being filled in the same Worker comes back once it closes, or
  // its screen stays as it was.
  const filling = useRef<Job[]>([]);
  filling.current = v?.working ?? [];
  useEffect(() => {
    if (looked) return () => filling.current.forEach((j) => j.worker !== undefined && bridge.input(j.worker, { type: "front" }).catch(() => {}));
  }, [looked?.key]);
  useEffect(() => {
    if (v) document.title = v.todo.length ? `WorkIt Auto Apply (${v.todo.length})` : "WorkIt Auto Apply";
  }, [v]);
  // The main page is Find jobs, where the window can read the student's matches. It is the first one, unless a run goes:
  // the window's page is loaded again as a run starts and ends.
  const main: Page = findsJobs(!!app.start, !!app.matches) ? "find" : "progress";
  const page = picked ?? (v?.running ? "progress" : main);
  // A run started from Find jobs or the queue: it shows on Apply now. Only as it starts: Find jobs stays open beside
  // a run going.
  const wasRunning = useRef(false);
  useEffect(() => {
    if (v?.running && !wasRunning.current && (picked === "add" || picked === "find")) setPage("progress");
    if (v) wasRunning.current = v.running;
  }, [v?.running, picked]);
  useEffect(() => void (page !== "home" && setOpenAt("")), [page]);
  // Each page opens at its top, never at the last page's scroll (scroll.ts). Before paint, so it never flashes.
  const [toTop] = useState(() => topOnSwitch(window));
  useLayoutEffect(() => toTop(page), [toTop, page]);
  if (!v) return <Connecting lost={lost} />;
  // No run going: the queue, when the window has one to show (app_window.Bridge's app methods).
  // Add jobs brings it back once there is something else to show.
  const first =
    !!app.queue &&
    page !== "progress" &&
    page !== "applied" &&
    page !== "answers" &&
    page !== "todos" &&
    page !== "settings" &&
    (page === "add" || page === "find" || (!v.todo.length && !v.working.length && !v.queued && !v.applied.length && !v.stopped.length));
  const add = () => setPage("add");
  // A job's to-do, on home: from its tile on Apply, or its card in Find jobs.
  const open = (key: string) => (setOpenAt(key), setPage("home"));
  // Find jobs (find.tsx) is where a student picks jobs, when the window can read their matches; the queue and a
  // pasted link stay a click away from it.
  const finds = !!app.matches && page !== "add";
  return (
    <div className="min-h-dvh">
      {/* Skip to Content comes first and shows only once focused, so a keyboard user steps past the top bar to the page.
          It moves the focus itself: the window's page has no address of its own for a #content to go to. */}
      {!looked && (
        <a
          href="#content"
          onClick={(e) => (e.preventDefault(), document.getElementById("content")?.focus())}
          className="sr-only rounded-control bg-panel text-label text-ink shadow-lift focus:not-sr-only focus:fixed focus:top-2 focus:left-(--lights) focus:z-50 focus:px-3 focus:py-2"
        >
          Skip to Content
        </a>
      )}
      {/* A form open over the page has every press and key: Tab never reaches a button behind it. */}
      {/* The window's one bar (title_bar.py): the Mac's buttons, then WorkIt's logo, and at its end the Safety level
          and the account. The pages are on the rail under it (2026-11-30, the user's call: the website's rail and its
          names, not tabs in the bar). The bar runs the window's whole width, since the Mac's buttons are on its line. */}
      <header inert={!!looked} className="sticky top-0 z-10 flex h-(--bar) items-center gap-3 bg-app/90 pr-5 pl-(--lights) inset-shadow-[0_-1px_0_var(--color-border)] backdrop-blur">
        {/* The lockup, as a Mac app shows itself (the user's pick of seven, 2026-12-01): the app's icon (WorkIt's figure in
            white on violet, as the Dock's icon), "Auto Apply" in Figtree, the face WorkIt's wordmark is drawn in, and
            under it "by" and WorkIt's logo. The product leads and the brand signs it: with the logo first and "Auto Apply"
            after it, beside it or past a hairline, it read as WorkIt's app on its Auto Apply page. */}
        <button aria-label="WorkIt Auto Apply: Home" className="flex cursor-pointer items-center gap-2.5 rounded-control" onClick={() => setPage(main)}>
          <span aria-hidden className="grid size-[30px] shrink-0 place-items-center rounded-[8px] bg-brand text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.25),0_1px_2px_rgb(40_20_90/0.3)]">
            <WorkItMark className="h-[15px]" />
          </span>
          <span className="flex flex-col items-start gap-1">
            <span className="font-brand text-[16px] leading-none font-bold tracking-[-0.01em] whitespace-nowrap text-ink">Auto Apply</span>
            <span className="flex items-center gap-1 text-[10.5px] leading-none text-ink-meta">
              by <WorkItLogo className="!h-[10px]" />
            </span>
          </span>
        </button>
        <div className="ml-auto flex items-center gap-3">
          <Mode app={app} settings={settings} />
          <AccountMenu app={app} settings={page === "settings"} onSettings={() => setPage("settings")} running={v.running} fail={setToast} />
        </div>
      </header>
      <div className="flex">
        {/* The website's rail (frontend/src/components/app-sidebar.tsx, variant "rail"; seeker-sidebar.tsx's names):
            88px, the width of the Mac's buttons above it, so the bar's logo and the rail start on one line. */}
        <aside inert={!!looked} className="sticky top-(--bar) h-[calc(100dvh-var(--bar))] w-22 shrink-0 overflow-y-auto border-r border-border bg-panel [scrollbar-width:none]">
          <nav aria-label="WorkIt Auto Apply">
            <Rail
              rows={[
                ...(findsJobs(!!app.start, !!app.matches) ? [{ key: "jobs", label: "Jobs", icon: BriefcaseIcon, on: first && finds, press: () => setPage("find") }] : []),
                { key: "auto", label: "Auto Apply", icon: LightningRoundedIcon, on: !(first && finds) && page !== "applied" && page !== "answers" && page !== "todos" && page !== "settings", press: () => setPage("progress"), badge: v.todo.length },
                ...(addsJobs(v, !!app.start) && !app.matches && !first ? [{ key: "add", label: "Add Jobs", icon: PlusIcon, press: add }] : []),
                ...(!first || app.applied ? [{ key: "tracker", label: "Tracker", icon: ListChecksIcon, on: page === "applied", press: () => setPage("applied") }] : []),
                { key: "answers", label: "Answers", icon: NotebookIcon, on: page === "answers", press: () => setPage("answers") },
                ...(todosOn ? [{ key: "todos", label: "To-dos", icon: CheckSquareIcon, on: page === "todos", press: () => setPage("todos") }] : []),
              ]}
            />
          </nav>
        </aside>
      {/* Every page fills the window, at one width. */}
      <main id="content" tabIndex={-1} inert={!!looked} className={cx("flex min-w-0 flex-1 flex-col px-6 pb-16 outline-none!", first && finds ? "pt-3" : "pt-10")}>
        <Limit usage={usage} run={state?.run} />
        {lost && (
          <p role="alert" className="mb-6 rounded-card border border-border bg-panel px-4 py-3 text-ink-meta">
            {NOT_RUNNING} This window shows what it last heard, and catches up once Apply is back.
          </p>
        )}
        {page === "answers" ? (
          <AnswersPage bridge={bridge} />
        ) : page === "todos" && todosOn ? (
          <Todos app={app} fail={setToast} />
        ) : page === "settings" ? (
          <Settings app={app} settings={settings} fail={setToast} />
        ) : page === "progress" ? (
          <Progress v={v} bridge={bridge} app={app} look={look} looking={!!looked} warn={aiUp(usage, v)} open={open} fail={setToast} add={findsJobs(!!app.start, !!app.matches) ? () => setPage("find") : app.queue && addsJobs(v, !!app.start) ? add : undefined} />
        ) : page === "applied" ? (
          <Applied jobs={v.applied} app={app} tracker={typeof state?.context?.tracker_url === "string" ? state.context.tracker_url : ""} find={findsJobs(!!app.start, !!app.matches) ? () => setPage("find") : undefined} />
        ) : first && finds ? (
          <Find app={app} v={v} open={open} queue={v.running ? undefined : add} joined={v.running ? (got) => setToast(joinedWords(got)) : undefined} />
        ) : first ? (
          <Start app={app} back={page === "add" ? () => setPage("progress") : undefined} />
        ) : (
          <Home v={v} openAt={openAt} bridge={bridge} app={app} look={look} fail={setToast} add={app.queue && addsJobs(v, !!app.start) ? add : undefined} applied={() => setPage("applied")} />
        )}
      </main>
      </div>
      {looked && app.frames && <LiveForm key={looked.key} job={looked} control={fixes(looked)} bridge={bridge} frames={app.frames} close={() => setLooking("")} fail={setToast} />}
      {toast && <div role="alert" className="rise fixed right-4 bottom-4 z-40 rounded-card bg-ink px-4 py-3 text-on-brand shadow-lift">{toast}</div>}
    </div>
  );
}

// The website's rail tile (app-sidebar.tsx's RAIL_BUTTON) with its icon line: the website draws each Phosphor glyph
// with a thin outline of its own colour (globals.css, KAN-365), lighter on the rail, about 1.7px at 24px; the window
// draws none elsewhere, so the rail sets it. The current tile is the rail's deeper lavender with a brand-ink name,
// never a filled glyph, and a hover the lighter one.
const RAIL_TILE =
  "flex h-16 w-full cursor-pointer flex-col items-center justify-center gap-1 rounded-control px-1 text-center text-note leading-3.5 font-medium transition-colors [&_svg]:size-6 [&_svg[viewBox='0_0_256_256']]:[stroke:currentColor] [&_svg[viewBox='0_0_256_256']]:[stroke-width:2] [&_svg[viewBox='0_0_256_256']]:[stroke-linejoin:round]";

// Auto Apply's mark on the website (custom-icons.tsx's LightningRoundedIcon): Phosphor's Lightning has sharp tips, and
// this bolt rounds them. Its path on a 24 grid, stroked at the rail's 1.7. Copied: change it with the website's.
const BOLT =
  "M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z";
function LightningRoundedIcon(props: { className?: string; "aria-hidden"?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinejoin="round" {...props}>
      <path d={BOLT} />
    </svg>
  );
}

// The rail's tiles, as the website's (app-sidebar.tsx's RAIL_BUTTON): a 64px tile, a 24px glyph over its 12px name, the
// current one on the brand's tint in brand ink. A count sits on the glyph's corner (the website's queue badge): the
// to-dos waiting on Auto Apply. None at 0.
type RailRow = { key: string; label: string; icon: Icon | typeof LightningRoundedIcon; on?: boolean; press: () => void; badge?: number };
function Rail({ rows }: { rows: RailRow[] }) {
  return (
    <ul className="flex flex-col gap-1 px-2 py-2">
      {rows.map(({ key, label, icon: Glyph, on, press, badge }) => (
        <li key={key}>
          <button
            type="button"
            onClick={press}
            aria-current={on ? "page" : undefined}
            aria-describedby={badge ? `rail-${key}-count` : undefined}
            className={cx(RAIL_TILE, on ? "bg-rail-selected text-brand-ink" : "text-ink hover:bg-rail-hover")}
          >
            <span className="relative inline-flex">
              <Glyph aria-hidden />
              {!!badge && (
                <span aria-hidden className="absolute -top-2 -right-3 flex h-4.5 min-w-4.5 items-center justify-center rounded-full bg-brand px-1 text-[11px] leading-none font-semibold text-on-brand tabular-nums">
                  {badge > 99 ? "99+" : badge}
                </span>
              )}
            </span>
            {label}
          </button>
          {/* The count is the tile's description, not its name, so the tile is "Auto Apply" whatever waits. */}
          {!!badge && (
            <span id={`rail-${key}-count`} className="sr-only">
              {badge} waiting on you
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

const NOT_RUNNING = "WorkIt Auto Apply isn't answering. If you quit it, open it again.";

// Before Apply's first state: never a blank page. If Apply doesn't answer at all, say so.
function Connecting({ lost }: { lost: boolean }) {
  return (
    <div role="status" className="grid min-h-dvh place-items-center px-6 text-center">
      <div>
        <span className="mx-auto grid size-10 place-items-center rounded-card bg-brand text-subtitle font-semibold text-on-brand">W</span>
        <p className={cx("mt-4 text-body text-ink-meta", !lost && "animate-pulse")}>{lost ? NOT_RUNNING : "Connecting to WorkIt Auto Apply…"}</p>
      </div>
    </div>
  );
}

// Today's AI Usage: a bar of the share of the Usage cap used, never a token count. It is read each minute, and again
// whenever a form leaves "Still working on" (`filling` changes), so the bar moves on by what that form used. A failed
// reading keeps the last one, so a WorkIt hiccup doesn't make the bar vanish; a reading from before a newer one
// started is dropped (`live`), so a slow one can't move the bar back. At the cap forms fill on without AI, and the
// Apply tab says so (view.aiUp).
function useUsage(app: AppMethods, filling: string): Usage | null {
  const [usage, setUsage] = useState<Usage | null>(null);
  useEffect(() => {
    if (!app.usage) return;
    let live = true;
    const read = () => app.usage!().then((u) => live && setUsage(u), () => {});
    read();
    const t = setInterval(read, 60_000);
    return () => {
      live = false;
      clearInterval(t);
    };
  }, [app, filling]);
  return usage;
}

// The bar sits at the foot of the page (`order-last`): it is worth a glance, never the first thing to read. From 80%
// the words say so. A run paused (a developer's, at Claude's own limit) has a banner on top, so no "We're on it" below
// reads as if applying goes on. Find jobs' Split View with two panes fills the window to its foot (find.tsx,
// `data-fills-window`), so the page has no foot to hold the bar: it is hidden there, and shows on every other page.
function Limit({ usage, run }: { usage: Usage | null; run?: Run }) {
  const line = limit(usage, undefined, run);
  if (!usage && !line) return null;
  const share = usage ? usedShare(usage) : 0;
  return (
    <>
      {run?.paused && line && <p role="status" className="mb-6 rounded-card bg-warning-tint px-4 py-3 font-semibold text-warning-deep">{line}</p>}
      {usage && (
        <section className="order-last mt-12 border-t border-border pt-4 in-[main:has([data-fills-window])]:hidden">
          <div className="flex items-baseline justify-between gap-4 text-detail text-ink-meta">
            <span>Today's AI Usage</span>
            <span>{usageLine(usage)}</span>
          </div>
          <div role="progressbar" aria-label="Today's AI Usage" aria-valuemin={0} aria-valuemax={100} aria-valuenow={share} className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-border">
            <span className={cx("block h-full rounded-full transition-[width] duration-700", share >= 80 ? "bg-warning-fill" : "bg-brand")} style={{ width: `${share}%` }} />
          </div>
          {!run?.paused && line && <p role="status" className="mt-1.5 text-detail text-ink-meta">{line}</p>}
        </section>
      )}
    </>
  );
}

// Every to-do in one list, under the card, so the one to act on comes first and the rest stay in sight: a row jumps
// to its card. Shown only when there is more than one.
function Needs({ v, at, go, now }: { v: View; at: number; go: (at: number) => void; now: number }) {
  const all = needsYou(v.todo, now);
  // What waits on an answer or a fix, apart from what is filled and checked and only wants a look and Submit.
  const lists = [
    { title: "Needs you", rows: all.filter((n) => v.todo[n.at].ask !== "submit") },
    { title: "Ready to submit", rows: all.filter((n) => v.todo[n.at].ask === "submit") },
  ].filter((l) => l.rows.length);
  return (
    <>
      {lists.map(({ title, rows }) => (
        <section key={title} className="mt-8">
          <h3 className="mb-2.5 text-subtitle">{title}</h3>
          <ul aria-label={title} className="overflow-hidden rounded-card border border-border bg-panel">
            {rows.map((n) => (
              <li key={n.key} className="border-b border-border last:border-0">
                <button
                  onClick={() => go(n.at)}
                  aria-current={n.at === at ? "true" : undefined}
                  className={cx("flex w-full cursor-pointer items-center gap-3 px-4 py-2.5 text-left hover:bg-hover", n.at === at && "bg-hover")}
                >
                  <Logo company={n.company} src={v.todo[n.at].source} size="sm" />
                  <span className="min-w-0 flex-1 truncate font-semibold">{n.company}</span>
                  <span className="shrink-0 text-detail text-ink-meta">{n.words}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

// The to-dos of the same kind as the one at `i` (questions and fixes, or forms ready to submit), by their place: a card
// counts among its own kind, so a lone question is never "1 of 4".
const kin = (todo: Job[], i: number) => todo.flatMap((j, k) => ((j.ask === "submit") === (todo[i]?.ask === "submit") ? [k] : []));

function Home({ v, openAt, bridge, app, look, fail, add, applied }: { v: View; openAt: string; bridge: Bridge; app: AppMethods; look?: (job: Job) => void; fail: Fail; add?: () => void; applied: () => void }) {
  const submitted = !v.todo.length && !v.working.length && !v.queued ? submittedLine(v) : "";
  // Which to-do is on top. Skip moves it to the next one; a done one leaves the pile by itself.
  const [top, setTop] = useState<Place>({ key: openAt, at: 0 });
  const i = placeOf(v.todo, top);
  const go = (to: number) => setTop({ key: v.todo[to % v.todo.length].key, at: to % v.todo.length });
  useEffect(() => {
    const job = v.todo[i];
    if (job && (job.key !== top.key || i !== top.at)) setTop({ key: job.key, at: i });
  }, [v, i, top]);
  const more = v.todo.length > 1;
  const now = useNow();
  useEffect(() => {
    if (!more) return;
    const down = (e: KeyboardEvent) => pressed(e, 0) === "skip" && go(i + 1);
    window.addEventListener("keydown", down);
    return () => window.removeEventListener("keydown", down);
  }, [more, i, v]);
  // Whether the focus is in the to-do card, so the next step's title takes it once a step ends (cards.tsx's Title).
  // Read from where the focus lands, never from a blur: a button removed with its step fires none in WKWebView.
  const card = useRef<HTMLDivElement>(null);
  const follows = useRef(false);
  useEffect(() => {
    const landed = (e: FocusEvent) => void (follows.current = !!card.current?.contains(e.target as Node));
    document.addEventListener("focusin", landed);
    return () => document.removeEventListener("focusin", landed);
  }, []);
  return (
    <>
      <h1 className="text-heading">{headline(v)}</h1>
      {runLine(v) && <p className="mt-1 text-body text-ink-meta">{runLine(v)}</p>}
      {v.todo.length ? (
        <>
          <FocusFollows value={follows}>
            <div ref={card} className="mt-5">
              <TodoCard job={v.todo[i]} bridge={bridge} app={app} look={look} at={kin(v.todo, i).indexOf(i)} of={kin(v.todo, i).length} skip={() => go(i + 1)} fail={fail} />
            </div>
          </FocusFollows>
          {more && <Needs v={v} at={i} go={go} now={now} />}
        </>
      ) : (
        <div className="rise mt-6 flex items-center gap-4 rounded-shell border border-border bg-panel px-6 py-5">
          <span className="grid size-10 shrink-0 place-items-center rounded-full bg-positive-tint text-positive-ink">
            <CheckIcon weight="bold" className="size-5" />
          </span>
          <p className="flex-1 text-ink-meta">
            {v.working.length || v.queued
              ? "Nothing needs you right now. We'll send a notification when something does."
              : v.stopped.length
                ? "The reason for each one is below. Try again where it's offered."
                : "Every application is done."}
            {submitted && (
              <>
                {" "}
                {submitted}{" "}
                <button onClick={applied} className="cursor-pointer font-semibold text-brand-ink underline-offset-2 hover:underline">
                  See them in Applied
                </button>
              </>
            )}
          </p>
          {add && !v.working.length && !v.queued && (
            <Button tone="primary" onClick={add}>
              <PlusIcon className="size-4" /> Add jobs
            </Button>
          )}
        </div>
      )}
      {(v.working.length > 0 || v.queued > 0 || v.waiting.length > 0) && (
        <section className="mt-10">
          <h3 className="mb-2.5 text-subtitle">Still working on</h3>
          {v.working.length > 0 && (
            <Rows>
              {v.working.map((job) => (
                <Row key={job.key} job={job} look={look} now={now} />
              ))}
            </Rows>
          )}
          {v.queued > 0 && <p className="px-0.5 pt-2 text-detail text-ink-meta">and {v.queued} more waiting to start</p>}
          {v.full && (
            <p className="px-0.5 pt-1 text-detail text-ink-meta">
              Up to {v.full} filled forms stay open at once, so your computer stays fast. The next job starts when you
              submit, let go of, or close one.
            </p>
          )}
          {v.waiting.length > 0 && (
            <Rows className="mt-3">
              {v.waiting.map((w) => (
                <Waiting key={w.link} job={w} bridge={bridge} fail={fail} />
              ))}
            </Rows>
          )}
        </section>
      )}
      {v.stopped.length > 0 && (
        <section className="mt-10">
          <h3 className="mb-2.5 text-subtitle">Didn't go through</h3>
          <Rows>
            {v.stopped.map((job) => (
              <Stopped key={job.key} job={job} bridge={bridge} app={app} look={look} fail={fail} />
            ))}
          </Rows>
        </section>
      )}
    </>
  );
}

// A job that failed or was skipped, with why, and Try again where Apply still holds its form to fill anew. Once
// pressed, the job moves to "Still working on" as Apply starts filling it.
function Stopped({ job, bridge, app, look, fail }: { job: Job; bridge: Bridge; app: AppMethods; look?: (job: Job) => void; fail: Fail }) {
  const [trying, setTrying] = useState(false);
  const retry = () => {
    setTrying(true);
    bridge.fillAgain(job.retry!).catch((e: Error) => (setTrying(false), fail(e.message)));
  };
  const { finish, site } = stopActions(job, !!app.open_posting);
  return (
    <div className="py-2.5">
      <div className="flex items-center gap-3">
        <Logo company={job.company} src={job.source} size="md" />
        <div className="min-w-0 flex-1">
          <div className="font-semibold">{job.company}</div>
          <div className="truncate text-detail text-ink-meta">{job.role}</div>
          <div className="mt-1 text-ink-muted">{job.reason}</div>
        </div>
        {job.retry && (
          <Button size="sm" disabled={trying} onClick={retry}>
            <ArrowClockwiseIcon className="size-3.5" /> {trying ? "Trying again…" : "Try again"}
          </Button>
        )}
      </div>
      {(finish || site) && (
        <div className="mt-1.5 flex flex-wrap gap-2 pl-8">
          {finish && look && (
            <Button tone="quiet" size="sm" onClick={() => look(job)}>
              <CursorClickIcon className="size-3.5" /> Finish it here
            </Button>
          )}
          {finish && (
            <Button tone="quiet" size="sm" onClick={() => bridge.open(job.worker!).catch((e: Error) => fail(e.message))}>
              <ArrowSquareOutIcon className="size-3.5" /> Open the form and finish it yourself
            </Button>
          )}
          {site && (
            <Button tone="quiet" size="sm" onClick={() => app.open_posting!(job.source.posting_url!).catch((e: Error) => fail(e.message))}>
              <ArrowSquareOutIcon className="size-3.5" /> Apply on the company's site
            </Button>
          )}
        </div>
      )}
      <Under job={job} app={app} />
    </div>
  );
}

// A list of jobs in a box, a line between each two: a row runs across the whole window, and the line is what leads the
// eye from a company to its status.
const Rows = ({ className, children }: { className?: string; children: ReactNode }) => <div className={cx("divide-y divide-border overflow-hidden rounded-card border border-border bg-panel px-4", className)}>{children}</div>;

// A job not started yet. Remove takes it out of this run; it leaves the list once Apply drops it.
function Waiting({ job, bridge, fail }: { job: Waits; bridge: Bridge; fail: Fail }) {
  const [removing, setRemoving] = useState(false);
  const remove = () => {
    setRemoving(true);
    bridge.remove(job.link).catch((e: Error) => (setRemoving(false), fail(e.message)));
  };
  return (
    <div className={cx("flex items-center gap-3 py-2.5", removing && "opacity-50")}>
      <Logo company={job.company} src={job.source} size="md" />
      <div className="min-w-0 flex-1">
        <div className="truncate font-semibold">{job.company}</div>
        {job.role && <div className="truncate text-detail text-ink-meta">{job.role}</div>}
      </div>
      <Button tone="quiet" size="sm" className="-mr-3" disabled={removing} onClick={remove} aria-label={`Remove ${job.company}`}>
        <XIcon className="size-3.5" /> Remove
      </Button>
    </div>
  );
}

// A job still being filled. `look`: Watch opens its form's live view. (Applied's rows are tracker.tsx's.)
function Row({ job, look, now = Date.now() }: { job: Job; look?: (job: Job) => void; now?: number }) {
  return (
    <div className="py-2.5">
      <div className="flex items-center gap-3">
        <Logo company={job.company} src={job.source} size="md" />
        <div className="min-w-0 flex-1">
          <div className="font-semibold">{job.company}</div>
          <div className="truncate text-detail text-ink-meta">{job.role}</div>
        </div>
          <span className="w-40 shrink-0 text-right">
            {look && job.worker !== undefined && (
              <Button tone="link" size="sm" className="-mr-3" onClick={() => look(job)}>
                Watch
              </Button>
            )}
            <span className="block text-detail text-ink-meta">{working(job, now)}</span>
            {job.step && <span className="block text-detail text-ink-meta">{job.step}</span>}
            <span className="mt-1.5 block h-1 overflow-hidden rounded-full bg-border">
              {bar(job) === "unknown" ? (
                <span className="sweep block h-full w-1/3 rounded-full bg-brand" />
              ) : (
                <span className="block h-full rounded-full bg-brand transition-[width] duration-700" style={{ width: `${Math.max(8, (bar(job) as number) * 100)}%` }} />
              )}
            </span>
          </span>
      </div>
    </div>
  );
}

// A row's Report a problem, under its text: open, its form spans the row and leaves the logo and button in place.
const Under = ({ job, app }: { job: Job; app: AppMethods }) => (
  <div className="pl-11">
    <Report job={job} app={app} />
  </div>
);

// A one-time strip on Start: how it works, until the student dismisses it. Remembered in this browser only, as a
// convenience: where storage fails (a private window), it shows again.
const SEEN = "apply.how-it-works.seen";
function HowItWorks() {
  const [seen, setSeen] = useState(() => {
    try {
      return localStorage.getItem(SEEN) === "1";
    } catch {
      return false;
    }
  });
  if (seen) return null;
  const dismiss = () => {
    setSeen(true);
    try {
      localStorage.setItem(SEEN, "1");
    } catch {}
  };
  return (
    <div role="note" className="mt-5 flex items-start gap-3 rounded-card border border-border bg-panel py-2.5 pr-2.5 pl-4 text-ink-muted">
      <p className="flex-1 py-1.5">{HOW_IT_WORKS}</p>
      <button onClick={dismiss} aria-label="Dismiss how it works" className={GLYPH}>
        <XIcon className="size-4" />
      </button>
    </div>
  );
}

// The student's Auto Apply queue on WorkIt, every job ticked, and one pasted link: Start runs them. Once it is
// pressed the queue leaves the view; app_window.Bridge swaps in the run's board, and this screen again when the run ends.
function Start({ app, back }: { app: AppMethods; back?: () => void }) {
  const [queue, setQueue] = useState<Queued[] | Error | null>(null);
  const [ticked, setTicked] = useState<boolean[]>([]);
  const [link, setLink] = useState("");
  const [started, setStarted] = useState(false);
  const [why, setWhy] = useState(""); // why the last run couldn't start or stopped
  useEffect(() => {
    app.queue!().then(
      (jobs) => (setQueue(jobs), setTicked(jobs.map(() => true))),
      (e: Error) => setQueue(e),
    );
    app.status?.().then(
      (s) => s.said && setWhy(said(s.said)),
      () => {},
    );
  }, [app]);
  const jobs = Array.isArray(queue) ? queue : [];
  const links = chosen(jobs, ticked, link);
  const note = queueNote(queue);
  // A run whose board never shows: once STARTING_WAIT has passed, and each 5 s after, ask whether it still goes.
  useEffect(() => {
    if (!started || !app.status) return;
    let live = true;
    let timer = setTimeout(function look() {
      app.status!().then(notStarted, (e: Error) => notStarted(e)).then((line) => {
        if (!live) return;
        if (line) setStarted(false), setWhy(line);
        else timer = setTimeout(look, 5_000);
      });
    }, STARTING_WAIT);
    return () => ((live = false), clearTimeout(timer));
  }, [started, app]);
  const start = () => {
    setStarted(true);
    setWhy("");
    app.start!(links).catch((e: Error) => (setStarted(false), setWhy(e.message)));
  };
  return (
    <div className="pt-4">
      <h1 className="text-center text-heading">What should we apply to?</h1>
      <p className="mt-1.5 text-center text-body text-ink-meta">We fill out the applications. You check each one and press Submit.</p>
      <HowItWorks />
      {started ? (
        <p role="status" className="mt-8 text-center text-ink-meta">
          Starting {links.length === 1 ? "your application" : `${links.length} applications`}…
        </p>
      ) : (
        <>
          {jobs.length > 0 && (
            <div className="mt-8 rounded-card border border-border bg-panel px-4 py-1.5">
              {jobs.map((q, i) => (
                <label key={q.url} className="flex cursor-pointer items-center gap-3 border-b border-border py-2.5 last:border-0">
                  <input
                    type="checkbox"
                    checked={!!ticked[i]}
                    onChange={() => setTicked(ticked.map((t, j) => (j === i ? !t : t)))}
                    className="size-4.5 accent-brand"
                  />
                  <Logo company={q.company ?? ""} src={q} size="md" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold">{q.title || "A job"}</span>
                    <span className="block text-detail text-ink-meta">{q.company}</span>
                  </span>
                </label>
              ))}
            </div>
          )}
          {note && <p className="mt-8 rounded-card border border-border bg-panel px-4 py-3.5 text-center text-ink-meta">{note}</p>}
          <input
            value={link}
            onChange={(e) => setLink(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && links.length > 0 && start()}
            placeholder={jobs.length ? "Or paste a job link" : "Paste a job link"}
            aria-label="A job posting's link"
            className={cx("h-10 w-full rounded-control border border-border-surface bg-panel px-3.5 outline-none focus:border-brand", queue ? "mt-3" : "mt-8")}
          />
        </>
      )}
      <div className="mt-6 flex justify-center">
        <Button tone="primary" size="lg" className="min-w-80" disabled={started || !links.length} onClick={start}>
          {started ? "Starting…" : startWords(links.length)}
        </Button>
      </div>
      {why &&
        (chromeMissing(why) ? (
          <ChromeNotice line={why} className="mt-3" />
        ) : (
          <p role="alert" className="mt-3 text-center text-ink-meta">
            {why}
          </p>
        ))}
      <p className="mt-4 text-center text-detail text-ink-meta">WorkIt submits a form only after you approve it.</p>
      {back && !started && (
        <div className="mt-6 text-center">
          <Button tone="quiet" onClick={back}>
            Back to your applications
          </Button>
        </div>
      )}
    </div>
  );
}
