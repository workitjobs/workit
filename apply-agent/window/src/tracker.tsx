// The Applied page as the website's Tracker draws it (frontend/src/app/(seeker)/applications: list.tsx, filter-bar.tsx),
// cut to what the window has: what the student applied to, this run's and then what WorkIt has from before
// (app_window.Bridge.applied), each once (view.appliedJobs). A search and Sort over one table: Job (the logo, the role
// over its company), Status, Date Applied, and a ⋯ menu (Open on WorkIt; Report a problem where this computer has the
// Application). Stages, notes and filters are WorkIt's: Open on WorkIt is a click away.
//
// What differs from the website, and why:
// - Every row's Status is Applied, a pill with no menu: the window can't move a stage.
// - A row opens nothing, but takes the hover tint all the same (KAN-1174, the user's call: with none, the eye lost its
//   row on the way to the ⋯ at the far side). The window has no WorkIt id for an application, so a row's Open on
//   WorkIt opens the Tracker searched for its company (query.ts's ?q=), where its row is.
// - No filters or Table Settings: with three columns there is nothing to filter, group or hide.
import { ArrowSquareOutIcon, ArrowsDownUpIcon, CheckIcon, CloudSlashIcon, DotsThreeIcon, FlagIcon, MagnifyingGlassIcon, PaperPlaneTiltIcon } from "@phosphor-icons/react";
import { type KeyboardEvent, type ReactNode, useEffect, useMemo, useRef, useState } from "react";

import type { AppliedJob, App as AppMethods } from "./bridge.ts";
import { Facet, ROW } from "./find-filters.tsx";
import { ReportForm, canReport } from "./report.tsx";
import { Button, GLYPH, Logo, cx, useDismiss } from "./ui.tsx";
import { type AppliedSort, type Job, APPLIED_SORTS, appliedDay, appliedJobs, appliedRows } from "./view.ts";

const TH = "h-10 px-4 text-left text-note font-medium text-ink-meta";
const TD = "px-4 py-3";
// A link that reads as a secondary Button (ui.tsx): pywebview opens its target=_blank in the student's own browser.
const LINK_BUTTON = "inline-flex h-9 shrink-0 items-center justify-center gap-2 rounded-control border border-border-surface bg-panel px-4 font-medium whitespace-nowrap transition hover:bg-hover active:scale-98";

// `tracker` is the student's Tracker on WorkIt (student.tracker_url), "" when the window has none. `find` goes to Find
// jobs, for the empty page's button.
export function Applied({ jobs, app, tracker, find }: { jobs: Job[]; app: AppMethods; tracker: string; find?: () => void }) {
  // undefined while WorkIt's list is still coming, so a slow read never says nothing was applied to; an Error once it
  // failed, so a failed read never reads as an empty list.
  const [earlier, setEarlier] = useState<AppliedJob[] | Error | null | undefined>(app.applied ? undefined : null);
  const [trying, setTrying] = useState(false);
  const read = () => {
    setTrying(true);
    app.applied?.().then(setEarlier, (e: Error) => setEarlier(e)).finally(() => setTrying(false));
  };
  useEffect(read, [app]);
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<AppliedSort>("applied");
  const listed = Array.isArray(earlier) ? earlier : null;
  const all = useMemo(() => appliedJobs(jobs, listed), [jobs, listed]);
  const shown = useMemo(() => appliedRows(all, q, sort), [all, q, sort]);
  const loading = earlier === undefined;
  const failed = earlier instanceof Error;
  const retry = (
    <Button disabled={trying} onClick={read}>
      {trying ? "Trying…" : "Try Again"}
    </Button>
  );

  let body: ReactNode;
  if (!all.length && loading) body = <Table rows={[]} app={app} tracker={tracker} bars={3} />;
  else if (!all.length && failed)
    body = (
      <Empty Icon={CloudSlashIcon} title="Your Applications Aren't Loading Right Now" action={retry} alert>
        WorkIt didn't answer. Try again in a few minutes.
      </Empty>
    );
  else if (!all.length)
    body = (
      <Empty
        Icon={PaperPlaneTiltIcon}
        title="No Applications Yet"
        action={
          find && (
            <Button onClick={find}>
              <MagnifyingGlassIcon className="size-4" /> Find Jobs
            </Button>
          )
        }
      >
        Jobs you apply to show here, from Auto Apply and from WorkIt.
      </Empty>
    );
  else if (!shown.length)
    body = (
      <Empty Icon={MagnifyingGlassIcon} title="No Matching Applications" action={<Button onClick={() => setQ("")}>Clear Search</Button>}>
        Nothing you applied to matches that search.
      </Empty>
    );
  else body = <Table rows={shown} app={app} tracker={tracker} bars={loading ? 1 : 0} />;

  return (
    <>
      <h1 className="text-heading">Applied</h1>
      <p className="mt-1 text-ink-meta">Everything you submitted, today and before. It's in your Tracker on WorkIt too.</p>
      {/* Find jobs' search and Sort (find.tsx, find-filters.tsx): the toolbar shows while the list loads too, so the
          table doesn't drop when the rows land. */}
      <div className="mt-6 flex items-center gap-2.5">
        {(all.length > 0 || loading) && (
          <label className="flex h-10 flex-1 items-center gap-2 rounded-full border border-border-surface bg-panel px-4 text-ink-meta focus-within:border-brand">
            <MagnifyingGlassIcon className="size-4" />
            <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} placeholder="Search job or company" aria-label="Search applications" className="flex-1 bg-transparent text-ink outline-none!" />
          </label>
        )}
        {tracker && (
          <a href={tracker} target="_blank" rel="noreferrer noopener" className={cx(LINK_BUTTON, "ml-auto")}>
            Open on WorkIt <ArrowSquareOutIcon className="size-3.5" />
          </a>
        )}
      </div>
      {(all.length > 0 || loading) && (
        <div className="mt-3 flex items-center gap-2">
          <Facet label={APPLIED_SORTS.find((s) => s.value === sort)!.label} name="Sort" Icon={ArrowsDownUpIcon}>
            {(close) =>
              APPLIED_SORTS.map((s) => (
                <button key={s.value} role="menuitemradio" aria-checked={s.value === sort} className={ROW} onClick={() => (setSort(s.value), close())}>
                  {s.label}
                  {s.value === sort && <CheckIcon className="size-4 text-brand" />}
                </button>
              ))
            }
          </Facet>
        </div>
      )}
      {all.length > 0 && failed && (
        <div role="alert" className="mt-4 flex items-center gap-4 rounded-card border border-border-surface bg-panel px-4 py-3 text-ink-meta">
          <CloudSlashIcon className="size-4 shrink-0" />
          <p className="min-w-0 flex-1">Your earlier applications aren't loading right now. Only this run's show.</p>
          {retry}
        </div>
      )}
      <div className="mt-4">{body}</div>
    </>
  );
}

// What the page shows in place of rows: nothing yet, nothing found, or a read that failed. Find jobs' own shape.
function Empty({ Icon, title, action, alert, children }: { Icon: typeof CloudSlashIcon; title: string; action?: ReactNode; alert?: boolean; children: ReactNode }) {
  return (
    <div role={alert ? "alert" : "status"} className="flex flex-col items-center rounded-card border border-border bg-panel px-6 py-10 text-center">
      <span className="grid size-10 place-items-center rounded-control bg-brand-tint text-brand">
        <Icon aria-hidden className="size-5" />
      </span>
      <p className="mt-3 text-subtitle">{title}</p>
      <p className="mt-1 max-w-md text-ink-meta">{children}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

// One card, grey headings, a rule between the rows. `bars`: rows of grey bars in the rows' shape while WorkIt's list is
// still coming (three with nothing to show yet, one under this run's jobs), so nothing moves when it lands.
function Table({ rows, app, tracker, bars = 0 }: { rows: Job[]; app: AppMethods; tracker: string; bars?: number }) {
  const now = Date.now();
  return (
    <div className="rounded-card border border-border bg-panel">
      <table className="w-full table-fixed border-collapse">
        <thead>
          <tr>
            <th className={TH}>Job</th>
            <th className={cx(TH, "w-36")}>Status</th>
            <th className={cx(TH, "w-36")}>Date Applied</th>
            <th className={cx(TH, "w-14")}>
              <span className="sr-only">More</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((job) => (
            <Row key={job.key} job={job} app={app} tracker={tracker} now={now} />
          ))}
          {Array.from({ length: bars }, (_, i) => (
            <tr key={`bar-${i}`} className="border-t border-border">
              <td className={TD}>
                {i === 0 && (
                  <span role="status" className="sr-only">
                    Finding what you applied to
                  </span>
                )}
                <span className="flex items-center gap-3">
                  <Bar className="size-8" />
                  <span className="flex flex-1 flex-col gap-1.5">
                    <Bar className="h-4 w-1/2" />
                    <Bar className="h-3.5 w-1/4" />
                  </span>
                </span>
              </td>
              <td className={TD}>
                <Bar className="h-6 w-20 rounded-full" />
              </td>
              <td className={TD}>
                <Bar className="h-3.5 w-14" />
              </td>
              <td className={TD} />
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const Bar = ({ className }: { className: string }) => <span aria-hidden className={cx("block animate-pulse rounded-control bg-hover", className)} />;

// One application. It greys under the pointer and while its menu is open, so the eye keeps its place. Report a problem opens its form in a
// row of its own under it, across the table.
function Row({ job, app, tracker, now }: { job: Job; app: AppMethods; tracker: string; now: number }) {
  const [reporting, setReporting] = useState(false);
  const [sent, setSent] = useState("");
  const [open, setOpen] = useState(false);
  const id = job.source.application_id;
  const reportable = !!id && canReport(app);
  const day = appliedDay(job.since, now);
  const actions = !!tracker || reportable;
  return (
    <>
      <tr className={cx("border-t border-border transition-colors hover:bg-hover", open && "bg-hover")}>
        <td className={TD}>
          <div className="flex min-w-0 items-center gap-3">
            <Logo company={job.company} src={job.source} size="md" />
            <div className="min-w-0">
              <p title={job.role || undefined} className="truncate font-semibold">
                {job.role || "A job"}
              </p>
              <p title={job.company} className="truncate text-detail text-ink-meta">
                {job.company}
              </p>
            </div>
          </div>
        </td>
        <td className={TD}>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-tint px-2.5 py-1 text-note font-medium text-brand-ink">
            <PaperPlaneTiltIcon aria-hidden className="size-3.5" /> Applied
          </span>
        </td>
        <td className={TD}>
          {day ? (
            <time dateTime={new Date(job.since!).toISOString()}>{day}</time>
          ) : (
            <span className="text-ink-faint">
              <span aria-hidden>—</span>
              <span className="sr-only">Not known</span>
            </span>
          )}
        </td>
        <td className={cx(TD, "py-0 text-center")}>
          {actions && (
            <Menu label={`More actions for ${job.role || job.company}`} open={open} setOpen={setOpen}>
              {tracker && (
                <a role="menuitem" href={`${tracker}?q=${encodeURIComponent(job.company)}`} target="_blank" rel="noreferrer noopener" className={ITEM} onClick={() => setOpen(false)}>
                  <ArrowSquareOutIcon className="size-4" /> Open on WorkIt
                </a>
              )}
              {reportable && (
                <button role="menuitem" className={ITEM} onClick={() => (setOpen(false), setSent(""), setReporting(true))}>
                  <FlagIcon className="size-4" /> Report a problem
                </button>
              )}
            </Menu>
          )}
        </td>
      </tr>
      {reportable && (reporting || sent) && (
        <tr>
          <td colSpan={4} className="px-4 pb-4">
            {sent && (
              <p role="status" className="text-ink-meta">
                {sent}
              </p>
            )}
            <ReportForm id={id} label={`Report a problem with ${job.company}`} app={app} open={reporting} at="" close={(said = "") => (setReporting(false), setSent(said))} />
          </td>
        </tr>
      )}
    </>
  );
}

const ITEM = "flex w-full cursor-pointer items-center gap-2.5 rounded-control px-2 py-2 text-left hover:bg-hover focus-visible:bg-hover focus-visible:outline-none";

// A row's ⋯ and its menu, as the profile menu works (account.tsx): a press outside or Escape closes it, the arrows move
// through its items, and Tab leaves it.
function Menu({ label, open, setOpen, children }: { label: string; open: boolean; setOpen: (open: boolean) => void; children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [root], button);
  const items = () => [...root.current!.querySelectorAll<HTMLElement>("[role=menuitem]")];
  useEffect(() => void (open && items()[0]?.focus()), [open]);
  const keys = (e: KeyboardEvent) => {
    if (e.key === "Tab") setOpen(false);
    const step = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
    if (!open || !step) return;
    e.preventDefault();
    const all = items();
    const at = all.indexOf(document.activeElement as HTMLElement);
    all[at < 0 ? (step > 0 ? 0 : all.length - 1) : (at + step + all.length) % all.length]?.focus();
  };
  return (
    <div ref={root} className="relative inline-block" onKeyDown={keys}>
      {/* Two steps darker than the row's hover grey (KAN-1174): in GLYPH's own, the ⋯ had no fill a hovered row could show, and one step (--color-selected) was too faint. The card edge's grey is the next neutral the tokens have. */}
      <button ref={button} aria-label={label} aria-haspopup="menu" aria-expanded={open} className={cx(GLYPH, "hover:bg-border-surface aria-expanded:bg-border-surface aria-expanded:text-ink")} onClick={() => setOpen(!open)}>
        <DotsThreeIcon weight="bold" className="size-5" />
      </button>
      {open && (
        <div role="menu" aria-label={label} className="absolute top-full right-0 z-30 mt-1 w-52 rounded-card border border-border bg-panel p-1 text-left shadow-lift">
          {children}
        </div>
      )}
    </div>
  );
}
