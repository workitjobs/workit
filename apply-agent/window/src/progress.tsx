// Auto Apply, as the website's (frontend/src/app/(seeker)/auto-apply: layout.tsx, auto-apply-tabs.tsx, up-next.tsx,
// queue-table.tsx): the page's h1 and two tabs, Queue and Application Info (2026-12-01, the user's call; the website's
// third, Desktop App, is this app). The Queue tab is every job of the student's: the forms that wait on them, those
// being filled, and the queue, each job once, with a search, Paste a Link (where the website has Add Jobs), and select
// boxes whose bar starts the picked jobs (Up Next's Auto Apply).
//
// TWO VIEWS OF THE SAME JOBS (the website's view rule, components/views.tsx): Grid View, the live forms as cards with
// their pictures (KAN-957's Apply tab, every feature kept), and List View, Up Next's table. Both hold the same groups in
// the same order (Needs You, Ready to Submit, Filling, Queued), with the same status and the same actions, from one
// list of rows (`groupsOf`), so neither can do what the other can't. In Grid View the queued jobs, which have no form
// to show yet, are the table's rows under the cards. The view picked is kept on this computer and never changes by
// itself; Grid View comes first, since watching and fixing forms is what the app does that the website can't.
//
// A row's status is its one action, as on the website: a to-do's opens its card (the to-do page, app.tsx's Home), a
// form being filled its live view (Watch). The rarer actions are its ⋯ menu: the live view of a to-do's form (Fix
// here), the posting, Stop (which asks first) and Remove From This Run.
import { ArrowSquareOutIcon, CheckIcon, ClockIcon, CursorClickIcon, EyeIcon, LinkSimpleIcon, ListBulletsIcon, MagnifyingGlassIcon, PencilLineIcon, SquaresFourIcon, StopCircleIcon, WarningIcon, XIcon, type Icon } from "@phosphor-icons/react";
import { type ReactNode, useEffect, useState } from "react";

import type { App, Bridge, Queued } from "./bridge.ts";
import { useScreens } from "./live.tsx";
import { Button, ChromeNotice, cx, EmptyState, GLYPH, Logo, MENU_ITEM, Notice, RowMenu, Tabs, useNow, ViewToggle } from "./ui.tsx";
import { AI_UP, chromeMissing, fixes, HOW_IT_WORKS, inProgress, type Job, joinedWords, type Listed, LIVE_OPENING, MAYBE_SENT, NO_FORM_OPEN, notStarted, STARTING_WAIT, type View } from "./view.ts";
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

type Acts = { bridge: Bridge; look?: (job: Job) => void; open: (key: string) => void; fail: (message: string) => void };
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

// A row's status, as the website's batch tab states (queue-table.tsx's TAB_STATUS): a word in its colour with its
// glyph. A queued job's is its words, grey.
type Kind = "needs" | "ready" | "filling" | "queued";
const STATUS: Record<Exclude<Kind, "queued">, { label: string; ink: string; Icon: Icon }> = {
  needs: { label: "Needs Your Input", ink: "text-warning", Icon: WarningIcon },
  ready: { label: "Ready to Submit", ink: "text-positive-ink", Icon: CheckIcon },
  filling: { label: "Filling", ink: "text-advanced", Icon: PencilLineIcon },
};
type Row = Listed & { kind: Kind };
type Group = { kind: Kind; title: string; rows: Row[] };

const nameOf = (job: Listed) => [job.company, job.role].filter(Boolean).join(", ");
// A WorkIt queue's job, not started: the one kind a select box picks, since Auto Apply starts it.
const pickable = (row: Row) => row.key.startsWith("queue ");

// Every job in its group, in the order a student acts on them: what waits on them first. One search over both views.
function groupsOf(v: View, queue: Queued[], now: number, q: string): Group[] {
  const { needs, ready, filling, queued } = inProgress(v, queue, now);
  const words = q.trim().toLowerCase();
  const kept = (rows: Listed[], kind: Kind) => rows.filter((r) => !words || `${r.company} ${r.role}`.toLowerCase().includes(words)).map((r) => ({ ...r, kind }));
  return [
    { kind: "needs" as const, title: "Needs You", rows: kept(needs, "needs") },
    { kind: "ready" as const, title: "Ready to Submit", rows: kept(ready, "ready") },
    { kind: "filling" as const, title: "Filling", rows: kept(filling, "filling") },
    { kind: "queued" as const, title: "Queued", rows: kept(queued, "queued") },
  ];
}

// `find` opens the Jobs page, where a window that reads matches picks jobs. `say` shows a line in the toast.
export function Queue({ v, app, find, looking, warn, say, ...acts }: Acts & { v: View; app: App; find?: () => void; looking: boolean; warn: boolean; say: (line: string) => void }) {
  const now = useNow();
  const [look, setLook] = useLook();
  // The student's Auto Apply queue on WorkIt, read once as the page opens: null while it is read. The run's own jobs
  // come with each state, so a queued job that starts moves up by itself.
  const [queue, setQueue] = useState<Queued[] | Error | null>(app.queue ? null : []);
  useEffect(() => {
    let live = true;
    app.queue?.().then(
      (jobs) => live && setQueue(jobs),
      (e: Error) => live && setQueue(e),
    );
    return () => void (live = false);
  }, [app]);
  // Why the last run couldn't start or stopped: it ends with the window's page loaded again, here.
  const [ended, setEnded] = useState("");
  useEffect(() => void app.status?.().then((s) => setEnded(s.said && said(s.said)), () => {}), [app]);
  const [q, setQ] = useState("");
  const groups = groupsOf(v, Array.isArray(queue) ? queue : [], now, q);
  const all = groupsOf(v, Array.isArray(queue) ? queue : [], now, "");
  const total = all.reduce((n, g) => n + g.rows.length, 0);
  const shown = groups.reduce((n, g) => n + g.rows.length, 0);
  const forms = groups.flatMap((g) => g.rows).filter((r) => r.job);
  const screens = useScreens(app.frames, look === "grid" && !looking && forms.length > 0);

  // The picked jobs (by link) and the pasted one, and their Start, as the queue screen's was: pressed, it says so in
  // place until the run's board shows (the window's page is loaded again then), or `notStarted` says why it didn't.
  // During a run they join it instead (Bridge.start), and the toast says how many did.
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [pasting, setPasting] = useState(false);
  const [link, setLink] = useState("");
  const [started, setStarted] = useState(0);
  const [why, setWhy] = useState("");
  const shownPicks = groups.flatMap((g) => g.rows).filter((r) => pickable(r) && picked.has(r.link ?? r.key));
  const start = (links: string[]) => {
    if (!links.length || !app.start) return;
    setStarted(links.length);
    setWhy("");
    app.start(links).then(
      (got) => {
        if (!v.running) return; // the run's own board comes, with the window's page loaded again
        setStarted(0);
        setPicked(new Set());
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

  const pick = { picked, set: setPicked, can: !!app.start && !started };
  const empty = total === 0 && Array.isArray(queue);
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
        {queue instanceof Error && <Notice Icon={WarningIcon}>We couldn't read your Auto Apply queue on WorkIt.</Notice>}
        {!v.running && <HowItWorks />}
      </div>

      {/* Up Next's toolbar: the search, then the page's one main action at the right, Paste a Link in Add Jobs' place
          (the window can't read saved jobs). The view switch sits beside it, as the Tracker's does. While jobs are
          picked, their bar takes the search's place (components/selection-bar.tsx). */}
      <div className="flex items-center gap-2.5">
        {shownPicks.length > 0 ? (
          <div role="toolbar" aria-label="Picked jobs" className="flex h-10 items-center gap-1 rounded-full border border-border-surface bg-panel pr-1.5 pl-1 shadow-panel">
            <button type="button" aria-label="Clear the picks" className={GLYPH} onClick={() => setPicked(new Set())}>
              <XIcon className="size-4" />
            </button>
            <span className="pr-2 font-medium tabular-nums">{shownPicks.length} selected</span>
            <span aria-hidden className="h-5 w-px bg-border-surface" />
            <Button tone="link" size="sm" disabled={!!started} onClick={() => start(shownPicks.map((r) => r.link ?? r.key.slice(6)))}>
              <LightningRoundedIcon className="size-4" /> {started ? "Starting…" : "Auto Apply"}
            </Button>
          </div>
        ) : (
          <label className="flex h-10 w-full max-w-80 items-center gap-2 rounded-full border border-border-surface bg-panel px-4 text-ink-meta focus-within:border-brand">
            <MagnifyingGlassIcon className="size-4 shrink-0" />
            <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} placeholder="Search job or company" aria-label="Search the queue" className="min-w-0 flex-1 bg-transparent text-ink outline-none!" />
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
        <form
          className="mt-3 flex items-center gap-2 rounded-card border border-border-surface bg-panel p-2"
          onSubmit={(e) => (e.preventDefault(), pasted && start([pasted]))}
        >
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
        ) : total > 0 && shown === 0 ? (
          <EmptyState Icon={MagnifyingGlassIcon} title="No Matching Jobs" action={<Button onClick={() => setQ("")}>Clear Search</Button>}>
            Nothing in your queue matches that search.
          </EmptyState>
        ) : look === "list" ? (
          <Table groups={groups} pick={pick} acts={acts} loading={queue === null} />
        ) : (
          <Grid groups={groups} screens={screens} pick={pick} acts={acts} loading={queue === null} />
        )}
      </div>
    </>
  );
}

type Pick = { picked: Set<string>; set: (picked: Set<string>) => void; can: boolean };

// Grid View: each started form a card with its live picture, in its group; the queued jobs, with no form yet, the
// table's rows under them.
function Grid({ groups, screens, pick, acts, loading }: { groups: Group[]; screens: Record<number, string>; pick: Pick; acts: Acts; loading: boolean }) {
  const queued = groups.find((g) => g.kind === "queued")!;
  return (
    <div className="flex flex-col gap-8">
      {groups
        .filter((g) => g.kind !== "queued" && g.rows.length)
        .map((g) => (
          <section key={g.kind} aria-label={g.title}>
            <GroupTitle title={g.title} count={g.rows.length} />
            <ul aria-label={g.title} className="grid items-start gap-4" style={{ gridTemplateColumns: COLUMNS }}>
              {g.rows.map((row) => (
                <Tile key={row.key} row={row} screen={row.job && screens[row.job.worker!]} {...acts} />
              ))}
            </ul>
          </section>
        ))}
      {(queued.rows.length > 0 || loading) && <Table groups={[queued]} pick={pick} acts={acts} loading={loading} />}
    </div>
  );
}

// Always four across, fewer where the window is too narrow for that many (gap-4 is 1rem), so a card is the same size
// however many share its group.
const COLUMNS = "repeat(auto-fill, minmax(max(15rem, calc((100% - 3rem) / 4 - 1px)), 1fr))";

// A group's name and its count in grey, as the website's group heads ("Queued 1").
const GroupTitle = ({ title, count }: { title: string; count: number }) => (
  <h2 className="mb-2.5 flex items-baseline gap-2 text-subtitle">
    {title}
    <span className="text-body font-medium text-ink-meta tabular-nums">{count}</span>
  </h2>
);

const TH = "h-10 px-4 text-left text-note font-medium text-ink-meta";
const TD = "px-4 py-3";

// List View: Up Next's table. One card, grey headings, a group head over each group's rows, a select box on every job
// Auto Apply can start. Its columns are the ones the window has: Job, Status and ⋯ (no resume, match or date).
function Table({ groups, pick, acts, loading }: { groups: Group[]; pick: Pick; acts: Acts; loading: boolean }) {
  const rows = groups.flatMap((g) => g.rows);
  const can = rows.filter(pickable);
  const all = can.length > 0 && can.every((r) => pick.picked.has(r.link ?? r.key));
  const toggle = (keys: string[], on: boolean) => {
    const next = new Set(pick.picked);
    keys.forEach((k) => (on ? next.add(k) : next.delete(k)));
    pick.set(next);
  };
  return (
    <div className="overflow-hidden rounded-card border border-border-surface bg-panel">
      <table className="w-full table-fixed border-collapse">
        <thead>
          <tr>
            <th className={cx(TH, "w-12 pr-0")}>
              {can.length > 0 && (
                <input type="checkbox" aria-label="Select every queued job" checked={all} disabled={!pick.can} onChange={() => toggle(can.map((r) => r.link ?? r.key), !all)} className="size-4 cursor-pointer accent-brand align-middle" />
              )}
            </th>
            <th className={TH}>Job</th>
            <th className={cx(TH, "w-[42%]")}>Status</th>
            <th className={cx(TH, "w-14")}>
              <span className="sr-only">More</span>
            </th>
          </tr>
        </thead>
        {groups
          .filter((g) => g.rows.length || (g.kind === "queued" && loading))
          .map((g) => (
            <tbody key={g.kind} aria-label={g.title}>
              <tr className="border-t border-border bg-well">
                <th colSpan={4} scope="colgroup" className="h-9 px-4 text-left text-body font-semibold">
                  {g.title} <span className="ml-1 font-medium text-ink-meta tabular-nums">{g.rows.length || ""}</span>
                </th>
              </tr>
              {g.rows.map((row) => (
                <TableRow key={row.key} row={row} pick={pick} toggle={toggle} acts={acts} />
              ))}
              {g.kind === "queued" && loading && (
                <tr className="border-t border-border">
                  <td colSpan={4} className={cx(TD, "animate-pulse text-ink-meta")} role="status">
                    Reading your Auto Apply queue…
                  </td>
                </tr>
              )}
            </tbody>
          ))}
      </table>
    </div>
  );
}

// Ending one job: asked, then under way. The row leaves by itself once Apply drops the job; a refusal (it was just
// submitted, say) brings its button back.
function useEnding(fail: Acts["fail"]) {
  const [step, setStep] = useState<"idle" | "asking" | "ending">("idle");
  const end = (act: Promise<void>) => (setStep("ending"), act.catch((e: Error) => (setStep("idle"), fail(e.message))));
  return { step, setStep, end };
}

function TableRow({ row, pick, toggle, acts }: { row: Row; pick: Pick; toggle: (keys: string[], on: boolean) => void; acts: Acts }) {
  const ending = useEnding(acts.fail);
  const id = row.link ?? row.key;
  const on = pickable(row) && pick.picked.has(id);
  return (
    <>
      <tr className={cx("border-t border-border", on && "bg-brand-tint/40")}>
        <td className={cx(TD, "pr-0")}>
          {pickable(row) && <input type="checkbox" aria-label={`Select ${nameOf(row)}`} checked={on} disabled={!pick.can} onChange={() => toggle([id], !on)} className="size-4 cursor-pointer accent-brand align-middle" />}
        </td>
        <td className={TD}>
          <JobName row={row} />
        </td>
        <td className={TD}>
          <Status row={row} acts={acts} step={ending.step} />
        </td>
        <td className={cx(TD, "py-0 text-center")}>
          <More row={row} acts={acts} ending={ending} />
        </td>
      </tr>
      {ending.step === "asking" && (
        <tr>
          <td colSpan={4} className="px-4 pb-3">
            <StopAsk row={row} acts={acts} ending={ending} />
          </td>
        </tr>
      )}
    </>
  );
}

// The job, as the website's Job cell: its logo, its title over its company. The title is the posting's link, opened
// in the student's own browser (pywebview opens a target=_blank there). A job with no title yet has its company for one.
function JobName({ row }: { row: Listed }) {
  const title = row.role || row.company;
  return (
    <div className="flex min-w-0 items-center gap-3">
      <Logo company={row.company} src={row.source} size="md" />
      <div className="min-w-0">
        {row.link ? (
          <a href={row.link} target="_blank" rel="noreferrer noopener" title={`${title}: open the posting`} className="block truncate font-semibold text-ink underline-offset-2 hover:underline">
            {title}
          </a>
        ) : (
          <p className="truncate font-semibold">{title}</p>
        )}
        {row.role && <p className="truncate text-detail text-ink-meta">{row.company}</p>}
      </div>
    </div>
  );
}

// A row's status: what it is doing, in its colour with its glyph, and how long or what it asks after a dot. It is the
// row's one action, as on the website: a to-do's opens its card, a form being filled its live view. `plain` on a card,
// whose picture and button already do both.
function Status({ row, acts, step, plain }: { row: Row; acts: Acts; step: string; plain?: boolean }) {
  if (step === "ending") return <span className="text-ink-meta">{row.kind === "queued" ? "Removing…" : "Stopping…"}</span>;
  if (row.kind === "queued")
    return (
      <span className="inline-flex max-w-full items-center gap-1.5 text-ink-meta">
        <ClockIcon aria-hidden className="size-4 shrink-0" />
        <span className="truncate">{row.words}</span>
      </span>
    );
  const { label, ink, Icon: Glyph } = STATUS[row.kind];
  const detail = row.words.replace(/^(Filling|Ready to submit)( · )?/, "");
  const act = plain ? undefined : row.opens ? () => acts.open(row.key) : row.job && acts.look ? () => acts.look!(row.job!) : undefined;
  const words = (
    <>
      <Glyph aria-hidden weight="bold" className="size-4 shrink-0" />
      <span className="shrink-0 font-medium">{row.job?.status === "checking" ? "Checking" : label}</span>
      {detail && <span className="truncate text-ink-meta">· {detail}</span>}
    </>
  );
  return act ? (
    <button type="button" onClick={act} aria-label={`${row.opens ?? "Watch"}: ${nameOf(row)}`} className={cx("-mx-2 inline-flex max-w-[calc(100%+1rem)] cursor-pointer items-center gap-1.5 rounded-control px-2 py-1 hover:bg-hover", ink)}>
      {words}
    </button>
  ) : (
    <span className={cx("inline-flex max-w-full items-center gap-1.5", ink)}>{words}</span>
  );
}

// A row's ⋯: the live view of a to-do's form, the posting, Stop, Remove From This Run.
function More({ row, acts, ending }: { row: Row; acts: Acts; ending: ReturnType<typeof useEnding> }) {
  const form = row.job;
  const live = !!form && !!acts.look && !!row.opens; // a to-do's status opens its card, so its form's view is here
  if (!live && !row.link && !row.letGo && !row.remove) return null;
  return (
    <RowMenu label={`More actions for ${nameOf(row)}`}>
      {(close) => (
        <>
          {live && (
            <button role="menuitem" className={MENU_ITEM} onClick={() => (close(), acts.look!(form!))}>
              {fixes(form!) ? <CursorClickIcon className="size-4" /> : <EyeIcon className="size-4" />} {fixes(form!) ? "Fix Here" : "Watch"}
            </button>
          )}
          {row.link && (
            <a role="menuitem" href={row.link} target="_blank" rel="noreferrer noopener" className={MENU_ITEM} onClick={close}>
              <ArrowSquareOutIcon className="size-4" /> Open the Posting
            </a>
          )}
          {row.letGo && (
            <button role="menuitem" aria-label={`Stop applying: ${nameOf(row)}`} disabled={ending.step !== "idle"} className={MENU_ITEM} onClick={() => (close(), ending.setStep("asking"))}>
              <StopCircleIcon className="size-4" /> Stop Applying
            </button>
          )}
          {row.remove && (
            <button role="menuitem" aria-label={`Remove: ${nameOf(row)}`} disabled={ending.step !== "idle"} className={MENU_ITEM} onClick={() => (close(), ending.end(acts.bridge.remove(row.remove!)))}>
              <XIcon className="size-4" /> Remove From This Run
            </button>
          )}
        </>
      )}
    </RowMenu>
  );
}

// Stop asks first: its form closes and nothing gets submitted.
function StopAsk({ row, acts, ending }: { row: Row; acts: Acts; ending: ReturnType<typeof useEnding> }) {
  return (
    <div role="group" aria-label={`Stop applying: ${nameOf(row)}`}>
      <p className="text-ink-meta">{row.job?.source.maybe_sent ? MAYBE_SENT : `Stop applying to ${row.company}? Its form closes and nothing gets submitted.`}</p>
      <div className="mt-2 flex gap-2">
        <Button tone="primary" size="sm" onClick={() => ending.end(acts.bridge.letGo(row.letGo!))}>
          Stop applying
        </Button>
        <Button tone="quiet" size="sm" onClick={() => ending.setStep("idle")}>
          Keep going
        </Button>
      </div>
    </div>
  );
}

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
