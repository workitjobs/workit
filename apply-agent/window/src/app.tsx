// The window: one screen that answers "what do I do now?".
import { ArrowClockwiseIcon, ArrowLeftIcon, ArrowSquareOutIcon, CheckIcon, CheckSquareIcon, CursorClickIcon, PlusIcon, SignInIcon, WarningIcon, XIcon } from "@phosphor-icons/react";
import { type ReactNode, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

import { AppSidebar, RailFootTile, RailMark, RailSidebarProvider, currentIndex, type SidebarNavGroup } from "../../../frontend/src/shared-ui/app-sidebar.tsx";
import { LightningRoundedIcon } from "../../../frontend/src/shared-ui/custom-icons.tsx";
import { EmptyState } from "../../../frontend/src/shared-ui/empty-state.tsx";
import { Greeting } from "../../../frontend/src/shared-ui/greeting.tsx";
import { Notice } from "../../../frontend/src/shared-ui/notice.tsx";
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from "../../../frontend/src/shared-ui/popover.tsx";
import { BAR_TITLE, RailCount, SHELL_COLUMN, SHELL_FRAME_STYLE, TopBar, seekerRail } from "../../../frontend/src/shared-ui/shell.tsx";
import { SidebarTrigger } from "../../../frontend/src/shared-ui/sidebar.tsx";
import { Account, Bell, Go, Warm, WindowLink } from "./account.tsx";
import type { ApplyState, Run, Writing } from "./apply.ts";
import { AnswersPage, SIGN_UP } from "./answers.tsx";
import type { App as AppMethods, Bridge, Update, Usage } from "./bridge.ts";
import { TodoCard, FocusFollows } from "./cards.tsx";
import { Find } from "./find.tsx";
import { JobSiteAccounts } from "./job-site-accounts.tsx";
import { LiveForm } from "./live.tsx";
import { AutoApply, Queue } from "./progress.tsx";
import { Report } from "./report.tsx";
import { topOnSwitch } from "./scroll.ts";
import { Mode, Settings, useSettings } from "./settings.tsx";
import { Todos } from "./todos.tsx";
import { Applied } from "./tracker.tsx";
import { Button, Logo, cx, pressed, useNow } from "./ui.tsx";
import { type Job, type Place, type View, type Waits, SAVED, addsJobs, aiUp, fixes, findsJobs, joinedWords, bar, headline, inWork, limit, stopActions, submittedLine, resetWords, AT_THE_LIMIT, usedShare, view, needsYou, placeOf, runLine, working } from "./view.ts";
import { STAGE } from "./words.ts";

type Fail = (message: string) => void;
// The window's pages: Jobs (find), Auto Apply (its Queue tab, `progress`, and its Application Info tab, `answers`, with
// the to-do page, `home`, under the Queue, and its Job-Site Accounts tab, `accounts`) and Tracker (`applied`); then
// To-dos for a developer, and Settings from the account menu. `site`: the website's own page in the page area (D36), in a web view of its own (apply/site_view.py).
type Page = "home" | "progress" | "applied" | "find" | "answers" | "accounts" | "todos" | "settings" | "site";
// Each page as the website's address for it, which lights its row on the shared rail (KAN-944, D36). Settings lights
// none, as the website's Settings, a dialog over the page, lights none.
const PATH: Record<Exclude<Page, "site">, string> = { find: "/jobs", progress: "/auto-apply", answers: "/auto-apply/info", accounts: "/auto-apply/accounts", home: "/auto-apply/to-do", applied: "/applications", todos: "/todos", settings: "/settings" };
// The website's moves that go to a page the window draws itself: Auto Apply's Queue, which acts on this Mac (D36). Every
// other page of the website's, Application Info under it too, stays the website's.
const OWN_PAGES = ["/auto-apply"];
// The bar's title, as the website's (its (seeker)/bar-title.tsx): the section's name, the page's h1 on a section's own
// page and a plain line over a page that has its own h1 (the to-do page, Tracker's Applied, Settings, To-dos).
const TITLE: Record<Exclude<Page, "site">, [string, boolean]> = { find: ["Jobs", true], progress: ["Auto Apply", true], answers: ["Auto Apply", true], accounts: ["Auto Apply", true], home: ["Auto Apply", false], applied: ["Tracker", false], todos: ["To-dos", false], settings: ["Settings", false] };
// A menu, popover or dialog of the window's own: open, it covers part of the page area, so the window's page goes over
// the website's till it closes (Bridge.cover_site). Not a toast: raised, the page would take every press on the
// website for the toast's 5 seconds.
const OVER_THE_PAGE = "[role=menu],[role=dialog],[role=alertdialog],[role=listbox]";

export function App({ bridge }: { bridge: Bridge }) {
  const [state, setState] = useState<ApplyState | null>(null);
  const [app, setApp] = useState<AppMethods>({});
  const [picked, setPage] = useState<Page | null>(window.APPLY_OPENS ? "answers" : null); // none yet: the first page
  const [infoAt, setInfoAt] = useState<string>(window.APPLY_OPENS ?? ""); // the part Application Info opens on, for Set Password
  const [openAt, setOpenAt] = useState(""); // the to-do Find jobs opened home at, by its key
  const [todosOn, setTodosOn] = useState(false); // the developer to-do tracker's flag is on (apply.todos)
  const [toast, setToast] = useState("");
  // The toast's Undo, kept with the line it belongs to, so a later line never shows it (the website's toast action).
  const [undo, setUndo] = useState<{ line: string; act: () => void } | null>(null);
  const say = (line: string, act?: () => void) => (setUndo(act ? { line, act } : null), setToast(line));
  const [lost, setLost] = useState(false); // /state's last ask got no answer: Apply stopped, or is restarting
  // The website's page the web view shows, by its path: it lights its rail row. The website moves on its own too
  // (a link, Back), and the web view says where (site_view.py's on_page, through window.workitSitePage).
  const [sitePath, setSitePath] = useState("/home");
  const sitePage = useRef<(path: string) => void>(() => {});
  // Each press of a page (`go`) and the window's first show count here: an answer from the website's web view applies
  // only while its press is the newest (2026-12-03, the review): each bridge call runs on a thread of its own, so a
  // slow show_site answered after a later press, put the website back over the Queue, and the press was lost.
  const pressSeq = useRef(0);
  const showsNow = useRef(false); // the website's page shows now: a stale show_site leaves it shown only then
  // The website's pages went to its sign-in, which never shows in the window (Bridge's site_view_for): the web view
  // stays hidden, and the page area says so, till a page of the website's loads again.
  const [siteOut, setSiteOut] = useState(false);
  // The first name the website greets with on Home (its bar's title), from the window's own sign-in.
  const [firstName, setFirstName] = useState("");
  useEffect(() => void app.account?.().then((who) => setFirstName(who.name?.trim().split(/\s+/)[0] ?? ""), () => {}), [app]);
  useEffect(() => {
    const hook = window as unknown as { workitSitePage?: (path: string) => void; workitSiteSignedOut?: () => void };
    hook.workitSitePage = (path) => sitePage.current(path);
    hook.workitSiteSignedOut = () => setSiteOut(true);
    return () => void (delete hook.workitSitePage, delete hook.workitSiteSignedOut);
  }, []);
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
    const t = setTimeout(() => setToast(""), undo?.line === toast ? 8000 : 5000); // with an action, as the website's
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
    if (v) document.title = v.todo.length ? `WorkIt (${v.todo.length})` : "WorkIt";
  }, [v]);
  // The main page is Find jobs, where the window can read the student's matches. It is the first one, unless a run goes:
  // the window's page is loaded again as a run starts and ends.
  const main: Page = findsJobs(!!app.start, !!app.matches) ? "find" : "progress";
  // Or is about to: a run's board says its links are on their way before it says a run goes, and the Jobs page showed
  // for a moment between (KAN-860).
  const going = !!v && (v.running || v.starting.length > 0);
  const page = picked ?? (going ? "progress" : main);
  // A run started from Find jobs: it shows on Auto Apply now. Only as it starts: Find jobs stays open beside a run going.
  const wasRunning = useRef(false);
  useEffect(() => {
    if (v?.running && !wasRunning.current && picked === "find") setPage("progress");
    if (v) wasRunning.current = v.running;
  }, [v?.running, picked]);
  useEffect(() => void (page !== "home" && setOpenAt("")), [page]);
  useEffect(() => void (page !== "answers" && setInfoAt("")), [page]);
  // A window with a web view opens on the website's own Jobs page, where the window's own would open (`main`).
  const opened = useRef(false);
  useEffect(() => {
    if (opened.current || !v || !app.show_site) return;
    opened.current = true;
    if (picked || going || main !== "find") return;
    const mine = pressSeq.current;
    void app.show_site("/jobs").then((shown) => {
      if (mine !== pressSeq.current) return void (showsNow.current || app.hide_site?.().catch(() => {}));
      if (shown === true) (setSitePath("/jobs"), setPage("site"));
    }, () => {});
  }, [v, app]);
  // The website's web view shows only on its page: any page of the window's own hides it. And while it shows, a menu,
  // popover or dialog of the window's raises the window's page over it, and lowers it again once none is open.
  const site = page === "site";
  const shows = site && !siteOut; // the website's page, over the page area
  useEffect(() => {
    showsNow.current = shows;
    document.documentElement.toggleAttribute("data-site", shows);
    if (!shows) return void app.hide_site?.().catch(() => {});
    let over = false;
    const watch = new MutationObserver(() => {
      const now = !!document.querySelector(OVER_THE_PAGE);
      if (now !== over) void app.cover_site?.((over = now)).catch(() => {});
    });
    watch.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["role"] });
    return () => {
      watch.disconnect();
      if (over) void app.cover_site?.(false).catch(() => {});
    };
  }, [shows, app]);
  // Each page opens at its top, never at the last page's scroll (scroll.ts). Before paint, so it never flashes.
  const [toTop] = useState(() => topOnSwitch(window));
  useLayoutEffect(() => toTop(page), [toTop, page]);
  if (!v) return <Connecting lost={lost} />;
  // The Queue tab, where the student's queue is (progress.tsx).
  const toQueue = () => setPage("progress");
  // A job's to-do, on its page under the Queue: from its row or card there, or its card in Find jobs.
  const open = (key: string) => (setOpenAt(key), setPage("home"));
  // The general job-site password's field. The window's own page, never the website's (`go`): its Application Info has none.
  const setPassword = app.accounts && (() => (pressSeq.current++, setInfoAt(SIGN_UP), setPage("answers")));
  // Find jobs (find.tsx) is where a student picks jobs, when the window can read their matches.
  const finds = page === "find" && findsJobs(!!app.start, !!app.matches);
  const jobs = findsJobs(!!app.start, !!app.matches) ? () => setPage("find") : undefined;
  // Where a shared link goes (WindowLink): the window's own Auto Apply Queue, which acts on this Mac; every other page is
  // the website's own, in the window's web view (D36). A window with none shows its own copy of Jobs, Tracker and
  // Application Info, and opens the rest of WorkIt in the student's browser.
  const go = (href: string) => {
    const mine = ++pressSeq.current;
    const path = href.split(/[?#]/)[0];
    const under = (p: string) => path === p || path.startsWith(`${p}/`);
    if (under("/todos") && todosOn) return setPage("todos");
    if (under("/auto-apply") && !under("/auto-apply/info")) return toQueue();
    const own = under("/jobs") || under("/search") ? jobs ?? toQueue
      : under("/applications") ? () => setPage("applied")
      : under("/auto-apply/info") ? () => setPage("answers")
      : () => void app.open_workit?.(path.split("/")[1] ?? "");
    void (app.show_site ? app.show_site(href) : Promise.resolve(false))
      .then((shown) => {
        if (mine !== pressSeq.current) return void (showsNow.current || app.hide_site?.().catch(() => {}));
        if (shown !== true) return own();
        setSiteOut(false); // it shows again; going to the sign-in, it says so again
        setSitePath(path);
        setPage("site");
      })
      .catch((e: Error) => setToast(e.message));
  };
  // Warms a page of the website ahead of a press of its row (WindowLink, 2026-12-03): the website's page in the web view
  // fetches it through its own router, so the press draws it at once. Never the window's own pages (the queue, To-dos),
  // nor the page that shows.
  const warm = (href: string) => {
    const path = href.split(/[?#]/)[0];
    const under = (p: string) => path === p || path.startsWith(`${p}/`);
    if (!app.prefetch_site || under("/todos") || (under("/auto-apply") && !under("/auto-apply/info"))) return;
    if (site && path === sitePath) return;
    void app.prefetch_site(href).catch(() => {});
  };
  // The website moved on its own: to a page the window draws itself, which it then shows, or to another of its own. The
  // web view says the path with its query (the Jobs page writes its filters into it), which names no row: the bar
  // read "WorkIt" and no row lit (2026-12-02).
  sitePage.current = (moved) => {
    const path = moved.split(/[?#]/)[0];
    if (OWN_PAGES.includes(path)) return go(moved);
    setSitePath(path);
    // A rail press moves the page with the website's router (site_view's hook), so a lost session's redirect to the
    // sign-in arrives as a move, which WebKit's check of a load never sees: the window says it is signed out, as it
    // does for a load (2026-12-03, the review). /login itself and below it, as site_view.decide matches.
    const signIn = ["/login", "/signup"].some((p) => path === p || path.startsWith(`${p}/`));
    setSiteOut(signIn);
  };
  // The website's rail and its rows (shared-ui/shell.tsx's seekerRail), with the window's count on Auto Apply: what
  // waits on the student there; and To-dos for a developer.
  const rail: SidebarNavGroup[] = seekerRail({ inbox: false, calendar: false }).map((group) => ({
    ...group,
    items: [
      ...group.items.map((item) => ("href" in item && item.href === "/auto-apply" && v.todo.length ? { ...item, badge: <RailCount count={v.todo.length}>waiting on you</RailCount> } : item)),
      ...(todosOn ? [{ href: "/todos", label: "To-dos", Icon: CheckSquareIcon }] : []),
    ],
  }));
  // On the website's page, the bar names its section, as the website's bar does: the rail row its path is under.
  const rows = rail.flatMap((group) => group.items);
  const row = site ? rows[currentIndex(rows, sitePath)] : undefined;
  const [title, isPageTitle] = site ? [row?.label ?? "WorkIt", false] : TITLE[page];
  const Title = isPageTitle ? "h1" : "p";
  return (
    <Go.Provider value={go}>
      <Warm.Provider value={warm}>
        {/* The website's frame (shared-ui/shell.tsx): the rail the window's full height, and beside it the bar over the
            page. Not the window's height: the window scrolls its document (scroll.ts), so the bar sticks to the top. */}
        <RailSidebarProvider className={site ? undefined : "bg-panel"} style={SHELL_FRAME_STYLE}>
          {/* Skip to Content comes first and shows only once focused, so a keyboard user steps past the rail and the bar
              to the page. It moves the focus itself: the window's page has no address of its own for a #content to go to. */}
          {!looked && (
            <a
              href="#content"
              onClick={(e) => (e.preventDefault(), document.getElementById("content")?.focus())}
              className="sr-only rounded-control bg-panel text-label text-ink shadow-lift focus:not-sr-only focus:fixed focus:top-2 focus:left-(--lights) focus:z-50 focus:px-3 focus:py-2"
            >
              Skip to Content
            </a>
          )}
          {/* A form open over the page has every press and key: Tab never reaches the rail or the bar behind it. The rail's
              top cell holds the Mac's three window buttons (title_bar.py marks <html> data-lights while they are there),
              and the website's mark where they are not: in full screen, and off the Mac. */}
          <div inert={!!looked} className="contents">
            <AppSidebar
              groups={rail}
              label="WorkIt"
              variant="rail"
              pathname={site ? sitePath : PATH[page]}
              linkAs={WindowLink}
              brand={<RailMark href="/home" LinkAs={WindowLink} className="[html[data-lights]_&]:hidden" />}
              foot={
                <>
                  <Mode app={app} settings={settings} />
                  <UsageMeter usage={usage} run={state?.run} />
                </>
              }
            />
          </div>
          <div className={SHELL_COLUMN}>
            <div inert={!!looked} className="sticky top-0 z-10">
              <TopBar
                // Below 768px the rail is a sheet, as on the website: this opens it. Only a Linux window is ever that
                // narrow (linux_window.smallest_width, KAN-860).
                start={<SidebarTrigger aria-label="Open Menu" className="size-10 shrink-0 rounded-full text-ink hover:bg-well md:hidden [&_svg]:size-4" />}
                title={
                  // On the website's Home, the bar greets, as the website's does: its title is the greeting.
                  site && sitePath === "/home" && firstName ? <Greeting firstName={firstName} className={BAR_TITLE} /> : <Title className={BAR_TITLE}>{title}</Title>
                }
                end={
                  <>
                    <Bell app={app} />
                    <Account app={app} running={v.running} onSettings={() => setPage("settings")} fail={setToast} />
                  </>
                }
              />
            </div>
            {/* Every page fills the window, at one width. The website's page is the web view's, over this one: the page area
                here stays clear, so the website shows through where a menu of the window's raises this page over it. */}
            {site && siteOut ? (
              <main id="content" tabIndex={-1} className="flex flex-1 items-center justify-center bg-app px-6 outline-none!">
                <EmptyState Icon={SignInIcon} title="WorkIt's pages aren't signed in" titleAs="h2">
                  The website's pages in this window need a sign-in of their own, which isn't built yet. For this try-out, sign them in from a terminal: <code>uv run apply window site-sign-in</code>.
                </EmptyState>
              </main>
            ) : site ? (
              <main id="content" tabIndex={-1} className="flex-1 outline-none!" />
            ) : (
            <main id="content" tabIndex={-1} inert={!!looked} className={cx("@container/main flex min-w-0 flex-1 flex-col bg-app px-6 pb-16 outline-none!", finds ? "pt-3" : "pt-10")}>
              <Paused usage={usage} run={state?.run} />
              <UpdateNotice app={app} />
              {lost && (
                <p role="alert" className="mb-6 rounded-card border border-border bg-panel px-4 py-3 text-ink-meta">
                  {NOT_RUNNING} This window shows what it last heard, and catches up once Apply is back.
                </p>
              )}
              {page === "answers" || page === "progress" || (page === "accounts" && app.accounts) || (page === "find" && !finds) ? (
                <AutoApply
                  tab={page === "answers" ? "info" : page === "accounts" ? "accounts" : "queue"}
                  setTab={(tab) => (tab === "info" ? go("/auto-apply/info") : setPage(tab === "accounts" ? "accounts" : "progress"))}
                  accounts={!!app.accounts}
                >
                  {page === "answers" ? (
                    <AnswersPage bridge={bridge} opens={infoAt} />
                  ) : page === "accounts" ? (
                    <JobSiteAccounts app={app} />
                  ) : (
                    <Queue v={v} bridge={bridge} app={app} look={look} looking={!!looked} warn={aiUp(usage)} open={open} fail={setToast} say={say} find={jobs && (() => go("/jobs"))} setPassword={setPassword} />
                  )}
                </AutoApply>
              ) : page === "todos" && todosOn ? (
                <Todos app={app} fail={setToast} />
              ) : page === "settings" ? (
                <Settings app={app} settings={settings} fail={setToast} />
              ) : page === "applied" ? (
                <Applied jobs={v.applied} app={app} tracker={typeof state?.context?.tracker_url === "string" ? state.context.tracker_url : ""} find={jobs && (() => go("/jobs"))} />
              ) : finds ? (
                <Find app={app} v={v} open={open} setPassword={setPassword} queue={v.running ? undefined : toQueue} joined={v.running ? (got) => setToast(joinedWords(got)) : undefined} />
              ) : (
                <Home v={v} openAt={openAt} bridge={bridge} app={app} look={look} fail={setToast} back={toQueue} add={app.queue && addsJobs(v, !!app.start) ? toQueue : undefined} applied={() => go("/applications")} />
              )}
            </main>
            )}
          </div>
        </RailSidebarProvider>
        {looked && app.frames && <LiveForm key={looked.key} job={looked} control={fixes(looked)} bridge={bridge} frames={app.frames} close={() => setLooking("")} answer={() => (setLooking(""), open(looked.key))} fail={setToast} />}
        {toast && (
          <div role="alert" className="rise fixed right-4 bottom-4 z-40 flex items-center gap-4 rounded-card bg-ink px-4 py-3 text-on-brand shadow-lift">
            {toast}
            {undo?.line === toast && (
              <button type="button" className="-my-1 cursor-pointer rounded-control px-2 py-1 font-semibold text-brand-pale hover:bg-white/10" onClick={() => (undo.act(), setUndo(null), setToast(""))}>
                Undo
              </button>
            )}
          </div>
        )}
      </Warm.Provider>
    </Go.Provider>
  );
}

const NOT_RUNNING = "WorkIt isn't answering. If you quit it, open it again.";

// Before Apply's first state: never a blank page. If Apply doesn't answer at all, say so.
function Connecting({ lost }: { lost: boolean }) {
  return (
    <div role="status" className="grid min-h-dvh place-items-center px-6 text-center">
      <div>
        <span className="mx-auto grid size-10 place-items-center rounded-card bg-brand text-subtitle font-semibold text-on-brand">W</span>
        <p className={cx("mt-4 text-body text-ink-meta", !lost && "animate-pulse")}>{lost ? NOT_RUNNING : "Starting WorkIt…"}</p>
      </div>
    </div>
  );
}

// Usage: the share of the day's Usage cap used, never a token count. It is read each minute, and again
// whenever a form leaves "Still working on" (`filling` changes), so the bar moves on by what that form used. A failed
// reading keeps the last one, so a WorkIt hiccup doesn't make the bar vanish; a reading from before a newer one
// started is dropped (`live`), so a slow one can't move the bar back. At the cap forms fill on without AI, and the
// Queue tab says so (view.aiUp).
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

// A run paused (a developer's, at Claude's own limit) has a banner on top of every page, since applying stops.
function Paused({ usage, run }: { usage: Usage | null; run?: Run }) {
  const line = limit(usage, undefined, run);
  return run?.paused && line ? <p role="status" className="mb-6 rounded-card bg-warning-tint px-4 py-3 font-semibold text-warning-deep">{line}</p> : null;
}

// An app to update or to open again, on Linux (Bridge.update), over every page: read as the window opens, then each 10
// minutes. The command is on a line of its own, whole and selectable, to copy into a terminal.
function UpdateNotice({ app }: { app: AppMethods }) {
  const [update, setUpdate] = useState<Update>({});
  useEffect(() => {
    if (!app.update) return;
    let live = true;
    const read = () => app.update!().then((u) => live && setUpdate(u), () => {});
    read();
    const t = setInterval(read, 600_000);
    return () => {
      live = false;
      clearInterval(t);
    };
  }, [app]);
  if (!update.words) return null;
  return (
    <Notice Icon={ArrowClockwiseIcon} className="mb-6">
      {update.words}
      {update.command && <code className="mt-1 block font-mono text-label wrap-anywhere select-all">{update.command}</code>}
    </Notice>
  );
}

// Usage, today's AI, at the rail's foot (2026-12-02, the user's picks, and its name, "Usage": a ring round Auto Apply's bolt, since Auto Apply is what
// spends it, then the rail's foot, where there is room, with Mode above it). The ring fills as the day's AI is used,
// amber from 80%; never a number on the rail, which read as a quota. A press opens the bell's own popover
// (shared-ui/popover.tsx) beside the rail: what is left in words, when it starts again, and what the limit means.
const RING = 2 * Math.PI * 12; // the ring's length: r 12 in a 28px box
function UsageMeter({ usage, run }: { usage: Usage | null; run?: Run }) {
  if (!usage) return null;
  const share = usedShare(usage);
  const close = run?.paused ? "" : limit(usage, undefined, run);
  const high = share >= 80;
  return (
    <Popover>
      <PopoverTrigger
        render={
          <RailFootTile aria-label={`Usage: ${share}% used today`}>
            <span aria-hidden className="relative grid size-6 place-items-center">
              <svg viewBox="0 0 28 28" className="absolute -inset-0.5 size-7! -rotate-90">
                <circle cx="14" cy="14" r="12" fill="none" strokeWidth="2" className="stroke-border" />
                {/* None at 0%: a round end of no length still draws a dot at the top. */}
                {share > 0 && <circle cx="14" cy="14" r="12" fill="none" strokeWidth="2" strokeLinecap="round" strokeDasharray={`${(share / 100) * RING} ${RING}`} className={cx("transition-[stroke-dasharray] duration-700", high ? "stroke-warning-fill" : "stroke-brand")} />}
              </svg>
              <LightningRoundedIcon className="size-3.5!" />
            </span>
            <span>Usage</span>
          </RailFootTile>
        }
      />
      <PopoverContent side="right" align="end" sideOffset={8} className="w-72 gap-0 p-0">
        {/* The share used as a number and when it resets in grey at the top right, as Claude's own usage reads (the
            user's call, 2026-12-03, reversing 2026-12-02's words-only "less than half left", which said too little). */}
        <div className="flex items-baseline justify-between gap-4 border-b border-border-subtle px-3 py-2.5">
          <PopoverTitle className="text-subtitle text-ink">Usage</PopoverTitle>
          <span className="text-note text-ink-meta">{resetWords(usage)}</span>
        </div>
        <div className="px-3 py-2.5">
          <div role="progressbar" aria-label="Today's usage" aria-valuemin={0} aria-valuemax={100} aria-valuenow={share} className="h-1.5 overflow-hidden rounded-full bg-border">
            <div className={cx("h-full rounded-full", high ? "bg-warning-fill" : "bg-brand")} style={{ width: `${share}%` }} />
          </div>
          <p className="mt-2 text-label text-ink tabular-nums">{share}% used today</p>
          {close && <p className="mt-1 text-label font-medium text-warning">{close}</p>}
        </div>
        <p className="border-t border-border-subtle px-3 py-2.5 text-note text-ink-meta">{AT_THE_LIMIT}</p>
      </PopoverContent>
    </Popover>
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
                  className={cx("flex w-full cursor-pointer flex-wrap items-center gap-x-3 px-4 py-2.5 text-left hover:bg-hover", n.at === at && "bg-hover")}
                >
                  <Logo company={n.company} src={v.todo[n.at].source} size="sm" />
                  <span className="min-w-[calc(100%-3rem)] flex-1 truncate font-semibold @min-[22rem]/main:min-w-0">{n.company}</span>
                  <span className="ml-10 shrink-0 text-detail text-ink-meta @min-[22rem]/main:ml-0">{n.words}</span>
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

// The to-do page: a page under the Queue tab, with its own Back and no tabs, as the website's Written Answers is a page
// under its Queue. `back` goes to the Queue.
function Home({ v, openAt, bridge, app, look, fail, add, applied, back }: { v: View; openAt: string; bridge: Bridge; app: AppMethods; look?: (job: Job) => void; fail: Fail; add?: () => void; applied: () => void; back: () => void }) {
  const submitted = !v.todo.length && !inWork(v) ? submittedLine(v) : "";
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
      <Button tone="quiet" size="sm" className="-mt-4 mb-3 -ml-3 self-start" onClick={back}>
        <ArrowLeftIcon className="size-4" /> Back to Queue
      </Button>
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
          {/* Never the green tick over a job that didn't go through (KAN-860). */}
          {v.stopped.length ? (
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-warning-tint text-warning">
              <WarningIcon weight="bold" className="size-5" />
            </span>
          ) : (
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-positive-tint text-positive-ink">
              <CheckIcon weight="bold" className="size-5" />
            </span>
          )}
          <p className="flex-1 text-ink-meta">
            {inWork(v)
              ? `${v.working.some((j) => j.putting) ? `${SAVED} ` : ""}Nothing needs you right now. We'll send a notification when something does.${v.stopped.length ? ` ${v.stopped.length === 1 ? "1 application" : `${v.stopped.length} applications`} didn't go through: see why below.` : ""}`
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
          {add && !inWork(v) && (
            <Button tone="primary" onClick={add}>
              <PlusIcon className="size-4" /> Add jobs
            </Button>
          )}
        </div>
      )}
      {inWork(v) && (
        <section className="mt-10">
          <h3 className="mb-2.5 text-subtitle">Still working on</h3>
          {v.working.length > 0 && (
            <Rows>
              {v.working.map((job) => (
                <Row key={job.key} job={job} look={look} now={now} bridge={bridge} fail={fail} />
              ))}
            </Rows>
          )}
          {v.starting.map((w) => (
            <p key={w.link} className="px-0.5 pt-2 text-detail text-ink-meta">
              {w.company}: Starting…
            </p>
          ))}
          {v.later.length > 0 && <p className="px-0.5 pt-2 text-detail text-ink-meta">{v.later.length === 1 ? "1 job starts" : `${v.later.length} jobs start`} when this run ends</p>}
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
              <Stopped key={job.key} opened={job.key === openAt} job={job} bridge={bridge} app={app} look={look} fail={fail} />
            ))}
          </Rows>
        </section>
      )}
    </>
  );
}

// A job that failed or was skipped, with why, and Try again where Apply still holds its form to fill anew. Once
// pressed, the job moves to "Still working on" as Apply starts filling it.
// `opened`: See Why on its Queue row opened the page for it, so it comes into view under the to-dos.
function Stopped({ job, opened, bridge, app, look, fail }: { job: Job; opened: boolean; bridge: Bridge; app: AppMethods; look?: (job: Job) => void; fail: Fail }) {
  const [trying, setTrying] = useState(false);
  const retry = () => {
    setTrying(true);
    bridge.fillAgain(job.retry!).catch((e: Error) => (setTrying(false), fail(e.message)));
  };
  const { finish, site } = stopActions(job, !!app.open_posting);
  const row = useRef<HTMLDivElement>(null);
  useEffect(() => void (opened && row.current?.scrollIntoView({ block: "center" })), [opened]);
  return (
    <div ref={row} className="py-2.5">
      <div className="flex flex-wrap items-center gap-3">
        <Logo company={job.company} src={job.source} size="md" />
        <div className={BESIDE_LOGO}>
          <div className="font-semibold">{job.company}</div>
          <div className="truncate text-detail text-ink-meta">{job.role}</div>
          <div className="mt-1 text-ink-muted">{job.reason}</div>
        </div>
        {job.retry && (
          <Button size="sm" className="ml-11 @min-[34rem]/main:ml-0" disabled={trying} onClick={retry}>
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
            <Button tone="quiet" size="sm" className="h-auto min-h-8 text-left whitespace-normal" onClick={() => bridge.open(job.worker!).catch((e: Error) => fail(e.message))}>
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

// A row's words beside its logo: what comes after them goes on a line of its own where the two don't fit (a third of a
// screen on a tiling desktop, KAN-860).
const BESIDE_LOGO = "min-w-[min(16rem,calc(100%-3rem))] flex-1";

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
function Row({ job, look, now = Date.now(), bridge, fail }: { job: Job; look?: (job: Job) => void; now?: number; bridge: Bridge; fail: Fail }) {
  return (
    <div className="py-2.5">
      <div className="flex flex-wrap items-center gap-3">
        <Logo company={job.company} src={job.source} size="md" />
        <div className={BESIDE_LOGO}>
          <div className="font-semibold">{job.company}</div>
          <div className="truncate text-detail text-ink-meta">{job.role}</div>
        </div>
          <span className="w-full shrink-0 pl-11 text-right @min-[34rem]/main:w-40 @min-[34rem]/main:pl-0">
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
      {job.writing && job.worker !== undefined && (
        <ul className="mt-2 pl-11">
          {job.writing.map((w) => (
            <Writes key={w.name} tile={`tile-${job.worker}`} question={w} bridge={bridge} fail={fail} />
          ))}
        </ul>
      )}
    </div>
  );
}

// One question WorkIt writes for the form now, where it is, and Write It Myself (KAN-1055): WorkIt stops writing it,
// and it waits for the student in Needs you. Once a model call carried it, its usage is spent: the press asks first.
function Writes({ tile, question, bridge, fail }: { tile: string; question: Writing; bridge: Bridge; fail: Fail }) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const take = () => {
    setBusy(true);
    bridge.writeMyself(tile, question.name).then(
      () => setAsking(false),
      (e: Error) => (setBusy(false), setAsking(false), fail(e.message)),
    );
  };
  const theirs = question.stage === "yours";
  return (
    <li className="py-1 text-detail">
      <div className="flex items-center gap-3">
        <span className="min-w-0 flex-1 truncate" title={question.label}>
          {question.label}
        </span>
        <span className="shrink-0 text-ink-meta">{STAGE[question.stage] ?? ""}</span>
        {!theirs && !asking && (
          <Button tone="quiet" size="sm" className="-mr-3" disabled={busy} onClick={() => (question.used ? setAsking(true) : take())}>
            Write It Myself
          </Button>
        )}
      </div>
      {asking && !theirs && (
        <div className="mt-1.5 rounded-md border border-border p-2.5">
          <p className="text-ink-meta">
            WorkIt already sent this question to the model, so today's usage for it is spent. You can still write it yourself.
            {question.text ? " Your answer box starts with what WorkIt wrote." : ""}
          </p>
          <div className="mt-2 flex gap-2">
            <Button tone="primary" size="sm" disabled={busy} onClick={take}>
              Write It Myself
            </Button>
            <Button tone="quiet" size="sm" disabled={busy} onClick={() => setAsking(false)}>
              Keep WorkIt's
            </Button>
          </div>
        </div>
      )}
    </li>
  );
}

// A row's Report a problem, under its text: open, its form spans the row and leaves the logo and button in place.
const Under = ({ job, app }: { job: Job; app: AppMethods }) => (
  <div className="pl-11">
    <Report job={job} app={app} />
  </div>
);
