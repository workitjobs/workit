// Auto Apply, as the website's (frontend/src/app/(seeker)/auto-apply: layout.tsx, auto-apply-tabs.tsx, up-next.tsx):
// the page's h1 and two tabs, Queue and Application Info (2026-12-01, the user's call; the website's third, Desktop
// App, is this app). The Queue tab is Up Next with the run in it: every job of the student's once, the forms that wait
// on them, those being filled, and their queue on WorkIt, under Up Next's toolbar (the search and the view switch,
// then Sort, Status, Match, All Filters and Table Settings) and its picks' bar (Auto Apply, Remove). No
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
import { CaretDownIcon, CheckIcon, EyeIcon, ExclamationMarkIcon, ListBulletsIcon, MagnifyingGlassIcon, SquaresFourIcon, WarningIcon } from "@phosphor-icons/react";

import { ACT_LOOK, ActIcon } from "./acts.tsx";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

import { Button } from "../../../frontend/src/shared-ui/button.tsx";
import { cn } from "../../../frontend/src/shared-ui/cn.ts";
import { LightningRoundedIcon } from "../../../frontend/src/shared-ui/custom-icons.tsx";
import { EmptyState } from "../../../frontend/src/shared-ui/empty-state.tsx";
import { TrashIcon } from "../../../frontend/src/shared-ui/icons.tsx";
import { Chip } from "../../../frontend/src/shared-ui/chip.tsx";
import { MatchBadge } from "../../../frontend/src/shared-ui/match-badge.tsx";
import { Notice } from "../../../frontend/src/shared-ui/notice.tsx";
import { PAGE_SEARCH, SearchField } from "../../../frontend/src/shared-ui/search-field.tsx";
import { SegmentedToggle } from "../../../frontend/src/shared-ui/segmented-control.tsx";
import { SelectionAction, SelectionBar } from "../../../frontend/src/shared-ui/selection-bar.tsx";
import { useFolds } from "../../../frontend/src/shared-ui/table-group.tsx";
import { TabButtons } from "../../../frontend/src/shared-ui/tabs.tsx";
import type { App, UpNext } from "./bridge.ts";
import { type Acts, FilterRow, KINDS, More, nameOf, NO_FILTERS, QueueTable, type Row, rowsOf, sectionsOf, sortRows, startable, StopAsk, filterRows, linkOf, type Sort, useEnding, useGroupBy } from "./queue-table.tsx";
import { ChromeNotice, Logo, useNow } from "./ui.tsx";
import { AI_UP, chromeMissing, joinedWords, notStarted, STARTING_WAIT, type View } from "./view.ts";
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
// The queue as it last read, kept while the window's page stays loaded (2026-12-03): a return to the Queue shows it at
// once and reads again behind it, so the skeleton shows only on the first visit. A failed read still shows its error.
// Signing out loads the sign-in page, a new document, so the next account never sees this one's queue.
let lastUpNext: UpNext[] | null = null;

function useUpNext(app: App): [UpNext[] | Error | null, () => void] {
  const [up, setUp] = useState<UpNext[] | Error | null>(app.up_next || app.queue ? lastUpNext : []);
  const live = useRef(true);
  // Only the newest read sets the rows (2026-12-03, the review): with the kept rows a student can press Remove while
  // the first read still scores, and that older read, answering after the remove's own, put the job back.
  const newest = useRef(0);
  const read = useCallback(() => {
    const mine = ++newest.current;
    const asked = app.up_next
      ? app.up_next()
      : app.queue
        ? app.queue().then((jobs) => (Array.isArray(jobs) ? jobs.map((q): UpNext => ({ ...q, id: "", page: "", auto_apply: true, match: null, added_at: null, open: true, resume: null })) : jobs))
        : Promise.resolve([]);
    asked.then(
      (got) => {
        if (mine !== newest.current) return;
        if (Array.isArray(got)) lastUpNext = got;
        if (live.current) setUp(Array.isArray(got) ? got : new Error("WorkIt didn't send your queue."));
      },
      (e: Error) => mine === newest.current && live.current && setUp(e),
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
      {/* The work list's groups as chips with their counts (the user's pick, 2026-12-03): one control that says what
          waits where and narrows to it, where the Status filter and the group headings said it twice. */}
      {rows.length > 0 && look === "grid" && (
        <div role="group" aria-label="Show" className="mt-3 flex flex-wrap gap-2">
          <Chip pressed={filters.kinds.length === 0} onClick={() => setFilters({ ...filters, kinds: [] })}>
            All <span className="tabular-nums opacity-70">{rows.length}</span>
          </Chip>
          {KINDS.map(({ kind, label, Icon, ink }) => {
            const n = rows.filter((r) => r.kind === kind).length;
            if (!n) return null;
            const on = filters.kinds.length === 1 && filters.kinds[0] === kind;
            return (
              <Chip key={kind} pressed={on} onClick={() => setFilters({ ...filters, kinds: on ? [] : [kind] })}>
                <Icon aria-hidden className={cn("size-4", !on && ink)} />
                {label} <span className="tabular-nums opacity-70">{n}</span>
              </Chip>
            );
          })}
        </div>
      )}
      {/* Up Next's second row, and the picks' bar over it. */}
      {rows.length > 0 && (
        <FilterRow
          status={look === "list"}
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
              const kind = KINDS.find((k) => k.kind === key);
              return (
                <section key={key} data-group={key} aria-label={label!}>
                  <div className="mb-3 flex items-center justify-between gap-3">
                    <h2>
                      <button type="button" onClick={() => fold(key)} aria-expanded={open} className="group/fold flex items-center gap-2 rounded-xs focus-visible:ring-2 focus-visible:ring-brand-ring focus-visible:outline-none">
                        <CaretDownIcon aria-hidden className={cn("size-3.5 text-ink-meta transition-[transform,color] duration-150 group-hover/fold:text-ink", !open && "-rotate-90")} />
                        {kind && <kind.Icon aria-hidden className={cn("size-4 shrink-0", kind.ink)} />}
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
                    <ul aria-label={label!} className="@container flex flex-col gap-2">
                      {members.map((row) => (
                        <Tile key={row.key} row={row} start={app.start && !started ? () => start([linkOf(row)]) : undefined} {...all} />
                      ))}
                    </ul>
                  )}
                </section>
              );
            })}
            {up === null && (
              <ul aria-hidden className="@container flex flex-col gap-2">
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

// One job as a row of Grid View's work list (2026-12-03, the user's pick; the row's own comment says what it holds).
// Before, in two days: picture cards, three a row, after the website Tracker's Card View card; then the Jobs page's
// card, its facts and the form beside it, which took six screens for 18 jobs. A closed posting wears the Tracker's
// Posting Closed pill in place of its steps. Nothing shows on hover alone.
function Tile({ row, start, ...acts }: Acts & { row: Row; start?: () => void }) {
  const ending = useEnding(acts.fail);
  const named = nameOf(row);
  const form = row.job;
  const title = row.role || row.company;
  const closed = row.kind === "closed";
  // The card's one button, filled, its colour and glyph by what the student does (the user's call, 2026-12-03): amber
  // in the kit's solid amber for anything held for them (acts.tsx), filled green for Review and Submit.
  // Grey-bordered it was the card's own white; violet on every card told a captcha from a field only by its words.
  // On purpose past the design kit's one filled button in sight.
  const button = row.opens ? (
    <Button
      variant={row.kind === "needs" ? "default" : "positive"}
      size="sm"
      className={cn("w-full", row.kind === "needs" && ACT_LOOK.needs)}
      onClick={() => acts.open(row.key)}
      aria-label={`${row.opens}: ${named}`}
    >
      <ActIcon ask={row.job?.ask} ready={row.kind === "ready"} />
      {row.opens}
    </Button>
  ) : startable(row) ? (
    // Filled WorkIt violet, as the Queue's other acts are filled (the user's call, 2026-12-03).
    <Button variant="default" size="sm" className="w-full" disabled={!start} onClick={start} aria-label={`Auto Apply: ${named}`}>
      <LightningRoundedIcon aria-hidden className="size-4" />
      Auto Apply
    </Button>
  ) : closed && row.id ? (
    <Button variant="secondary" size="sm" className="w-full" onClick={() => acts.remove([row])} aria-label={`Remove From Queue: ${named}`}>
      {/* The website's Remove glyph (the selection bar's), so every act in the list carries one. */}
      <TrashIcon aria-hidden className="size-4" />
      Remove From Queue
    </Button>
  ) : null;
  return (
    // One job as a row of the work list (the user's pick, 2026-12-03, direction A of the review): what the student
    // does comes first and the job's facts stay on the Jobs page, where they chose it. 18 Jobs-page cards took six
    // screens; these rows put about ten on one. The logo, the role and company, the steps at one width so every
    // row's line up, and the act at one width, so the buttons make a column.
    <li aria-busy={ending.step === "ending" || undefined} className={cn("rounded-card border border-border-surface bg-panel transition-opacity", ending.step === "ending" && "opacity-60")}>
      <div className="flex items-center gap-4 px-4 py-3">
        <span className={cn("shrink-0", closed && "opacity-50 grayscale")}>
          <Logo company={row.company} src={row.source} size="xl" />
        </span>
        <div className="min-w-0 flex-1">
          {/* One line, cut off. The whole role is its title, and the posting's. */}
          <p title={title} className={cn("truncate text-subtitle", closed ? "text-ink-muted" : "text-ink")}>
            {row.link ? (
              <a href={row.link} target="_blank" rel="noreferrer noopener" className="transition-colors duration-150 hover:text-brand">
                {title}
              </a>
            ) : (
              title
            )}
          </p>
          <div className="mt-0.5 flex min-w-0 items-center gap-2 text-note text-ink-muted">
            {row.role && <span className="truncate">{row.company}</span>}
            {row.match != null && <MatchBadge score={row.match} />}
          </div>
        </div>
        <div className="hidden w-64 shrink-0 @min-[44rem]:block">
          {closed ? (
            // The end of the road, as the website Tracker marks a closed posting (applications/closed-saved.tsx).
            <span className="rounded-full bg-ink px-2.5 py-1 text-label font-medium whitespace-nowrap text-on-inverse">Posting Closed</span>
          ) : (
            <FormSteps row={row} />
          )}
        </div>
        {/* The act at one width, so a column of rows reads as a column of buttons. A form being filled has no act: its
            live view is the student's one press there, as the picture's View was. */}
        <div className="flex w-52 shrink-0 justify-end">
          {ending.step === "idle" &&
            (button ??
              (form && acts.look ? (
                // A form WorkIt is filling or sending: the student watches; Fix Here waits in its ⋯ for a held one.
                <Button variant="secondary" size="sm" className="w-full" onClick={() => acts.look!(form)} aria-label={`Watch: ${named}`}>
                  <EyeIcon aria-hidden className="size-4" />
                  Watch
                </Button>
              ) : null))}
        </div>
        <More row={row} acts={acts} ending={ending} />
      </div>
      {ending.step === "asking" && (
        <div className="border-t border-border px-4 py-3">
          <StopAsk row={row} acts={acts} ending={ending} />
        </div>
      )}
    </li>
  );
}

// A card's place while the queue is read, in its shape: no words the card replaces.
function TileSkeleton() {
  return (
    <li className="flex items-center gap-4 rounded-card border border-border-surface bg-panel px-4 py-3">
      <span className="size-10 shrink-0 rounded-control bg-ink/6" />
      <span className="flex-1">
        <span className="block h-4 w-1/2 rounded bg-ink/6" />
        <span className="mt-2 block h-3 w-1/4 rounded bg-ink/6" />
      </span>
      <span className="hidden h-8 w-64 rounded bg-ink/6 @min-[44rem]:block" />
      <span className="h-9 w-52 rounded bg-ink/6" />
    </li>
  );
}

// Where a job stands: three steps, always the same, Fill, Review and Submit (2026-12-03, the user's call), each a dot on
// one rail with its name over it, after the website Tracker's line of steps (applications/stage-steps.tsx). The names
// never move and never change to another word: only their tense says the state (the user's call, 2026-12-03, since a
// "Needs You" or "Ready to Submit" in a step's place made the same spot mean three things on three cards):
//   upcoming  the bare verb (Fill, Review, Submit), a hollow grey dot;
//   current   the verb as it happens (Filling, Submitting) with a turning ring, or the bare verb where the step waits:
//             amber with "!" when it waits on the student (a question, a captcha or a sign-in stop Fill; a field to
//             check stops Review; an emailed code stops Submit), green where Review waits on their Submit, a dashed
//             grey circle for a job not started, queued on WorkIt or in the run;
//   done      the past tense (Filled, Reviewed, Submitted), WorkIt's purple with a white check.
// What the student does is the card's button's to say (view.ts, opensFor). A queued job, on WorkIt or in the run, is
// not started: one look for both. A closed posting has no steps (Tile). Purple for done is WorkIt's: its
// work finished, as the Tracker's Applied, where a submitted form goes, is purple. The tense, the check and the "!"
// carry the meaning with the colour, never the colour alone, and a screen reader hears the state (`SAYS`).
type StepLook = "upcoming" | "done" | "working" | "needs" | "ready" | "waiting" | "starting" | "sending";
type Step = { label: string; look: StepLook };
const SAYS: Partial<Record<StepLook, string>> = {
  needs: "needs you",
  ready: "ready for your review",
  waiting: "not started",
  starting: "starting",
};

function stepsOf(row: Row): Step[] {
  const up = (label: string): Step => ({ label, look: "upcoming" });
  const done = (label: string): Step => ({ label, look: "done" });
  const source = row.job?.source;
  const ask = row.job?.ask;
  // Sending, or Apply typing the emailed code after the student's own Submit, is past Review whatever the row's kind:
  // read first, or a form whose code was being typed showed the student's "!" on Fill (2026-12-03, the review).
  if (source?.submitting || source?.sending || source?.coding)
    return [done("Filled"), done("Reviewed"), { label: "Submitting", look: "sending" }];
  if (row.kind === "ready") return [done("Filled"), { label: "Review", look: "ready" }, up("Submit")];
  // A held form that waits on an answer to check or the student's OK is filled; one that waits on an emailed code was
  // submitted by the student: as Find's stage words say (find-view.ts, FILLED).
  if (row.kind === "needs" && (ask === "check" || ask === "approve"))
    return [done("Filled"), { label: "Review", look: "needs" }, up("Submit")];
  if (row.kind === "needs" && ask === "code") return [done("Filled"), done("Reviewed"), { label: "Submit", look: "needs" }];
  const first: Step | null =
    row.kind === "needs"
      ? { label: "Fill", look: "needs" }
      : row.kind === "filling"
        ? { label: "Filling", look: "working" }
        : row.kind === "queued"
          ? { label: "Fill", look: !row.fromQueue && row.words.startsWith("Starting") ? "starting" : "waiting" }
          : null;
  return [first ?? up("Fill"), up("Review"), up("Submit")];
}

// Each look's dot: its fill, its ring, and the glyph in it.
const SPIN = "animate-spin motion-reduce:animate-none";
function Dot({ look }: { look: StepLook }) {
  const base = "relative z-[1] grid size-5 shrink-0 place-items-center rounded-full";
  if (look === "done")
    return (
      <span aria-hidden className={cn(base, "bg-brand text-on-brand")}>
        <CheckIcon weight="bold" className="size-3" />
      </span>
    );
  if (look === "needs")
    return (
      // The website's stage fills carry a white glyph (stage-colors.ts): amber is warning-strong, since white on the
      // bright warning-fill is 2.1:1 and drew the "!" in black, the one dot unlike the rest (the user's catch, 2026-12-03).
      <span aria-hidden className={cn(base, "bg-warning-strong text-white ring-4 ring-warning-tint")}>
        <ExclamationMarkIcon weight="bold" className="size-3" />
      </span>
    );
  if (look === "ready") return <span aria-hidden className={cn(base, "bg-positive ring-4 ring-positive-tint")} />;
  // Not started: a dashed circle (the user's call, 2026-12-03). A clock marked a job the run held for a free slot, apart
  // from one only queued on WorkIt, but to the student both are queued, and the run's turns are not theirs to watch.
  if (look === "waiting") return <span aria-hidden className={cn(base, "border-2 border-dashed border-ink-meta bg-panel")} />;
  // WorkIt at work: a ring that turns, as a filling row's status draws it (queue-table.tsx).
  // The ring's colour is the outer dot's own: without one, Tailwind's ring took the text colour and drew it black.
  const turning = {
    working: { arc: "border-advanced/25 border-t-advanced", ring: "ring-advanced-tint" },
    starting: { arc: "border-ink-meta/25 border-t-ink-meta", ring: "ring-inert-tint" },
    sending: { arc: "border-brand/25 border-t-brand", ring: "ring-brand-tint" },
  } as const;
  if (look in turning) {
    const { arc, ring } = turning[look as keyof typeof turning];
    return (
      <span aria-hidden className={cn(base, "bg-panel ring-4", ring)}>
        <span className={cn("absolute inset-0 rounded-full border-2", arc, SPIN)} />
      </span>
    );
  }
  return <span aria-hidden className={cn(base, "border-2 border-border-strong bg-panel")} />;
}

function FormSteps({ row, className }: { row: Row; className?: string }) {
  const steps = stepsOf(row);
  const at = steps.findIndex((s) => s.look !== "done" && s.look !== "upcoming");
  return (
    <ol aria-label={at < 0 ? "Step: Not started" : `Step: ${steps[at].label}${SAYS[steps[at].look] ? `, ${SAYS[steps[at].look]}` : ""}`} className={cn("grid grid-cols-3", className)}>
      {steps.map((step, i) => {
        const current = i === at;
        return (
          <li key={i} aria-current={current ? "step" : undefined} className="flex flex-col items-center gap-1.5 text-center">
            <span title={step.label} className={cn("max-w-full truncate text-meta", current ? "font-semibold text-ink" : step.look === "done" ? "text-ink-muted" : "text-ink-meta")}>
              {step.label}
            </span>
            <span className="relative flex w-full justify-center">
              {/* The rail to the next step, purple once this step is done. */}
              {i < steps.length - 1 && <span aria-hidden className={cn("absolute top-1/2 left-1/2 h-0.5 w-full -translate-y-1/2", step.look === "done" ? "bg-brand/35" : "bg-border-subtle")} />}
              <Dot look={step.look} />
            </span>
          </li>
        );
      })}
    </ol>
  );
}
