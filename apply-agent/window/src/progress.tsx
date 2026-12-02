// Auto Apply, as the website's (frontend/src/app/(seeker)/auto-apply: layout.tsx, auto-apply-tabs.tsx, up-next.tsx):
// the page's h1 and two tabs, Queue and Application Info (2026-12-01, the user's call; the website's third, Desktop
// App, is this app). The Queue tab is Up Next with the run in it: every job of the student's once, the forms that wait
// on them, those being filled, and their queue on WorkIt, under Up Next's toolbar (the search and the view switch,
// then Sort, Status, Company, Match, All Filters and Table Settings) and its picks' bar (Auto Apply, Remove). No
// Paste a Link and no how-it-works strip (2026-12-01, the user's call): the website's page has neither, and a link
// pasted in belongs on the Jobs page, for a job it doesn't list, once that is designed.
//
// TWO VIEWS OF THE SAME JOBS (the website's view rule, components/views.tsx): Grid View, the live forms as cards with
// their pictures (KAN-957's board, every feature kept), and List View, Up Next's table (queue-table.tsx). Both come
// from one list of rows (`rowsOf`) under the same filters. Grid View is cards only (2026-12-02, the user's call): a job
// with no form yet (Queued, Posting Closed) is a card too, with no picture; a table of them under the cards made one
// view of two. Its cards are grouped by status under List View's group headings (the user's call, the same day: one
// list of every card, with no groups, was hard to scan). Its picks are each card's own button (Auto Apply, Remove From
// Queue); picking several at once is List View's select boxes. The view picked is kept on this computer and never changes by itself; Grid View comes first,
// since watching and fixing forms is what the app does that the website can't.
import { CaretDownIcon, EyeIcon, FileDashedIcon, ListBulletsIcon, MagnifyingGlassIcon, ProhibitIcon, SquaresFourIcon, WarningIcon } from "@phosphor-icons/react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

import { Button } from "../../../frontend/src/shared-ui/button.tsx";
import { cn } from "../../../frontend/src/shared-ui/cn.ts";
import { LightningRoundedIcon } from "../../../frontend/src/shared-ui/custom-icons.tsx";
import { EmptyState } from "../../../frontend/src/shared-ui/empty-state.tsx";
import { CompanyIcon, TrashIcon } from "../../../frontend/src/shared-ui/icons.tsx";
import { MatchBadge } from "../../../frontend/src/shared-ui/match-badge.tsx";
import { Notice } from "../../../frontend/src/shared-ui/notice.tsx";
import { PAGE_SEARCH, SearchField } from "../../../frontend/src/shared-ui/search-field.tsx";
import { SegmentedToggle } from "../../../frontend/src/shared-ui/segmented-control.tsx";
import { SelectionAction, SelectionBar } from "../../../frontend/src/shared-ui/selection-bar.tsx";
import { useFolds } from "../../../frontend/src/shared-ui/table-group.tsx";
import { TabButtons } from "../../../frontend/src/shared-ui/tabs.tsx";
import type { App, UpNext } from "./bridge.ts";
import { useScreens } from "./live.tsx";
import { type Acts, FilterRow, KINDS, More, nameOf, NO_FILTERS, QueueTable, type Row, rowsOf, sectionsOf, sortRows, startable, StopAsk, filterRows, linkOf, type Sort, useEnding, useGroupBy } from "./queue-table.tsx";
import { ChromeNotice, Logo, useNow } from "./ui.tsx";
import { AI_UP, chromeMissing, fixes, joinedWords, LIVE_OPENING, NO_FORM_OPEN, notStarted, STARTING_WAIT, type View } from "./view.ts";
import { said } from "./words.ts";

export type Tab = "queue" | "info";

// The section's frame, as the website's layout.tsx and auto-apply-tabs.tsx: its ruled tabs (the shared TabButtons: the
// window has no URL for TabLinks), then the open tab; its h1, "Auto Apply", is the shared top bar's title (app.tsx), as
// the website's is. The tabs stay put from tab to tab. A page under a tab (the to-do page) draws neither, as the
// website's Written Answers doesn't.
export function AutoApply({ tab, setTab, children }: { tab: Tab; setTab: (tab: Tab) => void; children: ReactNode }) {
  return (
    <>
      <div className="-mx-1 mb-4 overflow-x-auto px-1 pt-1 [scrollbar-width:none]">
        <TabButtons
          ruled
          label="Auto Apply"
          value={tab}
          onChange={setTab}
          className="min-w-max"
          options={[
            { value: "queue", label: "Queue" },
            { value: "info", label: "Application Info" },
          ]}
        />
      </div>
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
  const [folded, fold] = useFolds();
  const [up, read] = useUpNext(app);
  // Why the last run couldn't start or stopped: it ends with the window's page loaded again, here.
  const [ended, setEnded] = useState("");
  useEffect(() => void app.status?.().then((s) => setEnded(s.said && said(s.said)), () => {}), [app]);
  const [filters, setFilters] = useState(NO_FILTERS);
  const [sort, setSort] = useState<Sort>("queue");
  const rows = rowsOf(v, Array.isArray(up) ? up : [], now);
  const shown = sortRows(filterRows(rows, filters), sort);
  const screens = useScreens(app.frames, look === "grid" && !looking && shown.some((r) => r.job));

  // The picked rows, by key; a pick counts only while its row shows, so nothing hidden is started or removed.
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const chosen = shown.filter((r) => picked.has(r.key));
  const clear = useCallback(() => setPicked(new Set()), []);

  // Start, as the queue screen's was: pressed, it says so in place until the run's board shows (the window's page is
  // loaded again then), or `notStarted` says why it didn't. During a run the links join it instead (Bridge.start), and
  // the toast says how many did.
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
        {stopped && (chromeMissing(stopped) ? <ChromeNotice line={stopped} /> : <Notice Icon={WarningIcon}>{stopped}</Notice>)}
        {v.stopped.length > 0 && (
          <Notice
            Icon={WarningIcon}
            actions={
              // The website's notice rule: a bordered button for one that goes somewhere new.
              <Button variant="secondary" size="sm" onClick={() => acts.open("")}>
                See Why
              </Button>
            }
          >
            {v.stopped.length === 1 ? "1 application didn't go through." : `${v.stopped.length} applications didn't go through.`}
          </Notice>
        )}
        {up instanceof Error && <Notice Icon={WarningIcon}>We couldn't read your Auto Apply queue on WorkIt.</Notice>}
      </div>

      {/* Up Next's first row (queue-filters.tsx): the search, then the view switch (the website's segmented toggle
          with its view glyphs, components/views.tsx) where the website has Add Jobs. */}
      <div className="flex flex-wrap items-center gap-3">
        {rows.length > 0 && <SearchField id="queue-search" label="Search the queue" placeholder="Search job or company" value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} enterKeyHint="search" className={PAGE_SEARCH} />}
        <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
          <SegmentedToggle
            label="View"
            value={look}
            onValueChange={(next) => setLook(next as Look)}
            options={[
              { value: "grid", label: "Grid View", icon: <SquaresFourIcon aria-hidden className="size-4" /> },
              { value: "list", label: "List View", icon: <ListBulletsIcon aria-hidden className="size-4" /> },
            ]}
          />
        </div>
      </div>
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
              <SelectionBar count={chosen.length} onClear={clear} className="absolute top-1/2 left-0 -translate-y-1/2">
                {/* Auto Apply is what a pick is for, so it leads; Remove goes last as a glyph, as on the website. */}
                <SelectionAction label={started ? "Starting…" : "Auto Apply"} icon={<LightningRoundedIcon aria-hidden />} disabled={!startPicks.length || !!started || !app.start} onClick={() => start(startPicks.map(linkOf))} />
                <SelectionAction danger iconOnly label="Remove" icon={<TrashIcon />} onClick={() => void remove(chosen)} />
              </SelectionBar>
            )
          }
        />
      )}
      {asking && (
        <Notice
          Icon={WarningIcon}
          className="mt-3"
          actions={
            <>
              <Button variant="section" className="hover:text-danger" onClick={() => void remove(asking, true)}>
                Stop and Remove
              </Button>
              <Button variant="section" onClick={() => setAsking(null)}>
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
                <Button variant="secondary" size="sm" onClick={find}>
                  <MagnifyingGlassIcon aria-hidden className="size-4" />
                  Find Jobs
                </Button>
              )
            }
          >
            Pick jobs on the Jobs page. Forms being filled and the ones that need you show here.
          </EmptyState>
        ) : rows.length > 0 && shown.length === 0 ? (
          <EmptyState
            Icon={MagnifyingGlassIcon}
            title="No Matching Jobs"
            action={
              <Button variant="secondary" size="sm" onClick={() => setFilters(NO_FILTERS)}>
                Clear Filters
              </Button>
            }
          >
            Nothing in your queue matches these filters.
          </EmptyState>
        ) : look === "list" ? (
          <QueueTable rows={shown} groupBy={groupBy} picked={picked} setPicked={setPicked} acts={all} loading={up === null} />
        ) : (
          // The groups by status, the most urgent first (KINDS' order: Needs You, Ready to Submit, Filling, Queued, Posting
          // Closed), each under List View's heading: its fold, its name and count, and Posting Closed's Remove All.
          <div className="flex flex-col gap-6">
            {sectionsOf(shown, "status").map(({ key, label, rows: members }) => {
              const open = !folded.has(key);
              return (
                <section key={key} data-group={key} aria-label={label!}>
                  <div className="mb-3 flex items-center justify-between gap-3">
                    <h2>
                      <button type="button" onClick={() => fold(key)} aria-expanded={open} className="group/fold flex items-center gap-2 rounded-xs focus-visible:ring-2 focus-visible:ring-brand-ring focus-visible:outline-none">
                        <CaretDownIcon aria-hidden className={cn("size-3.5 text-ink-meta transition-[transform,color] duration-150 group-hover/fold:text-ink", !open && "-rotate-90")} />
                        <span className="text-label font-semibold text-ink">{label}</span>
                        <span className="text-note text-ink-meta tabular-nums">{members.length}</span>
                      </button>
                    </h2>
                    {key === "closed" && (
                      <Button variant="section" onClick={() => all.remove(members)}>
                        Remove All
                      </Button>
                    )}
                  </div>
                  {open && (
                    <ul aria-label={label!} className="grid gap-3" style={{ gridTemplateColumns: CARDS }}>
                      {members.map((row) => (
                        <Tile key={row.key} row={row} screen={row.job && screens[row.job.worker!]} start={app.start && !started ? () => start([linkOf(row)]) : undefined} {...all} />
                      ))}
                    </ul>
                  )}
                </section>
              );
            })}
            {up === null && (
              <ul aria-hidden className="grid gap-3" style={{ gridTemplateColumns: CARDS }}>
                {[0, 1].map((i) => (
                  <TileSkeleton key={i} />
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </>
  );
}

// Boxy cards: three a row on the app's usual window (1280px), two on its narrowest (900px), four on a wide screen.
const CARDS = "repeat(auto-fill, minmax(min(100%, 20rem), 1fr))";

// One job as a card (2026-12-02, the user's picks after a review of Grid View), its parts stacked, after the website
// Tracker's Card View card (frontend/src/app/(seeker)/applications/cards.tsx): the form's live picture across the top,
// then the job (logo, the role with the match after it, the company with its glyph, ⋯), the line of steps, and its one
// next step as a button across the card's foot.
// Before, in one day: four small cards across, each group on its own row, the picture too small to read; then one wide
// card a row, "abnormally large" (the user's words); then two a row, picture beside the text, which the user found too
// rectangular. Each said its status twice (a group heading or a grey line under the steps), and a held form's had two
// buttons to two places (Fix here on its picture and the to-do's button).
// The picture is a button, never the form itself (a click on a small picture must not land on its Submit): it opens the
// live view, and only a form being filled, which has no button, names it, as View with an eye. A job with no form yet
// shows a dashed place for one, with a dashed page (or a closed posting's no-entry sign), and nothing to click. Nothing shows on hover alone. The role is
// one line, cut off.
function Tile({ row, screen, start, ...acts }: Acts & { row: Row; screen?: string; start?: () => void }) {
  const ending = useEnding(acts.fail);
  const named = nameOf(row);
  const form = row.job;
  const yours = !!form && fixes(form);
  const act = form?.source.verified ? "Review" : "Fix here"; // checked, nothing left to fix: the student looks it over
  const title = row.role || row.company;
  const closed = row.kind === "closed";
  // The card's one button: the to-do's next step, or what a job not started can do (bordered). A held form's (Fix,
  // Answer) is amber with the warning glyph, apart from Review and Submit's brand fill (the user's pick, 2026-12-02):
  // the two were one purple and read as the same kind of step.
  const button = row.opens ? (
    <Button variant={row.kind === "needs" ? "caution" : "default"} size="sm" className="w-full" onClick={() => acts.open(row.key)} aria-label={`${row.opens}: ${named}`}>
      {row.kind === "needs" && <WarningIcon aria-hidden className="size-4" />}
      {row.opens}
    </Button>
  ) : startable(row) ? (
    <Button variant="secondary" size="sm" className="w-full" disabled={!start} onClick={start} aria-label={`Auto Apply: ${named}`}>
      <LightningRoundedIcon aria-hidden className="size-4" />
      Auto Apply
    </Button>
  ) : closed && row.id ? (
    <Button variant="secondary" size="sm" className="w-full" onClick={() => acts.remove([row])} aria-label={`Remove From Queue: ${named}`}>
      Remove From Queue
    </Button>
  ) : null;
  // A dashed page for a form not opened yet (the user's pick, 2026-12-02, over a clock), the no-entry sign for a closed
  // posting.
  const Glyph = closed ? ProhibitIcon : FileDashedIcon;
  return (
    <li aria-busy={ending.step === "ending" || undefined} className={cn("flex flex-col rounded-card border border-border-surface bg-panel p-3 transition-opacity", ending.step === "ending" && "opacity-60")}>
      <button
        disabled={!acts.look || !form}
        onClick={() => acts.look!(form!)}
        aria-label={form ? `${yours ? act : "View"}: ${named}` : named}
        className={cn(
          "relative block aspect-16/10 w-full cursor-pointer overflow-hidden rounded-control border transition-colors enabled:hover:border-ink-meta focus-visible:ring-2 focus-visible:ring-brand-ring focus-visible:outline-none disabled:cursor-default",
          // No form yet: an empty place for one, dashed, with the state's glyph.
          form ? "border-border-subtle bg-surface" : "border-dashed border-border-control bg-panel",
        )}
      >
        {screen ? (
          <img src={screen} alt="" draggable={false} className="size-full object-contain object-top" />
        ) : form ? (
          <span className="grid size-full animate-pulse place-items-center px-2 text-center text-note text-ink-meta">{LIVE_OPENING}</span>
        ) : row.kind === "queued" || closed ? (
          <span className="grid size-full place-items-center">
            <Glyph aria-hidden className="size-7 text-ink-meta/60" />
          </span>
        ) : (
          <span className="grid size-full place-items-center px-2 text-center text-note text-ink-meta">{NO_FORM_OPEN}</span>
        )}
        {form && acts.look && !row.opens && (
          <span className="absolute right-2 bottom-2 inline-flex items-center gap-1 rounded-full bg-panel/95 px-2 py-0.5 text-meta font-medium text-ink shadow-sm ring-1 ring-border-subtle">
            <EyeIcon aria-hidden className="size-3.5" />
            View
          </span>
        )}
      </button>
      <div className="mt-3 flex min-w-0 items-start gap-3">
        <span className={cn("shrink-0", closed && "opacity-50 grayscale")}>
          <Logo company={row.company} src={row.source} size="md" square />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex min-w-0 items-center gap-2">
            {/* One line, cut off (the user's call, 2026-12-02): a role that wrapped pushed the match onto a line of its
                own and the card's steps out of line with its neighbours'. The whole role is its title, and the
                posting's. */}
            {row.link ? (
              <a href={row.link} target="_blank" rel="noreferrer noopener" title={title} className="min-w-0 truncate text-subtitle leading-5 text-ink transition-colors duration-150 hover:text-brand">
                {title}
              </a>
            ) : (
              <p title={title} className="min-w-0 truncate text-subtitle leading-5 text-ink">
                {title}
              </p>
            )}
            {row.match != null && <MatchBadge score={row.match} />}
          </div>
          {row.role && (
            <p className="mt-1 flex items-center gap-1.5 text-note text-ink-meta">
              <CompanyIcon aria-hidden className="size-3.5 shrink-0" />
              <span className="truncate">{row.company}</span>
            </p>
          )}
        </div>
        <More row={row} acts={acts} ending={ending} />
      </div>
      <FormSteps row={row} className="mt-4" />
      {button && ending.step === "idle" && <div className="mt-auto pt-4">{button}</div>}
      {ending.step === "asking" && (
        <div className="-mx-3 mt-3 border-t border-border px-3 pt-3">
          <StopAsk row={row} acts={acts} ending={ending} />
        </div>
      )}
    </li>
  );
}

// A card's place while the queue is read, in its shape: no words the card replaces.
function TileSkeleton() {
  return (
    <li className="flex flex-col rounded-card border border-border-surface bg-panel p-3">
      <span className="block aspect-16/10 w-full rounded-control bg-ink/6" />
      <span className="mt-3 flex items-start gap-3">
        <span className="size-8 shrink-0 rounded-control bg-ink/6" />
        <span className="flex-1">
          <span className="block h-4 w-3/4 rounded bg-ink/6" />
          <span className="mt-2 block h-3 w-1/3 rounded bg-ink/6" />
        </span>
      </span>
      <span className="mt-5 block h-8 w-full rounded bg-ink/6" />
    </li>
  );
}

// Where a job stands, as the website Tracker's line of steps (applications/stage-steps.tsx): a dot a step on one rail,
// its name over it. The first step is named by what the job is now: Queued (or the run's own word for a job it hasn't
// started, "Waiting to start"), Filling, Needs You when it waits on the student (in the warning colour), or Posting
// Closed. A held form is a stop on the way, not a step every form takes.
const STEP_TONE: Record<string, { fill: string; tint: string; ring: string }> = {
  filling: { fill: "bg-advanced", tint: "bg-advanced-tint", ring: "ring-advanced-tint" },
  needs: { fill: "bg-warning", tint: "bg-warning-tint", ring: "ring-warning-tint" },
  ready: { fill: "bg-positive", tint: "bg-positive-tint", ring: "ring-positive-tint" },
  queued: { fill: "bg-ink-meta", tint: "bg-border-subtle", ring: "ring-border-subtle" },
  closed: { fill: "bg-ink-muted", tint: "bg-border-subtle", ring: "ring-border-subtle" },
};
const FIRST: Partial<Record<Row["kind"], string>> = { needs: "Needs You", queued: "Queued", closed: "Posting Closed" };
function FormSteps({ row, className }: { row: Row; className?: string }) {
  const at = row.kind === "ready" ? 1 : 0;
  const tone = STEP_TONE[row.kind] ?? STEP_TONE.filling;
  const first = row.kind === "queued" && !row.fromQueue && row.words ? row.words : (FIRST[row.kind] ?? "Filling");
  const steps = [first, "Ready to Submit", "Submitted"];
  return (
    <ol aria-label={`Step: ${steps[at]}`} className={cn("grid grid-cols-3", className)}>
      {steps.map((step, i) => {
        const done = i <= at;
        const current = i === at;
        return (
          <li key={step} aria-current={current ? "step" : undefined} className="relative flex flex-col items-center gap-1.5 text-center">
            <span title={step} className={cn("max-w-full truncate text-meta", current ? "font-semibold text-ink" : done ? "text-ink-muted" : "text-ink-meta")}>{step}</span>
            {i < steps.length - 1 && <span aria-hidden className={cn("absolute top-[1.65rem] left-1/2 h-0.5 w-full", i < at ? tone.tint : "bg-border-subtle")} />}
            <span aria-hidden className={cn("relative z-[1] size-3.5 rounded-full border-2", done ? cn(tone.fill, "border-transparent") : "border-border-strong bg-panel", current && cn("ring-4", tone.ring))} />
          </li>
        );
      })}
    </ol>
  );
}
