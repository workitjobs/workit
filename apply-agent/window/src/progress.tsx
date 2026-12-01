// Auto Apply, as the website's (frontend/src/app/(seeker)/auto-apply: layout.tsx, auto-apply-tabs.tsx, up-next.tsx):
// the page's h1 and two tabs, Queue and Application Info (2026-12-01, the user's call; the website's third, Desktop
// App, is this app). The Queue tab is Up Next with the run in it: every job of the student's once, the forms that wait
// on them, those being filled, and their queue on WorkIt, under Up Next's toolbar (the search, Paste a Link in Add
// Jobs' place, then Sort, Status, Company, Match, All Filters and Table Settings) and its picks' bar (Auto Apply,
// Remove).
//
// TWO VIEWS OF THE SAME JOBS (the website's view rule, components/views.tsx): Grid View, the live forms as cards with
// their pictures (KAN-957's board, every feature kept), and List View, Up Next's table (queue-table.tsx). Both come
// from one list of rows (`rowsOf`) under the same filters, so neither can do what the other can't. In Grid View the
// jobs with no form yet (Queued, Posting Closed) are the table's rows under the cards. The view picked is kept on this
// computer and never changes by itself; Grid View comes first, since watching and fixing forms is what the app does
// that the website can't.
import { LinkSimpleIcon, ListBulletsIcon, MagnifyingGlassIcon, SquaresFourIcon, TrashIcon, WarningIcon, XIcon } from "@phosphor-icons/react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

import type { App, UpNext } from "./bridge.ts";
import { useScreens } from "./live.tsx";
import { type Acts, FilterRow, JobName, KINDS, More, nameOf, NO_FILTERS, type Row, rowsOf, SelectionAction, SelectionBar, sortRows, startable, Status, StopAsk, Table, filterRows, linkOf, type Sort, useEnding, useGroupBy } from "./queue-table.tsx";
import { Button, ChromeNotice, cx, EmptyState, GLYPH, Notice, Tabs, useNow, ViewToggle } from "./ui.tsx";
import { AI_UP, chromeMissing, fixes, HOW_IT_WORKS, joinedWords, LIVE_OPENING, NO_FORM_OPEN, notStarted, STARTING_WAIT, type View } from "./view.ts";
import { said } from "./words.ts";

export type Tab = "queue" | "info";

// The section's frame, as the website's layout.tsx: the h1, then the tabs, then the open tab. The tabs stay put from
// tab to tab. A page under a tab (the to-do page) draws neither, as the website's Written Answers doesn't.
export function AutoApply({ tab, setTab, children }: { tab: Tab; setTab: (tab: Tab) => void; children: ReactNode }) {
  return (
    <>
      <h1 className="text-heading">Auto Apply</h1>
      <Tabs
        label="Auto Apply"
        className="mt-4 mb-4"
        value={tab}
        onChange={setTab}
        options={[
          { value: "queue", label: "Queue" },
          { value: "info", label: "Application Info" },
        ]}
      />
      {children}
    </>
  );
}

type Look = "grid" | "list";

// The view picked, kept in this browser only, as a convenience (the Jobs page's own): where storage fails, Grid View.
const LOOK = "apply.queue-view";
function useLook(): [Look, (look: Look) => void] {
  const [look, setLook] = useState<Look>(() => {
    try {
      return localStorage.getItem(LOOK) === "list" ? "list" : "grid";
    } catch {
      return "grid";
    }
  });
  const pick = (next: Look) => {
    setLook(next);
    try {
      localStorage.setItem(LOOK, next);
    } catch {}
  };
  return [look, pick];
}

const STARTED = new Set(["needs", "ready", "filling"]);

// The student's queue on WorkIt as the Queue tab reads it (Bridge.up_next), each time the page opens and after a
// Remove or its Undo: null while it is read. A window with only `queue` reads that, with no WorkIt facts. The run's own
// jobs come with each state, so a queued job that starts moves up by itself.
function useUpNext(app: App): [UpNext[] | Error | null, () => void] {
  const [up, setUp] = useState<UpNext[] | Error | null>(app.up_next || app.queue ? null : []);
  const live = useRef(true);
  const read = useCallback(() => {
    const asked = app.up_next
      ? app.up_next()
      : app.queue
        ? app.queue().then((jobs) => (Array.isArray(jobs) ? jobs.map((q) => ({ ...q, id: "", match: null, added_at: null, open: true, resume: null })) : jobs))
        : Promise.resolve([]);
    asked.then(
      (got) => live.current && setUp(Array.isArray(got) ? got : new Error("WorkIt didn't send your queue.")),
      (e: Error) => live.current && setUp(e),
    );
  }, [app]);
  useEffect(() => {
    live.current = true;
    read();
    return () => void (live.current = false);
  }, [read]);
  return [up, read];
}

// `find` opens the Jobs page, where a window that reads matches picks jobs. `say` shows a line in the toast, with an
// Undo when it is given one.
export function Queue({ v, app, find, looking, warn, say, ...acts }: Omit<Acts, "remove"> & { v: View; app: App; find?: () => void; looking: boolean; warn: boolean; say: (line: string, undo?: () => void) => void }) {
  const now = useNow();
  const [look, setLook] = useLook();
  const [groupBy, setGroupBy] = useGroupBy();
  const [up, read] = useUpNext(app);
  // Why the last run couldn't start or stopped: it ends with the window's page loaded again, here.
  const [ended, setEnded] = useState("");
  useEffect(() => void app.status?.().then((s) => setEnded(s.said && said(s.said)), () => {}), [app]);
  const [filters, setFilters] = useState(NO_FILTERS);
  const [sort, setSort] = useState<Sort>("queue");
  const rows = rowsOf(v, Array.isArray(up) ? up : [], now);
  const shown = sortRows(filterRows(rows, filters), sort);
  const cards = shown.filter((r) => STARTED.has(r.kind));
  const screens = useScreens(app.frames, look === "grid" && !looking && cards.some((r) => r.job));

  // The picked rows, by key; a pick counts only while its row shows, so nothing hidden is started or removed.
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const chosen = shown.filter((r) => picked.has(r.key));
  const clear = useCallback(() => setPicked(new Set()), []);

  // Start, as the queue screen's was: pressed, it says so in place until the run's board shows (the window's page is
  // loaded again then), or `notStarted` says why it didn't. During a run the links join it instead (Bridge.start), and
  // the toast says how many did.
  const [pasting, setPasting] = useState(false);
  const [link, setLink] = useState("");
  const [started, setStarted] = useState(0);
  const [why, setWhy] = useState("");
  const start = (links: string[]) => {
    if (!links.length || !app.start) return;
    setStarted(links.length);
    setWhy("");
    app.start(links).then(
      (got) => {
        if (!v.running) return; // the run's own board comes, with the window's page loaded again
        setStarted(0);
        clear();
        setPasting(false);
        setLink("");
        say(joinedWords(got));
      },
      (e: Error) => (setStarted(0), setWhy(e.message)),
    );
  };
  // A run whose board never shows: once STARTING_WAIT has passed, and each 5 s after, ask whether it still goes.
  useEffect(() => {
    if (!started || v.running || !app.status) return;
    let live = true;
    let timer = setTimeout(function ask() {
      app.status!().then(notStarted, (e: Error) => notStarted(e)).then((line) => {
        if (!live) return;
        if (line) setStarted(0), setWhy(line);
        else timer = setTimeout(ask, 5_000);
      });
    }, STARTING_WAIT);
    return () => ((live = false), clearTimeout(timer));
  }, [started, v.running, app]);
  const pasted = /^https?:\/\/\S+$/.test(link.trim()) ? link.trim() : "";
  const stopped = why || (!v.running && ended);

  // Remove, for any rows (the picks' bar, a row's ⋯, Posting Closed's Remove All): a form being filled or held stops
  // (its form closes, nothing is submitted: asked first), a job of the run not started leaves the run, and a job of the
  // WorkIt queue leaves the queue (Bridge.dequeue), with Undo in the toast, which queues it again at the end, as the
  // website's Remove does.
  const [asking, setAsking] = useState<Row[] | null>(null);
  const remove = async (targets: Row[], sure = false) => {
    const stops = targets.filter((r) => r.letGo);
    if (stops.length && !sure) return setAsking(targets);
    setAsking(null);
    const done = await Promise.all(
      targets.map((r) =>
        (r.letGo ? acts.bridge.letGo(r.letGo) : r.remove ? acts.bridge.remove(r.remove) : r.fromQueue && r.id && app.dequeue ? app.dequeue(r.id) : Promise.reject(new Error())).then(
          () => r,
          () => null,
        ),
      ),
    );
    const gone = done.filter((r): r is Row => !!r);
    const failed = targets.length - gone.length;
    const queued = gone.filter((r) => r.fromQueue && r.id);
    clear();
    read();
    const one = targets.length === 1 && gone.length === 1;
    const line = one
      ? `${targets[0].role || "A job"} from ${targets[0].company} is removed from the queue.`
      : `${gone.length} ${gone.length === 1 ? "job is" : "jobs are"} removed from the queue.${failed ? ` ${failed} couldn't be removed.` : ""}`;
    say(
      line,
      queued.length && app.dequeue
        ? async () => {
            // One at a time, so they join the queue's end in the order they had.
            let lost = 0;
            for (const r of queued) await app.dequeue!(r.id!, true).catch(() => (lost += 1));
            if (lost) say(`Couldn't put ${lost} back in the queue.`);
            read();
          }
        : undefined,
    );
  };
  const all: Acts = { ...acts, remove: (targets) => void remove(targets) };

  const empty = rows.length === 0 && Array.isArray(up);
  const startPicks = chosen.filter(startable);
  return (
    <>
      {/* The notices over the queue, in the website's amber band: what stops a run, or waits on the student. */}
      <div className="mb-4 flex flex-col gap-3 empty:hidden">
        {warn && <Notice Icon={WarningIcon}>{AI_UP}</Notice>}
        {stopped &&
          (chromeMissing(stopped) ? (
            <ChromeNotice line={stopped} />
          ) : (
            <Notice alert Icon={WarningIcon}>
              {stopped}
            </Notice>
          ))}
        {v.stopped.length > 0 && (
          <Notice
            Icon={WarningIcon}
            actions={
              <Button tone="link" size="sm" onClick={() => acts.open("")}>
                See Why
              </Button>
            }
          >
            {v.stopped.length === 1 ? "1 application didn't go through." : `${v.stopped.length} applications didn't go through.`}
          </Notice>
        )}
        {up instanceof Error && <Notice Icon={WarningIcon}>We couldn't read your Auto Apply queue on WorkIt.</Notice>}
        {!v.running && <HowItWorks />}
      </div>

      {/* Up Next's first row: the search, then the view switch and the page's main action, Paste a Link, in Add Jobs'
          place (the window can't read saved jobs). */}
      <div className="flex items-center gap-3">
        {rows.length > 0 && (
          <label className="flex h-10 w-full max-w-80 items-center gap-2 rounded-full border border-border-control bg-panel px-4 text-ink-meta focus-within:border-brand">
            <MagnifyingGlassIcon className="size-4 shrink-0" />
            <input value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} maxLength={200} placeholder="Search job or company" aria-label="Search the queue" className="min-w-0 flex-1 bg-transparent text-ink outline-none!" />
          </label>
        )}
        <span className="ml-auto" />
        <ViewToggle
          label="View"
          value={look}
          onChange={setLook}
          options={[
            { value: "grid", label: "Grid View", Icon: SquaresFourIcon },
            { value: "list", label: "List View", Icon: ListBulletsIcon },
          ]}
        />
        {app.start && (
          <Button tone="primary" aria-expanded={pasting} onClick={() => setPasting(!pasting)}>
            <LinkSimpleIcon className="size-4" /> Paste a Link
          </Button>
        )}
      </div>
      {pasting && (
        <form className="mt-3 flex items-center gap-2 rounded-card border border-border-surface bg-panel p-2" onSubmit={(e) => (e.preventDefault(), pasted && start([pasted]))}>
          <input
            autoFocus
            value={link}
            onChange={(e) => setLink(e.target.value)}
            placeholder="Paste a job posting's link"
            aria-label="A job posting's link"
            className="h-9 min-w-0 flex-1 rounded-control border border-border-control bg-panel px-3 outline-none focus:border-brand"
          />
          <Button tone="primary" type="submit" disabled={!pasted || !!started}>
            <LightningRoundedIcon className="size-4" /> {started ? "Starting…" : "Auto Apply"}
          </Button>
          <Button tone="quiet" type="button" onClick={() => (setPasting(false), setLink(""))}>
            Cancel
          </Button>
        </form>
      )}
      {/* Up Next's second row, and the picks' bar over it. */}
      {rows.length > 0 && (
        <FilterRow
          rows={rows}
          filters={filters}
          set={setFilters}
          sort={sort}
          setSort={setSort}
          groupBy={look === "list" ? groupBy : undefined}
          setGroupBy={look === "list" ? setGroupBy : undefined}
          selection={
            chosen.length > 0 && (
              <SelectionBar count={chosen.length} clear={clear}>
                <SelectionAction label={started ? "Starting…" : "Auto Apply"} icon={<LightningRoundedIcon />} disabled={!startPicks.length || !!started || !app.start} onClick={() => start(startPicks.map(linkOf))} />
                <SelectionAction danger iconOnly label="Remove" icon={<TrashIcon />} onClick={() => void remove(chosen)} />
                <SelectionAction iconOnly label="Clear the picks" icon={<XIcon />} onClick={clear} />
              </SelectionBar>
            )
          }
        />
      )}
      {asking && (
        <Notice
          alert
          Icon={WarningIcon}
          className="mt-3"
          actions={
            <>
              <Button tone="primary" size="sm" onClick={() => void remove(asking, true)}>
                Stop and Remove
              </Button>
              <Button tone="quiet" size="sm" onClick={() => setAsking(null)}>
                Keep Going
              </Button>
            </>
          }
        >
          {(() => {
            const n = asking.filter((r) => r.letGo).length;
            return `Stop applying to ${n === 1 ? nameOf(asking.find((r) => r.letGo)!) : `${n} jobs`}? ${n === 1 ? "Its form closes" : "Their forms close"} and nothing gets submitted.`;
          })()}
        </Notice>
      )}
      {started > 0 && !v.running && (
        <p role="status" className="mt-3 text-ink-meta">
          Starting {started === 1 ? "your application" : `${started} applications`}…
        </p>
      )}

      <div className="mt-4">
        {empty ? (
          <EmptyState
            Icon={LightningRoundedIcon}
            title="Nothing Queued Yet"
            action={
              find && (
                <Button onClick={find}>
                  <MagnifyingGlassIcon className="size-4" /> Find Jobs
                </Button>
              )
            }
          >
            Paste a job's link, or pick jobs on the Jobs page. Forms being filled and the ones that need you show here.
          </EmptyState>
        ) : rows.length > 0 && shown.length === 0 ? (
          <EmptyState Icon={MagnifyingGlassIcon} title="No Matching Jobs" action={<Button onClick={() => setFilters(NO_FILTERS)}>Clear Filters</Button>}>
            Nothing in your queue matches these filters.
          </EmptyState>
        ) : look === "list" ? (
          <Table rows={shown} groupBy={groupBy} picked={picked} setPicked={setPicked} acts={all} loading={up === null} />
        ) : (
          <div className="flex flex-col gap-8">
            {KINDS.filter((k) => STARTED.has(k.kind)).map((k) => {
              const group = cards.filter((r) => r.kind === k.kind);
              return (
                group.length > 0 && (
                  <section key={k.kind} aria-label={k.label}>
                    <h2 className="mb-2.5 flex items-center gap-2 text-subtitle">
                      <k.Icon aria-hidden className={cx("size-4.5", k.ink)} />
                      {k.label}
                      <span className="text-body font-medium text-ink-meta tabular-nums">{group.length}</span>
                    </h2>
                    <ul aria-label={k.label} className="grid items-start gap-4" style={{ gridTemplateColumns: COLUMNS }}>
                      {group.map((row) => (
                        <Tile key={row.key} row={row} screen={row.job && screens[row.job.worker!]} {...all} />
                      ))}
                    </ul>
                  </section>
                )
              );
            })}
            {(shown.length > cards.length || up === null) && <Table rows={shown.filter((r) => !STARTED.has(r.kind))} groupBy="status" picked={picked} setPicked={setPicked} acts={all} loading={up === null} />}
          </div>
        )}
      </div>
    </>
  );
}

// Always four across, fewer where the window is too narrow for that many (gap-4 is 1rem), so a card is the same size
// however many share its group.
const COLUMNS = "repeat(auto-fill, minmax(max(15rem, calc((100% - 3rem) / 4 - 1px)), 1fr))";

// One form, live. Its picture is a button, never the form itself: a click on a small picture must not land on its
// Submit. It opens the live view: Fix here on a form held for the student, else Watch, named on the picture.
function Tile({ row, screen, ...acts }: Acts & { row: Row; screen?: string }) {
  const ending = useEnding(acts.fail);
  const named = nameOf(row);
  const form = row.job;
  const yours = !!form && fixes(form);
  const act = form?.source.verified ? "Review" : "Fix here"; // checked, nothing left to fix: the student looks it over
  return (
    <li className="flex flex-col overflow-hidden rounded-card border border-border-surface bg-panel">
      <button
        disabled={!acts.look || !form}
        onClick={() => acts.look!(form!)}
        aria-label={`${yours ? act : "Watch"}: ${named}`}
        className="group relative block aspect-16/10 w-full cursor-pointer overflow-hidden border-b border-border bg-surface disabled:cursor-default"
      >
        {screen ? (
          <img src={screen} alt="" draggable={false} className="size-full object-contain object-top" />
        ) : (
          <span className={cx("grid size-full place-items-center px-4 text-center text-ink-meta", form && "animate-pulse")}>{form ? LIVE_OPENING : NO_FORM_OPEN}</span>
        )}
        {form && acts.look && (
          <span className={cx("absolute right-2 bottom-2 rounded-control px-3 py-1.5 text-label font-semibold shadow-lift", yours ? "bg-brand text-on-brand" : "bg-panel text-ink opacity-0 transition group-hover:opacity-100 group-focus-visible:opacity-100")}>
            {yours ? act : "Watch"}
          </span>
        )}
      </button>
      <div className="flex items-start gap-2 pt-2.5 pr-1.5 pl-3">
        <div className="min-w-0 flex-1">
          <JobName row={row} />
        </div>
        <More row={row} acts={acts} ending={ending} />
      </div>
      {/* The status on its own line, whole: beside the button it was cut to "N…". The button under it, across the card. */}
      <div className="flex flex-col gap-2.5 px-3 pt-1.5 pb-3">
        <Status row={row} acts={acts} step={ending.step} plain />
        {row.opens && ending.step === "idle" && (
          <Button size="sm" className="w-full" onClick={() => acts.open(row.key)} aria-label={`${row.opens}: ${named}`}>
            {row.opens}
          </Button>
        )}
      </div>
      {ending.step === "asking" && (
        <div className="border-t border-border px-3 py-3">
          <StopAsk row={row} acts={acts} ending={ending} />
        </div>
      )}
    </li>
  );
}

// A one-time strip: how it works, until the student dismisses it. Remembered in this browser only, as a convenience:
// where storage fails (a private window), it shows again.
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
    <div role="note" className="flex items-start gap-3 rounded-card border border-border-surface bg-panel py-2 pr-2 pl-4 text-ink-muted">
      <p className="flex-1 py-1.5">{HOW_IT_WORKS}</p>
      <button onClick={dismiss} aria-label="Dismiss how it works" className={GLYPH}>
        <XIcon className="size-4" />
      </button>
    </div>
  );
}

// Auto Apply's mark on the website (custom-icons.tsx's LightningRoundedIcon): Phosphor's Lightning has sharp tips, and
// this bolt rounds them. Its path on a 24 grid. Copied: change it with the website's.
const BOLT =
  "M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z";
export function LightningRoundedIcon(props: { className?: string; "aria-hidden"?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinejoin="round" aria-hidden {...props}>
      <path d={BOLT} />
    </svg>
  );
}
