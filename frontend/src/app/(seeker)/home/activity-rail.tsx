"use client";

import { useMemo, useState, useSyncExternalStore } from "react";

import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Skeleton } from "@/components/shadcn/skeleton";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { FACT_LABEL, FACT_VALUE } from "@/components/ui/fact";
import { SectionHeading, SectionHeadingSkeleton } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";

import { SECTION_CARD } from "../field-styles";
import { localDay } from "../tracker";
import type { AppliedApplication } from "./data";
import { DayApplications } from "./day-applications";
import { Streak } from "./streak";
import { buildGrid, computeStats, dayMs, monthLabels, type Cell } from "./streak-model";

/**
 * Activity as a card of Home's
 * right rail (./rail.tsx, ./frame.tsx), after the compact activity card of
 * a dashboard the user picked: the last 13 weeks of applications as a grid
 * of days, big enough to read at a glance, with the two streaks under it.
 * Activity was a full-width card under Top Matches, a year of days with
 * four number tiles under them (./streak.tsx). That card is not gone: Past
 * Year opens it whole in a dialog, with its 3D view, its numbers and its
 * days that open their applications.
 *
 * The days are the year's own grid (./streak-model.ts, `buildGrid`), cut to
 * its last 13 weeks, so a day here has the colour it has in the year: weeks
 * run left to right, Sunday on top, today last. Each day's level is in
 * the --color-streak-* steps the year draws, an empty day in
 * --color-border-subtle. Hover or focus a day and the line under the
 * heading says what was sent that day; a filled day is a button that opens
 * that day's applications (./day-applications.tsx), as in the year. Empty
 * days are not buttons, so the keyboard stops only where there is
 * something to open.
 *
 * TODAY IS THE VIEWER'S, as in ./streak.tsx: the server counts each
 * application on its UTC day and the browser swaps in its own after
 * hydration, through useSyncExternalStore, so the two never mismatch.
 */

const WEEKS = 13;

/** Empty, then levels 1–4, as the year's canvas draws them
 *  (./streak-canvas.ts, LEVEL_TOKENS). */
const LEVEL = ["bg-border-subtle", "bg-streak-1", "bg-streak-2", "bg-streak-3", "bg-streak-4"];

/** Sunday is the grid's top row; Mon, Wed and Fri are named, as in the year. */
const WEEKDAY = ["", "Mon", "", "Wed", "", "Fri", ""];

const NUMBER = new Intl.NumberFormat("en-US");
const DAY = new Intl.DateTimeFormat("en-US", {
  weekday: "short",
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});

const applications = (n: number) => (n === 1 ? "application" : "applications");
const daysWord = (n: number) => (n === 1 ? "day" : "days");
const counted = (n: number) => (n ? `${NUMBER.format(n)} ${applications(n)}` : "No applications");

const noSubscription = () => () => {};
const pad = (n: number) => String(n).padStart(2, "0");
const localToday = () => {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};
const utcToday = () => new Date().toISOString().slice(0, 10);
const inBrowser = () => true;
const onServer = () => false;

export function ActivityRail({ applied }: { applied: AppliedApplication[] }) {
  const today = useSyncExternalStore(noSubscription, localToday, utcToday);
  const local = useSyncExternalStore(noSubscription, inBrowser, onServer);
  const model = useMemo(() => {
    const days = applied.map((app) => ({
      date: local ? localDay(app.appliedOn) : app.appliedOn.slice(0, 10),
      count: 1,
    }));
    const grid = buildGrid(days, dayMs(today));
    const from = Math.max(0, grid.weeks - WEEKS) * 7;
    const cells = grid.cells.slice(from);
    return { cells, months: monthLabels(cells, WEEKS), stats: computeStats(cells) };
  }, [applied, local, today]);

  const [active, setActive] = useState<Cell | null>(null);
  const [yearOpen, setYearOpen] = useState(false);
  // Kept after it closes, so the dialog keeps its words while it fades out.
  const [day, setDay] = useState<{ date: string; open: boolean } | null>(null);
  const dayApplications = useMemo(
    () =>
      day
        ? applied
            .filter((app) => localDay(app.appliedOn) === day.date)
            .sort((a, b) => Date.parse(a.appliedOn) - Date.parse(b.appliedOn))
        : [],
    [applied, day],
  );

  const { stats } = model;
  const line = active
    ? `${counted(active.count)} on ${DAY.format(dayMs(active.date))}`
    : `${counted(stats.total)} in the last 3 months`;

  return (
    <Card as="section" padding="none" aria-labelledby="activity" className={SECTION_CARD}>
      <div className="flex items-baseline justify-between gap-4">
        <SectionHeading id="activity">Activity</SectionHeading>
        <Button variant="section" size="section" onClick={() => setYearOpen(true)}>
          Past Year
        </Button>
      </div>
      {/* Not a live region: it changes under a passing pointer. A day's own
          button carries its count for a screen reader. */}
      <p className="text-body text-ink-meta mt-1 truncate">{line}</p>

      {/* The months over their first week, then the weekday names beside
          seven rows of days. One grid for both, so a month sits over its
          own column at any width. */}
      <div
        role="group"
        aria-label={`${counted(stats.total)} in the last 3 months`}
        className="mt-4 grid gap-[3px]"
        style={{ gridTemplateColumns: `auto repeat(${WEEKS}, minmax(0, 1fr))` }}
        onMouseLeave={() => setActive(null)}
      >
        <span aria-hidden="true" />
        {Array.from({ length: WEEKS }, (_, week) => {
          const month = model.months.find((m) => m.week === week);
          return (
            <span
              key={`m${week}`}
              aria-hidden="true"
              className="text-note text-ink-meta h-4 overflow-visible whitespace-nowrap"
            >
              {month?.label}
            </span>
          );
        })}
        {WEEKDAY.map((name, row) => (
          <Row
            key={row}
            name={name}
            cells={model.cells.filter((cell) => cell.day === row)}
            first={model.cells[0]?.week ?? 0}
            onActive={setActive}
            onOpen={(date) => setDay({ date, open: true })}
          />
        ))}
      </div>

      <dl className="border-border-subtle mt-4 grid grid-cols-2 gap-4 border-t pt-4">
        <div>
          <dt className={FACT_LABEL}>Current Streak</dt>
          <dd className={FACT_VALUE}>
            {NUMBER.format(stats.current.days)} {daysWord(stats.current.days)}
          </dd>
        </div>
        <div>
          <dt className={FACT_LABEL}>Longest Streak</dt>
          <dd className={FACT_VALUE}>
            {NUMBER.format(stats.longest.days)} {daysWord(stats.longest.days)}
          </dd>
        </div>
      </dl>

      <Dialog open={yearOpen} onOpenChange={setYearOpen}>
        <DialogContent className="sm:max-w-4xl">
          <DialogHeader>
            <DialogTitle>Your Past Year</DialogTitle>
            <DialogDescription>Every day you sent an application.</DialogDescription>
          </DialogHeader>
          <DialogBody>
            {/* Mounted only while open, so its canvas measures the dialog. */}
            {yearOpen && <Streak applied={applied} framed={false} />}
          </DialogBody>
        </DialogContent>
      </Dialog>

      {day && (
        <DayApplications
          date={day.date}
          open={day.open}
          applications={dayApplications}
          onClose={() => setDay({ ...day, open: false })}
        />
      )}
    </Card>
  );
}

/** One weekday's row: its name, then that weekday in each of the weeks.
 *  The last week may end before this weekday (today is its last day), so a
 *  row can be a day short and leaves that cell empty. */
function Row({
  name,
  cells,
  first,
  onActive,
  onOpen,
}: {
  name: string;
  cells: Cell[];
  first: number;
  onActive: (cell: Cell | null) => void;
  onOpen: (date: string) => void;
}) {
  return (
    <>
      <span aria-hidden="true" className="text-note text-ink-meta flex items-center pr-1.5">
        {name}
      </span>
      {Array.from({ length: WEEKS }, (_, i) => {
        const cell = cells.find((c) => c.week - first === i);
        if (!cell) return <span key={i} aria-hidden="true" />;
        const box = cn("aspect-square rounded-[3px]", LEVEL[cell.level]);
        const label = `${counted(cell.count)} on ${DAY.format(dayMs(cell.date))}`;
        return cell.count > 0 ? (
          <button
            key={i}
            type="button"
            aria-label={`${label}. Open them.`}
            onMouseEnter={() => onActive(cell)}
            onFocus={() => onActive(cell)}
            onBlur={() => onActive(null)}
            onClick={() => onOpen(cell.date)}
            className={cn(
              box,
              "hover:ring-ink focus-visible:ring-brand-ring cursor-pointer hover:ring-1 focus-visible:ring-2 focus-visible:outline-none",
            )}
          />
        ) : (
          <span key={i} aria-hidden="true" onMouseEnter={() => onActive(cell)} className={box} />
        );
      })}
    </>
  );
}

/** Activity while the tracker loads: the heading, its line, the grid's
 *  room and the two streaks, at their heights. */
export function ActivityRailSkeleton() {
  return (
    <Card
      as="section"
      padding="none"
      aria-label="Activity"
      aria-busy="true"
      className={SECTION_CARD}
    >
      <SectionHeadingSkeleton />
      <div aria-hidden="true">
        <div className="mt-1 flex h-5 items-center">
          <Skeleton className="h-3.5 w-48" />
        </div>
        <Skeleton className="mt-4 aspect-[2/1] w-full" />
        <div className="border-border-subtle mt-4 grid grid-cols-2 gap-4 border-t pt-4">
          {Array.from({ length: 2 }, (_, i) => (
            <div key={i} className="flex flex-col gap-1.5">
              <Skeleton className="h-3 w-24" />
              <Skeleton className="h-4 w-14" />
            </div>
          ))}
        </div>
      </div>
    </Card>
  );
}
