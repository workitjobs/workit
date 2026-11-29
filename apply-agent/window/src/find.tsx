// Find jobs: the website's Jobs page (frontend/src/app/(seeker)/jobs) in the window: its search, filters, orders, cards
// with the match rail, and Load More through every job, to pick from and start applying in one go.
// app_window.Bridge.matches reads each page; a pick starts a run of its link, as a ticked queued job does.
import {
  ArrowSquareOutIcon,
  BuildingOfficeIcon,
  CalendarBlankIcon,
  CheckIcon,
  ClockUserIcon,
  LightningIcon,
  MagnifyingGlassIcon,
  MapPinIcon,
  MoneyIcon,
  PlusIcon,
  StepsIcon,
  XIcon,
} from "@phosphor-icons/react";
import { memo, useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import type { App, Filters, Match, Sort } from "./bridge.ts";
import { FilterRow, STYLE_ICON } from "./find-filters.tsx";
import { ago, facts, FRESH_FOR, fromSaved, inRun, leaves, listKey, nextList, nextPage, NO_FILTERS, PAGE, picksOn, stageMark, tier, topPicks, type List } from "./find-view.ts";
import { Button, Logo, cx } from "./ui.tsx";
import { notStarted, STARTING_WAIT, type View } from "./view.ts";
import { said } from "./words.ts";

// What Find jobs last showed: coming back finds the same list, every page of it until it is FRESH_FOR old, with the
// picks made and the jobs hidden. Only while the window's page is loaded: a run that starts or ends loads it again
// (app_window.Bridge.show_board), which starts Find jobs over.
const kept = {
  filters: null as Filters | null,
  sort: "match" as Sort,
  key: "",
  list: null as List | null,
  stages: {} as Record<string, string>,
  picked: new Map<string, Match>(),
  hidden: new Set<string>(),
};
// How long "Finding jobs that fit you…" shows before the page says the first search is slow.
const SLOW_MATCHES = 6_000;

// During a run (`joined`), Start applying adds the picks to it, and the queue's link is gone: the queue starts runs.
export function Find({ app, v, queue, joined }: { app: App; v: View; queue?: () => void; joined?: (n: number) => void }) {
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
  const [starting, setStarting] = useState(false);
  const [why, setWhy] = useState(""); // why the last run couldn't start or stopped
  useEffect(() => {
    app.status?.().then(
      (s) => s.said && setWhy(said(s.said)),
      () => {},
    );
    if (kept.filters) return;
    const none = () => setFilters((f) => f ?? NO_FILTERS);
    if (app.saved_filters) app.saved_filters().then((saved) => setFilters((f) => f ?? fromSaved(saved)), none);
    else none();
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
  }, [q]);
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
    const had = kept.key === key && kept.list && Date.now() - kept.list.at < FRESH_FOR ? kept.list : null;
    Object.assign(kept, { filters, sort, key, list: had });
    setError("");
    setMoreError(false);
    setLoading(false);
    setList(had);
    if (had) return;
    app.matches!(filters, sort, 0, PAGE).then(
      (page) => keep(key, { jobs: page.jobs, next: page.jobs.length, more: page.more, emptyBank: page.empty_bank, at: Date.now() }),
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
  const { going, applied } = inRun(v);
  // A job WorkIt lists no more: applied to in this run, or saved or applied to anywhere.
  const gone = (j: Match) => applied.has(j.url) || leaves(stages[j.id]);
  const shown = (list?.jobs ?? []).filter((j) => !hidden.has(j.id) && !gone(j));
  const ready = [...picked.values()].filter((j) => !going.has(j.url) && !gone(j));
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
        const next = nextList(list, page, offset, left);
        keep(key, next);
        setLoading(false);
        setFocus(next.jobs[list.jobs.length]?.id ?? "");
      },
      () => kept.key === key && (setLoading(false), setMoreError(true)),
    );
  };
  // Each card is drawn again only when its own job changes: the window's state comes each second, over every page.
  const toggle = useCallback(
    (job: Match) =>
      setPicked((was) => {
        const next = new Map(was);
        if (!next.delete(job.url)) next.set(job.url, job);
        return next;
      }),
    [],
  );
  const hide = useCallback((job: Match) => {
    setHidden((was) => new Set(was).add(job.id));
    setPicked((was) => new Map([...was].filter(([url]) => url !== job.url)));
  }, []);
  const top = () => {
    const next = new Map(picked);
    topPicks(shown, ready, (j) => going.has(j.url) || !!stages[j.id]).forEach((j) => next.set(j.url, j));
    setPicked(next);
  };
  // A run whose board never shows: once STARTING_WAIT has passed, and each 5 s after, ask whether it still goes (as
  // the queue screen's Start does in app.tsx).
  useEffect(() => {
    if (!starting || !app.status) return;
    let live = true;
    let timer = setTimeout(function look() {
      app.status!().then(notStarted, (e: Error) => notStarted(e)).then((line) => {
        if (!live) return;
        if (line) setStarting(false), setWhy(line);
        else timer = setTimeout(look, 5_000);
      });
    }, STARTING_WAIT);
    return () => ((live = false), clearTimeout(timer));
  }, [starting, app]);
  const start = () => {
    setStarting(true);
    setWhy("");
    app.start!(ready.map((j) => j.url)).then(
      () => joined && (setStarting(false), setPicked(new Map()), joined(ready.length)),
      (e: Error) => (setStarting(false), setWhy(e.message)),
    );
  };
  return (
    <div className="pb-24" onClickCapture={(e) => (e.target as Element).closest("a[target=_blank]") && (away.current = true)}>
      {/* The search and filters stay in reach while the list scrolls under them, below the window's own header. */}
      <div className="sticky top-13 z-5 -mx-6 bg-app px-6 pt-3 pb-4">
        <div className="flex items-center gap-2.5">
          <label className="flex h-10 flex-1 items-center gap-2 rounded-full border border-border-surface bg-panel px-4 text-ink-meta focus-within:border-brand">
            <MagnifyingGlassIcon className="size-4" />
            <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} placeholder="Search jobs or companies" aria-label="Search jobs" className="flex-1 bg-transparent text-ink outline-none!" />
          </label>
          {queue && (
            <Button tone="quiet" className="h-10 px-3" onClick={queue}>
              Your queue · paste a link
            </Button>
          )}
        </div>
        <FilterRow app={app} filters={filters ?? NO_FILTERS} set={setFilters} sort={sort} setSort={setSort} />
      </div>
      {why && (
        <p role="alert" className="mb-3 rounded-card border border-border bg-panel px-4 py-3 text-note text-ink-meta">
          {why}
        </p>
      )}
      {list?.emptyBank && (
        <p className="mb-3 rounded-card border border-border bg-panel px-4 py-3 text-ink-meta">
          You have no experiences on WorkIt yet, so WorkIt can't match jobs to you. Add them on WorkIt first. Until then, these are the newest jobs.
        </p>
      )}
      {(!list || shown.length > 0) && !error && (
        <div className="mb-2.5 flex min-h-5 items-center justify-between text-note text-ink-meta">
          <span role="status">{!list && (slow ? "Still scoring jobs against your experience. The first search can take up to a minute." : "Finding jobs that fit you…")}</span>
          {shown.length > 0 && (
            <button className="flex cursor-pointer items-center gap-1 font-medium text-brand hover:text-brand-hover" onClick={top}>
              <LightningIcon className="size-3.5" /> Add my top 5
            </button>
          )}
        </div>
      )}
      {error ? (
        <div role="alert" className="flex flex-col items-center gap-3 rounded-card border border-border bg-panel px-4 py-6 text-center text-ink-meta">
          {error}
          <Button onClick={() => setTries(tries + 1)}>Try Again</Button>
        </div>
      ) : !list ? (
        [0, 1, 2].map((i) => <div key={i} className="mb-3 h-52 animate-pulse rounded-card border border-border bg-panel" />)
      ) : !shown.length && !list.more ? (
        <div className="flex flex-col items-center gap-3 rounded-card border border-border bg-panel px-4 py-8 text-center text-ink-meta">
          {picksOn(filters!) || filters!.q?.length ? "No jobs match these filters. Loosen one, or clear them all." : "No jobs yet. New jobs land here as companies post them."}
          {(picksOn(filters!) > 0 || !!filters!.q?.length) && <Button onClick={() => (setQ(""), setFilters(NO_FILTERS))}>Clear Filters</Button>}
        </div>
      ) : (
        <>
          <div ref={cards} role="list" aria-label="Jobs" className="flex flex-col gap-3">
            {shown.map((job) => (
              <Card key={job.id} job={job} picked={picked.has(job.url)} going={going.has(job.url)} mark={stageMark(stages[job.id])} toggle={toggle} hide={hide} />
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
          </div>
        </>
      )}
      {ready.length > 0 && (
        <div className="rise fixed inset-x-0 bottom-4 z-20 mx-auto flex w-[min(46rem,calc(100%-2rem))] items-center gap-3 rounded-shell bg-ink py-2.5 pr-2.5 pl-4 text-on-brand shadow-lift">
          <span className="flex">
            {ready.slice(0, 4).map((j, i) => (
              <span key={j.url} className={cx("rounded-control ring-2 ring-ink", i > 0 && "-ml-2")}>
                <Logo company={j.company ?? ""} src={j} size="sm" />
              </span>
            ))}
          </span>
          <span className="min-w-0 text-note text-ink-faint">
            <b className="block text-body text-on-brand">{ready.length === 1 ? "1 job ready" : `${ready.length} jobs ready`}</b>
            We fill them out. You check each one and press Submit.
          </span>
          <button className="ml-auto cursor-pointer px-2 text-note text-ink-faint hover:text-on-brand" onClick={() => setPicked(new Map())}>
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

// `mark`: what WorkIt has of it already ("In your queue", "Needs you", "Skipped"), or "".
type CardProps = { job: Match; picked: boolean; going: boolean; mark: string; toggle: (job: Match) => void; hide: (job: Match) => void };

// One job, as the website's card. A press anywhere on one Auto Apply fills picks it; one it can't fill, or one this
// run has, is not picked.
const Card = memo(function Card({ job, picked, going, mark, toggle, hide }: CardProps) {
  const f = facts(job);
  const picks = job.auto_apply && !going;
  return (
    <article
      role="listitem"
      data-job={job.id}
      onClick={picks ? () => toggle(job) : undefined}
      className={cx("flex rounded-card border bg-panel transition hover:border-ink-meta hover:shadow-lift", picks && "cursor-pointer", picked ? "border-brand ring-1 ring-brand" : "border-border-surface")}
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
              {mark && <Badge tone="bg-inert-tint text-ink-meta">{mark}</Badge>}
            </div>
            <h3 title={job.title ?? ""} className="mt-1 truncate text-title">
              <PageLink job={job} className="hover:text-brand">
                {job.title || "A job"}
              </PageLink>
            </h3>
            <div className="truncate text-body">{job.company}</div>
          </div>
          <button title="Not interested" aria-label={`Not interested: ${job.title}`} className="cursor-pointer rounded-control p-1 text-ink-meta hover:bg-hover hover:text-ink" onClick={(e) => (e.stopPropagation(), hide(job))}>
            <XIcon className="size-4" />
          </button>
        </div>
        <div className="mt-3 grid grid-cols-3 gap-x-4 gap-y-2 border-t border-border pt-3">
          <Fact icon={<MapPinIcon />} title={f.places.join("\n")}>
            {f.places.length > 1 ? `${f.places[0]} +${f.places.length - 1} more` : f.places[0]}
          </Fact>
          <Fact icon={<ClockUserIcon />}>{f.type}</Fact>
          <Fact icon={<MoneyIcon />}>{f.pay}</Fact>
          <Fact icon={<StyleIcon style={job.work_style} />}>{f.style}</Fact>
          <Fact icon={<StepsIcon />}>{f.level}</Fact>
          <Fact icon={<CalendarBlankIcon />}>{f.start}</Fact>
        </div>
        <div className="mt-auto pt-3">
          <div className="flex justify-end gap-2 border-t border-border pt-3">
            <PageLink job={job} className={LINK}>
              View Job <ArrowSquareOutIcon className="size-4" />
            </PageLink>
            {going ? (
              <Button disabled>
                <CheckIcon className="size-4" /> In progress
              </Button>
            ) : job.auto_apply ? (
              <Button tone={picked ? "secondary" : "primary"} aria-pressed={picked} className={cx(picked && "border-positive/40 bg-positive-tint text-positive-ink hover:bg-positive-tint")}>
                {picked ? <CheckIcon className="size-4" /> : <PlusIcon className="size-4" />}
                {picked ? "Added" : "Add to Auto Apply"}
              </Button>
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
});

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
      <span className="truncate">{children}</span>
    </span>
  ) : (
    <span className="h-5" />
  );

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
