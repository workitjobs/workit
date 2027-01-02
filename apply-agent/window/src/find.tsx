// Find jobs: the website's Jobs page (frontend/src/app/(seeker)/jobs) in the window: its search, filters, orders, its
// two views (Card View's cards with the match rail, and Split View's list beside the open job, job-view.tsx), and Load
// More through every job, to pick from and start applying in one go.
// app_window.Bridge.matches reads each page; a pick starts a run of its link, as a ticked queued job does.
import { ArrowSquareOutIcon, FileArrowUpIcon, LightningIcon, ListBulletsIcon, MagnifyingGlassIcon, PlusIcon, RowsIcon, SidebarSimpleIcon } from "@phosphor-icons/react";
import { memo, useCallback, useEffect, useRef, useState, type MouseEvent } from "react";

import type { App, Filters, JobDetail, Match, MatchPage, Sort } from "./bridge.ts";
import { FilterRow, Segmented } from "./find-filters.tsx";
import { ago, freshList, fromSaved, inRun, keptLists, leaves, listKey, nextList, nextPage, NO_FILTERS, PAGE, picksOn, readView, saveView, stageMark, topPicks, type JobsView, type List, type RunStage } from "./find-view.ts";
import { CompactCard, JobPage, JobPageSkeleton, RailSkeleton, type Tab } from "./job-view.tsx";
import { Badge, Bone, FactGrid, JobActions, JobGlyphs, MatchTile, PageLink, STARTING, StillLoading } from "./jobs-ui.tsx";
import { Button, ChromeNotice, cx, Logo, PasswordNotice } from "./ui.tsx";
import { jobKey, notStarted, STARTING_WAIT, type View, chromeMissing, passwordMissing } from "./view.ts";
import { said } from "./words.ts";

// What Find jobs last showed: coming back finds the same list, every page of it until it is FRESH_FOR old, with the
// picks made and the jobs hidden. `lists` keeps the last LISTS lists read, each by its key and its first page only, so
// going back to an order or a filter shows its list with no read. A run that starts or ends loads the window's page
// again (app_window.Bridge.show_board), so the Bridge keeps all of this over that (keep_find, keep_list, find_kept):
// the list shown then comes back as its first page.
const kept = {
  filters: null as Filters | null,
  sort: "match" as Sort,
  key: "",
  list: null as List | null, // the list shown, a kept one or a list of newest jobs shown for want of experiences
  lists: new Map<string, List>(),
  stages: {} as Record<string, string>,
  picked: new Map<string, Match>(),
  hidden: new Set<string>(),
};
const firstPage = (page: MatchPage): List => ({ jobs: page.jobs, next: page.jobs.length, more: page.more, emptyBank: page.empty_bank, at: Date.now() });

// "Paste a Link or Use Your Queue" and "Add My Top 5" (2026-12-01): hidden till they are drawn to match the website's
// Jobs page. The queue screen and topPicks stay; true brings both buttons back, at the search row's end, before the
// view switch (`top` below), since the status row they shared took a 36px gap over the cards on its own.
const PICK_SHORTCUTS = false;

// The website's Split View has room for the list beside the open job from @4xl of its main column (56rem, 896px, its
// gutters inside it). The window's column is the window less the 88px rail: 984px of window. Narrower, Split View is the
// list alone, and a job opens by itself with Back. Asked of the window's width, not a container: a container query's
// containment made the column the containing block of the pick bar, which is fixed to the window.
const TWO_PANES = "(min-width: 984px)";
function useTwoPanes() {
  const [wide, setWide] = useState(() => matchMedia(TWO_PANES).matches);
  useEffect(() => {
    const query = matchMedia(TWO_PANES);
    const change = () => setWide(query.matches);
    query.addEventListener("change", change);
    return () => query.removeEventListener("change", change);
  }, []);
  return wide;
}

// Each job's page as last read, or why it couldn't be, so a job opened again shows at once while the window's page is
// loaded. Try Again drops one and reads it again.
const pages = new Map<string, JobDetail | Error>();

// During a run (`joined`), Start applying adds the picks to it, and the queue's link is gone: the queue starts runs.
// `open` goes to a job's to-do on home, by its key.
export function Find({ app, v, open, setPassword, queue, joined }: { app: App; v: View; open: (key: string) => void; setPassword?: () => void; queue?: () => void; joined?: (got: { added?: number; later?: number }) => void }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const look = () => setScrolled(window.scrollY > 0);
    look();
    addEventListener("scroll", look, { passive: true });
    return () => removeEventListener("scroll", look);
  }, []);
  // Null until the student's saved preferences are read: the list opens under them, as the website's does.
  const [filters, setFilters] = useState<Filters | null>(kept.filters);
  const [sort, setSort] = useState<Sort>(kept.sort);
  const [q, setQ] = useState(kept.filters?.q?.[0] ?? "");
  const [list, setList] = useState<List | null>(null);
  // A filter, the order or the search changed and its list is being read: the list drawn stays, dimmed, till it comes
  // (the website's PendingFeed), rather than jumping to a skeleton or a line of words.
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [tries, setTries] = useState(0);
  const [loading, setLoading] = useState(false); // Load More's page is being read
  const [moreError, setMoreError] = useState(false);
  const [hidden, setHidden] = useState(kept.hidden);
  const [picked, setPicked] = useState(kept.picked);
  // The stage of each application the student has on WorkIt, by its job's id.
  const [stages, setStages] = useState(kept.stages);
  // Card View or Split View, kept on this computer as the website keeps it (find-view.ts's readView); the job open in
  // Split View (none: the list's first beside it, or the list alone on a narrow window), and its tab.
  const [view, setViewState] = useState<JobsView>(() => readView(() => localStorage));
  const twoPanes = useTwoPanes();
  const [openId, setOpenId] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [, setRead] = useState(0); // a job's page read draws again
  const [pageTries, setPageTries] = useState(0); // Try Again on a job's page
  useEffect(() => void Object.assign(kept, { hidden, picked, stages }), [hidden, picked, stages]);
  useEffect(() => {
    if (filters) app.keep_find?.({ filters, sort, picked: [...picked.values()], hidden: [...hidden] }).catch(() => {});
  }, [app, filters, sort, picked, hidden]);
  const [starting, setStarting] = useState(false);
  const [sent, setSent] = useState<Set<string>>(new Set()); // the links handed to a run, till it shows their stage
  const [why, setWhy] = useState(""); // why the last run couldn't start or stopped
  // What the student saves or applies to on WorkIt, in a run or on WorkIt's website a job's page away, changes the list
  // here: read as Find jobs opens, and again when they come back from a link of it. True once read; a read that fails
  // leaves the cards saying what they last said.
  const readStages = () => (app.stages ? app.stages().then((s) => (setStages(s), true), () => false) : Promise.resolve(false));
  const [landed, setLanded] = useState(true); // false while the lists the Bridge kept wait for that read (below)
  useEffect(() => {
    app.status?.().then(
      (s) => s.said && setWhy(said(s.said)),
      () => {},
    );
    const staged = readStages();
    if (kept.filters) return;
    const none = () => setFilters((f) => f ?? NO_FILTERS);
    const saved = () => (app.saved_filters ? app.saved_filters().then((s) => setFilters((f) => f ?? fromSaved(s)), none) : none());
    if (!app.find_kept) return void saved();
    app.find_kept().then((had) => {
      if (!had.filters) return saved();
      // The lists the Bridge kept were read before this page loaded, maybe before a run that just ended applied to some
      // of their jobs. A list read now leaves those out; here this page's stages tell them. So the lists wait for that
      // read, and a list is read again when it fails. Only the lists: the filters, order and words come back at once,
      // and what the student changes during the read, which can take WorkIt's 20 s, stays.
      const lists = had.lists ?? [];
      if (lists.length) {
        setLanded(false);
        staged.then((read) => {
          if (read) kept.lists = new Map(lists);
          setLanded(true);
        });
      }
      setPicked(new Map((had.picked ?? []).map((job) => [job.url, job])));
      setHidden(new Set(had.hidden));
      setSort(had.sort ?? "match");
      setQ(had.filters.q?.[0] ?? "");
      setFilters(had.filters);
    }, saved);
  }, [app]);
  const away = useRef(false);
  useEffect(() => {
    const back = () => {
      if (away.current) readStages();
      away.current = false;
      // Told to add their experiences on WorkIt, they may have: scored jobs take the newest ones' place.
      const { key, filters, sort, list } = kept;
      if (list?.emptyBank && filters)
        app.matches!(filters, sort, 0, PAGE).then(
          (page) => page.empty_bank || keep(key, firstPage(page)),
          () => {}, // the newest jobs stay
        );
    };
    window.addEventListener("focus", back);
    return () => window.removeEventListener("focus", back);
  }, [app]);
  // The search box asks once the student stops typing. Unchanged words ask nothing again.
  useEffect(() => {
    const want = q.trim();
    const t = setTimeout(() => setFilters((f) => (!f || (f.q?.[0] ?? "") === want ? f : { ...f, q: want ? [want] : [] })), 500);
    return () => clearTimeout(t);
  }, [q, !filters]); // words typed before the filters are read wait for them
  const key = filters && listKey(sort, filters);
  // A list kept under its key, here and in the Bridge, or taken out of both with null.
  const store = (of: string, list: List | null) => {
    kept.lists = keptLists(kept.lists, of, list);
    app.keep_list?.(of, kept.lists.get(of) ?? null).catch(() => {});
  };
  // Kept, and shown unless the student went on to another list while it was read. A list of newest jobs shown for want
  // of experiences is never kept: it is read again each time, so the scored list takes its place once they add them.
  const keep = (of: string, next: List) => {
    store(of, next.emptyBank ? null : next);
    if (kept.key !== of) return;
    kept.list = next;
    setList(next);
    setPending(false);
  };
  useEffect(() => {
    if (!key || !filters || !landed) return; // the skeleton till the Bridge's lists land
    let live = true;
    // The list shown, back from another tab, has every page loaded; any other comes back as its first page.
    const had = freshList(kept.key === key && kept.list && !kept.list.emptyBank ? kept.list : kept.lists.get(key));
    Object.assign(kept, { filters, sort, key, list: had });
    setError("");
    setMoreError(false);
    setLoading(false);
    // A list already drawn stays, dimmed, till this one comes; none yet draws the skeleton.
    setList((was) => had ?? was);
    setPending(!had);
    if (had) return;
    app.matches!(filters, sort, 0, PAGE).then(
      (page) => keep(key, firstPage(page)),
      (e: Error) => live && (setError(e.message), setPending(false)),
    );
    return () => void (live = false);
  }, [app, key, tries, landed]); // filters and sort are read through key
  const run = inRun(v);
  // A job with nothing left to do: over in this run, or saved or applied to anywhere. WorkIt lists it no more.
  const gone = (j: Match) => j.applied || run.over.has(jobKey(j.url)) || leaves(stages[j.id]);
  const shown = (list?.jobs ?? []).filter((j) => !hidden.has(j.id) && !gone(j));
  const ready = [...picked.values()].filter((j) => !run.stages.has(jobKey(j.url)) && !gone(j));
  // After a page loads, the keyboard goes on from its first job's title, where the button was.
  const cards = useRef<HTMLDivElement>(null);
  const [focus, setFocus] = useState("");
  useEffect(() => {
    if (focus) cards.current?.querySelector<HTMLElement>(`[data-job="${CSS.escape(focus)}"] h3 :is(a, button)`)?.focus();
  }, [focus]);
  const more = () => {
    if (!list || !filters || !key) return;
    setLoading(true);
    setMoreError(false);
    const left = list.jobs.filter(gone).length;
    const { offset, size } = nextPage(list, left);
    app.matches!(filters, sort, offset, size).then(
      (page) => {
        if (kept.key !== key) return;
        // The bank filled, or emptied, since: this page is another list's, which is read from its start.
        if (page.empty_bank !== list.emptyBank) return void ((kept.list = null), store(key, null), setTries((n) => n + 1));
        const next = nextList(list, page, offset, left);
        keep(key, next);
        setLoading(false);
        setFocus(next.jobs[list.jobs.length]?.id ?? "");
      },
      () => kept.key === key && (setLoading(false), setMoreError(true)),
    );
  };
  const toggle = useCallback(
    (job: Match) =>
      setPicked((was) => {
        const next = new Map(was);
        if (!next.delete(job.url)) next.set(job.url, job);
        return next;
      }),
    [],
  );
  // Saved on WorkIt from this page (the website's bookmark): shown at once, sent through Bridge.save_job, and put back
  // with a line that says so when WorkIt refuses.
  const [saved, setSaved] = useState<Set<string>>(() => new Set());
  const [saveNote, setSaveNote] = useState("");
  const save = useCallback(
    (job: Match, on: boolean) => {
      const flip = (to: boolean) => setSaved((was) => { const next = new Set(was); to ? next.add(job.id) : next.delete(job.id); return next; });
      flip(on);
      setSaveNote("");
      app.save_job?.(job.id, on).then(
        (got) => got.error && (flip(!on), setSaveNote(got.error)),
        () => (flip(!on), setSaveNote(on ? "WorkIt couldn't save that job. Try again in a moment." : "WorkIt couldn't take that job out of saved. Try again in a moment.")),
      );
    },
    [app],
  );
  const hide = useCallback((job: Match) => {
    setHidden((was) => new Set(was).add(job.id));
    setPicked((was) => new Map([...was].filter(([url]) => url !== job.url)));
  }, []);
  const top = topPicks(shown, ready, (j) => run.stages.has(jobKey(j.url)) || sent.has(j.url) || !!stages[j.id]);
  const hid = (list?.jobs ?? []).filter((j) => hidden.has(j.id) && !gone(j)).length;
  // A run whose board never shows: once STARTING_WAIT has passed, and each 5 s after, ask whether it still goes (as
  // the queue screen's Start does in app.tsx).
  useEffect(() => {
    if (!starting || !app.status) return;
    let live = true;
    let timer = setTimeout(function look() {
      app.status!().then(notStarted, (e: Error) => notStarted(e)).then((line) => {
        if (!live) return;
        if (line) setStarting(false), setSent(new Set()), setWhy(line);
        else timer = setTimeout(look, 5_000);
      });
    }, STARTING_WAIT);
    return () => ((live = false), clearTimeout(timer));
  }, [starting, app]);
  const start = () => {
    const links = new Set(ready.map((j) => j.url));
    setStarting(true);
    setSent(links);
    setWhy("");
    app.start!([...links]).then(
      (got) => {
        if (!joined) return; // the run's own board comes, with the window's page loaded again
        const left = (was: Map<string, Match>) => new Map([...was].filter(([url]) => !links.has(url))); // a job picked meanwhile stays
        kept.picked = left(kept.picked); // and when the student left the page meanwhile
        setPicked(left);
        setStarting(false);
        joined(got);
        setTimeout(() => setSent((now) => (now === links ? new Set() : now)), STAGE_COMES);
      },
      (e: Error) => (setStarting(false), setSent(new Set()), setWhy(e.message)),
    );
  };

  // Split View: the job open beside the list, or alone on a narrow window. A job that left the list since (hidden,
  // saved, sent) stays open while it is in the list read; with two panes and none picked, the list's first is open.
  const split = view === "split";
  const openJob = split ? ((list?.jobs ?? []).find((j) => j.id === openId) ?? (twoPanes ? shown[0] : undefined)) : undefined;
  const alone = split && !twoPanes && !!openJob;
  const listScroll = useRef(0); // where a narrow list was, for Back
  const setView = (next: JobsView) => {
    setViewState(next);
    saveView(() => localStorage, next);
    setOpenId(null);
  };
  // Read through a ref, so the memoized cards' handler never goes stale as the window is resized.
  const panes = useRef(twoPanes);
  panes.current = twoPanes;
  const openIt = useCallback((job: Match) => {
    if (!panes.current) (listScroll.current = window.scrollY), window.scrollTo(0, 0);
    setOpenId(job.id);
    setTab("overview");
  }, []);
  // Back to the narrow list, where it was, with the keyboard on the job it opened.
  const back = () => {
    const from = openId ?? "";
    setOpenId(null);
    requestAnimationFrame(() => {
      window.scrollTo(0, listScroll.current);
      document.querySelector<HTMLElement>(`[data-job="${CSS.escape(from)}"] h3 button`)?.focus({ preventScroll: true });
    });
  };
  // The open job's page is read once it opens.
  const openKey = openJob?.id;
  useEffect(() => {
    if (!openKey || pages.has(openKey) || !app.job) return;
    let live = true;
    const got = (detail: JobDetail | Error) => (pages.set(openKey, detail), live && setRead((n) => n + 1));
    app.job(openKey).then(got, got);
    return () => void (live = false);
  }, [app, openKey, pageTries]);
  // Each job opens at its top; in the rail, the open job is brought into view by the rail's own scroll (scrollIntoView
  // would move the window too), only as the job changes or the list lands, not on each Load More.
  const pane = useRef<HTMLDivElement>(null);
  const rail = useRef<HTMLDivElement>(null);
  useEffect(() => {
    pane.current?.scrollTo(0, 0);
    const box = rail.current;
    const row = box?.querySelector<HTMLElement>("[data-open]");
    if (!box || !row) return;
    const at = row.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop;
    if (at < box.scrollTop || at + row.offsetHeight > box.scrollTop + box.clientHeight) box.scrollTop = at - box.clientHeight / 3;
  }, [openKey, !!list]);
  const stageOf = (job: Match) => run.stages.get(jobKey(job.url)) ?? (sent.has(job.url) ? STARTING : undefined);
  const jobProps = (job: Match) => ({
    job,
    picked: picked.has(job.url),
    stage: stageOf(job),
    mark: stageMark(stages[job.id]),
    saved: saved.has(job.id) || stages[job.id] === "saved",
    save: app.save_job ? save : undefined,
    hide,
    toggle,
    open,
  });

  const showHidden = (
    <Button tone="link" size="sm" onClick={() => setHidden(new Set())}>
      {hid === 1 ? "Show the job you hid" : `Show the ${hid} jobs you hid`}
    </Button>
  );
  const busy = (className?: string) => cx("transition-opacity duration-150", pending && "pointer-events-none opacity-50", className);
  // A long wait says it is still working (the website's StillLoading), over the skeleton or the dimmed list.
  const late = (className?: string) => (!list || pending) && !error && <StillLoading key={`${key}:${tries}`} match={sort === "match"} className={className} />;
  const failed = error && (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-card border border-border bg-panel px-4 py-6 text-center text-ink-meta">
      {error}
      <Button onClick={() => setTries(tries + 1)}>Try Again</Button>
    </div>
  );
  const nothing = list && !shown.length && !list.more && (
    <div className={busy("flex flex-col items-center gap-3 rounded-card border border-border bg-panel px-4 py-8 text-center text-ink-meta")}>
      {list.jobs.length ? "That's every job here: the rest are hidden, saved or applied to." : picksOn(filters!) || filters!.q?.length ? "No jobs match these filters. Loosen one, or clear them all." : "No jobs yet. New jobs land here as companies post them."}
      {(picksOn(filters!) > 0 || !!filters!.q?.length) && <Button onClick={() => (setQ(""), setFilters(NO_FILTERS))}>Clear Filters</Button>}
      {hid > 0 && showHidden}
    </div>
  );
  // What the list is: a search's results, the student's best matches, or the newest jobs (jobs-rail.tsx's listTitle).
  const title = filters?.q?.length ? "Search Results" : sort === "match" && !list?.emptyBank ? "Best Matches" : "Newest Jobs";

  // The website's JobsTopRow and filter row (feed-header.tsx): the search at the left, the view at the right end.
  const header = (
    <>
      <div className="flex items-center justify-between gap-3">
        <label className="flex h-10 max-w-80 min-w-48 flex-1 items-center gap-2 rounded-full border border-border-surface bg-panel px-4 text-ink-meta focus-within:border-brand">
          <MagnifyingGlassIcon className="size-4" />
          <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} placeholder="Search jobs or companies" aria-label="Search jobs" className="min-w-0 flex-1 bg-transparent text-ink outline-none!" />
        </label>
        <div className="flex items-center gap-2">
          {/* The window's own ways to pick, which the website's page has no need of: the queue and a pasted link (the
              queue screen), and the five best jobs at once. Off for now (PICK_SHORTCUTS); turned back on, they sit
              here, before the view switch. */}
          {PICK_SHORTCUTS && queue && (
            <Button size="sm" onClick={queue}>
              <PlusIcon className="size-4" /> Paste a Link or Use Your Queue
            </Button>
          )}
          {PICK_SHORTCUTS && top.length > 0 && (
            <Button size="sm" onClick={() => setPicked(new Map([...picked, ...top.map((j): [string, Match] => [j.url, j])]))}>
              <LightningIcon className="size-4" /> Add My Top 5
            </Button>
          )}
          <ViewSwitch view={view} twoPanes={twoPanes} set={setView} />
        </div>
      </div>
      <FilterRow app={app} filters={filters ?? NO_FILTERS} set={setFilters} sort={sort} setSort={setSort} />
    </>
  );
  const notices = (
    <>
      {why &&
        (chromeMissing(why) ? (
          <ChromeNotice line={why} className="mb-3" />
        ) : passwordMissing(why) ? (
          <PasswordNotice line={why} set={setPassword} className="mb-3" />
        ) : (
          <p role="alert" className="mb-3 rounded-card border border-border bg-panel px-4 py-3 text-ink-meta">
            {why}
          </p>
        ))}
      {list?.emptyBank && <BankPrompt app={app} />}
      {saveNote && (
        <p role="alert" className="mb-2 text-ink-meta">
          {saveNote}
        </p>
      )}
    </>
  );
  const pickBar = ready.length > 0 && (
    <div className="rise fixed inset-x-0 bottom-4 z-20 mx-auto flex w-[min(46rem,calc(100%-2rem))] flex-wrap items-center gap-3 rounded-shell bg-ink py-2.5 pr-2.5 pl-4 text-on-brand shadow-lift min-[36rem]:flex-nowrap">
      <span className="flex shrink-0">
        {ready.slice(0, 4).map((j, i) => (
          <span key={j.url} className={cx("rounded-control bg-panel ring-2 ring-panel", i > 0 && "-ml-1.5")}>
            <Logo company={j.company ?? ""} src={j} size="sm" />
          </span>
        ))}
      </span>
      <span className="min-w-0 flex-1 basis-32 text-detail text-ink-faint min-[36rem]:flex-initial min-[36rem]:basis-auto">
        <b className="block text-body text-on-brand">{ready.length === 1 ? "1 job ready" : `${ready.length} jobs ready`}</b>
        We fill them out. You check each one and press Submit.
      </span>
      <button className="ml-auto h-11 shrink-0 cursor-pointer rounded-control px-4 font-medium text-on-brand/80 hover:bg-on-brand/12 hover:text-on-brand" onClick={() => setPicked(new Map())}>
        Clear
      </button>
      <Button tone="primary" size="lg" className="shrink-0" disabled={starting} onClick={start}>
        <LightningIcon className="size-4" />
        {starting ? (joined ? "Adding…" : "Starting…") : joined ? "Add to this run" : "Start applying"}
      </Button>
    </div>
  );
  const leaving = (e: MouseEvent) => (e.target as Element).closest("a[target=_blank]") && (away.current = true);
  // The Split View's list: each job a compact card that opens it. Beside the job, each card is edged on its own; alone,
  // the rows share one white card (KAN-558).
  const railList = (framed: boolean) => (
    <>
      <div ref={cards} role="list" aria-label="Jobs" className={framed ? "flex flex-col gap-2 px-3 pt-3" : "divide-y divide-border-subtle overflow-hidden rounded-card border border-border-surface bg-panel"}>
        {shown.map((job) => {
          const { toggle: _, open: __, ...card } = jobProps(job);
          return (
            <div role="listitem" key={job.id}>
              <CompactCard {...card} current={!!openJob && job.id === openJob.id} framed={framed} openJob={openIt} />
            </div>
          );
        })}
      </div>
      <div className={cx("mt-3 flex flex-col items-stretch gap-2 text-center text-ink-meta", framed && "px-3")}>
        {list?.more && (
          <Button size="sm" disabled={loading} onClick={more}>
            {loading ? "Loading…" : moreError ? "Try Again" : "Load More Jobs"}
          </Button>
        )}
        {moreError && <p role="alert">Couldn't load more jobs. Try again in a moment.</p>}
        {hid > 0 && showHidden}
      </div>
    </>
  );
  const listHead = (className: string) => (
    <div className={className}>
      {list ? (
        <>
          <h2 className="text-body font-semibold text-ink">{title}</h2>
          <div className="mt-0.5 text-meta text-ink-meta">
            {shown.length} {shown.length === 1 ? "job" : "jobs"}
            {list.more ? " loaded" : ""}
          </div>
        </>
      ) : (
        // The title's and the count's lines, as bars over the list's own.
        <div aria-hidden>
          <div className="flex h-5 items-center">
            <Bone className="h-3.5 w-24" />
          </div>
          <div className="mt-0.5 flex h-3.75 items-center">
            <Bone className="h-2.5 w-14" />
          </div>
        </div>
      )}
    </div>
  );

  // A narrow window's Split View, a job open: the job alone, with Back to the list.
  if (alone && openJob)
    return (
      <div className="pb-24" onClickCapture={leaving}>
        <JobPage {...jobProps(openJob)} detail={pages.get(openJob.id)} tab={tab} setTab={setTab} back={back} split={false} retry={() => (pages.delete(openJob.id), setPageTries((n) => n + 1))} />
        {pickBar}
      </div>
    );

  // Split View with room for two panes (jobs-rail.tsx): the header over one panel to the window's foot, the list down
  // its left and the open job beside it, each scrolling on its own. The frame is held to the height under the shell's
  // top bar (--top-bar; the page under it doesn't scroll), and each pane's height is its box's, set by `absolute inset-0`, never a
  // flex basis of 0 in a column: WebKit, which draws the app, gave such a child no height at all (All Filters,
  // 2026-12-01). -mt-3 and -mb-16 take back <main>'s own padding above and below Find (`data-fills-window` marks the
  // page that fills the window).
  if (split && twoPanes)
    return (
      <div data-fills-window className="sticky top-(--top-bar) -mt-3 -mb-16 flex h-[calc(100dvh-var(--top-bar))] flex-col pt-3" onClickCapture={leaving}>
        <div className="shrink-0 pb-3">
          {header}
          {notices}
        </div>
        {failed || nothing || (
          <div className="relative min-h-0 flex-auto">
            <div aria-busy={pending} className={busy("absolute inset-0 flex overflow-hidden rounded-t-card border border-b-0 border-border-surface bg-panel")}>
              <aside aria-label="Jobs list" className="flex w-[clamp(20rem,calc(100%-48rem),34rem)] shrink-0 flex-col border-r border-border-surface">
                {/* The job's action bar's height, so the heading lines up with the bar beside it. */}
                {listHead("flex h-15 shrink-0 flex-col justify-center px-4")}
                <div className="relative min-h-0 flex-auto">
                  <div ref={rail} className={cx("absolute inset-0 overflow-y-auto overscroll-none [scrollbar-width:none]", ready.length ? "pb-24" : "pb-4")}>
                    {late("px-4 pt-3")}
                    {list ? railList(true) : <RailSkeleton framed />}
                  </div>
                </div>
              </aside>
              <div ref={pane} className={cx("relative min-w-0 flex-1 overflow-y-auto overscroll-none px-4", ready.length ? "pb-24" : "pb-6")}>
                {openJob ? <JobPage {...jobProps(openJob)} detail={pages.get(openJob.id)} tab={tab} setTab={setTab} split retry={() => (pages.delete(openJob.id), setPageTries((n) => n + 1))} /> : <JobPageSkeleton />}
              </div>
            </div>
          </div>
        )}
        {pickBar}
      </div>
    );

  return (
    <div className="pb-24" onClickCapture={leaving}>
      {/* The search and filters stay in reach while the list scrolls under them, below the window's own header. */}
      {/* A hairline marks it once the list scrolls under it, as the website's feed header (feed-header.tsx): gone at
          rest, where the list starts below it anyway. */}
      <div className={cx("sticky top-(--top-bar) z-5 -mx-6 bg-app px-6 pt-3 pb-4 transition-shadow", scrolled && "shadow-[0_1px_0_var(--color-border)]")}>{header}</div>
      {notices}
      {/* No status row: while a list is read the skeleton (or the list before it, dimmed) holds its place, and only a
          long wait adds a line over it. */}
      {late("mb-3")}
      {failed ||
        (!list ? (
          split ? (
            <RailSkeleton framed={false} />
          ) : (
            <CardsSkeleton />
          )
        ) : (
          nothing ||
          (split ? (
            // A narrow window's Split View: the list alone (jobs-rail.tsx below @4xl/main); a job opens by itself.
            <div aria-busy={pending} className={busy()}>
              {listHead("pt-1 pb-3")}
              {railList(false)}
            </div>
          ) : (
            <div aria-busy={pending} className={busy()}>
              <div ref={cards} role="list" aria-label="Jobs" className="flex flex-col gap-3">
                {shown.map((job) => (
                  <Card key={job.id} {...jobProps(job)} />
                ))}
              </div>
              <div className="mt-6 flex flex-col items-center gap-2 text-ink-meta">
                {list.more ? (
                  <Button disabled={loading} onClick={more}>
                    {loading ? "Loading…" : moreError ? "Try Again" : "Load More Jobs"}
                  </Button>
                ) : sort === "match" && !list.emptyBank ? (
                  // Best Match scores the jobs nearest the student's experience (the API's CANDIDATES), not every one.
                  <>
                    <p>Those are your best matches.</p>
                    <Button onClick={() => setSort("newest")}>See Every Job, Newest First</Button>
                  </>
                ) : (
                  <p>That's every job that matches.</p>
                )}
                {moreError && <p role="alert">Couldn't load more jobs. Try again in a moment.</p>}
                {hid > 0 && showHidden}
              </div>
            </div>
          ))
        ))}
      {pickBar}
    </div>
  );
}

// The website's view switch (view-switch.tsx) at the search row's right end: two glyphs named by their tooltips, Card
// View (rows) and Split View (a sidebar), on the website's segmented track. Where there is no room for two panes, Split
// View is the list alone, drawn as a list's glyph under the same name, as the website's is.
function ViewSwitch({ view, twoPanes, set }: { view: JobsView; twoPanes: boolean; set: (view: JobsView) => void }) {
  return (
    <Segmented
      label="View"
      value={view}
      pick={(next) => set(next as JobsView)}
      options={[
        { value: "cards", name: "Card View", label: <RowsIcon aria-hidden className="size-4" /> },
        { value: "split", name: "Split View", label: twoPanes ? <SidebarSimpleIcon aria-hidden className="size-4" /> : <ListBulletsIcon aria-hidden className="size-4" /> },
      ]}
    />
  );
}

// `stage`: where this run is with it, when it has it. `mark`: else what WorkIt has of it already ("In your queue", "Needs
// you", "Skipped"), or "".
type CardProps = { job: Match; picked: boolean; stage?: RunStage; mark: string; saved: boolean; save?: (job: Match, on: boolean) => void; toggle: (job: Match) => void; hide: (job: Match) => void; open: (key: string) => void };

// How long after a run's answer it may take to show a job's stage (the state comes each second).
const STAGE_COMES = 3_000;

// Drawn again only when what it shows changes. The state comes each second with a new stage of the same words, and
// what its buttons do never changes.
const same = (a: CardProps, b: CardProps) =>
  a.job === b.job && a.picked === b.picked && a.mark === b.mark && a.saved === b.saved && JSON.stringify(a.stage) === JSON.stringify(b.stage);

// A card's facts and its match column, narrower where the page is (only Linux's window goes under 900px, KAN-860): at the
// full 240px the match left the title 90px of a 600px window. Below 34rem of page it goes under the card's buttons.
const FACTS = "grid-cols-2 @2xl/main:grid-cols-3";
const MATCH = "w-full @min-[34rem]/main:w-44 @2xl/main:w-60";
const SIDE = "flex-col @min-[34rem]/main:flex-row";

// One job, as the website's card. A press anywhere on one Auto Apply fills picks it; one it can't fill, or one this
// run has, is not picked.
const Card = memo(function Card({ job, picked, stage, mark, saved, save, toggle, hide, open }: CardProps) {
  const picks = job.auto_apply && !stage;
  return (
    <article
      role="listitem"
      data-job={job.id}
      onClick={picks ? () => toggle(job) : undefined}
      className={cx("flex rounded-card border bg-panel transition hover:border-ink-meta hover:shadow-lift", SIDE, picks && "cursor-pointer", picked && !stage ? "border-brand ring-1 ring-brand" : "border-border-surface")}
    >
      <div className="flex min-w-0 flex-1 flex-col p-4">
        <div className="flex items-start gap-3">
          <span className="@min-[34rem]/main:hidden">
            <Logo company={job.company ?? ""} src={job} size="xl" />
          </span>
          <span className="hidden @min-[34rem]/main:block">
            <Logo company={job.company ?? ""} src={job} size="2xl" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap gap-1.5">
              {job.posted_at ? <Badge tone="bg-positive-tint text-positive-ink">{ago(job.posted_at)}</Badge> : <Badge tone="bg-inert-tint text-ink-meta italic">Post date not listed</Badge>}
              {job.auto_apply && (
                <Badge tone="bg-brand-tint text-brand">
                  <LightningIcon className="size-3.5" /> Auto Apply
                </Badge>
              )}
              {mark && !stage && <Badge tone="bg-inert-tint text-ink-meta">{mark}</Badge>}
            </div>
            <h3 title={job.title ?? ""} className="mt-1 line-clamp-2 text-title @min-[34rem]/main:block @min-[34rem]/main:truncate">
              <PageLink job={job} className="hover:text-brand">
                {job.title || "A job"}
              </PageLink>
            </h3>
            <div className="truncate text-body">{job.company}</div>
          </div>
          {/* The card's top right, as the website's (listing-card.tsx): Not Interested and Save as bare glyphs, then ⋯. */}
          <JobGlyphs job={job} saved={saved} save={save} hide={hide} className="-mt-1 -mr-1" />
        </div>
        <FactGrid job={job} columns={FACTS} className="mt-3 border-t border-border pt-3" />
        <div className="mt-auto pt-3">
          <div className="flex flex-wrap items-center justify-end gap-2 border-t border-border pt-3">
            <JobActions job={job} picked={picked} stage={stage} toggle={toggle} open={open} />
          </div>
        </div>
      </div>
      <MatchTile job={job} className={cx(MATCH, "p-2")} />
    </article>
  );
}, same);

// An empty experience bank: WorkIt has nothing to score jobs against, so the list is the newest jobs. Its two ways to
// fill the bank open on WorkIt, in the student's own browser; back in the window, the list is read again.
function BankPrompt({ app }: { app: App }) {
  const go = (page: "resumes" | "experiences") => void app.open_workit?.(page).catch(() => {});
  return (
    <section aria-labelledby="find-bank" className="mb-3 rounded-card border border-border-surface bg-panel p-4">
      <h2 id="find-bank" className="text-subtitle">
        Add Your Experiences
      </h2>
      <p className="mt-1 text-ink-meta">You have no experiences on WorkIt yet, so WorkIt can't match jobs to you. Upload a resume to fill them in, or tell WorkIt about one thing you did. Until then, these are the newest jobs.</p>
      {app.open_workit && (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button tone="primary" size="sm" onClick={() => go("resumes")}>
            <FileArrowUpIcon aria-hidden className="size-4" />
            Upload a Resume
            <ArrowSquareOutIcon aria-hidden className="size-3.5" />
          </Button>
          <Button size="sm" onClick={() => go("experiences")}>
            <PlusIcon aria-hidden className="size-4" />
            Add What You Did
            <ArrowSquareOutIcon aria-hidden className="size-3.5" />
          </Button>
        </div>
      )}
    </section>
  );
}

// Four cards in the job card's own shape while the first page is read: the logo tile; the badge, title and company;
// the ruled facts in their 20px rows; the ruled buttons; and the match tile with its ring. The status line above says
// what is happening, so these are hidden from screen readers.
function CardsSkeleton() {
  return (
    <div aria-hidden className="flex flex-col gap-3">
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className={cx("flex rounded-card border border-border-surface bg-panel", SIDE)}>
          <div className="flex min-w-0 flex-1 flex-col p-4">
            <div className="flex items-start gap-3">
              <Bone className="size-20 shrink-0" />
              <div className="flex-1 space-y-2">
                <Bone className="h-6 w-32 rounded-full" />
                <Bone className="h-6 w-2/3" />
                <Bone className="h-4 w-1/3" />
              </div>
            </div>
            <div className={cx("mt-3 grid gap-x-4 gap-y-2 border-t border-border pt-3", FACTS)}>
              {[0, 1, 2, 3, 4, 5].map((f) => (
                <span key={f} className="flex h-5 items-center">
                  <Bone className="h-3.5 w-4/5" />
                </span>
              ))}
            </div>
            <div className="mt-auto pt-3">
              <div className="flex justify-end gap-2 border-t border-border pt-3">
                <Bone className="h-9 w-28" />
                <Bone className="h-9 w-40" />
              </div>
            </div>
          </div>
          <div className={cx("flex shrink-0 p-2", MATCH)}>
            <div className="flex flex-1 flex-col items-center justify-center gap-2 rounded-card bg-well px-4 py-3">
              <Bone className="size-22 rounded-full" />
              <Bone className="h-4 w-24" />
              <Bone className="h-3 w-36" />
              <Bone className="h-3 w-32" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

