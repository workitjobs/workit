"use client";

import { useId } from "react";

import { ChevronLeftIcon, ChevronRightIcon } from "@/components/icons";
import { IconButton } from "@/components/ui/icon-button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { TEXT } from "@/components/ui/text-roles";

import { count } from "./format";

/** The page sizes an admin table offers. */
export const PAGE_SIZES = [10, 25, 50, 100] as const;

/** The rows of `rows` that page `page` of `size` shows. */
export function pageOf<T>(rows: readonly T[], page: number, size: number): T[] {
  return rows.slice(page * size, page * size + size);
}

/**
 * An admin table's foot (KAN-439, 2026-12-09, the user's ask): how many rows
 * a page shows, which rows these are of how many, and the way to the page
 * before and after. It replaced See More, which grew the card by 75 rows at
 * once.
 *
 * No table on the website had pages yet: the Tracker, Up Next and Documents
 * show every row in a box that scrolls. So this is built from the website's
 * own parts, the select (ui/select.tsx) and the row-sized glyph button
 * (`IconButton place="row"`), in the Tracker's type (`TEXT.columnHeader`'s
 * size and grey), and it belongs beside the shared table parts once a
 * second table needs it.
 *
 * The arrows carry no tooltip: a Previous or a Next arrow is read on sight
 * (shared-ui/tip.tsx). The count is a live region, so a screen reader hears
 * the new rows' numbers after a page turn.
 */
export function TablePages({
  page,
  size,
  total,
  onPage,
  onSize,
}: {
  /** Counted from 0. */
  page: number;
  size: number;
  total: number;
  onPage: (page: number) => void;
  /** A new size starts again at the first page. */
  onSize: (size: number) => void;
}) {
  const label = useId();
  const last = Math.max(0, Math.ceil(total / size) - 1);
  const from = total === 0 ? 0 : page * size + 1;
  const to = Math.min(total, (page + 1) * size);
  return (
    <div className="border-border-subtle flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t px-4 py-2">
      <div className="flex items-center gap-2">
        <span id={label} className={TEXT.columnHeader}>
          Rows per Page
        </span>
        <Select value={String(size)} onValueChange={(value) => onSize(Number(value))}>
          <SelectTrigger size="sm" aria-labelledby={label} className="text-note text-ink min-w-16">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {PAGE_SIZES.map((n) => (
              <SelectItem key={n} value={String(n)}>
                {n}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div className="flex items-center gap-2">
        <p className={`${TEXT.columnHeader} tabular-nums`} aria-live="polite">
          {count(from)}–{count(to)} of {count(total)}
        </p>
        <IconButton
          label="Previous Page"
          tooltip={false}
          place="row"
          disabled={page === 0}
          onClick={() => onPage(page - 1)}
        >
          <ChevronLeftIcon />
        </IconButton>
        <IconButton
          label="Next Page"
          tooltip={false}
          place="row"
          disabled={page >= last}
          onClick={() => onPage(page + 1)}
        >
          <ChevronRightIcon />
        </IconButton>
      </div>
    </div>
  );
}
