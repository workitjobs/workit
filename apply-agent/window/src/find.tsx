// Find jobs: the website's Jobs page (frontend/src/app/(seeker)/jobs) in the window: its search, filters, orders, cards
// with the match rail, and Load More through every job, to pick from and start applying in one go.
// app_window.Bridge.matches reads each page; a pick starts a run of its link, as a ticked queued job does.
import {
  ArrowSquareOutIcon,
  BookmarkSimpleIcon,
  CaretDownIcon,
  DotsThreeIcon,
  NotePencilIcon,
  ProhibitIcon,
  BuildingOfficeIcon,
  CalendarBlankIcon,
  CheckIcon,
  CircleNotchIcon,
  ClockIcon,
  ClockUserIcon,
  FileArrowUpIcon,
  LightningIcon,
  MagnifyingGlassIcon,
  MapPinIcon,
  MoneyIcon,
  PlusIcon,
  StepsIcon,
  WarningCircleIcon,
  WarningIcon,
  XIcon,
} from "@phosphor-icons/react";
import { memo, useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import type { App, Filters, Match, MatchPage, Sort } from "./bridge.ts";
import { FilterRow, STYLE_ICON } from "./find-filters.tsx";
import { ago, facts, FRESH_FOR, fromSaved, inRun, leaves, listKey, nextList, nextPage, NO_FILTERS, PAGE, picksOn, stageMark, STEPS, tier, topPicks, type List, type RunStage } from "./find-view.ts";
import { Button, GLYPH, Logo, cx, useDismiss, ChromeNotice } from "./ui.tsx";
import { jobKey, notStarted, STARTING_WAIT, type View, chromeMissing } from "./view.ts";
import { said } from "./words.ts";

// What Find jobs last showed: coming back finds the same list, every page of it until it is FRESH_FOR old, with the
// picks made and the jobs hidden. Only while the window's page is loaded: a run that starts or ends loads it again
// (app_window.Bridge.show_board), and the Bridge keeps what narrows the list, the picks and the jobs hidden over that.
const kept = {
  filters: null as Filters | null,
  sort: "match" as Sort,
  key: "",
  list: null as List | null,
  stages: {} as Record<string, string>,
  picked: new Map<string, Match>(),
  hidden: new Set<string>(),
};
const firstPage = (page: MatchPage): List => ({ jobs: page.jobs, next: page.jobs.length, more: page.more, emptyBank: page.empty_bank, at: Date.now() });

// How long "Finding jobs that fit you…" shows before the page says the first search is slow.
// "Paste a Link or Use Your Queue" and "Add My Top 5" (2026-12-01): hidden till they are drawn to match the website's
// Jobs page. The queue screen and topPicks stay; true brings both buttons back.
const PICK_SHORTCUTS = false;
const SLOW_MATCHES = 6_000;

// During a run (`joined`), Start applying adds the picks to it, and the queue's link is gone: the queue starts runs.
// `open` goes to a job's to-do on home, by its key.
export function Find({ app, v, open, queue, joined }: { app: App; v: View; open: (key: string) => void; queue?: () => void; joined?: (got: { added?: number; later?: number }) => void }) {
  // Null until the student's saved preferences are read: the list opens under them, as the website's does.
  const [filters, setFilters] = useState<Filters | null>(kept.filters);
  const [sort, setSort] = useState<Sort>(kept.sort);
  const [q, setQ] = useState(kept.filters?.q?.[0] ?? "");
  const [list, setList] = useState<List | null>(null);
  const [error, setError] = useState("");
  const [tries, setTries] = useState(0);
  const [loading, setLoading] = useState(false); // Load More's page is being read
  const [moreError, setMoreError] = useState(false);
  const [hidden, setHidden] = useState(kept.hidden);
  const [picked, setPicked] = useState(kept.picked);
  // The stage of each application the student has on WorkIt, by its job's id.
  const [stages, setStages] = useState(kept.stages);
  useEffect(() => void Object.assign(kept, { hidden, picked, stages }), [hidden, picked, stages]);
  useEffect(() => {
    if (filters) app.keep_find?.({ filters, sort, picked: [...picked.values()], hidden: [...hidden] }).catch(() => {});
  }, [app, filters, sort, picked, hidden]);
  const [starting, setStarting] = useState(false);
  const [sent, setSent] = useState<Set<string>>(new Set()); // the links handed to a run, till it shows their stage
  const [why, setWhy] = useState(""); // why the last run couldn't start or stopped
  useEffect(() => {
    app.status?.().then(
      (s) => s.said && setWhy(said(s.said)),
      () => {},
    );
    if (kept.filters) return;
    const none = () => setFilters((f) => f ?? NO_FILTERS);
    const saved = () => (app.saved_filters ? app.saved_filters().then((s) => setFilters((f) => f ?? fromSaved(s)), none) : none());
    if (!app.find_kept) return void saved();
    app.find_kept().then((had) => {
      if (!had.filters) return saved();
      setPicked(new Map((had.picked ?? []).map((job) => [job.url, job])));
      setHidden(new Set(had.hidden));
      setSort(had.sort ?? "match");
      setQ(had.filters.q?.[0] ?? "");
      setFilters(had.filters);
    }, saved);
  }, [app]);
  // What the student saves or applies to on WorkIt's website, a job's page away, changes the list here: read as Find
  // jobs opens, and again when they come back from a link of it.
  const away = useRef(false);
  useEffect(() => {
    const read = () =>
      app.stages?.().then(setStages, () => {}); // the cards then say what they last said
    const back = () => {
      if (away.current) read();
      away.current = false;
      // Told to add their experiences on WorkIt, they may have: scored jobs take the newest ones' place.
      const { key, filters, sort, list } = kept;
      if (list?.emptyBank && filters)
        app.matches!(filters, sort, 0, PAGE).then(
          (page) => page.empty_bank || keep(key, firstPage(page)),
          () => {}, // the newest jobs stay
        );
    };
    read();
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
  // Shown and kept, unless the student went on to another list while it was read.
  const keep = (of: string, next: List) => {
    if (kept.key !== of) return;
    kept.list = next;
    setList(next);
  };
  useEffect(() => {
    if (!key || !filters) return;
    let live = true;
    const had = kept.key === key && kept.list && !kept.list.emptyBank && Date.now() - kept.list.at < FRESH_FOR ? kept.list : null;
    Object.assign(kept, { filters, sort, key, list: had });
    setError("");
    setMoreError(false);
    setLoading(false);
    setList(had);
    if (had) return;
    app.matches!(filters, sort, 0, PAGE).then(
      (page) => keep(key, firstPage(page)),
      (e: Error) => live && setError(e.message),
    );
    return () => void (live = false);
  }, [app, key, tries]); // filters and sort are read through key
  // Scoring the first time takes WorkIt up to a minute (app_window.MATCHES_WAIT): past a few seconds, say so.
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    setSlow(false);
    if (list || error) return;
    const t = setTimeout(() => setSlow(true), SLOW_MATCHES);
    return () => clearTimeout(t);
  }, [list, error]);
  const run = inRun(v);
  // A job with nothing left to do: over in this run, or saved or applied to anywhere. WorkIt lists it no more.
  const gone = (j: Match) => j.applied || run.over.has(jobKey(j.url)) || leaves(stages[j.id]);
  const shown = (list?.jobs ?? []).filter((j) => !hidden.has(j.id) && !gone(j));
  const ready = [...picked.values()].filter((j) => !run.stages.has(jobKey(j.url)) && !gone(j));
  // After a page loads, the keyboard goes on from its first job, where the button was.
  const cards = useRef<HTMLDivElement>(null);
  const [focus, setFocus] = useState("");
  useEffect(() => {
    if (focus) cards.current?.querySelector<HTMLElement>(`[data-job="${CSS.escape(focus)}"] a`)?.focus();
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
        if (page.empty_bank !== list.emptyBank) return void ((kept.list = null), setTries((n) => n + 1));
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
  const showHidden = (
    <Button tone="link" size="sm" onClick={() => setHidden(new Set())}>
      {hid === 1 ? "Show the job you hid" : `Show the ${hid} jobs you hid`}
    </Button>
  );
  return (
    <div className="pb-24" onClickCapture={(e) => (e.target as Element).closest("a[target=_blank]") && (away.current = true)}>
      {/* The search and filters stay in reach while the list scrolls under them, below the window's own header. */}
      <div className="sticky top-(--bar) z-5 -mx-6 bg-app px-6 pt-3 pb-2">
        <div className="flex items-center gap-2.5">
          <label className="flex h-10 flex-1 items-center gap-2 rounded-full border border-border-surface bg-panel px-4 text-ink-meta focus-within:border-brand">
            <MagnifyingGlassIcon className="size-4" />
            <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} placeholder="Search jobs or companies" aria-label="Search jobs" className="flex-1 bg-transparent text-ink outline-none!" />
          </label>
        </div>
        <FilterRow app={app} filters={filters ?? NO_FILTERS} set={setFilters} sort={sort} setSort={setSort} />
      </div>
      {why &&
        (chromeMissing(why) ? (
          <ChromeNotice line={why} className="mb-3" />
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
      {/* The window's own ways to pick, which the website's page has no need of: the queue and a pasted link (the queue
          screen), and the five best jobs at once. Off for now (PICK_SHORTCUTS, 2026-12-01, the user's call): neither
          matches the website's page yet. Turned back on, they sit together here as quiet buttons. */}
      {(!list || shown.length > 0) && !error && (
        <div className="mb-2 flex min-h-9 items-center justify-between gap-3 text-ink-meta">
          <span role="status">{!list && (!slow ? "Finding jobs that fit you…" : sort === "match" ? "Still scoring jobs against your experience. The first search can take up to a minute." : "Still reading the newest jobs.")}</span>
          <div className="flex items-center gap-2">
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
          </div>
        </div>
      )}
      {error ? (
        <div role="alert" className="flex flex-col items-center gap-3 rounded-card border border-border bg-panel px-4 py-6 text-center text-ink-meta">
          {error}
          <Button onClick={() => setTries(tries + 1)}>Try Again</Button>
        </div>
      ) : !list ? (
        <CardsSkeleton />
      ) : !shown.length && !list.more ? (
        <div className="flex flex-col items-center gap-3 rounded-card border border-border bg-panel px-4 py-8 text-center text-ink-meta">
          {list.jobs.length ? "That's every job here: the rest are hidden, saved or applied to." : picksOn(filters!) || filters!.q?.length ? "No jobs match these filters. Loosen one, or clear them all." : "No jobs yet. New jobs land here as companies post them."}
          {(picksOn(filters!) > 0 || !!filters!.q?.length) && <Button onClick={() => (setQ(""), setFilters(NO_FILTERS))}>Clear Filters</Button>}
          {hid > 0 && showHidden}
        </div>
      ) : (
        <>
          <div ref={cards} role="list" aria-label="Jobs" className="flex flex-col gap-3">
            {shown.map((job) => (
              <Card
                key={job.id}
                job={job}
                picked={picked.has(job.url)}
                stage={run.stages.get(jobKey(job.url)) ?? (sent.has(job.url) ? STARTING : undefined)}
                mark={stageMark(stages[job.id])}
                saved={saved.has(job.id) || stages[job.id] === "saved"}
                save={app.save_job ? save : undefined}
                toggle={toggle}
                hide={hide}
                open={open}
              />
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
        </>
      )}
      {ready.length > 0 && (
        <div className="rise fixed inset-x-0 bottom-4 z-20 mx-auto flex w-[min(46rem,calc(100%-2rem))] items-center gap-3 rounded-shell bg-ink py-2.5 pr-2.5 pl-4 text-on-brand shadow-lift">
          <span className="flex">
            {ready.slice(0, 4).map((j, i) => (
              <span key={j.url} className={cx("rounded-control bg-panel ring-2 ring-panel", i > 0 && "-ml-1.5")}>
                <Logo company={j.company ?? ""} src={j} size="sm" />
              </span>
            ))}
          </span>
          <span className="min-w-0 text-detail text-ink-faint">
            <b className="block text-body text-on-brand">{ready.length === 1 ? "1 job ready" : `${ready.length} jobs ready`}</b>
            We fill them out. You check each one and press Submit.
          </span>
          <button className="ml-auto h-11 cursor-pointer rounded-control px-4 font-medium text-on-brand/80 hover:bg-on-brand/12 hover:text-on-brand" onClick={() => setPicked(new Map())}>
            Clear
          </button>
          <Button tone="primary" size="lg" disabled={starting} onClick={start}>
            <LightningIcon className="size-4" />
            {starting ? (joined ? "Adding…" : "Starting…") : joined ? "Add to this run" : "Start applying"}
          </Button>
        </div>
      )}
    </div>
  );
}

// `stage`: where this run is with it, when it has it. `mark`: else what WorkIt has of it already ("In your queue", "Needs
// you", "Skipped"), or "".
type CardProps = { job: Match; picked: boolean; stage?: RunStage; mark: string; saved: boolean; save?: (job: Match, on: boolean) => void; toggle: (job: Match) => void; hide: (job: Match) => void; open: (key: string) => void };

// Handed to a run that hasn't shown its stage yet, and how long after its answer that may take (the state comes each
// second).
const STARTING: RunStage = { words: "Starting", step: 1, tone: "working" };
const STAGE_COMES = 3_000;

// Drawn again only when what it shows changes. The state comes each second with a new stage of the same words, and
// what its buttons do never changes.
const same = (a: CardProps, b: CardProps) =>
  a.job === b.job && a.picked === b.picked && a.mark === b.mark && a.saved === b.saved && JSON.stringify(a.stage) === JSON.stringify(b.stage);

// One job, as the website's card. A press anywhere on one Auto Apply fills picks it; one it can't fill, or one this
// run has, is not picked.
const Card = memo(function Card({ job, picked, stage, mark, saved, save, toggle, hide, open }: CardProps) {
  const f = facts(job);
  const picks = job.auto_apply && !stage;
  return (
    <article
      role="listitem"
      data-job={job.id}
      onClick={picks ? () => toggle(job) : undefined}
      className={cx("flex rounded-card border bg-panel transition hover:border-ink-meta hover:shadow-lift", picks && "cursor-pointer", picked && !stage ? "border-brand ring-1 ring-brand" : "border-border-surface")}
    >
      <div className="flex min-w-0 flex-1 flex-col p-4">
        <div className="flex items-start gap-3">
          <Logo company={job.company ?? ""} src={job} size="2xl" />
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
            <h3 title={job.title ?? ""} className="mt-1 truncate text-title">
              <PageLink job={job} className="hover:text-brand">
                {job.title || "A job"}
              </PageLink>
            </h3>
            <div className="truncate text-body">{job.company}</div>
          </div>
          {/* The card's top right, as the website's (listing-card.tsx): Not Interested and Save as bare glyphs, then ⋯. */}
          <div className="-mt-1 -mr-1 flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
            <button title="Not interested" aria-label={`Not Interested in ${job.title}`} className={GLYPH} onClick={() => hide(job)}>
              <ProhibitIcon className="size-4" />
            </button>
            {save && (
              <button
                title={saved ? "Saved" : "Save"}
                aria-label={saved ? `Remove ${job.title} from saved` : `Save ${job.title}`}
                aria-pressed={saved}
                className={cx(GLYPH, saved && "text-brand hover:text-brand")}
                onClick={() => save(job, !saved)}
              >
                <BookmarkSimpleIcon className="size-4" weight={saved ? "fill" : "regular"} />
              </button>
            )}
            <Menu
              label={`More for ${job.title}`}
              trigger={<DotsThreeIcon className="size-4" weight="bold" />}
              triggerClass={GLYPH}
              items={[{ label: "View on WorkIt", note: "The job's page, with its description, in your browser.", href: job.page, icon: <ArrowSquareOutIcon className="size-4" /> }]}
            />
          </div>
        </div>
        <div className="mt-3 grid grid-cols-3 gap-x-4 gap-y-2 border-t border-border pt-3">
          <Fact icon={<MapPinIcon />} title={f.places.length > 1 ? "" : undefined}>
            {f.places.length > 1 ? <Places places={f.places} /> : f.places[0]}
          </Fact>
          <Fact icon={<ClockUserIcon />}>{f.type}</Fact>
          <Fact icon={<MoneyIcon />}>{f.pay}</Fact>
          <Fact icon={<StyleIcon style={job.work_style} />}>{f.style}</Fact>
          <Fact icon={<StepsIcon />}>{f.level}</Fact>
          <Fact icon={<CalendarBlankIcon />}>{f.start}</Fact>
        </div>
        <div className="mt-auto pt-3">
          <div className="flex items-center justify-end gap-2 border-t border-border pt-3">
            {stage && <Stage stage={stage} />}
            {!stage && (
              <a href={`${job.page}/tailor`} target="_blank" rel="noreferrer noopener" title="Opens Tailor on WorkIt" className={LINK} onClick={(e) => e.stopPropagation()}>
                <NotePencilIcon className="size-4" /> Tailor My Resume
              </a>
            )}
            {stage ? (
              stage.key !== undefined && (
                // A held form's Fix is amber with the warning glyph, apart from Review and Submit (the Queue's cards'
                // own, progress.tsx).
                <Button tone={stage.tone === "stopped" ? "secondary" : stage.tone === "needs" ? "caution" : "primary"} onClick={() => open(stage.key!)}>
                  {stage.tone === "needs" && <WarningIcon aria-hidden className="size-4" />}
                  {stage.tone === "ready" ? "Review and Submit" : stage.tone === "stopped" ? "See why" : "Fix"}
                </Button>
              )
            ) : job.auto_apply ? (
              <AutoApplySplit job={job} picked={picked} toggle={toggle} />
            ) : (
              <a href={job.url} target="_blank" rel="noreferrer noopener" className={LINK}>
                Apply Now <ArrowSquareOutIcon className="size-4" />
              </a>
            )}
          </div>
        </div>
      </div>
      <aside aria-label="Why this matches" className="flex w-60 shrink-0 p-2">
        <div className="flex flex-1 flex-col items-center justify-center gap-2 rounded-card bg-well px-4 py-3">
          <Ring score={job.match ?? null} />
          {job.match == null ? (
            <p className="text-note font-semibold text-ink-meta">No score yet</p>
          ) : (
            <>
              <p className="font-semibold">{tier(job.match).label}</p>
              <ul className="mt-1 flex w-fit max-w-full flex-col gap-1.5">
                {job.highlights?.map((h) => (
                  <li key={h.text} className="flex items-start gap-1.5">
                    <span className="sr-only">{h.met ? "In your favour:" : "Worth weighing:"}</span>
                    <span aria-hidden className="mt-0.5 grid size-4 shrink-0 place-items-center">
                      {h.met ? <CheckIcon className="size-4 text-positive-ink" /> : <span className="size-1.5 rounded-full bg-ink-faint" />}
                    </span>
                    <span title={h.detail ?? h.text} className={cx("line-clamp-2 text-label", h.met ? "text-ink" : "text-ink-muted")}>
                      {h.text}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </aside>
    </article>
  );
}, same);

const STAGE_TEXT = { waiting: "text-ink-meta", working: "text-brand-ink", needs: "text-warning-deep", ready: "text-positive-ink", stopped: "text-warning-deep" };
const STAGE_BAR = { waiting: "bg-ink-faint", working: "bg-brand", needs: "bg-warning-fill", ready: "bg-positive", stopped: "bg-ink-faint" };

// Where Apply is with the job: in words, over a bar with a part for each of STEPS.
function Stage({ stage }: { stage: RunStage }) {
  const Icon = { waiting: ClockIcon, working: CircleNotchIcon, needs: WarningCircleIcon, ready: CheckIcon, stopped: WarningCircleIcon }[stage.tone];
  return (
    <span role="status" title={stage.why} className="mr-auto min-w-0">
      <span className={cx("flex items-center gap-1.5 text-label font-semibold", STAGE_TEXT[stage.tone])}>
        <Icon aria-hidden className={cx("size-4 shrink-0", stage.tone === "working" && "animate-spin motion-reduce:animate-none")} />
        <span className="truncate">{stage.words}</span>
      </span>
      <span aria-hidden className="mt-1.5 flex gap-1">
        {STEPS.map((name, i) => (
          <span key={name} title={name} className={cx("h-1 w-9 rounded-full", i < stage.step ? STAGE_BAR[stage.tone] : "bg-border")} />
        ))}
      </span>
    </span>
  );
}

const LINK = "inline-flex h-9 items-center gap-2 rounded-control border border-border-surface bg-panel px-4 font-medium whitespace-nowrap hover:bg-hover";

// The job's own page on WorkIt (its description, Tailor, Save), in the student's browser: pywebview opens a
// target=_blank there, as on the To-dos page. It never picks the card it is on.
const PageLink = ({ job, className, children }: { job: Match; className: string; children: ReactNode }) => (
  <a href={job.page} target="_blank" rel="noreferrer noopener" aria-label={`${job.title} at ${job.company}, on WorkIt`} className={className} onClick={(e) => e.stopPropagation()}>
    {children}
  </a>
);

const Badge = ({ tone, children }: { tone: string; children: ReactNode }) => <span className={cx("flex h-6 items-center gap-1 rounded-full px-2 text-note", tone)}>{children}</span>;

const StyleIcon = ({ style }: { style: Match["work_style"] }) => {
  const Icon = STYLE_ICON[style ?? ""] ?? BuildingOfficeIcon;
  return <Icon />;
};

// A fact the posting doesn't state keeps its place, so each sits in the same column on every card.
const Fact = ({ icon, title, children }: { icon: ReactNode; title?: string; children?: ReactNode }) =>
  children ? (
    <span title={title ?? String(children)} className="flex min-w-0 items-center gap-2 text-body [&>svg]:size-4 [&>svg]:shrink-0 [&>svg]:text-ink-muted">
      {icon}
      {typeof children === "string" ? <span className="truncate">{children}</span> : children}
    </span>
  ) : (
    <span className="h-5" />
  );

// A job in more than one place shows the first, then "+2 more", which opens every place in a small list: on hover, a
// press or a key. The first place truncates and "+N more" never does, so the way to the rest always shows. A press on
// it, or in its list, never picks the card. The list sits under the sticky search (z-5) and over the cards below.
function Places({ places }: { places: string[] }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLSpanElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useDismiss(open, () => setOpen(false), [root], button);
  useEffect(() => () => clearTimeout(timer.current), []);
  // The mouse opens it after a short rest, and closes it a moment after it leaves, so crossing the gap keeps it open.
  const later = (to: boolean) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setOpen(to), to ? 150 : 200);
  };
  const [first, ...rest] = places;
  return (
    <span ref={root} className="relative flex min-w-0 items-baseline gap-1" onMouseEnter={() => later(true)} onMouseLeave={() => later(false)} onClick={(e) => e.stopPropagation()}>
      <span className="truncate">{first}</span>
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-label={`${rest.length} more ${rest.length === 1 ? "place" : "places"}`}
        className="shrink-0 cursor-pointer whitespace-nowrap text-brand-ink underline decoration-dotted underline-offset-2 hover:text-brand-hover"
        onClick={() => (clearTimeout(timer.current), setOpen(!open))}
      >
        +{rest.length} more
      </button>
      {open && (
        <span role="group" aria-label={`${places.length} places`} className="absolute top-full left-0 z-4 mt-1 w-max max-w-72 cursor-default rounded-card border border-border bg-panel p-3 shadow-lift">
          <span className="block text-note text-ink-meta">{places.length} places</span>
          <span role="list" className="mt-1.5 flex flex-col gap-1">
            {places.map((place) => (
              <span role="listitem" key={place}>
                {place}
              </span>
            ))}
          </span>
        </span>
      )}
    </span>
  );
}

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
        <div key={i} className="flex rounded-card border border-border-surface bg-panel">
          <div className="flex min-w-0 flex-1 flex-col p-4">
            <div className="flex items-start gap-3">
              <Bone className="size-20 shrink-0" />
              <div className="flex-1 space-y-2">
                <Bone className="h-6 w-32 rounded-full" />
                <Bone className="h-6 w-2/3" />
                <Bone className="h-4 w-1/3" />
              </div>
            </div>
            <div className="mt-3 grid grid-cols-3 gap-x-4 gap-y-2 border-t border-border pt-3">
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
          <div className="flex w-60 shrink-0 p-2">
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

const Bone = ({ className }: { className: string }) => <span className={cx("block animate-pulse rounded-control bg-ink/6 motion-reduce:animate-none", className)} />;

function Ring({ score }: { score: number | null }) {
  const r = (64 - 5) / 2;
  const round = 2 * Math.PI * r;
  return (
    <span className="relative grid size-22 place-items-center">
      <svg viewBox="0 0 64 64" aria-hidden className="absolute inset-0 -rotate-90">
        <circle cx="32" cy="32" r={r} fill="none" stroke="var(--color-border-strong)" strokeWidth="5" />
        {score != null && <circle cx="32" cy="32" r={r} fill="none" stroke={tier(score).color} strokeWidth="5" strokeLinecap="round" strokeDasharray={`${(round * score) / 100} ${round}`} />}
      </svg>
      {score == null ? (
        <span aria-hidden className="text-heading text-ink-faint">
          –
        </span>
      ) : (
        <span className="text-heading">
          {score}
          <small className="text-note font-normal text-ink-meta">%</small>
        </span>
      )}
    </span>
  );
}

// The website's Auto Apply button (apply-split-button.tsx): Auto Apply, which picks the job for this window's run, with
// Apply Manually under its arrow, which opens the job's application on the company's site in the student's browser.
// Picked, it reads Added on the quiet look, as the website's reads Queued.
function AutoApplySplit({ job, picked, toggle }: { job: Match; picked: boolean; toggle: (job: Match) => void }) {
  const look = picked ? "border border-border-surface bg-panel text-ink hover:bg-hover" : "bg-brand text-on-brand hover:bg-brand-hover";
  return (
    <div className="inline-flex shrink-0" onClick={(e) => e.stopPropagation()}>
      <button aria-pressed={picked} onClick={() => toggle(job)} className={cx("inline-flex h-9 cursor-pointer items-center gap-2 rounded-l-control px-4 font-semibold whitespace-nowrap transition", look)}>
        {picked ? <CheckIcon className="size-4" /> : <LightningIcon className="size-4" />}
        {picked ? "Added" : "Auto Apply"}
      </button>
      <Menu
        label="Ways to apply"
        trigger={<CaretDownIcon className="size-4" />}
        triggerClass={cx("inline-flex h-9 cursor-pointer items-center rounded-r-control px-2.5 transition", look, picked ? "border-l-0 shadow-[inset_1px_0_0_var(--color-border-surface)]" : "shadow-[inset_1px_0_0_rgb(255_255_255/0.3)]")}
        wide
        items={[
          {
            label: picked ? "Take Out of This Run" : "Auto Apply",
            note: picked ? "Leave this job out of the run you start." : "WorkIt fills out the application in Chrome. You review it and submit.",
            icon: <LightningIcon className="size-4 text-brand" />,
            press: () => toggle(job),
          },
          { label: "Apply Manually", note: "Open the application on the company's site.", href: job.url, icon: <ArrowSquareOutIcon className="size-4" /> },
        ]}
      />
    </div>
  );
}

type MenuItem = { label: string; note?: string; icon?: ReactNode; href?: string; press?: () => void };

// A small menu under its trigger, as the website's dropdowns: a press outside or Escape closes it, and each row is a
// link (opened in the student's browser) or an action.
function Menu({ label, trigger, triggerClass, items, wide }: { label: string; trigger: ReactNode; triggerClass: string; items: MenuItem[]; wide?: boolean }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [root], button);
  const row = "flex w-full cursor-pointer items-start gap-3 rounded-control px-3 py-2.5 text-left hover:bg-hover";
  return (
    <div ref={root} className="relative" onClick={(e) => e.stopPropagation()}>
      <button ref={button} type="button" aria-label={label} title={label} aria-haspopup="menu" aria-expanded={open} className={triggerClass} onClick={() => setOpen(!open)}>
        {trigger}
      </button>
      {open && (
        <div role="menu" aria-label={label} className={cx("absolute top-full right-0 z-10 mt-1 rounded-card border border-border bg-panel p-1.5 shadow-lift", wide ? "w-80" : "w-64")}>
          {items.map((item) => {
            const body = (
              <>
                {item.icon && <span className="mt-0.5 shrink-0 text-ink-meta">{item.icon}</span>}
                <span className="flex flex-col gap-0.5">
                  <span className="font-medium text-ink">{item.label}</span>
                  {item.note && <span className="text-label text-ink-meta">{item.note}</span>}
                </span>
              </>
            );
            return item.href ? (
              <a key={item.label} role="menuitem" href={item.href} target="_blank" rel="noreferrer noopener" className={row} onClick={() => setOpen(false)}>
                {body}
              </a>
            ) : (
              <button key={item.label} role="menuitem" type="button" className={row} onClick={() => (setOpen(false), item.press?.())}>
                {body}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
