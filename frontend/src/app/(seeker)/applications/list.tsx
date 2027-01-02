"use client";

import { ProhibitIcon } from "@phosphor-icons/react/ssr";
import {
  columnOrderingFeature,
  columnPinningFeature,
  columnResizingFeature,
  columnSizingFeature,
  columnVisibilityFeature,
  createColumnHelper,
  createSortedRowModel,
  rowSortingFeature,
  sortFn_basic,
  sortFn_text,
  tableFeatures,
  useTable,
  type ColumnSizingState,
  type Header,
} from "@tanstack/react-table";
import Link from "@/components/intent-link";
import {
  useEffect,
  useRef,
  useState,
  type ComponentType,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

import { SortIcon, TailorIcon } from "@/components/icons";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/shadcn/table";
import { ClickableRow } from "@/components/clickable-row";
import { ClosedPostingsRow } from "@/components/closed-postings-row";
import { PickBox } from "@/components/selection-bar";
import { Checkbox } from "@/components/shadcn/checkbox";
import { MatchBadge } from "@/components/match-badge";
import { Reflow } from "@/components/reflow";
import { GroupHeadingRow, useFolds } from "@/components/table-group";
import { useShallowPush } from "@/components/shallow-routing";
import { Card } from "@/components/ui/card";
import {
  STICKY_HEAD,
  STICKY_TH,
  STICKY_TH_FROZEN,
  FROZEN_EDGE,
  frozenFill,
  rowFill,
  TABLE_FILL,
  useFillPage,
} from "@/components/fill-page";
import { PlacesValue } from "@/components/places-value";
import { cn } from "@/lib/cn";
import { useKeepFocus } from "@/lib/keep-focus";

import { STAGE_COLOR, STAGE_ICON, STAGE_LABEL, STAGE_ORDER, type StageKey } from "../stage-colors";
import { StageMenu } from "./[jobId]/tracker-controls";
import { useTrackerPick } from "./pick";
import { ClosedSavedControl, RemoveClosedButton } from "./closed-saved";
import { LocalDate } from "../local-time";
import { isClosedSaved, type Application } from "../tracker";
import { ApplicationTile } from "./application-tile";
import {
  COLUMNS,
  FROZEN,
  MAX_WIDTH,
  MIN_WIDTH,
  moveColumn,
  setColumnLayout,
  useColumnLayout,
  type ColumnId,
  type ColumnLayout,
  type GroupBy,
} from "./column-layout";
import {
  applicationHref,
  applicationsHref,
  filterCount,
  SORT_DESC,
  SORT_VALUE,
  type Sort,
} from "./query";
import { useApplicationsQuery } from "./view-switcher";
import { ViewResumeButton } from "./view-resume";
import { Missing } from "@/components/ui/missing";
import { TEXT } from "@/components/ui/text-roles";

/**
 * The applications as a table, one row each, in the order job trackers read
 * (KAN-256): what and who (Role, with its company under it), where it stands (Status, Date
 * Applied), how good it is (Match), the job's facts (Job Type;
 * Location; Workplace; Salary), and what was sent and whether it is still
 * open (Resume; Posting). Role stays frozen at the
 * left while the rest scrolls. Company and Role were two frozen columns
 * (KAN-256) until they took so much width that few other columns showed;
 * stacked in one again, the company's name is still filtered and sorted on
 * as its own field.
 *
 * Source and Notes / Next Step left the table (2026-11-05): the user found
 * them more than a row needs. Source, the hiring system the posting is on,
 * is on the application's page (./[jobId]/your-application.tsx) and stays a
 * filter here; Notes was a placeholder, since nothing stores notes yet.
 *
 * Status is the stage menu (./[jobId]/tracker-controls.tsx's StageMenu,
 * 2026-11-05), so a stage changes from the row as from a card; its cell
 * keeps a click, or a pick in its popup, from opening the application.
 *
 * Its frame follows the company Home's Recent Applicants
 * (company/applicants-preview.tsx): one white card, 12px grey headings,
 * rules between rows and no box around each.
 *
 * A TANSTACK TABLE V9 (KAN-282), as the company table is (company/table.tsx,
 * which says why v8 examples do not apply), so the seeker can arrange it as
 * a Notion table: drag a heading to a new place, resize a column by its
 * heading's right edge (or its arrow keys), and hide columns from the
 * Columns menu in the filter bar. That layout is this browser's
 * (./column-layout.ts); the frozen Role column cannot move or hide.
 *
 * SORTING IS IN THE URL, ?sort=, like every other choice on this page, so an
 * order can be shared and Back undoes it. A heading, or the filter row's
 * Sort (./filter-bar.tsx, KAN-827), moves it in place
 * (components/shallow-routing.tsx): the rows are already here, and the table
 * sorts them itself. Five columns sort, each one way, the way it is read
 * (SORT_DESC in ./query.ts): Role by its company A to Z (then by role, so a company's
 * roles sit together; `?sort=company`), Status furthest along first, Date Applied
 * latest first, Match best first, Salary best first. What has no value
 * to sort by goes last either way, in the order it came in. The rest do not
 * sort; the filters above the table pick those out. The heading in force
 * says so in aria-sort as well as in its chevron.
 *
 * IT SCROLLS SIDEWAYS, as a Notion table does, rather than dropping columns:
 * every column keeps its width (a fixed table layout, each width from the
 * layout) and cuts what does not fit, with the whole value on hover. A last,
 * empty column takes whatever room is left, so a resize never stretches the
 * others. A row opens its application's own page (./[jobId]) on a click
 * anywhere (components/clickable-row.tsx); the role is its link.
 */
const FEATURES = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  sortFns: { basic: sortFn_basic, text: sortFn_text },
  columnOrderingFeature,
  columnPinningFeature,
  columnSizingFeature,
  columnResizingFeature,
  columnVisibilityFeature,
});

/** The sort each sortable column's heading picks. Role's is `company`: the
 *  merged column sorts by its company, the URL keeping the older name. */
const COLUMN_SORT: Partial<Record<ColumnId, Sort>> = {
  role: "company",
  status: "status",
  applied: "applied",
  match: "match",
  pay: "pay",
};

/** The column a sort is drawn on. */
const SORT_COLUMN = Object.fromEntries(
  Object.entries(COLUMN_SORT).map(([id, sort]) => [sort, id]),
) as Record<Sort, ColumnId>;

/** What a sort's heading says it sorts by, when that is not the heading. */
const SORT_HINT: Partial<Record<Sort, string>> = { company: "Sort by company, A to Z" };

/** A fact cell's value as plain text, or a faint dash where the job has
 *  none, its word ("Not listed") for a screen reader (2026-11-10). Each
 *  cell drew its column's glyph (a calendar, a pin, a briefcase) and
 *  "Not yet", "Not listed", "Not scored", "Not sent" in about a fifth of
 *  them: the column's heading already names it, and the words were noise.
 *  The cards (./cards.tsx) keep the glyphs, where nothing else names a
 *  fact. */
function FactValue({
  value,
  missing,
  title,
}: {
  value: ReactNode;
  missing: string;
  title?: string;
}) {
  const has = value != null && value !== "";
  return has ? (
    <span title={title} className="block truncate">
      {value}
    </span>
  ) : (
    <Missing word={missing} />
  );
}

/** Each column's cell. The cells are drawn as the job cards draw their facts
 *  (ui/fact.tsx); Status, Match and Posting are pills. */
const CELL: Record<ColumnId, (app: Application) => ReactNode> = {
  // The logo, then the role over its company, as the list drew it before
  // KAN-256. The role is cut to the column (at two lines in a phone's
  // 208px column, one from 672px of page), the whole title on hover:
  // scraped titles run long ("... 2027 in Eurasburg / Bavaria"). The row
  // opens on a click anywhere (components/clickable-row.tsx); the role is the link a
  // keyboard reaches.
  role: (app) => (
    <div className="flex min-w-0 items-center gap-3">
      <ApplicationTile application={app} size="sm" muted={isClosedSaved(app)} />
      <div className="min-w-0">
        <Link
          href={applicationHref(app.id)}
          title={app.role}
          className="text-label text-ink hover:text-brand focus-visible:ring-brand-ring -my-1 block truncate rounded-xs py-1 font-semibold transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none @max-2xl/main:line-clamp-2 @max-2xl/main:whitespace-normal"
        >
          {app.role}
        </Link>
        <div className="flex min-w-0 items-center gap-1.5">
          <p className="text-note text-ink-meta truncate" title={app.company}>
            {app.company}
          </p>
          {/* A resume made for this job, ready to send (KAN-217). */}
          {/* Tailored as a word beside the company, not a pill: the
              pill stood 8px taller than the line, so a row with one was
              taller than a row without (2026-11-10). */}
          {app.tailored && (
            <span className="text-note text-brand inline-flex shrink-0 items-center gap-1">
              <TailorIcon className="size-3.5" />
              Tailored
            </span>
          )}
        </div>
      </div>
    </div>
  ),
  // The stage menu, as on a card and the application's page: a stage
  // changes from the row, without opening the application.
  status: (app) =>
    isClosedSaved(app) ? (
      <ClosedSavedControl app={app} />
    ) : (
      <StageMenu jobId={app.id} stage={app.stage} placeholder="Saved" className="w-full" compact />
    ),
  applied: (app) => (
    <FactValue
      value={app.appliedOn ? <LocalDate at={app.appliedOn} /> : null}
      missing="Not applied yet"
    />
  ),
  match: (app) =>
    app.match != null ? <MatchBadge score={app.match} /> : <Missing word="Not scored" />,
  track: (app) => <FactValue value={app.track} missing="Not listed" />,
  // Several places: the first, then "+N more", which opens them all.
  location: (app) =>
    (app.places?.length ?? 0) > 1 ? (
      <PlacesValue places={app.places ?? []} />
    ) : (
      <FactValue value={app.location} missing="Not listed" title={app.location ?? undefined} />
    ),
  workModel: (app) => <FactValue value={app.workModel} missing="Not listed" />,
  pay: (app) => <FactValue value={app.pay} missing="Not listed" />,
  // View Resume (KAN-267), a quiet text button, as Auto Apply's is.
  resume: (app) =>
    app.sentResume ? (
      <ViewResumeButton resume={app.sentResume} quiet />
    ) : (
      <Missing word="Not sent" />
    ),
};

const helper = createColumnHelper<typeof FEATURES, Application>();

/** Built once: `columns` must keep its identity between renders. */
const COLUMN_DEFS = helper.columns(
  COLUMNS.map(({ id, label, width }) =>
    helper.accessor((app) => (COLUMN_SORT[id] ? SORT_VALUE[COLUMN_SORT[id]](app) : undefined), {
      id,
      header: label,
      size: width,
      minSize: MIN_WIDTH,
      maxSize: MAX_WIDTH,
      enableSorting: COLUMN_SORT[id] != null,
      sortFn: COLUMN_SORT[id] === "company" ? "text" : "basic",
      sortUndefined: "last",
    }),
  ),
);

const PINNING = { start: FROZEN, end: [] };

type Group<R> = {
  key: string;
  label: string;
  /** A stage's glyph and its colour on the band. */
  Icon?: ComponentType<{ className?: string }>;
  tone?: string;
  rows: R[];
};

/**
 * The rows in their groups, each group's rows in the table's own sort
 * (Table Settings' Group By, ./column-layout.ts). By Status, the stages in
 * the board's order, then Posting Closed: a saved job whose posting closed
 * leaves Saved for it, as Auto Apply's queue gathers its closed jobs, so
 * they can be seen and removed together. By Job Type or Workplace, A to Z,
 * then Not Listed. An empty group is not drawn.
 */
function groupRows<R extends { original: Application }>(
  rows: R[],
  by: Exclude<GroupBy, "none">,
): Group<R>[] {
  if (by === "status") {
    const keyOf = (app: Application) => (isClosedSaved(app) ? "closed" : app.stage);
    const stages: Group<R>[] = STAGE_ORDER.map((stage: StageKey) => ({
      key: stage,
      label: STAGE_LABEL[stage],
      Icon: STAGE_ICON[stage],
      tone: STAGE_COLOR[stage].onTint,
      rows: rows.filter((row) => keyOf(row.original) === stage),
    }));
    const closed = rows.filter((row) => keyOf(row.original) === "closed");
    // Ink, as Up Next's: no stage is black.
    const last = { key: "closed", label: "Posting Closed", Icon: ProhibitIcon, tone: "text-ink" };
    return [...stages, { ...last, rows: closed }].filter((group) => group.rows.length > 0);
  }
  const valueOf = (app: Application) => app[by] ?? "";
  const values = [...new Set(rows.map((row) => valueOf(row.original)))].sort((a, b) =>
    a === "" ? 1 : b === "" ? -1 : a.localeCompare(b),
  );
  return values.map((value) => ({
    key: value || "none",
    label: value || "Not Listed",
    rows: rows.filter((row) => valueOf(row.original) === value),
  }));
}

/** The columns whose cells are one control or score each (a match pill,
 *  View): centred under a centred heading, by the table rule in
 *  frontend/docs/design.md (2026-11-10). Text columns stay left-aligned. */
const CENTRED: ColumnId[] = ["match", "resume"];

const TH = `px-4 ${TEXT.columnHeader}`;
/** A plain fact cell: one line of note text in ink, as easy to read as the
 *  role; it was grey, which read as disabled (KAN-256). */
const TD = `px-4 ${TEXT.tableCell}`;
/** A frozen cell paints the row's own background (white, the hover tint
 *  with the row) so scrolled cells don't show through. FROZEN AT EVERY
 *  WIDTH (2026-11-10). Job starts at 320px, about a phone's whole table,
 *  so below 672px of page (`PHONE_JOB`) it is 208px instead, and Status
 *  shows beside it. Until then it was frozen only from 672px and scrolled
 *  with the rest below that, so a phone's table showed the job alone, cut
 *  Status in half at its edge, and gave no sign the stage was there. Its
 *  place is a custom property, not `left`, which would shift a narrow
 *  page's `relative` heading. */
const FROZEN_CELL = "z-1 bg-panel sticky left-(--frozen-left)";
/** The last frozen column draws the edge the scrolled cells pass under: a
 *  shadow, since a collapsed table's borders don't move with a sticky cell. */
/** The Job column's width below 672px of page, over its kept width
 *  (`!`, since the kept width is an inline style): 208px leaves a phone's
 *  table room for most of Status beside it. */
const PHONE_JOB = "@max-2xl/main:w-52!";

/** How far one arrow key press resizes a column. */
const KEY_STEP = 16;

/**
 * Whether the table runs on past its card's right edge from where it is
 * scrolled to: then a fade at the edge says there is more (2026-11-10). It
 * ran 400px past a 1440px window's card, cut a heading mid-word ("Pay
 * Ran…") and gave no sign it scrolled. Read again on a scroll and a resize.
 */
function useMoreToRight() {
  const ref = useRef<HTMLElement>(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const box = ref.current?.querySelector<HTMLElement>('[data-slot="table-container"]');
    if (!box) return;
    const read = () => setMore(box.scrollLeft + box.clientWidth < box.scrollWidth - 1);
    read();
    box.addEventListener("scroll", read, { passive: true });
    const observer = new ResizeObserver(read);
    observer.observe(box);
    if (box.firstElementChild) observer.observe(box.firstElementChild);
    return () => {
      box.removeEventListener("scroll", read);
      observer.disconnect();
    };
  }, []);
  return { ref, more };
}

export function ApplicationsList({ applications }: { applications: Application[] }) {
  const { ref: edgeRef, more: moreToRight } = useMoreToRight();
  useKeepFocus(edgeRef);
  // The table scrolls inside its card, down to the page's foot, so the
  // search and the filters above stay in view (components/fill-page.ts).
  const fill = useFillPage();
  const query = useApplicationsQuery();
  const push = useShallowPush();
  const layout = useColumnLayout();
  const [drag, setDrag] = useState<Drag>(null);

  const table = useTable({
    features: FEATURES,
    columns: COLUMN_DEFS,
    data: applications,
    getRowId: (app) => app.id,
    columnResizeMode: "onChange",
    state: {
      sorting: [{ id: SORT_COLUMN[query.sort], desc: SORT_DESC[query.sort] }],
      columnPinning: PINNING,
      columnOrder: [...FROZEN, ...layout.order],
      columnVisibility: Object.fromEntries(layout.hidden.map((id) => [id, false])),
      columnSizing: layout.widths as ColumnSizingState,
    },
    // The resize handles write here; the layout keeps it.
    onColumnSizingChange: (updater) => {
      const widths = typeof updater === "function" ? updater(layout.widths) : updater;
      setColumnLayout({ ...layout, widths: widths as ColumnLayout["widths"] });
    },
  });

  const lastFrozen = FROZEN[FROZEN.length - 1];

  /** A frozen column's sticky place, after the frozen columns before it:
   *  today Role alone, at the left edge. */
  function frozenStyle(id: ColumnId) {
    const column = table.getColumn(id);
    return column?.getIsPinned()
      ? ({ "--frozen-left": `${column.getStart("start")}px` } as CSSProperties)
      : undefined;
  }

  function frozenClasses(id: ColumnId) {
    return FROZEN.includes(id) && cn(FROZEN_CELL, id === lastFrozen && FROZEN_EDGE);
  }

  const rows = table.getRowModel().rows;
  const groups = layout.group === "none" ? null : groupRows(rows, layout.group);
  // A group heading spans every shown column and the filler after them.
  const span = table.getVisibleLeafColumns().length + 1;
  const [folded, fold] = useFolds();

  // Grouped by Status, the closed postings are one row until Review
  // (components/closed-postings-row.tsx). A search or a filter shows them.
  const [reviewing, setReviewing] = useState(false);
  const narrowed =
    query.closed || query.q !== "" || query.stages.length > 0 || filterCount(query.filters) > 0;
  const closedHidden = layout.group === "status" && !reviewing && !narrowed;

  // The picked rows (./pick.tsx): kept within the rows shown, which the
  // bar over the filter row reads.
  const { picked, setPicked, setShown } = useTrackerPick();
  // A closed job hidden behind its row is not shown, so Select All and the
  // bar's Remove never reach a job the student cannot see.
  useEffect(() => {
    setShown(
      applications
        .filter((app) => !(closedHidden && isClosedSaved(app)))
        .map(({ id, role, stage }) => ({ id, role, stage })),
    );
  }, [applications, closedHidden, setShown]);
  const pickable = closedHidden ? rows.filter((row) => !isClosedSaved(row.original)) : rows;
  const shownPicked = pickable.filter((row) => picked.has(row.id)).length;
  function pick(id: string, on: boolean) {
    setPicked(on ? [...picked, id] : [...picked].filter((other) => other !== id));
  }

  const drawRow = (row: (typeof rows)[number], i: number) => {
    const isPicked = picked.has(row.id);
    return (
      <Reflow key={row.id}>
        <ClickableRow
          href={applicationHref(row.id)}
          className={cn("animate-fade", rowFill(isPicked))}
          style={{ animationDelay: `${Math.min(i, 10) * 25}ms` }}
        >
          {row.getVisibleCells().map((cell) => {
            const id = cell.column.id as ColumnId;
            return (
              <TableCell
                key={cell.id}
                // A click in the resume cell around View Resume is a
                // near miss, not a wish to open the application:
                // ClickableRow leaves a prevented click alone.
                // The stage menu's cell too: its options open in a
                // popup, whose clicks still reach the row in React.
                onClick={
                  id === "status" || (id === "resume" && row.original.sentResume)
                    ? (event) => event.preventDefault()
                    : undefined
                }
                className={cn(
                  TD,
                  "overflow-hidden",
                  CENTRED.includes(id) && "text-center",
                  id === "role" && "py-3",
                  frozenClasses(id),
                  FROZEN.includes(id) && cn("transition-colors", frozenFill(isPicked)),
                )}
                style={frozenStyle(id)}
              >
                {id === "role" ? (
                  // Job starts with the row's select box, as Up Next's Job
                  // and Documents' Name do (components/selection-bar.tsx).
                  <div className="flex min-w-0 items-center gap-3">
                    <PickBox>
                      <Checkbox
                        className="border-ink-meta"
                        checked={isPicked}
                        onCheckedChange={(on) => pick(row.id, on === true)}
                        aria-label={`Select ${row.original.role} at ${row.original.company}`}
                      />
                    </PickBox>
                    <div className="min-w-0 flex-1">{CELL[id](row.original)}</div>
                  </div>
                ) : (
                  CELL[id](row.original)
                )}
              </TableCell>
            );
          })}
          <TableCell aria-hidden />
        </ClickableRow>
      </Reflow>
    );
  };

  return (
    <Card
      ref={edgeRef}
      as="section"
      padding="none"
      tabIndex={-1}
      aria-label="Applications"
      className="relative mt-4 overflow-hidden outline-none"
    >
      <span
        aria-hidden="true"
        className={cn(
          "from-panel pointer-events-none absolute inset-y-0 right-0 z-3 w-12 bg-linear-to-l to-transparent transition-opacity duration-200",
          moreToRight ? "opacity-100" : "opacity-0",
        )}
      />
      <Table
        containerRef={fill}
        containerClassName={TABLE_FILL}
        className="table-fixed"
        // At least as wide as the card; past that, as wide as its columns.
        style={{ width: table.getTotalSize(), minWidth: "100%" }}
      >
        <TableHeader className={STICKY_HEAD}>
          {table.getHeaderGroups().map((group) => (
            <TableRow key={group.id} className="hover:bg-transparent">
              {group.headers.map((header) => (
                <HeadCell
                  key={header.id}
                  header={header}
                  label={header.column.columnDef.header as string}
                  sort={query.sort}
                  onSort={(sort) => push(applicationsHref(query, { sort, app: null }))}
                  drag={drag}
                  onDrag={setDrag}
                  onDrop={(id, target) => setColumnLayout(moveColumn(layout, id, target))}
                  order={layout.order}
                  className={cn(
                    frozenClasses(header.column.id as ColumnId),
                    // Sticky on both axes: over the scrolled cells and the
                    // other headings.
                    FROZEN.includes(header.column.id as ColumnId) && "z-3",
                    // Its rule under it and its edge beside it (STICKY_TH_FROZEN).
                    header.column.id === lastFrozen && STICKY_TH_FROZEN,
                    header.column.id === "role" && PHONE_JOB,
                  )}
                  style={frozenStyle(header.column.id as ColumnId)}
                  centred={CENTRED.includes(header.column.id as ColumnId)}
                  lead={
                    header.column.id === "role" && (
                      <PickBox>
                        <Checkbox
                          className="border-ink-meta"
                          checked={pickable.length > 0 && shownPicked === pickable.length}
                          indeterminate={shownPicked > 0 && shownPicked < pickable.length}
                          // As Up Next's: picks every shown row, or unpicks
                          // while any is picked.
                          onCheckedChange={() =>
                            setPicked(shownPicked > 0 ? [] : pickable.map((row) => row.id))
                          }
                          aria-label={shownPicked > 0 ? "Unselect All" : "Select All"}
                        />
                      </PickBox>
                    )
                  }
                />
              ))}
              {/* The rest of the card's width, so a resize never stretches
                  the other columns. */}
              <TableHead aria-hidden className={STICKY_TH} />
            </TableRow>
          ))}
        </TableHeader>

        <TableBody>
          {groups
            ? groups.flatMap((group) => {
                const open = !folded.has(group.key);
                const closed = group.key === "closed";
                return [
                  // A group's heading (components/table-group.tsx): a stage's
                  // in its glyph and colour.
                  <GroupHeadingRow
                    key={`group:${group.key}`}
                    colSpan={span}
                    label={group.label}
                    count={group.rows.length}
                    open={open}
                    onToggle={() => fold(group.key)}
                    Icon={group.Icon}
                    iconClassName={group.tone}
                  />,
                  open && closed && (
                    <ClosedPostingsRow
                      key="closed-postings"
                      colSpan={span}
                      jobs={group.rows.map(({ original }) => original)}
                      reviewing={!closedHidden}
                      onReview={narrowed ? undefined : () => setReviewing(!reviewing)}
                      removeAll={
                        <RemoveClosedButton
                          variant="secondary"
                          apps={group.rows.map(({ original }) => ({
                            id: original.id,
                            role: original.role,
                          }))}
                        />
                      }
                    />
                  ),
                  ...(open && !(closed && closedHidden) ? group.rows.map(drawRow) : []),
                ];
              })
            : rows.map(drawRow)}
        </TableBody>
      </Table>
      <ColumnGhost drag={drag} />
    </Card>
  );
}

/** A heading being dragged: its column, the column it would land beside,
 *  and where its raised copy is drawn (viewport px, `ColumnGhost`). */
type Drag = {
  id: ColumnId;
  label: string;
  over: ColumnId | null;
  left: number;
  top: number;
  width: number;
  height: number;
} | null;

/** How far the pointer moves sideways before a press on a heading becomes
 *  a drag: less is a click, which sorts. */
const DRAG_START = 4;
/** Near the scroll box's side edge, a drag scrolls the table that way. */
const DRAG_EDGE = 32;
const DRAG_SCROLL = 12;

/**
 * The dragged heading's raised copy, sliding along the heading row
 * (2026-11-11): at the row's height and between the table's edges, so the
 * column moves left and right on a track, as Notion's does. The browser's
 * own drag image followed the pointer anywhere on the page. In a portal,
 * so no ancestor's transform or clip moves it.
 */
function ColumnGhost({ drag }: { drag: Drag }) {
  if (!drag || typeof document === "undefined") return null;
  return createPortal(
    <div
      aria-hidden
      className="bg-panel ring-border-subtle shadow-lift rounded-control text-note text-ink-meta pointer-events-none fixed z-50 flex items-center px-4 font-medium ring-1"
      style={{ left: drag.left, top: drag.top, width: drag.width, height: drag.height }}
    >
      <span className="truncate">{drag.label}</span>
    </div>,
    document.body,
  );
}

/**
 * One column heading: its label (a sort button where the column sorts), a
 * drag to move it, and a resize handle on its right edge.
 *
 * THE WHOLE HEADING CELL MOVES ITS COLUMN (2026-11-11, after Notion's
 * tables): a movable heading fills grey under the pointer with a grab
 * cursor, the cue that it drags, and a press anywhere in it that moves
 * sideways drags the column (`press`). The drag runs on a track: a raised
 * copy of the heading (`ColumnGhost`) slides left and right along the
 * heading row, held between the table's edges, whatever the pointer does
 * up and down; the column lands beside the heading under the pointer's x,
 * marked by a brand bar, and Escape puts it back. Near the table's side
 * edge it scrolls that way. It was the browser's own drag and drop until
 * the same day, whose image followed the pointer anywhere on the page; only
 * the label dragged before that, with no cue, and Table Settings had Move
 * Left and Move Right arrows per column. A keyboard moves a column with
 * Alt+Left and Alt+Right from its heading's sort button or resize handle.
 * A press on the resize handle never starts a move. Frozen columns neither
 * drag nor take a drop. A drag takes a mouse: a finger on a heading
 * scrolls the table, and a phone keeps its order, which Reset Columns
 * goes back to.
 *
 * THE RESIZE HANDLE is 24px wide across the edge, a target the size the
 * rest of the table's controls are, with a 2px line (KAN-577; it was 8px).
 * It is TanStack's resize handler on mouse and touch, a
 * double click back to the default width, and the arrow keys for a
 * keyboard (a focusable separator with its width as its value). Its mouse
 * press cancels the browser's own default, and no move starts while a
 * column resizes: a resize moves the headings under a still-pressed
 * pointer, and Chrome then began a drag of the heading that slid under it
 * (with the browser's drag, before 2026-11-11), which swallowed the
 * mouse-up and left the resize following the pointer.
 */
function HeadCell({
  header,
  label,
  sort,
  onSort,
  drag,
  onDrag,
  onDrop,
  order,
  className,
  style,
  centred = false,
  lead,
}: {
  header: Header<typeof FEATURES, Application, unknown>;
  label: string;
  /** Before the label: Job's Select All box. */
  lead?: ReactNode;
  sort: Sort;
  onSort: (sort: Sort) => void;
  drag: Drag;
  onDrag: (drag: Drag) => void;
  onDrop: (id: ColumnId, target: ColumnId) => void;
  order: ColumnId[];
  className?: string;
  style?: CSSProperties;
  /** A column of one control or score per row: its heading centred too. */
  centred?: boolean;
}) {
  const column = header.column;
  const id = column.id as ColumnId;
  const movable = !FROZEN.includes(id);
  const columnSort = COLUMN_SORT[id];
  const active = columnSort != null && sort === columnSort;
  const direction = columnSort ? (SORT_DESC[columnSort] ? "desc" : "asc") : undefined;
  const resize = header.getResizeHandler();
  const width = header.getSize();

  // Where the dragged column lands, beside this one.
  const over = drag != null && drag.over === id && drag.id !== id;
  const side = over && order.indexOf(drag.id) < order.indexOf(id) ? "right" : "left";

  function onKeyDown(event: KeyboardEvent) {
    // Alt+arrow moves the column (the heading's `onKeyDown`), not its width.
    if (event.altKey) return;
    const step = event.key === "ArrowLeft" ? -KEY_STEP : event.key === "ArrowRight" ? KEY_STEP : 0;
    if (!step) return;
    event.preventDefault();
    column.table.setColumnSizing((sizing) => ({
      ...sizing,
      [id]: Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, width + step)),
    }));
  }

  /** A press on the heading: past DRAG_START sideways it drags the column
   *  (`Drag`, `ColumnGhost`), a mouse only (a finger scrolls the table),
   *  never from the resize handle. Release drops it beside the column
   *  under the pointer; Escape puts it back. */
  function press(event: ReactPointerEvent<HTMLTableCellElement>) {
    if (!movable || event.pointerType !== "mouse" || event.button !== 0) return;
    if ((event.target as HTMLElement).closest('[role="separator"]')) return;
    const cell = event.currentTarget;
    const box = cell.closest<HTMLElement>('[data-slot="table-container"]');
    if (!box) return;
    const startX = event.clientX;
    const grab = startX - cell.getBoundingClientRect().left;
    let moving = false;
    let landing: ColumnId | null = null;

    function move(e: PointerEvent) {
      if (!moving) {
        if (Math.abs(e.clientX - startX) < DRAG_START) return;
        moving = true;
        document.body.style.userSelect = "none";
        document.body.style.cursor = "grabbing";
      }
      if (e.clientX > box!.getBoundingClientRect().right - DRAG_EDGE)
        box!.scrollLeft += DRAG_SCROLL;
      else if (e.clientX < box!.getBoundingClientRect().left + DRAG_EDGE)
        box!.scrollLeft -= DRAG_SCROLL;
      const bounds = box!.getBoundingClientRect();
      const rect = cell.getBoundingClientRect();
      // The movable heading under the pointer's x; past the frozen one, or
      // off the headings, the last it was over.
      const hit = [...cell.parentElement!.querySelectorAll<HTMLElement>("th[data-column]")].find(
        (th) => {
          const r = th.getBoundingClientRect();
          return e.clientX >= r.left && e.clientX < r.right;
        },
      );
      const hitId = hit?.dataset.column as ColumnId | undefined;
      if (hitId && !FROZEN.includes(hitId)) landing = hitId;
      onDrag({
        id,
        label,
        over: landing,
        left: Math.min(Math.max(e.clientX - grab, bounds.left), bounds.right - rect.width),
        top: rect.top,
        width: rect.width,
        height: rect.height,
      });
    }
    function stop() {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", cancel);
      window.removeEventListener("keydown", escape);
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
      onDrag(null);
      if (!moving) return;
      // The release ends a drag, not a sort: its click is swallowed, and
      // the listener goes after this task, so no later click is.
      const swallow = (e: MouseEvent) => {
        e.stopPropagation();
        e.preventDefault();
      };
      window.addEventListener("click", swallow, { capture: true, once: true });
      setTimeout(() => window.removeEventListener("click", swallow, { capture: true }));
    }
    function up() {
      const target = landing;
      const moved = moving;
      stop();
      if (moved && target && target !== id) onDrop(id, target);
    }
    function cancel() {
      stop();
    }
    function escape(e: globalThis.KeyboardEvent) {
      if (e.key === "Escape") cancel();
    }
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", cancel);
    window.addEventListener("keydown", escape);
  }

  return (
    <TableHead
      aria-sort={active ? (direction === "asc" ? "ascending" : "descending") : undefined}
      // Held at the top of the table's scroll box (STICKY_TH, positioned,
      // so the resize handle still sits on its edge).
      className={cn(
        TH,
        STICKY_TH,
        className,
        movable &&
          "hover:bg-hover cursor-grab transition-colors duration-150 select-none active:cursor-grabbing",
        drag?.id === id && "opacity-50",
      )}
      style={{ width, ...style }}
      data-column={id}
      onPointerDown={press}
      onKeyDown={(event) => {
        // Alt+Left and Alt+Right: the keyboard's way to move the column.
        if (!movable || !event.altKey) return;
        const at = order.indexOf(id);
        const target =
          event.key === "ArrowLeft"
            ? order[at - 1]
            : event.key === "ArrowRight"
              ? order[at + 1]
              : null;
        if (!target) return;
        event.preventDefault();
        onDrop(id, target);
      }}
    >
      <div
        className={cn("flex min-w-0 items-center", centred && "justify-center", lead && "gap-3")}
      >
        {lead}
        {columnSort ? (
          <button
            type="button"
            onClick={() => onSort(columnSort)}
            title={SORT_HINT[columnSort]}
            className="hover:text-ink focus-visible:ring-brand-ring inline-flex min-h-6 min-w-0 items-center gap-1 rounded-xs transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none"
          >
            <span className="truncate">{label}</span>
            {/* Keyed on its state, so the glyph pops in when the column
                takes the sort rather than swapping in place. */}
            <SortIcon
              key={active ? direction : "none"}
              className={cn(
                "animate-pop size-3.5 shrink-0",
                active ? "text-brand" : "text-ink-meta",
              )}
              direction={active ? direction : undefined}
            />
          </button>
        ) : (
          <span className="truncate">{label}</span>
        )}
      </div>

      {over && (
        <span
          aria-hidden
          className={cn(
            "bg-brand pointer-events-none absolute inset-y-1 w-0.5 rounded-full",
            side === "left" ? "left-0" : "right-0",
          )}
        />
      )}

      <div
        role="separator"
        aria-orientation="vertical"
        aria-label={`Resize ${label}`}
        aria-valuenow={width}
        aria-valuemin={MIN_WIDTH}
        aria-valuemax={MAX_WIDTH}
        tabIndex={0}
        title="Drag to resize, double-click to reset"
        onMouseDown={(event) => {
          event.preventDefault();
          resize(event);
        }}
        onTouchStart={resize}
        onDoubleClick={() => column.resetSize()}
        onKeyDown={onKeyDown}
        className={cn(
          "group/resize focus-visible:ring-brand-ring absolute inset-y-0 -right-3 z-2 flex w-6 cursor-col-resize touch-none justify-center select-none focus-visible:ring-2 focus-visible:outline-none",
        )}
      >
        <span
          className={cn(
            "h-full w-0.5 transition-colors",
            column.getIsResizing() ? "bg-brand" : "group-hover/resize:bg-border-control",
          )}
        />
      </div>
    </TableHead>
  );
}
