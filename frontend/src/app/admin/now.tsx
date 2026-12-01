import {
  CheckCircleIcon,
  MinusCircleIcon,
  WarningCircleIcon,
  WarningIcon,
} from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { FIRST_SECTION_TARGET } from "./pages";

/**
 * How every admin page opens (KAN-953's look, shared in KAN-1010): the
 * page's answer in one line (a glyph, a title, a reason), then a row of
 * labelled numbers on the page's ground, with no box, the first of them
 * leading. An admin reads this row and may stop there.
 */

/**
 * A page's state. Red is a failure only; `none` (grey) is a state that is
 * by design or has nothing to say: no readings yet, a worker not scheduled.
 * Scrape Health's unscheduled worker was a red "Not Running" card until
 * KAN-1010, an alarm on every visit for a state nobody had to fix.
 */
export type Level = "red" | "amber" | "green" | "none";

/** Each level's glyph and chip. The glyph and the title say the level, so it is never colour alone. */
const LEVELS: Record<Level, { Icon: typeof WarningIcon; chip: string }> = {
  red: { Icon: WarningIcon, chip: "bg-danger-tint text-danger" },
  amber: { Icon: WarningCircleIcon, chip: "bg-warning-tint text-warning" },
  green: { Icon: CheckCircleIcon, chip: "bg-positive-tint text-positive-ink" },
  none: { Icon: MinusCircleIcon, chip: "bg-well text-ink-meta" },
};

/** The page's answer and its numbers, the first section of the page. */
export function Now({
  id,
  level,
  title,
  reason,
  children,
  facts,
}: {
  /** The section's id, from `./pages.ts`. */
  id: string;
  /**
   * The page's state, drawn as a glyph before the title. A page with no
   * rule for its state (Fill Health has no threshold yet) leaves it out
   * and draws no glyph, rather than a green it cannot back.
   */
  level?: Level;
  title: string;
  reason: string;
  /** The numbers, as `Figure`s; none for a page with nothing to count yet. */
  children?: ReactNode;
  /**
   * Quieter facts under the numbers, a label and its value at body size,
   * for what an admin checks only when the numbers look wrong (Scrape
   * Health's queue): never a second row of figures.
   */
  facts?: { label: string; value: string }[];
}) {
  const look = level && LEVELS[level];
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={FIRST_SECTION_TARGET}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {look && (
          <span
            className={cn(
              "flex size-8 shrink-0 items-center justify-center rounded-full",
              look.chip,
            )}
          >
            <look.Icon size={18} weight="fill" aria-hidden />
          </span>
        )}
        <h2 id={`${id}-title`} className="text-title text-ink">
          {title}
        </h2>
        <p className="text-body text-ink-muted">{reason}</p>
      </div>
      {children && (
        <dl className="mt-6 grid grid-cols-2 gap-x-8 gap-y-6 @3xl/main:grid-cols-4">{children}</dl>
      )}
      {facts && (
        <dl className="text-body border-border-subtle mt-6 flex flex-wrap gap-x-6 gap-y-2 border-t pt-4">
          {facts.map((f) => (
            <div key={f.label} className="flex gap-1.5">
              <dt className="text-ink-meta">{f.label}</dt>
              <dd className="text-ink font-medium tabular-nums">{f.value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

/**
 * One number of the row: its label over the figure, a rule at its left from
 * the second on. The lead is `text-hero` (40px) and the rest `text-heading`
 * (26px): at 40px beside 36px the four read as equal, so the lead did not
 * lead. Each is a subgrid over the row's two tracks, labels in one and
 * figures in the other, so figures of two sizes sit on one baseline.
 */
export function Figure({
  label,
  value,
  unit,
  lead = false,
}: {
  label: string;
  value: string;
  /** Body text beside the figure: "of 100", "s". */
  unit?: string;
  lead?: boolean;
}) {
  return (
    <div className="@3xl/main:border-border-surface row-span-2 grid grid-rows-subgrid gap-y-1 @3xl/main:border-l @3xl/main:pl-8 @3xl/main:first:border-l-0 @3xl/main:first:pl-0">
      <dt className="text-label text-ink-meta">{label}</dt>
      <dd className="flex items-baseline gap-1.5 self-baseline">
        <span
          className={cn("text-ink font-medium tabular-nums", lead ? "text-hero" : "text-heading")}
        >
          {value}
        </span>
        {unit && <span className="text-body text-ink-muted">{unit}</span>}
      </dd>
    </div>
  );
}
