// Up Next's table, its filter row and its rows, for the window's Queue tab (progress.tsx), as the website draws them
// (frontend/src/app/(seeker)/auto-apply: queue-table.tsx, queue-filters.tsx, queue-layout.ts; components/table-group.tsx,
// selection-bar.tsx, match-badge.tsx). Copied: change them with the website's.
//
// One list of rows (`rowsOf`) feeds both views: the run's forms (Needs You, Ready to Submit, Filling, from the run's
// board) and the student's queue on WorkIt (Queued, and Posting Closed for a posting that closed, from
// Bridge.up_next), each job once. A queued job's WorkIt facts (its id, match, date added and picked resume) follow it
// as it starts, found by its link.
//
// What differs from the website, and why:
// - Its statuses are the run's, finer than the website's two (In Progress, Queued): the window holds each form, so it
//   knows which wait on the student and which are only being filled.
// - The Resume cell names the resume the student picked for the job on WorkIt, or says the run picks one at Start: the
//   window has no resume preview, so it has no View, and no Change Resume or I Already Applied in the ⋯ menu.
// - All Filters opens a panel under its button, not a dialog: the window has no dialog of its own for filters.
import { ArrowSquareOutIcon, ArrowsDownUpIcon, BuildingsIcon, CaretDownIcon, CheckIcon, ClockIcon, CursorClickIcon, EyeIcon, FunnelSimpleIcon, MagnifyingGlassIcon, PencilLineIcon, ProhibitIcon, RadioButtonIcon, SlidersHorizontalIcon, StopCircleIcon, TargetIcon, TrashIcon, WarningIcon, XIcon, type Icon } from "@phosphor-icons/react";
import { type ReactNode, useEffect, useRef, useState } from "react";

import type { Bridge, UpNext } from "./bridge.ts";
import { Facet, ROW } from "./find-filters.tsx";
import { Button, cx, Logo, MENU_ITEM, RowMenu, useDismiss } from "./ui.tsx";
import { fixes, inProgress, type Job, jobKey, type Listed, MAYBE_SENT, type View } from "./view.ts";

export type Kind = "needs" | "ready" | "filling" | "queued" | "closed";

// Each group, in the order a student acts on them, with its glyph and colour (the website's TAB_STATUS and
// STATUS_OPTIONS). `word` is a started form's status in its row.
export const KINDS: { kind: Kind; label: string; Icon: Icon; ink: string; word?: string }[] = [
  { kind: "needs", label: "Needs You", Icon: WarningIcon, ink: "text-warning", word: "Needs Your Input" },
  { kind: "ready", label: "Ready to Submit", Icon: CheckIcon, ink: "text-positive-ink", word: "Ready to Submit" },
  { kind: "filling", label: "Filling", Icon: PencilLineIcon, ink: "text-advanced", word: "Filling" },
  { kind: "queued", label: "Queued", Icon: ClockIcon, ink: "text-ink-meta" },
  { kind: "closed", label: "Posting Closed", Icon: ProhibitIcon, ink: "text-ink" },
];
const KIND = Object.fromEntries(KINDS.map((k) => [k.kind, k])) as Record<Kind, (typeof KINDS)[number]>;

// One job: what the board lists, and its WorkIt facts. `id` is its WorkIt job, for Remove From Queue; `fromQueue` a job
// of the student's WorkIt queue not started yet, the one kind Auto Apply starts.
export type Row = Listed & { kind: Kind; id?: string; match: number | null; added: string | null; resume: string | null; fromQueue: boolean };

export function rowsOf(v: View, up: UpNext[], now: number): Row[] {
  const byKey = new Map(up.map((u) => [jobKey(u.url), u]));
  const { needs, ready, filling, queued } = inProgress(v, up.filter((u) => u.open), now);
  const of = (kind: Kind) => (r: Listed): Row => {
    const fromQueue = r.key.startsWith("queue ");
    const links = fromQueue ? [r.key.slice(6)] : [r.link, r.job?.source.link, r.job?.source.posting_url, r.remove];
    const u = links.map((l) => (l ? byKey.get(jobKey(l)) : undefined)).find((found): found is UpNext => !!found);
    return { ...r, kind, id: u?.id, match: u?.match ?? null, added: u?.added_at ?? null, resume: u?.resume ?? null, fromQueue };
  };
  const closed = up
    .filter((u) => !u.open)
    .map((u): Row => ({ key: `closed ${u.url}`, company: u.company || "", role: u.title ?? "", words: "", source: u, kind: "closed", id: u.id, match: u.match, added: u.added_at, resume: u.resume, fromQueue: true }));
  return [...needs.map(of("needs")), ...ready.map(of("ready")), ...filling.map(of("filling")), ...queued.map(of("queued")), ...closed];
}

export const nameOf = (job: Listed) => [job.company, job.role].filter(Boolean).join(", ");
export const startable = (row: Row) => row.fromQueue && row.kind === "queued";
export const linkOf = (row: Row) => row.link ?? row.key.replace(/^(queue|closed) /, "");

// The match bands, as the website's (lib/match.ts's TIERS): its Match filter and Group By Match read them.
const BANDS = [
  { min: 80, label: "Excellent Match", ink: "text-match-excellent", color: "var(--color-match-excellent)" },
  { min: 65, label: "Good Match", ink: "text-match-good", color: "var(--color-match-good)" },
  { min: 40, label: "Fair Match", ink: "text-match-fair", color: "var(--color-match-fair)" },
  { min: 0, label: "Weak Match", ink: "text-match-weak", color: "var(--color-match-weak)" },
];
const NOT_SCORED = "Not Scored";
const bandFor = (score: number) => BANDS.find((b) => score >= b.min) ?? BANDS[BANDS.length - 1];
const bandOf = (score: number | null) => (score == null ? NOT_SCORED : bandFor(score).label);
const MATCH_KEYS = [...BANDS.map((b) => b.label), NOT_SCORED];

export type Filters = { q: string; kinds: Kind[]; companies: string[]; match: string[] };
export const NO_FILTERS: Filters = { q: "", kinds: [], companies: [], match: [] };
const picks = (f: Filters) => f.kinds.length + f.companies.length + f.match.length;
export const isFiltered = (f: Filters) => f.q.trim() !== "" || picks(f) > 0;

export function filterRows(rows: Row[], f: Filters): Row[] {
  const q = f.q.trim().toLowerCase();
  return rows.filter(
    (r) =>
      (!q || `${r.role} ${r.company}`.toLowerCase().includes(q)) &&
      (!f.kinds.length || f.kinds.includes(r.kind)) &&
      (!f.companies.length || f.companies.includes(r.company)) &&
      (!f.match.length || f.match.includes(bandOf(r.match))),
  );
}

export type Sort = "queue" | "match" | "company";
const SORTS: { value: Sort; label: string }[] = [
  { value: "queue", label: "Queue Order" },
  { value: "match", label: "Best Match" },
  { value: "company", label: "Company (A to Z)" },
];
export function sortRows(rows: Row[], sort: Sort): Row[] {
  if (sort === "queue") return rows;
  const by = sort === "match" ? (a: Row, b: Row) => (b.match ?? -1) - (a.match ?? -1) : (a: Row, b: Row) => a.company.localeCompare(b.company);
  return [...rows].sort(by);
}

// Table Settings' Group By (the website's queue-layout.ts): kept in this browser, as a convenience.
export type GroupBy = "status" | "match" | "none";
const GROUP_BY: { value: GroupBy; label: string }[] = [
  { value: "status", label: "Status" },
  { value: "match", label: "Match" },
  { value: "none", label: "None" },
];
const GROUPED = "apply.queue-group-by";
export function useGroupBy(): [GroupBy, (by: GroupBy) => void] {
  const [by, setBy] = useState<GroupBy>(() => {
    try {
      const kept = localStorage.getItem(GROUPED);
      return kept === "match" || kept === "none" ? kept : "status";
    } catch {
      return "status";
    }
  });
  return [
    by,
    (next) => {
      setBy(next);
      try {
        localStorage.setItem(GROUPED, next);
      } catch {}
    },
  ];
}

type Section = { key: string; label: string | null; Icon?: Icon; ink?: string; rows: Row[] };
function sectionsOf(rows: Row[], by: GroupBy): Section[] {
  if (by === "none") return [{ key: "all", label: null, rows }];
  const all =
    by === "status"
      ? KINDS.map((k) => ({ key: k.kind, label: k.label, Icon: k.Icon, ink: k.ink, rows: rows.filter((r) => r.kind === k.kind) }))
      : MATCH_KEYS.map((key) => ({ key, label: key, rows: rows.filter((r) => bandOf(r.match) === key) }));
  return all.filter((s) => s.rows.length);
}

// The website's three field filters are 144px at least (queue-filters.tsx's `min-w-36`), on the button itself.
const FIELD = "min-w-36 [&>button]:w-full";

// The filter row (queue-filters.tsx's second row): Sort, Status, Company and Match, Clear Filters, then All Filters
// and, in List View, Table Settings. While rows are picked, their bar takes its place (`selection`).
export function FilterRow({ rows, filters, set, sort, setSort, groupBy, setGroupBy, selection }: {
  rows: Row[];
  filters: Filters;
  set: (f: Filters) => void;
  sort: Sort;
  setSort: (s: Sort) => void;
  groupBy?: GroupBy;
  setGroupBy?: (by: GroupBy) => void;
  selection?: ReactNode;
}) {
  const companies = [...new Set(rows.map((r) => r.company).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  if (selection) return <div className="mt-3 flex h-10 items-center">{selection}</div>;
  return (
    <div className="mt-3 flex h-10 items-center gap-2">
      <Facet label={SORTS.find((s) => s.value === sort)!.label} name="Sort" Icon={ArrowsDownUpIcon}>
        {(close) =>
          SORTS.map((s) => (
            <button key={s.value} role="menuitemradio" aria-checked={s.value === sort} className={ROW} onClick={() => (setSort(s.value), close())}>
              {s.label}
              {s.value === sort && <CheckIcon className="size-4 text-brand" />}
            </button>
          ))
        }
      </Facet>
      <Facet label="Status" Icon={RadioButtonIcon} count={filters.kinds.length} className={FIELD}>
        {() => <Ticks options={KINDS.map((k) => ({ value: k.kind, label: k.label, Icon: k.Icon, ink: k.ink }))} values={filters.kinds} set={(kinds) => set({ ...filters, kinds: kinds as Kind[] })} />}
      </Facet>
      <Facet label="Company" Icon={BuildingsIcon} count={filters.companies.length} className={FIELD}>
        {() => <Companies companies={companies} values={filters.companies} set={(companies) => set({ ...filters, companies })} />}
      </Facet>
      <Facet label="Match" Icon={TargetIcon} count={filters.match.length} className={FIELD}>
        {() => <Ticks options={MATCH_KEYS.map((key) => ({ value: key, label: key, ink: BANDS.find((b) => b.label === key)?.ink ?? "text-ink-faint", dot: true }))} values={filters.match} set={(match) => set({ ...filters, match })} />}
      </Facet>
      {isFiltered(filters) && (
        <Button tone="quiet" size="sm" className="ml-auto" onClick={() => set(NO_FILTERS)}>
          Clear Filters
        </Button>
      )}
      <Pop label="All Filters" Icon={FunnelSimpleIcon} count={picks(filters)} className={isFiltered(filters) ? "" : "ml-auto"}>
        <div className="w-80 p-2">
          <PanelPart title="Status">
            {KINDS.map((k) => (
              <Chip key={k.kind} on={filters.kinds.includes(k.kind)} press={() => set({ ...filters, kinds: toggled(filters.kinds, k.kind) })}>
                <k.Icon className={cx("size-4", k.ink)} /> {k.label}
              </Chip>
            ))}
          </PanelPart>
          <PanelPart title="Company">
            {companies.length ? (
              companies.map((c) => (
                <Chip key={c} on={filters.companies.includes(c)} press={() => set({ ...filters, companies: toggled(filters.companies, c) })}>
                  {c}
                </Chip>
              ))
            ) : (
              <p className="text-label text-ink-meta">No companies yet.</p>
            )}
          </PanelPart>
          <PanelPart title="Match">
            {MATCH_KEYS.map((key) => (
              <Chip key={key} on={filters.match.includes(key)} press={() => set({ ...filters, match: toggled(filters.match, key) })}>
                <Dot className={BANDS.find((b) => b.label === key)?.ink ?? "text-ink-faint"} /> {key}
              </Chip>
            ))}
          </PanelPart>
        </div>
      </Pop>
      {groupBy && setGroupBy && (
        <Pop label="Table Settings" Icon={SlidersHorizontalIcon}>
          <div className="w-52 p-1.5">
            <p className="px-2 pt-1 pb-1.5 text-note font-medium text-ink-meta">Group By</p>
            {GROUP_BY.map((g) => (
              <button key={g.value} role="menuitemradio" aria-checked={g.value === groupBy} className={ROW} onClick={() => setGroupBy(g.value)}>
                {g.label}
                {g.value === groupBy && <CheckIcon className="size-4 text-brand" />}
              </button>
            ))}
          </div>
        </Pop>
      )}
    </div>
  );
}

const toggled = <T,>(values: T[], value: T) => (values.includes(value) ? values.filter((v) => v !== value) : [...values, value]);
const Dot = ({ className }: { className?: string }) => (
  <svg viewBox="0 0 16 16" aria-hidden className={cx("size-4 shrink-0", className)}>
    <circle cx="8" cy="8" r="4" fill="currentColor" />
  </svg>
);

// A filter's options as rows with their boxes (find-filters.tsx's Tick).
function Ticks({ options, values, set }: { options: { value: string; label: string; Icon?: Icon; ink: string; dot?: boolean }[]; values: string[]; set: (values: string[]) => void }) {
  return (
    <>
      {options.map((o) => (
        <label key={o.value} className={ROW}>
          <span className="flex min-w-0 items-center gap-2">
            {o.dot ? <Dot className={o.ink} /> : o.Icon && <o.Icon className={cx("size-4 shrink-0", o.ink)} />}
            <span className="truncate">{o.label}</span>
          </span>
          <input type="checkbox" checked={values.includes(o.value)} onChange={() => set(toggled(values, o.value))} className="size-4 shrink-0 accent-brand" />
        </label>
      ))}
    </>
  );
}

// Company: a search over the companies in the queue, then their boxes (the website's SearchFacet).
function Companies({ companies, values, set }: { companies: string[]; values: string[]; set: (values: string[]) => void }) {
  const [search, setSearch] = useState("");
  const shown = companies.filter((c) => c.toLowerCase().includes(search.trim().toLowerCase()));
  return (
    <div className="w-64">
      <label className="mb-1 flex h-9 items-center gap-2 rounded-control border border-border-control px-2.5 text-ink-meta focus-within:border-brand">
        <MagnifyingGlassIcon className="size-4" />
        <input autoFocus value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search companies" aria-label="Search companies" className="min-w-0 flex-1 bg-transparent text-ink outline-none!" />
      </label>
      {shown.length ? <Ticks options={shown.map((c) => ({ value: c, label: c, ink: "" }))} values={values} set={set} /> : <p className="px-2 py-2 text-label text-ink-meta">No company by that name.</p>}
    </div>
  );
}

// A round glyph button on the filter row's right end and the panel it opens (All Filters, Table Settings). A picked
// count sits on its corner, as the website's All Filters shows it.
function Pop({ label, Icon: Glyph, count = 0, className, children }: { label: string; Icon: Icon; count?: number; className?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [root], button);
  return (
    <div ref={root} className={cx("relative shrink-0", className)}>
      <button
        ref={button}
        type="button"
        title={label}
        aria-label={count ? `${label}, ${count} selected` : label}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={cx("relative grid size-10 cursor-pointer place-items-center rounded-full border bg-panel transition hover:bg-hover active:scale-95", count ? "border-brand text-brand" : "border-border-surface text-ink")}
      >
        <Glyph className="size-4.5" />
        {count > 0 && <span className="absolute -top-1 -right-1 grid h-4.5 min-w-4.5 place-items-center rounded-full bg-brand px-1 text-[11px] leading-none font-semibold text-on-brand tabular-nums">{count}</span>}
      </button>
      {open && (
        <div role="group" aria-label={label} className="absolute top-12 right-0 z-30 rounded-card border border-border bg-panel shadow-lift">
          {children}
        </div>
      )}
    </div>
  );
}

const PanelPart = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="border-b border-border px-2 py-3 last:border-0">
    <h3 className="mb-2 text-label font-semibold">{title}</h3>
    <div className="flex flex-wrap gap-2">{children}</div>
  </section>
);

const Chip = ({ on, press, children }: { on: boolean; press: () => void; children: ReactNode }) => (
  <button type="button" aria-pressed={on} onClick={press} className={cx("inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-full border px-3 text-label", on ? "border-brand bg-brand-tint text-brand" : "border-border-surface bg-panel hover:bg-hover")}>
    {children}
  </button>
);

// The picked rows' bar (components/selection-bar.tsx), over the filter row: the count, then what to do to them. Escape
// unpicks them.
export function SelectionBar({ count, clear, children }: { count: number; clear: () => void; children: ReactNode }) {
  useEffect(() => {
    const key = (e: KeyboardEvent) => e.key === "Escape" && !e.defaultPrevented && !document.querySelector("[aria-modal]") && clear();
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [clear]);
  return (
    <div role="toolbar" aria-label={`${count} selected`} className="z-20 flex h-10 items-stretch divide-x divide-border-subtle overflow-hidden rounded-control border border-border-surface bg-panel shadow-lift">
      <span className="flex items-center px-4 whitespace-nowrap text-brand tabular-nums">{count} selected</span>
      {children}
    </div>
  );
}

export function SelectionAction({ label, icon, iconOnly, danger, ...button }: { label: string; icon: ReactNode; iconOnly?: boolean; danger?: boolean; disabled?: boolean; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} title={label} className={cx("flex cursor-pointer items-center justify-center gap-2 whitespace-nowrap transition-colors hover:bg-hover disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4", iconOnly ? "w-10" : "px-4", danger && "hover:text-danger")} {...button}>
      {icon}
      {!iconOnly && label}
    </button>
  );
}

export type Acts = { bridge: Bridge; look?: (job: Job) => void; open: (key: string) => void; fail: (message: string) => void; remove: (rows: Row[]) => void };

// Ending one job: asked, then under way. The row leaves by itself once Apply drops the job; a refusal (it was just
// submitted, say) brings its button back.
export function useEnding(fail: Acts["fail"]) {
  const [step, setStep] = useState<"idle" | "asking" | "ending">("idle");
  const end = (act: Promise<unknown>) => (setStep("ending"), act.catch((e: Error) => (setStep("idle"), fail(e.message))));
  return { step, setStep, end };
}
export type Ending = ReturnType<typeof useEnding>;

// The website's table, class for class (shadcn/table.tsx's TableHead and TableCell, activity-list.tsx's TH and TD,
// text-roles.ts's columnHeader and tableCell, fill-page.ts's STICKY_TH, queue-table.tsx's COLUMNS and ROLE_FROZEN):
// copied, never redrawn by eye. The first cut was redrawn: a select box in a 56px column of its own, 14px text and an
// 8px-round logo, where the website has the box in the Job cell 12px from a 4px-round logo, and 12px and 13px text.
const TH = "h-10 px-4 text-left align-middle whitespace-nowrap text-note font-medium text-ink-meta shadow-[inset_0_-1px_0_var(--color-border-subtle)]";
const TD = "px-4 py-3 align-middle whitespace-nowrap text-note text-ink";
// The Job column's edge, as the website's frozen column draws it.
const EDGE = "relative after:pointer-events-none after:absolute after:inset-y-0 after:right-0 after:w-px after:bg-border-surface";
const COLS = 6;

// The website's select box (shadcn/checkbox.tsx): 16px, 4px corners, an ink-meta edge, the brand's fill with a white
// check when on. A real checkbox under it, so it is one to the keyboard and to a screen reader.
export function PickBox({ label, checked, mixed, onChange }: { label: string; checked: boolean; mixed?: boolean; onChange: () => void }) {
  return (
    <span className="relative grid size-4 shrink-0 place-items-center">
      <input
        type="checkbox"
        aria-label={label}
        checked={checked}
        ref={(box) => void (box && (box.indeterminate = !!mixed && !checked))}
        onChange={onChange}
        className="peer size-4 cursor-pointer appearance-none rounded-[4px] border border-ink-meta bg-panel transition-colors outline-none checked:border-brand checked:bg-brand indeterminate:border-brand indeterminate:bg-brand focus-visible:ring-3 focus-visible:ring-brand/50"
      />
      <CheckIcon aria-hidden weight="bold" className="pointer-events-none absolute size-3 text-on-brand opacity-0 peer-checked:opacity-100" />
      <span aria-hidden className="pointer-events-none absolute h-0.5 w-2 rounded-full bg-on-brand opacity-0 peer-indeterminate:opacity-100" />
    </span>
  );
}

// Up Next's table: Job (its select box, logo, title and company, ruled off from the rest), Status, Resume, Match, Date
// Added and ⋯; a group head over each group, whose caret folds it, with Remove All on Posting Closed's.
export function Table({ rows, groupBy, picked, setPicked, acts, loading }: { rows: Row[]; groupBy: GroupBy; picked: Set<string>; setPicked: (picked: Set<string>) => void; acts: Acts; loading?: boolean }) {
  const [folded, setFolded] = useState<Set<string>>(new Set());
  const all = rows.length > 0 && rows.every((r) => picked.has(r.key));
  const some = rows.some((r) => picked.has(r.key));
  const pick = (keys: string[], on: boolean) => {
    const next = new Set(picked);
    keys.forEach((k) => (on ? next.add(k) : next.delete(k)));
    setPicked(next);
  };
  return (
    <div className="overflow-hidden rounded-card border border-border-surface bg-panel shadow-panel">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[60rem] table-fixed caption-bottom">
          <thead>
            <tr>
              <th className={cx(TH, EDGE)}>
                <span className="flex items-center gap-3">
                  {/* As the website's: a press picks every row, or unpicks while any is picked. */}
                  <PickBox label={some ? "Unselect All" : "Select All"} checked={all} mixed={some} onChange={() => (some ? setPicked(new Set()) : pick(rows.map((r) => r.key), true))} />
                  Job
                </span>
              </th>
              <th className={cx(TH, "w-60")}>Status</th>
              <th className={cx(TH, "w-52 text-center")}>Resume</th>
              <th className={cx(TH, "w-24 text-center")}>Match</th>
              <th className={cx(TH, "w-28")}>Date Added</th>
              <th className={cx(TH, "w-14 text-center")}>
                <span className="sr-only">More</span>
              </th>
            </tr>
          </thead>
          {sectionsOf(rows, groupBy).map((s) => {
            const open = !folded.has(s.key);
            return (
              <tbody key={s.key} aria-label={s.label ?? undefined}>
                {s.label && (
                  // components/table-group.tsx's GroupHeadingRow.
                  <tr className="border-b border-border-subtle bg-well/50">
                    <td colSpan={COLS} className="px-4 py-2 align-middle">
                      <div className="flex items-center justify-between gap-3">
                        <button
                          type="button"
                          aria-expanded={open}
                          onClick={() => setFolded((f) => (f.has(s.key) ? new Set([...f].filter((k) => k !== s.key)) : new Set([...f, s.key])))}
                          className="group/fold flex cursor-pointer items-center gap-2 rounded-xs focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none"
                        >
                          <CaretDownIcon className={cx("size-3.5 text-ink-meta transition-[transform,color] duration-150 group-hover/fold:text-ink", !open && "-rotate-90")} />
                          <span className="text-label font-semibold text-ink">{s.label}</span>
                          <span className="text-note text-ink-meta tabular-nums">{s.rows.length}</span>
                        </button>
                        {s.key === "closed" && (
                          // The website's `section` button: text only.
                          <button type="button" className="cursor-pointer rounded-xs text-label text-ink-muted hover:text-danger" onClick={() => acts.remove(s.rows)}>
                            Remove All
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
                {open && s.rows.map((row) => <TableRow key={row.key} row={row} on={picked.has(row.key)} pick={(on) => pick([row.key], on)} acts={acts} />)}
              </tbody>
            );
          })}
          {loading && (
            <tbody>
              <tr>
                <td colSpan={COLS} role="status" className={cx(TD, "animate-pulse text-ink-meta")}>
                  Reading your Auto Apply queue…
                </td>
              </tr>
            </tbody>
          )}
        </table>
      </div>
    </div>
  );
}

function TableRow({ row, on, pick, acts }: { row: Row; on: boolean; pick: (on: boolean) => void; acts: Acts }) {
  const ending = useEnding(acts.fail);
  const title = row.role || row.company;
  return (
    <>
      {/* A row opens nothing, so it takes no hover tint (the website's rows that open nothing); a picked one the
          brand's tint (fill-page.ts's rowFill). */}
      <tr className={cx("border-b border-border-subtle transition-colors last:border-0", on && "bg-brand-tint")}>
        <td className={cx(TD, EDGE)}>
          <div className="flex min-w-0 items-center gap-3">
            <PickBox label={`Select ${nameOf(row)}`} checked={on} onChange={() => pick(!on)} />
            <Logo company={row.company} src={row.source} size="md" square />
            <div className="min-w-0">
              {row.link ? (
                <a href={row.link} target="_blank" rel="noreferrer noopener" className="block rounded-xs text-label font-semibold wrap-break-word whitespace-normal text-ink transition-colors duration-150 hover:text-brand">
                  {title}
                </a>
              ) : (
                <p className="text-label font-semibold wrap-break-word whitespace-normal text-ink">{title}</p>
              )}
              {row.role && <p className="truncate text-note text-ink-meta">{row.company}</p>}
            </div>
          </div>
        </td>
        <td className={cx(TD, "overflow-hidden")}>
          <Status row={row} acts={acts} step={ending.step} />
        </td>
        <td className={cx(TD, "overflow-hidden text-center")}>
          <Resume row={row} />
        </td>
        <td className={cx(TD, "text-center")}>{row.match == null ? <None /> : <MatchBadge score={row.match} />}</td>
        <td className={TD}>{row.added ? <time dateTime={row.added}>{day(row.added)}</time> : <None />}</td>
        <td className={cx(TD, "py-0 text-center")}>
          <More row={row} acts={acts} ending={ending} />
        </td>
      </tr>
      {ending.step === "asking" && (
        <tr className="border-b border-border-subtle">
          <td colSpan={COLS} className="px-4 pt-1 pb-3 text-body whitespace-normal">
            <StopAsk row={row} acts={acts} ending={ending} />
          </td>
        </tr>
      )}
    </>
  );
}

const day = (at: string) => new Date(at).toLocaleDateString("en-US", { month: "short", day: "numeric" });
const None = () => (
  <span className="text-ink-faint">
    <span aria-hidden>–</span>
    <span className="sr-only">None</span>
  </span>
);

// The resume a queued job goes out with: the one the student picked for it on WorkIt, else the run picks one at Start.
function Resume({ row }: { row: Row }) {
  if (row.resume) return <span className="block truncate" title={row.resume}>{row.resume}</span>;
  return row.id ? <span className="text-ink-meta">Picked at Start</span> : <None />;
}

// The website's match badge: its ring in the band's colour, then the score.
const RADIUS = 5.4;
const ROUND = 2 * Math.PI * RADIUS;
export function MatchBadge({ score }: { score: number }) {
  return (
    <span className="inline-flex shrink-0 items-center gap-1 rounded-full border border-border-surface px-2 py-0.5 text-note font-medium text-ink tabular-nums">
      <svg viewBox="0 0 14 14" aria-hidden className="size-3.5 shrink-0">
        <circle cx="7" cy="7" r={RADIUS} fill="none" strokeWidth="1.7" className="stroke-border-strong" />
        <circle cx="7" cy="7" r={RADIUS} fill="none" strokeWidth="1.7" strokeLinecap="round" strokeDasharray={ROUND} strokeDashoffset={ROUND * (1 - score / 100)} transform="rotate(-90 7 7)" style={{ stroke: bandFor(score).color }} />
      </svg>
      {score}%<span className="sr-only">, {bandFor(score).label}</span>
    </span>
  );
}

// The job, as the website's Job cell: its logo, its title over its company. The title is the posting's link, opened
// in the student's own browser (pywebview opens a target=_blank there). A job with no title yet has its company for one.
export function JobName({ row }: { row: Listed }) {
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

// A row's status: a started form's in its colour with its glyph, then what it asks or how long after a dot; a job of
// the run not started yet, its words in grey. A job of the WorkIt queue has none, as on the website: its group says it.
// It is the row's one action: a to-do's opens its card, a form being filled its live view. `plain` on a card, whose
// picture and button already do both.
export function Status({ row, acts, step, plain }: { row: Row; acts: Acts; step: string; plain?: boolean }) {
  if (step === "ending") return <span className="text-ink-meta">{row.kind === "queued" || row.kind === "closed" ? "Removing…" : "Stopping…"}</span>;
  const k = KIND[row.kind];
  if (!k.word)
    return row.fromQueue ? null : (
      <span className="inline-flex max-w-full items-center gap-1.5 font-medium text-ink-meta">
        <ClockIcon aria-hidden className="size-3.5 shrink-0" />
        <span className="truncate">{row.words}</span>
      </span>
    );
  const detail = row.words.replace(/^(Filling|Checking|Ready to submit)( · )?/, "");
  const act = plain ? undefined : row.opens ? () => acts.open(row.key) : row.job && acts.look ? () => acts.look!(row.job!) : undefined;
  const words = (
    <>
      <k.Icon aria-hidden className="size-3.5 shrink-0" />
      <span className="shrink-0">{row.job?.status === "checking" ? "Checking" : k.word}</span>
      {detail && <span className="truncate font-normal text-ink-meta">· {detail}</span>}
    </>
  );
  // The website's status (queue-table.tsx's Status): a 12px word in its colour with its glyph; one that acts
  // underlines under the pointer.
  return act ? (
    <button type="button" onClick={act} aria-label={`${row.opens ?? "Watch"}: ${nameOf(row)}`} className={cx("inline-flex max-w-full cursor-pointer items-center gap-1.5 rounded-sm text-note font-medium underline-offset-2 hover:underline", k.ink)}>
      {words}
    </button>
  ) : (
    <span className={cx("inline-flex max-w-full items-center gap-1.5 text-note font-medium", k.ink)}>{words}</span>
  );
}

// A row's ⋯: the live view of a to-do's form, the posting, Stop, and Remove (from this run, or from the queue).
export function More({ row, acts, ending }: { row: Row; acts: Acts; ending: Ending }) {
  const form = row.job;
  const live = !!form && !!acts.look && !!row.opens; // a to-do's status opens its card, so its form's view is here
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
          {row.fromQueue && row.id && (
            <button role="menuitem" className={cx(MENU_ITEM, "hover:text-danger")} onClick={() => (close(), acts.remove([row]))}>
              <TrashIcon className="size-4" /> Remove From Queue
            </button>
          )}
        </>
      )}
    </RowMenu>
  );
}

// Stop asks first: its form closes and nothing gets submitted.
export function StopAsk({ row, acts, ending }: { row: Row; acts: Acts; ending: Ending }) {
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
