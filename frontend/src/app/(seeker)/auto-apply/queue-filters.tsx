"use client";

import { SELECTION_ROW } from "@/components/selection-bar";
import { useRef, useState, type ReactNode } from "react";

import { AllFiltersBody, AllFiltersDialog, FilterSection } from "@/components/all-filters-dialog";
import { FieldFacet, type FacetOption } from "@/components/field-facet";
import { AllFiltersButton, ClearFiltersButton } from "@/components/filter-actions";
import { OptionChip as Chip } from "@/components/filter-controls";
import { MatchIcon } from "@/components/icons";
import { MATCH_BAND_GLYPH } from "@/components/match-badge";
import { GroupByOptions, TableSettingsMenu } from "@/components/table-settings";
import { SortMenu } from "@/components/sort-menu";
import { PAGE_SEARCH, SearchField } from "@/components/ui/search-field";
import { cn } from "@/lib/cn";
import { matches, searchWords } from "@/shared-ui/search-words";

import { StatusIcon } from "../applications/icons";
import { sortItems } from "./activity-list";
import type { Sort } from "./query";
import { QUEUE_GROUP_BY, setQueueGroupBy, useQueueGroupBy } from "./queue-layout";
import { GROUP_ORDER, MATCH_KEYS, matchKey, type QueueGroup, type QueueRow } from "./queue-table";

/**
 * Up Next's toolbar (2026-11-10): the Tracker's, row for row, so the page
 * tables read alike (applications/filter-bar.tsx, resumes/built-resumes.tsx).
 *
 *   1. The search over job and company, with the page's actions at its
 *      right (`actions`: Add Jobs, or what to do to the picked rows), where
 *      the Tracker has its view switch and Documents Upload and Generate.
 *   2. Sort first (`QUEUE_SORTS`, KAN-827), as on every page table, then a
 *      dropdown each for Status and Match (no Company: the search matches
 *      the company, word by word, 2026-12-03), then, at the right,
 *      Clear (while anything is searched or picked), All Filters (a panel
 *      with every one of them, `QueueAllFilters`) and Table Settings, which
 *      holds Group By (components/table-settings.tsx, ./queue-layout.ts).
 *
 * It was one row for a day (2026-11-10), the search beside the dropdowns
 * under an "Up Next" heading that held Add Jobs: the user found it unlike
 * the other two tables, so the heading went and the search took the
 * Tracker's own row (2026-11-11). With nothing queued, only the actions
 * show: there is nothing to search or filter.
 *
 * IN THE PAGE, NOT THE URL. Up Next holds every queued job already, so the
 * rows are filtered here as the student types or picks, with nothing sent;
 * the picks last while the page is open (a refresh after a batch keeps
 * them). The Tracker's ride in its URL because its server filters them.
 */
export type QueueFilters = {
  q: string;
  groups: QueueGroup[];
  /** Match bands by name (`matchKey`). */
  match: string[];
};

export const NO_QUEUE_FILTERS: QueueFilters = { q: "", groups: [], match: [] };

/** Up Next's orders (KAN-827), Live Activity's sorts that fit a queue
 *  (./activity-list.tsx): the queue's own, the default (the job the
 *  extension opens next at the top), the best match first, and companies A
 *  to Z. Each sorts the rows under each Group By heading. Clear leaves it,
 *  as an order is not a filter. */
export type QueueSort = Extract<Sort, "queue" | "match" | "company">;
export const QUEUE_SORTS: { value: QueueSort; label: string }[] = [
  { value: "queue", label: "Queue Order" },
  { value: "match", label: "Best Match" },
  { value: "company", label: "Company (A to Z)" },
];

/** The rows in `sort`'s order; the queue's own is the order they came in. */
export function sortQueue(rows: QueueRow[], sort: QueueSort) {
  return sort === "queue" ? rows : sortItems(rows, sort);
}

/** Status's options: Up Next's groups, in its order, with the glyph each
 *  row's status draws when no heading names it. */
const STATUS_OPTIONS: (FacetOption & { value: QueueGroup })[] = GROUP_ORDER.map(
  ({ id, label, Icon, ink }) => ({ value: id, label, Icon, iconClassName: ink }),
);

/** Each band with the score ring filled to its middle (MATCH_BAND_GLYPH), as
 *  Group By Match's headings draw it; Not Scored's ring is empty. */
const MATCH_OPTIONS: FacetOption[] = MATCH_KEYS.map((key) => ({
  value: key,
  label: key,
  Icon: MATCH_BAND_GLYPH[key],
}));

/** How many values are picked, for All Filters' badge. */
function pickCount(filters: QueueFilters) {
  return filters.groups.length + filters.match.length;
}

/** The rows `filters` let through, in their order. */
export function filterQueue(rows: QueueRow[], filters: QueueFilters) {
  const words = searchWords(filters.q);
  return rows.filter(
    (row) =>
      matches(`${row.role} ${row.company}`, words) &&
      (filters.groups.length === 0 || filters.groups.includes(row.group)) &&
      (filters.match.length === 0 || filters.match.includes(matchKey(row.match))),
  );
}

/** Whether anything is searched or picked, so Clear shows. */
export function isFiltered(filters: QueueFilters) {
  return filters.q !== "" || pickCount(filters) > 0;
}

export function QueueToolbar({
  rows,
  filters,
  onChange,
  sort,
  onSort,
  actions,
  selection,
}: {
  /** Every row, filtered or not: the Company options and the panel's count. */
  rows: QueueRow[];
  filters: QueueFilters;
  onChange: (filters: QueueFilters) => void;
  sort: QueueSort;
  onSort: (sort: QueueSort) => void;
  /** The search row's right end. */
  actions: ReactNode;
  /** The picked rows' bar, laid over the filter row
   *  (components/selection-bar.tsx). */
  selection?: ReactNode;
}) {
  const groupBy = useQueueGroupBy();
  const [allOpen, setAllOpen] = useState(false);
  // Clear leaves with the last pick, so its press hands focus here.
  const allButton = useRef<HTMLButtonElement>(null);
  const filtered = isFiltered(filters);

  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        {rows.length > 0 && (
          <SearchField
            id="queue-search"
            label="Search Up Next"
            placeholder="Search job or company"
            value={filters.q}
            onChange={(event) => onChange({ ...filters, q: event.target.value })}
            enterKeyHint="search"
            className={PAGE_SEARCH}
          />
        )}
        <div className="ml-auto flex flex-wrap items-center justify-end gap-2">{actions}</div>
      </div>

      {/* THE DROPDOWNS STEP OUT ONE AT A TIME, from the right, at the
          Tracker's own widths for its first three (Status from 488px of
          row, Company 640, Match 792); Sort and All Filters, which holds
          them all, stay at every width. A phone's row is Sort, All Filters
          and Table Settings. */}
      {rows.length > 0 && (
        <div className={cn("@container mt-3 flex items-center gap-2", SELECTION_ROW)}>
          {selection}
          <SortMenu value={sort} options={QUEUE_SORTS} onChange={onSort} />
          <FieldFacet
            label="Status"
            Icon={StatusIcon}
            options={STATUS_OPTIONS}
            values={filters.groups}
            onChange={(groups) => onChange({ ...filters, groups: groups as QueueGroup[] })}
            className="hidden min-w-36 @min-[30.5rem]:flex"
          />
          <FieldFacet
            label="Match"
            Icon={MatchIcon}
            options={MATCH_OPTIONS}
            values={filters.match}
            onChange={(match) => onChange({ ...filters, match })}
            className="hidden min-w-36 @min-[40rem]:flex"
          />

          {filtered && (
            <ClearFiltersButton
              className="animate-fade ml-auto shrink-0"
              onClick={() => {
                allButton.current?.focus();
                onChange(NO_QUEUE_FILTERS);
              }}
            />
          )}
          <AllFiltersButton
            ref={allButton}
            count={pickCount(filters)}
            onClick={() => setAllOpen(true)}
            className={cn("shrink-0", !filtered && "ml-auto")}
          />
          <TableSettingsMenu>
            <GroupByOptions options={QUEUE_GROUP_BY} value={groupBy} onChange={setQueueGroupBy} />
          </TableSettingsMenu>
        </div>
      )}

      <QueueAllFilters
        open={allOpen}
        onOpenChange={setAllOpen}
        rows={rows}
        filters={filters}
        onApply={onChange}
      />
    </>
  );
}

/**
 * All Filters for Up Next, in the shared panel
 * (components/all-filters-dialog.tsx): Status and Match as option chips.
 * "Show 4 Jobs" counts the draft.
 */
function QueueAllFilters({
  open,
  onOpenChange,
  rows,
  filters,
  onApply,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  rows: QueueRow[];
  filters: QueueFilters;
  onApply: (filters: QueueFilters) => void;
}) {
  return (
    <AllFiltersDialog open={open} onOpenChange={onOpenChange}>
      <PanelBody
        rows={rows}
        filters={filters}
        onApply={(next) => {
          onApply(next);
          onOpenChange(false);
        }}
      />
    </AllFiltersDialog>
  );
}

function PanelBody({
  rows,
  filters,
  onApply,
}: {
  rows: QueueRow[];
  filters: QueueFilters;
  onApply: (filters: QueueFilters) => void;
}) {
  const [draft, setDraft] = useState(filters);
  const count = filterQueue(rows, draft).length;

  /** `value` ticked or unticked, the list kept in the options' order. */
  function toggle<K extends "groups" | "match">(key: K, value: string, order: readonly string[]) {
    setDraft((d) => {
      const now = d[key] as string[];
      const next = now.includes(value) ? now.filter((v) => v !== value) : [...now, value];
      return { ...d, [key]: order.filter((v) => next.includes(v)) };
    });
  }

  return (
    <AllFiltersBody
      onClear={() => setDraft({ ...NO_QUEUE_FILTERS, q: draft.q })}
      onShow={() => onApply(draft)}
      showLabel={`Show ${count} ${count === 1 ? "Job" : "Jobs"}`}
    >
      <FilterSection Icon={StatusIcon} label="Status" first>
        {STATUS_OPTIONS.map((option) => (
          <Chip
            key={option.value}
            Icon={option.Icon}
            iconClassName={option.iconClassName}
            pressed={draft.groups.includes(option.value)}
            onClick={() =>
              toggle(
                "groups",
                option.value,
                STATUS_OPTIONS.map((o) => o.value),
              )
            }
          >
            {option.label}
          </Chip>
        ))}
      </FilterSection>

      <FilterSection Icon={MatchIcon} label="Match">
        {MATCH_KEYS.map((key) => (
          <Chip
            key={key}
            Icon={MATCH_BAND_GLYPH[key]}
            pressed={draft.match.includes(key)}
            onClick={() => toggle("match", key, MATCH_KEYS)}
          >
            {key}
          </Chip>
        ))}
      </FilterSection>
    </AllFiltersBody>
  );
}
