"use client";

import type { ComponentType, ReactNode } from "react";

import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "./dialog.tsx";
import { Skeleton } from "./skeleton.tsx";
import { Button } from "./button.tsx";

/**
 * The All Filters panel (2026-11-11), one frame for every page that has
 * one: the Jobs page's (jobs/all-filters.tsx, KAN-823), the Tracker's
 * (applications/field-filters.tsx), Auto Apply's Up Next
 * (auto-apply/queue-filters.tsx) and Documents' resumes
 * (resumes/resume-filters.tsx), opened by `AllFiltersButton`
 * (components/filter-actions.tsx). The Jobs page drew a copy of its own
 * until KAN-823.
 *
 * A dialog titled All Filters over a scrolling column of `FilterSection`s
 * and a foot with Clear All and "Show 12 Applications". The picks are a
 * draft until Show, which counts it; closing drops it. `children` mounts
 * only while the dialog is open, so the caller's draft (its state) starts
 * from the table's picks at each opening. A panel whose options load
 * (the Jobs page's places and roles) shows `AllFiltersSkeleton` meanwhile.
 */
export function AllFiltersDialog({
  open,
  onOpenChange,
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: ReactNode;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[min(44rem,calc(100dvh-2rem))] sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>All Filters</DialogTitle>
        </DialogHeader>
        {open && children}
      </DialogContent>
    </Dialog>
  );
}

/** Clear All at the left and Show at the right, on a phone too. */
const FOOT = "flex-row items-center justify-between sm:justify-between";

/** The panel's sections, then its foot: Clear All on the left, Show on the
 *  right with the draft's count ("Show 4 Jobs"). */
export function AllFiltersBody({
  children,
  onClear,
  onShow,
  showLabel,
}: {
  children: ReactNode;
  onClear: () => void;
  onShow: () => void;
  showLabel: string;
}) {
  return (
    <>
      <DialogBody data-panel-scroll className="gap-6">
        {children}
      </DialogBody>
      <DialogFooter className={FOOT}>
        <Button variant="ghost" onClick={onClear}>
          Clear All
        </Button>
        <Button onClick={onShow}>{showLabel}</Button>
      </DialogFooter>
    </>
  );
}

/** The panel's body while its options load (KAN-823; it was the line
 *  "Loading the filters…"): `sections` sections as bars, each a glyph and
 *  name over a row of chips, then the foot's two buttons, at the heights of
 *  what replaces them. The dialog's title stays real. */
export function AllFiltersSkeleton({ sections }: { sections: number }) {
  return (
    <div role="status" className="flex min-h-0 flex-auto flex-col gap-5">
      <span className="sr-only">Loading the filters</span>
      <DialogBody aria-hidden="true" className="gap-6 overflow-hidden">
        {Array.from({ length: sections }, (_, i) => (
          <div key={i}>
            <div className="mb-2.5 flex h-5 items-center gap-2">
              <Skeleton className="size-4 shrink-0" />
              <Skeleton className="h-3.5 w-28" />
            </div>
            <div className="flex flex-wrap gap-2">
              <Skeleton className="h-9 w-24 rounded-full" />
              <Skeleton className="h-9 w-28 rounded-full" />
              <Skeleton className="h-9 w-20 rounded-full" />
            </div>
          </div>
        ))}
      </DialogBody>
      <DialogFooter aria-hidden="true" className={FOOT}>
        <Skeleton className="h-[2.625rem] w-20" />
        <Skeleton className="h-[2.625rem] w-28" />
      </DialogFooter>
    </div>
  );
}

/** One field's section: its glyph and name over its options (chips or a
 *  search picker). Space sets it apart from the next (KAN-1138), not a rule:
 *  sections side by side go in a grid with the body's own `gap-6`. */
export function FilterSection({
  Icon,
  label,
  children,
}: {
  Icon: ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  label: string;
  children: ReactNode;
}) {
  return (
    <section>
      <h3 className="text-body text-ink mb-2.5 flex items-center gap-2 font-semibold">
        <Icon aria-hidden className="text-ink-meta size-4 shrink-0" />
        {label}
      </h3>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </section>
  );
}
