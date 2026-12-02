// Up Next's toolbar, table and rows for the window's Queue tab (progress.tsx), built from the website's own parts
// (frontend/src/shared-ui, KAN-944), never copies of them: the filters, All Filters, Table Settings, the select boxes,
// the table's cells, its group heads, the match badge and the ⋯ menu are the website's. What is ported is the
// composite's layout, from frontend/src/app/(seeker)/auto-apply: queue-filters.tsx's QueueToolbar and
// QueueAllFilters, queue-table.tsx's QueueTable, Row and Status, row-menu.tsx's RowMenu. Change them with the
// website's, or move them into shared-ui once they take their data as props.
//
// One list of rows (`rowsOf`) feeds both views: the run's forms (Needs You, Ready to Submit, Filling, from the run's
// board) and the student's queue on WorkIt (Queued, and Posting Closed for a posting that closed, from
// Bridge.up_next), each job once. A queued job's WorkIt facts (its id, match, date added and picked resume) follow it
// as it starts, found by its link.
//
// What differs from the website, and why:
// - Its groups are the run's, finer than the website's In Progress and Queued: the window holds each form, so it
//   knows which wait on the student and which are only being filled.
// - The Resume cell names the resume the student picked for the job on WorkIt, or says the run picks one at Start:
//   the window has no resume preview, so it has no View, and no Change Resume or I Already Applied in the ⋯ menu.
// - The table grows with the page, never scrolls inside it (no TABLE_FILL): the window scrolls its page, not `main`.
import { ArrowSquareOutIcon, CheckIcon, ClockIcon, CursorClickIcon, EyeIcon, PencilLineIcon, ProhibitIcon, RadioButtonIcon, StopCircleIcon, WarningIcon, XIcon, type Icon } from "@phosphor-icons/react";
import { useCallback, useRef, useState, type ReactNode } from "react";

import { AllFiltersBody, AllFiltersDialog, FilterSection } from "../../../frontend/src/shared-ui/all-filters-dialog.tsx";
import { Button } from "../../../frontend/src/shared-ui/button.tsx";
import { Checkbox } from "../../../frontend/src/shared-ui/checkbox.tsx";
import { cn } from "../../../frontend/src/shared-ui/cn.ts";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "../../../frontend/src/shared-ui/dropdown-menu.tsx";
import { type FacetOption, FieldFacet } from "../../../frontend/src/shared-ui/field-facet.tsx";
import { STICKY_HEAD, STICKY_TH, frozenFill } from "../../../frontend/src/shared-ui/fill-page.ts";
import { AllFiltersButton, ClearFiltersButton } from "../../../frontend/src/shared-ui/filter-actions.tsx";
import { OptionChip as Chip, SearchPicker } from "../../../frontend/src/shared-ui/filter-controls.tsx";
import { IconButton } from "../../../frontend/src/shared-ui/icon-button.tsx";
import { CompanyIcon, EllipsisIcon, MatchIcon } from "../../../frontend/src/shared-ui/icons.tsx";
import { MatchBadge } from "../../../frontend/src/shared-ui/match-badge.tsx";
import { MATCH_TIERS, matchTier } from "../../../frontend/src/shared-ui/match.ts";
import { SearchFacet } from "../../../frontend/src/shared-ui/search-facet.tsx";
import { PickBox, SELECTION_ROW } from "../../../frontend/src/shared-ui/selection-bar.tsx";
import { SortMenu } from "../../../frontend/src/shared-ui/sort-menu.tsx";
import { GroupHeadingRow } from "../../../frontend/src/shared-ui/table-group.tsx";
import { GroupByOptions, TableSettingsMenu } from "../../../frontend/src/shared-ui/table-settings.tsx";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../../../frontend/src/shared-ui/table.tsx";
import { TEXT } from "../../../frontend/src/shared-ui/text-roles.ts";
import type { Bridge, UpNext } from "./bridge.ts";
import { Logo } from "./ui.tsx";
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

// The match bands, as the website's Group By Match and Match filter read them (queue-table.tsx's MATCH_KEYS).
const NOT_SCORED = "Not Scored";
const MATCH_KEYS = [...MATCH_TIERS, NOT_SCORED];
const bandOf = (score: number | null) => (score == null ? NOT_SCORED : matchTier(score));
const MATCH_INK: Record<string, string> = {
  "Excellent Match": "text-match-excellent",
  "Good Match": "text-match-good",
  "Fair Match": "text-match-fair",
  "Weak Match": "text-match-weak",
};
function BandDot({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" className={className}>
      <circle cx="8" cy="8" r="4" fill="currentColor" />
    </svg>
  );
}
const MATCH_OPTIONS: FacetOption[] = MATCH_KEYS.map((key) => ({ value: key, label: key, Icon: BandDot, iconClassName: MATCH_INK[key] ?? "text-ink-faint" }));
const STATUS_OPTIONS: FacetOption[] = KINDS.map((k) => ({ value: k.kind, label: k.label, Icon: k.Icon, iconClassName: k.ink }));

export type Filters = { q: string; kinds: Kind[]; companies: string[]; match: string[] };
export const NO_FILTERS: Filters = { q: "", kinds: [], companies: [], match: [] };
const pickCount = (f: Filters) => f.kinds.length + f.companies.length + f.match.length;
export const isFiltered = (f: Filters) => f.q !== "" || pickCount(f) > 0;

export function filterRows(rows: Row[], f: Filters): Row[] {
  const q = f.q.trim().toLowerCase();
  return rows.filter(
    (r) =>
      (q === "" || r.role.toLowerCase().includes(q) || r.company.toLowerCase().includes(q)) &&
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

type Section = { key: string; label: string | null; rows: Row[] };
export function sectionsOf(rows: Row[], by: GroupBy): Section[] {
  if (by === "none") return [{ key: "all", label: null, rows }];
  const all =
    by === "status"
      ? KINDS.map((k) => ({ key: k.kind, label: k.label, rows: rows.filter((r) => r.kind === k.kind) }))
      : MATCH_KEYS.map((key) => ({ key, label: key, rows: rows.filter((r) => bandOf(r.match) === key) }));
  return all.filter((s) => s.rows.length);
}

// Up Next's second row (queue-filters.tsx's QueueToolbar): Sort, Status, Company and Match, Clear Filters, All
// Filters, and in List View Table Settings; the picks' bar over it while any row is picked (`selection`, laid over
// by SELECTION_ROW). Company's options are the companies in the queue.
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
  const [allOpen, setAllOpen] = useState(false);
  const allButton = useRef<HTMLButtonElement>(null);
  const companies = [...new Set(rows.map((r) => r.company).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  const filtered = isFiltered(filters);
  return (
    <>
      <div className={cn("@container mt-3 flex items-center gap-2", SELECTION_ROW)}>
        {selection}
        <SortMenu value={sort} options={SORTS} onChange={setSort} />
        <FieldFacet label="Status" Icon={RadioButtonIcon} options={STATUS_OPTIONS} values={filters.kinds} onChange={(kinds) => set({ ...filters, kinds: kinds as Kind[] })} className="hidden min-w-36 @min-[30.5rem]:flex" />
        <SearchFacet label="Company" Icon={CompanyIcon} searchLabel="Search companies" empty="No company by that name." options={companies} values={filters.companies} onChange={(companies) => set({ ...filters, companies })} className="hidden min-w-36 @min-[40rem]:flex" />
        <FieldFacet label="Match" Icon={MatchIcon} options={MATCH_OPTIONS} values={filters.match} onChange={(match) => set({ ...filters, match })} className="hidden min-w-36 @min-[49.5rem]:flex" />
        {filtered && (
          <ClearFiltersButton
            className="animate-fade ml-auto shrink-0"
            onClick={() => {
              allButton.current?.focus();
              set(NO_FILTERS);
            }}
          />
        )}
        <AllFiltersButton ref={allButton} count={pickCount(filters)} onClick={() => setAllOpen(true)} className={cn("shrink-0", !filtered && "ml-auto")} />
        {groupBy && setGroupBy && (
          <TableSettingsMenu>
            <GroupByOptions options={GROUP_BY} value={groupBy} onChange={setGroupBy} />
          </TableSettingsMenu>
        )}
      </div>
      <AllFiltersDialog open={allOpen} onOpenChange={setAllOpen}>
        <PanelBody rows={rows} companies={companies} filters={filters} onApply={(next) => (set(next), setAllOpen(false))} />
      </AllFiltersDialog>
    </>
  );
}

// All Filters (queue-filters.tsx's QueueAllFilters): Status and Match as option chips, Company as a search picker, on
// a draft that "Show N Jobs" applies.
function PanelBody({ rows, companies, filters, onApply }: { rows: Row[]; companies: string[]; filters: Filters; onApply: (filters: Filters) => void }) {
  const [draft, setDraft] = useState(filters);
  const [cleared, setCleared] = useState(0);
  const count = filterRows(rows, draft).length;
  function toggle<K extends "kinds" | "match">(key: K, value: string, order: readonly string[]) {
    setDraft((d) => {
      const now = d[key] as string[];
      const next = now.includes(value) ? now.filter((v) => v !== value) : [...now, value];
      return { ...d, [key]: order.filter((v) => next.includes(v)) };
    });
  }
  return (
    <AllFiltersBody
      onClear={() => {
        setDraft({ ...NO_FILTERS, q: draft.q });
        setCleared((n) => n + 1);
      }}
      onShow={() => onApply(draft)}
      showLabel={`Show ${count} ${count === 1 ? "Job" : "Jobs"}`}
    >
      <FilterSection Icon={RadioButtonIcon} label="Status" first>
        {STATUS_OPTIONS.map((option) => (
          <Chip key={option.value} Icon={option.Icon} pressed={draft.kinds.includes(option.value as Kind)} onClick={() => toggle("kinds", option.value, STATUS_OPTIONS.map((o) => o.value))}>
            {option.label}
          </Chip>
        ))}
      </FilterSection>
      <FilterSection Icon={CompanyIcon} label="Company">
        <SearchPicker
          key={`company-${cleared}`}
          label="Companies"
          placeholder="Search a company"
          empty="No company by that name in your queue."
          options={companies.map((value) => ({ value, label: value, nested: false }))}
          values={draft.companies}
          onChange={(values) => setDraft((d) => ({ ...d, companies: values }))}
        />
      </FilterSection>
      <FilterSection Icon={MatchIcon} label="Match">
        {MATCH_KEYS.map((key) => (
          <Chip key={key} pressed={draft.match.includes(key)} onClick={() => toggle("match", key, MATCH_KEYS)}>
            {key}
          </Chip>
        ))}
      </FilterSection>
    </AllFiltersBody>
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

// queue-table.tsx's columns and their frame, class for class (activity-list.tsx's TH and TD on text-roles.ts).
const TH = `px-4 ${TEXT.columnHeader}`;
const TD = `px-4 py-3 ${TEXT.tableCell}`;
const ALIGN = "text-left";
const COLUMNS: { id: string; label: string; width?: string; folds?: boolean }[] = [
  { id: "role", label: "Job" },
  { id: "status", label: "Status", width: "w-60" },
  { id: "resume", label: "Resume", width: "w-52" },
  { id: "match", label: "Match", width: "w-0 @3xl/main:w-24", folds: true },
  { id: "added", label: "Date Added", width: "w-0 @3xl/main:w-28", folds: true },
  { id: "menu", label: "More", width: "w-14" },
];
const CENTRED = new Set(["resume", "match"]);
const ROLE_FROZEN =
  "z-1 bg-panel @3xl/main:sticky @3xl/main:left-0 @3xl/main:after:pointer-events-none @3xl/main:after:absolute @3xl/main:after:inset-y-0 @3xl/main:after:right-0 @3xl/main:after:w-px @3xl/main:after:bg-border-surface";
const ROLE_HEAD_EDGE = "@3xl/main:shadow-[inset_0_-1px_0_var(--color-border-subtle)]";
const MENU_HEAD_EDGE = "in-data-clipped:shadow-[inset_0_-1px_0_var(--color-border-subtle),-1px_0_0_var(--color-border-subtle),-8px_0_12px_-4px_rgb(18_26_40/0.2)]";
const TABLE_WIDTH = "min-w-[47rem] @xl/main:min-w-[60rem]";
const FOLDS = "px-0 @3xl/main:px-4";
const FOLDED = "hidden @3xl/main:inline";
const STICKY_END = "sticky right-0 z-1 bg-panel in-data-clipped:shadow-[-1px_0_0_var(--color-border-subtle),-8px_0_12px_-4px_rgb(18_26_40/0.2)]";

// Whether the table hides columns past its right edge (queue-table.tsx's useClipped).
function useClipped() {
  const [clipped, setClipped] = useState(false);
  const ref = useCallback((table: HTMLTableElement | null) => {
    const box = table?.parentElement;
    if (!table || !box) return;
    const measure = () => setClipped(box.scrollLeft + box.clientWidth < box.scrollWidth - 1);
    const observer = new ResizeObserver(measure);
    observer.observe(box);
    observer.observe(table);
    box.addEventListener("scroll", measure, { passive: true });
    return () => {
      observer.disconnect();
      box.removeEventListener("scroll", measure);
    };
  }, []);
  return [clipped, ref] as const;
}

// Up Next's table (queue-table.tsx's QueueTable): the select boxes, the columns, a group head over each group whose
// caret folds it, with Remove All on Posting Closed's.
export function QueueTable({ rows, groupBy, picked, setPicked, acts, loading }: { rows: Row[]; groupBy: GroupBy; picked: Set<string>; setPicked: (picked: Set<string>) => void; acts: Acts; loading?: boolean }) {
  const [clipped, tableRef] = useClipped();
  const [folded, setFolded] = useState<ReadonlySet<string>>(new Set());
  const fold = (key: string) => setFolded((now) => (now.has(key) ? new Set([...now].filter((k) => k !== key)) : new Set([...now, key])));
  const all = rows.length > 0 && rows.every((r) => picked.has(r.key));
  const some = rows.some((r) => picked.has(r.key));
  const pick = (key: string, on: boolean) => setPicked(new Set(on ? [...picked, key] : [...picked].filter((k) => k !== key)));
  return (
    // The website's Card at padding "none": its edge, corners and shadow.
    <div className="overflow-hidden rounded-card border border-border-surface bg-panel shadow-panel" data-clipped={clipped || undefined}>
      <Table ref={tableRef} className={cn(TABLE_WIDTH, "table-fixed")}>
        <TableHeader className={STICKY_HEAD}>
          <TableRow className="hover:bg-transparent">
            {COLUMNS.map((column) => (
              <TableHead
                key={column.id}
                className={cn(
                  TH,
                  STICKY_TH,
                  column.width,
                  column.id === "role" ? ROLE_FROZEN : CENTRED.has(column.id) ? "text-center" : ALIGN,
                  column.folds && FOLDS,
                  column.id === "menu" && STICKY_END,
                  (column.id === "role" || column.id === "menu") && "z-3",
                  column.id === "role" && ROLE_HEAD_EDGE,
                  column.id === "menu" && MENU_HEAD_EDGE,
                )}
              >
                {column.id === "role" ? (
                  <span className="flex items-center gap-3">
                    <PickBox>
                      <Checkbox className="border-ink-meta" checked={all} indeterminate={some && !all} onCheckedChange={() => setPicked(some ? new Set() : new Set(rows.map((r) => r.key)))} aria-label={some ? "Unselect All" : "Select All"} />
                    </PickBox>
                    {column.label}
                  </span>
                ) : column.id === "menu" ? (
                  <span className="sr-only">{column.label}</span>
                ) : column.folds ? (
                  <span className={FOLDED}>{column.label}</span>
                ) : (
                  column.label
                )}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        {sectionsOf(rows, groupBy).map(({ key, label, rows: members }) => {
          const open = label == null || !folded.has(key);
          return (
            <TableBody key={key} aria-label={label ?? undefined}>
              {label != null && (
                <GroupHeadingRow
                  colSpan={COLUMNS.length}
                  label={label}
                  count={members.length}
                  open={open}
                  onToggle={() => fold(key)}
                  action={
                    key === "closed" && (
                      <Button variant="section" onClick={() => acts.remove(members)}>
                        Remove All
                      </Button>
                    )
                  }
                />
              )}
              {open && members.map((row) => <QueueRow key={row.key} row={row} byStatus={groupBy === "status"} picked={picked.has(row.key)} pick={(on) => pick(row.key, on)} acts={acts} />)}
            </TableBody>
          );
        })}
        {loading && (
          <TableBody>
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={COLUMNS.length} role="status" className={cn(TD, "animate-pulse text-ink-meta")}>
                Reading your Auto Apply queue…
              </TableCell>
            </TableRow>
          </TableBody>
        )}
      </Table>
    </div>
  );
}

// queue-table.tsx's Row: a row opens nothing, so it takes no hover tint; a picked one the brand's tint.
function QueueRow({ row, byStatus, picked, pick, acts }: { row: Row; byStatus: boolean; picked: boolean; pick: (on: boolean) => void; acts: Acts }) {
  const ending = useEnding(acts.fail);
  const title = row.role || row.company;
  return (
    <>
      <TableRow className={cn("animate-fade", picked ? "bg-brand-tint hover:bg-brand-tint" : "has-[[data-popup-open]]:bg-hover hover:bg-transparent")}>
        <TableCell className={cn(TD, ROLE_FROZEN, "transition-colors", frozenFill(picked))}>
          <div className="flex min-w-0 items-center gap-3">
            <PickBox>
              <Checkbox className="border-ink-meta" checked={picked} onCheckedChange={(on) => pick(on === true)} aria-label={`Select ${nameOf(row)}`} />
            </PickBox>
            <Logo company={row.company} src={row.source} size="md" square />
            <div className="min-w-0">
              {row.link ? (
                <a href={row.link} target="_blank" rel="noreferrer noopener" className="block rounded-xs text-label font-semibold wrap-break-word whitespace-normal text-ink transition-colors duration-150 hover:text-brand focus-visible:ring-2 focus-visible:ring-brand-ring focus-visible:outline-none">
                  {title}
                </a>
              ) : (
                <p className="text-label font-semibold wrap-break-word whitespace-normal text-ink">{title}</p>
              )}
              <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-note text-ink-meta">
                {row.role && (
                  <span className="truncate" title={row.company}>
                    {row.company}
                  </span>
                )}
                {/* Match and Date Added, here while their columns are closed (COLUMNS). */}
                <span className="flex shrink-0 items-center gap-2 @3xl/main:hidden">
                  {row.match != null && <MatchBadge score={row.match} />}
                  {row.added && <span>Added {day(row.added)}</span>}
                </span>
              </p>
            </div>
          </div>
        </TableCell>
        <TableCell className={cn(TD, ALIGN, "overflow-hidden")}>
          <Status row={row} acts={acts} step={ending.step} byStatus={byStatus} />
        </TableCell>
        <TableCell className={cn(TD, "overflow-hidden text-center")}>
          <Resume row={row} />
        </TableCell>
        <TableCell className={cn(TD, "text-center", FOLDS)}>
          <span className={FOLDED}>{row.match != null ? <MatchBadge score={row.match} /> : <None label="Not scored" />}</span>
        </TableCell>
        <TableCell className={cn(TD, ALIGN, FOLDS)}>
          <span className={FOLDED}>{row.added ? <time dateTime={row.added}>{day(row.added)}</time> : <None label="Not known" />}</span>
        </TableCell>
        <TableCell className={cn(TD, "py-0 text-center", STICKY_END, "transition-colors", frozenFill(picked))}>
          <More row={row} acts={acts} ending={ending} />
        </TableCell>
      </TableRow>
      {ending.step === "asking" && (
        <TableRow className="hover:bg-transparent">
          <TableCell colSpan={COLUMNS.length} className="px-4 pt-1 pb-3 whitespace-normal">
            <StopAsk row={row} acts={acts} ending={ending} />
          </TableCell>
        </TableRow>
      )}
    </>
  );
}

// The website's LocalDate, short, in the student's own time zone: "Nov 17".
const day = (at: string) => new Date(at).toLocaleDateString("en-US", { month: "short", day: "numeric" });
const None = ({ label }: { label: string }) => (
  <span className="text-ink-faint">
    <span aria-hidden="true">–</span>
    <span className="sr-only">{label}</span>
  </span>
);

// The resume a queued job goes out with: the one the student picked for it on WorkIt, else the run picks one at Start.
function Resume({ row }: { row: Row }) {
  if (row.resume)
    return (
      <span className="block truncate" title={row.resume}>
        {row.resume}
      </span>
    );
  return row.id ? <span className="text-ink-meta">Picked at Start</span> : <None label="None" />;
}

// The job, as a card names it (Grid View): its logo, its title over its company. The title is the posting's link,
// opened in the student's own browser (pywebview opens a target=_blank there).
export function JobName({ row }: { row: Listed }) {
  const title = row.role || row.company;
  return (
    <div className="flex min-w-0 items-center gap-3">
      <Logo company={row.company} src={row.source} size="md" square />
      <div className="min-w-0">
        {row.link ? (
          <a href={row.link} target="_blank" rel="noreferrer noopener" title={`${title}: open the posting`} className="block truncate text-label font-semibold text-ink transition-colors duration-150 hover:text-brand">
            {title}
          </a>
        ) : (
          <p className="truncate text-label font-semibold">{title}</p>
        )}
        {row.role && <p className="truncate text-note text-ink-meta">{row.company}</p>}
      </div>
    </div>
  );
}

// A row's status (queue-table.tsx's Status): ONE item, a word in its colour with its glyph, a button where there is
// somewhere to go: a to-do's opens its card, a form being filled its live view. What it asks, and how long, are its
// title. A job of the WorkIt queue has none under the Status groups, whose names say it; a job of the run not started
// yet says where it stands. `plain` on a card, whose picture and button already do both.
export function Status({ row, acts, step, plain, byStatus = true }: { row: Row; acts: Acts; step: string; plain?: boolean; byStatus?: boolean }) {
  if (step === "ending") return <PlainStatus Icon={ClockIcon} label={row.kind === "queued" || row.kind === "closed" ? "Removing…" : "Stopping…"} ink="text-ink-meta" />;
  if (row.kind === "closed") return byStatus ? null : <PlainStatus Icon={ProhibitIcon} label="Posting Closed" ink="text-ink" />;
  if (row.kind === "queued") {
    if (!row.fromQueue) return <PlainStatus Icon={ClockIcon} label={row.words} ink="text-ink-meta" />;
    return byStatus ? null : <PlainStatus Icon={ClockIcon} label="Queued" ink="text-ink-meta" />;
  }
  const k = KIND[row.kind];
  const label = row.job?.status === "checking" ? "Checking" : k.word!;
  const glyph =
    row.kind === "filling" ? (
      // A spinning ring while it fills, as the website's; still with reduced motion.
      <span aria-hidden="true" className="size-3.5 shrink-0 animate-spin rounded-full border-2 border-advanced/25 border-t-advanced motion-reduce:animate-none" />
    ) : (
      <k.Icon aria-hidden className="size-3.5 shrink-0" />
    );
  const act = plain ? undefined : row.opens ? () => acts.open(row.key) : row.job && acts.look ? () => acts.look!(row.job!) : undefined;
  if (!act)
    return (
      <span title={row.words} className={cn("inline-flex items-center gap-1.5 text-note font-medium", k.ink)}>
        {glyph}
        {label}
      </span>
    );
  return (
    <button type="button" onClick={act} title={row.words} aria-label={`${row.opens ?? "Watch"}: ${nameOf(row)}`} className={cn("inline-flex items-center gap-1.5 rounded-sm text-note font-medium underline-offset-2 hover:underline focus-visible:ring-2 focus-visible:ring-brand-ring focus-visible:outline-none", k.ink)}>
      {glyph}
      {label}
    </button>
  );
}

function PlainStatus({ Icon: Glyph, label, ink }: { Icon: Icon; label: string; ink: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-note font-medium", ink)}>
      <Glyph aria-hidden className="size-3.5 shrink-0" />
      {label}
    </span>
  );
}

// A row's ⋯ (row-menu.tsx's RowMenu): the live view of a to-do's form, the posting, Stop, and Remove (from this run,
// or from the queue, in the danger colour as the website's Remove From Queue).
export function More({ row, acts, ending }: { row: Row; acts: Acts; ending: Ending }) {
  const form = row.job;
  const live = !!form && !!acts.look && !!row.opens; // a to-do's status opens its card, so its form's view is here
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <IconButton place="row" label={`More actions for ${nameOf(row)}`} tooltip={false}>
            <EllipsisIcon />
          </IconButton>
        }
      />
      <DropdownMenuContent align="end" className="w-52">
        {live && (
          <DropdownMenuItem onClick={() => acts.look!(form!)}>
            {fixes(form!) ? <CursorClickIcon aria-hidden className="size-4 text-ink" /> : <EyeIcon aria-hidden className="size-4 text-ink" />}
            {fixes(form!) ? "Fix Here" : "Watch"}
          </DropdownMenuItem>
        )}
        {row.link && (
          <DropdownMenuItem render={<a href={row.link} target="_blank" rel="noreferrer noopener" />}>
            <ArrowSquareOutIcon aria-hidden className="size-4 text-ink" />
            Open the Posting
          </DropdownMenuItem>
        )}
        {row.letGo && (
          <DropdownMenuItem aria-label={`Stop applying: ${nameOf(row)}`} disabled={ending.step !== "idle"} onClick={() => ending.setStep("asking")}>
            <StopCircleIcon aria-hidden className="size-4 text-ink" />
            Stop Applying
          </DropdownMenuItem>
        )}
        {row.remove && (
          <DropdownMenuItem aria-label={`Remove: ${nameOf(row)}`} disabled={ending.step !== "idle"} onClick={() => ending.end(acts.bridge.remove(row.remove!))}>
            <XIcon className="size-4" />
            Remove From This Run
          </DropdownMenuItem>
        )}
        {row.fromQueue && row.id && (
          <DropdownMenuItem variant="destructive" onClick={() => acts.remove([row])}>
            <XIcon className="size-4" />
            Remove From Queue
          </DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

// Stop asks first: its form closes and nothing gets submitted.
export function StopAsk({ row, acts, ending }: { row: Row; acts: Acts; ending: Ending }) {
  return (
    <div role="group" aria-label={`Stop applying: ${nameOf(row)}`} className="text-body">
      <p className="text-ink-meta">{row.job?.source.maybe_sent ? MAYBE_SENT : `Stop applying to ${row.company}? Its form closes and nothing gets submitted.`}</p>
      <div className="mt-2 flex gap-2">
        <Button size="sm" onClick={() => ending.end(acts.bridge.letGo(row.letGo!))}>
          Stop Applying
        </Button>
        <Button variant="ghost" size="sm" onClick={() => ending.setStep("idle")}>
          Keep Going
        </Button>
      </div>
    </div>
  );
}
