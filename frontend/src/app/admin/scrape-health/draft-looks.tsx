import {
  BriefcaseIcon,
  ClockCounterClockwiseIcon,
  CloudArrowDownIcon,
  HandGrabbingIcon,
  HourglassIcon,
  MoonIcon,
  PauseIcon,
  QueueIcon,
  TrayArrowDownIcon,
  WarningIcon,
  XCircleIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType } from "react";

import { StatTile } from "@/components/stat-tile";
import { Card } from "@/components/ui/card";
import { SegmentedLinks } from "@/components/ui/segmented-control";
import { cn } from "@/lib/cn";
import type { ScrapeHealth } from "@/lib/fill-health";
import type { Status } from "@/lib/scrape-status";

import { count } from "../format";
import { StateGlyph } from "../now";
import { FIRST_SECTION_TARGET, SCRAPE_SECTIONS } from "../pages";
import { factsOf, percent, sumsOf } from "./status-line";

/**
 * DRAFT, KAN-1010 (2026-12-01): two directions for how the admin pages open
 * and what they stand on, drawn on the real Scrape Health page for the
 * user's pick, with `?look=a` or `?look=b`; with neither, the page as it
 * is. The pick keeps one, moves it to every admin page and deletes this
 * file and the switch.
 *
 * A: a real grey ground (`bg-well`), the status in a card with the queue's
 *    facts under it, each with a glyph, then Home's own `StatTile`s with
 *    their glyph chips, every figure at one size (36px, Home's).
 * B: a white ground, every card on its hairline with no shadow, and the
 *    status, the four numbers (26px, the title's size) and the facts in
 *    one summary card, ruled into cells.
 */
export type Look = "now" | "a" | "b";

export function lookOf(value: string | string[] | undefined): Look {
  return value === "a" || value === "b" ? value : "now";
}

/** What each look's page stands on. B also lays every tile card flat on a hairline. */
export const GROUND: Record<Look, string> = {
  now: "",
  a: "bg-well",
  b: "bg-panel [&_.shadow-tile]:border-border-surface [&_.shadow-tile]:border [&_.shadow-tile]:shadow-none",
};

type Glyph = ComponentType<{ size?: number; className?: string; "aria-hidden"?: boolean }>;

/** The queue's facts with a glyph each, so the eye finds one by its shape. */
function factRows(data: ScrapeHealth): { label: string; value: string; Icon: Glyph }[] {
  const f = factsOf(data);
  return [
    { label: "Last Import", value: f.lastImport, Icon: TrayArrowDownIcon },
    { label: "Stale Boards", value: f.stale, Icon: ClockCounterClockwiseIcon },
    { label: "Resting Boards", value: f.resting, Icon: MoonIcon },
    { label: "Tasks Pending", value: f.pending, Icon: QueueIcon },
    { label: "Tasks Claimed", value: f.claimed, Icon: HandGrabbingIcon },
    { label: "Oldest Pending Task", value: f.oldest, Icon: HourglassIcon },
  ];
}

/** The facts as columns: a glyph, the label, and the value at the column's end. */
function Facts({ data, className }: { data: ScrapeHealth; className?: string }) {
  return (
    <dl
      className={cn(
        // Two columns, so the second starts under the third number: three over four
        // numbers lined up with nothing. Filled down, so the boards' facts are the left
        // column and the tasks' the right, where across they alternated.
        "text-body grid gap-y-3 @xl/main:grid-flow-col @xl/main:grid-cols-2 @xl/main:grid-rows-3",
        className,
      )}
    >
      {factRows(data).map(({ label, value, Icon }) => (
        <div key={label} className="flex items-center gap-2.5">
          <Icon size={16} aria-hidden className="text-ink-meta shrink-0" />
          <dt className="text-ink-meta min-w-0 flex-1">{label}</dt>
          <dd className="text-ink font-medium tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The status line: its glyph, its title and its reason, in one row. */
function Head({ status }: { status: Status }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <StateGlyph level={status.level} icon={status.level === "none" ? PauseIcon : undefined} />
      <h2 id="status-title" className="text-title text-ink">
        {status.title}
      </h2>
      <p className="text-body text-ink-muted">{status.reason}</p>
    </div>
  );
}

/** A tile's chip: red where it counts failures and there are some, else grey. */
const failing = (n: number) => (n > 0 ? "bg-danger-tint text-danger" : undefined);

/** Direction A: the status card with its facts, then Home's four stat tiles. */
export function OpeningA({ status, data }: { status: Status; data: ScrapeHealth }) {
  const { done, failed, newJobs } = sumsOf(data);
  return (
    <section
      id={SCRAPE_SECTIONS.status.id}
      aria-labelledby="status-title"
      className={cn("flex flex-col gap-4", FIRST_SECTION_TARGET)}
    >
      <Card tone="tile" padding="none">
        <div className="px-5 py-4">
          <Head status={status} />
        </div>
        <Facts data={data} className="border-border-subtle gap-x-14 border-t px-5 py-4" />
      </Card>
      <div className="grid grid-cols-2 gap-4 *:min-w-0 @4xl/main:grid-cols-4">
        <StatTile
          label="Failure Rate"
          Icon={XCircleIcon}
          tone={failing(failed)}
          value={percent(failed, done + failed)}
          unit={`${count(failed)} reads`}
        />
        <StatTile
          label="Reads Done"
          Icon={CloudArrowDownIcon}
          tone="bg-kpi-applied-chip text-kpi-applied"
          // Whole, as words: as a number the tile counts it up and shortens it ("31.9K")
          // beside 4,005 in full.
          value={count(done)}
        />
        <StatTile
          label="New Jobs Seen"
          Icon={BriefcaseIcon}
          tone="bg-kpi-match-chip text-kpi-match"
          value={count(newJobs)}
        />
        <StatTile
          label="Failing Boards"
          Icon={WarningIcon}
          tone={failing(data.boards.failing)}
          value={count(data.boards.failing)}
          unit={`of ${count(data.boards.boards)}`}
        />
      </div>
    </section>
  );
}

/** One of B's four cells: a glyph and its label over the figure. */
function Cell({
  label,
  value,
  unit,
  Icon,
  danger = false,
}: {
  label: string;
  value: string;
  unit?: string;
  Icon: Glyph;
  danger?: boolean;
}) {
  return (
    <div className="min-w-0 px-5 py-4">
      <dt className="text-label text-ink-meta flex items-center gap-2">
        <Icon size={16} aria-hidden className={cn("shrink-0", danger && "text-danger")} />
        {label}
      </dt>
      <dd className="mt-2 flex flex-wrap items-baseline gap-x-1.5">
        <span className="text-heading text-ink font-medium tabular-nums">{value}</span>
        {unit && <span className="text-body text-ink-muted whitespace-nowrap">{unit}</span>}
      </dd>
    </div>
  );
}

/** Direction B: one summary card, the status over four cells over the facts. */
export function OpeningB({ status, data }: { status: Status; data: ScrapeHealth }) {
  const { done, failed, newJobs } = sumsOf(data);
  return (
    <Card
      as="section"
      padding="none"
      id={SCRAPE_SECTIONS.status.id}
      aria-labelledby="status-title"
      className={FIRST_SECTION_TARGET}
    >
      <div className="px-5 py-4">
        <Head status={status} />
      </div>
      {/* Ruled into cells: a rule left of each but the first in its row, and over the
          second row where there are two. */}
      <dl className="border-border-subtle *:border-border-subtle grid grid-cols-2 border-t @3xl/main:grid-cols-4 @3xl/main:[&>*:not(:first-child)]:border-l @max-3xl/main:[&>*:nth-child(even)]:border-l @max-3xl/main:[&>*:nth-child(n+3)]:border-t">
        <Cell
          label="Failure Rate"
          Icon={XCircleIcon}
          danger={failed > 0}
          value={percent(failed, done + failed)}
          unit={`${count(failed)} reads`}
        />
        <Cell label="Reads Done" Icon={CloudArrowDownIcon} value={count(done)} />
        <Cell label="New Jobs Seen" Icon={BriefcaseIcon} value={count(newJobs)} />
        <Cell
          label="Failing Boards"
          Icon={WarningIcon}
          danger={data.boards.failing > 0}
          value={count(data.boards.failing)}
          unit={`of ${count(data.boards.boards)}`}
        />
      </dl>
      <Facts data={data} className="border-border-subtle gap-x-10 border-t px-5 py-4" />
    </Card>
  );
}

/** The draft's switch, fixed at the window's foot, so the two looks swap in place. */
export function LookSwitch({ look, days }: { look: Look; days: number }) {
  const href = (to: Look) => `?days=${days}${to === "now" ? "" : `&look=${to}`}`;
  return (
    <div className="bg-panel border-border-surface shadow-lift fixed right-6 bottom-6 z-40 flex items-center gap-3 rounded-full border py-1.5 pr-1.5 pl-4">
      <span className="text-label text-ink-meta">Draft</span>
      <SegmentedLinks
        label="Admin Look"
        value={look}
        options={[
          { value: "now", label: "Current", href: href("now") },
          { value: "a", label: "A: Tiles", href: href("a") },
          { value: "b", label: "B: One Card", href: href("b") },
        ]}
      />
    </div>
  );
}
