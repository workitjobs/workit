import {
  CheckCircleIcon,
  CircleDashedIcon,
  WarningCircleIcon,
  WarningIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType, CSSProperties } from "react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/cn";

import { HelpTip } from "./help-tip";
import { FIRST_SECTION_TARGET } from "./pages";

/**
 * How every admin page opens (KAN-1010): one summary card. The page's
 * answer in one line (a glyph, a title, a reason), then four numbers in
 * cells ruled apart, then, where a page has them, its facts in two
 * columns. An admin reads this card and may stop there.
 *
 * It was a row on the page's ground with no box (KAN-953), its first
 * number at 40px beside three at 26px, and six facts in a line of text.
 * The user found it loose text in no consistent size, the near-white ground
 * under it ugly, and the facts hard to find (2026-12-01). Two directions
 * were drawn on Scrape Health, and the user picked this one: a white
 * ground, every card flat on its hairline, the numbers in one card.
 *
 * EVERY NUMBER IS ONE SIZE, `text-heading` (26px), the page title's. The
 * first leads by its place, never by its size: a 40px figure in a row of
 * 26px ones read as a mistake. EVERY NUMBER AND FACT HAS A GLYPH before
 * its label, so the eye finds one by its shape.
 */

/**
 * A page's state. Red is a failure only; `none` (grey) is a state that is
 * by design or has nothing to say: no readings yet, a worker not scheduled.
 * Scrape Health's unscheduled worker was a red "Not Running" card until
 * KAN-1010, an alarm on every visit for a state nobody had to fix.
 */
export type Level = "red" | "amber" | "green" | "none";

type Glyph = ComponentType<{
  size?: number;
  className?: string;
  weight?: "fill" | "regular";
  "aria-hidden"?: boolean;
}>;

/**
 * Each level's glyph and chip. The glyph and the title say the level, so it
 * is never colour alone. `none` is an empty dashed ring, drawn in outline:
 * nothing to report. It was a filled minus-circle, which zoomed in read as
 * a dark bullet, or as "remove". A page whose grey state has a better glyph
 * passes it (`icon`: Scrape Health's Not Scheduled is a pause).
 */
const LEVELS: Record<Level, { Icon: Glyph; chip: string; weight: "fill" | "regular" }> = {
  red: { Icon: WarningIcon, chip: "bg-danger-tint text-danger", weight: "fill" },
  amber: { Icon: WarningCircleIcon, chip: "bg-warning-tint text-warning", weight: "fill" },
  green: { Icon: CheckCircleIcon, chip: "bg-positive-tint text-positive-ink", weight: "fill" },
  none: { Icon: CircleDashedIcon, chip: "bg-well text-ink-meta", weight: "regular" },
};

/** One of the card's numbers: its glyph and label over the figure. */
export type SummaryFigure = {
  label: string;
  value: string;
  /** Body text beside the figure: "of 100", "633 reads". It never breaks inside. */
  unit?: string;
  Icon: Glyph;
  /** Draws the glyph red: a count of failures that has some. */
  danger?: boolean;
  /** What the number means, behind a "?" after its label. */
  help?: string;
};

/** One of the card's facts: a glyph, the label, and the value at the column's end. */
export type SummaryFact = { label: string; value: string; Icon: Glyph };

export function Summary({
  id,
  level,
  icon,
  title,
  reason,
  figures,
  facts,
}: {
  /** The section's id, from `./pages.ts`. */
  id: string;
  /**
   * The page's state, drawn as a glyph before the title. A page with no
   * rule for its state (Fill Health, Fill Reports) leaves it out and draws
   * no glyph, rather than a green it cannot back.
   */
  level?: Level;
  /** A glyph in place of the level's own, for a state it names better (a pause). */
  icon?: Glyph;
  title: string;
  reason: string;
  /** Four, ruled into cells; none when the page has nothing to count yet. */
  figures?: SummaryFigure[];
  /** The page's facts now, which an admin reads only when the numbers look wrong. */
  facts?: SummaryFact[];
}) {
  return (
    <Card
      as="section"
      padding="none"
      elevated={false}
      id={id}
      aria-labelledby={`${id}-title`}
      className={FIRST_SECTION_TARGET}
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-5 py-4">
        {level && <StateGlyph level={level} icon={icon} />}
        <h2 id={`${id}-title`} className="text-title text-ink">
          {title}
        </h2>
        <p className="text-body text-ink-muted">{reason}</p>
      </div>

      {figures && figures.length > 0 && (
        // A rule left of each cell but the first in its row, and over the second row
        // where a phone has two.
        <dl className="border-border-subtle *:border-border-subtle grid grid-cols-2 border-t @3xl/main:grid-cols-4 @3xl/main:[&>*:not(:first-child)]:border-l @max-3xl/main:[&>*:nth-child(even)]:border-l @max-3xl/main:[&>*:nth-child(n+3)]:border-t">
          {figures.map(({ label, value, unit, Icon, danger, help }) => (
            <div key={label} className="min-w-0 px-5 py-4">
              <dt className="text-label text-ink-meta flex items-center gap-2">
                <Icon
                  size={16}
                  aria-hidden
                  className={cn("size-4 shrink-0", danger && "text-danger")}
                />
                {label}
                {help && <HelpTip about={label} text={help} />}
              </dt>
              <dd className="mt-2 flex flex-wrap items-baseline gap-x-1.5">
                <span className="text-heading text-ink font-medium tabular-nums">{value}</span>
                {unit && <span className="text-body text-ink-muted whitespace-nowrap">{unit}</span>}
              </dd>
            </div>
          ))}
        </dl>
      )}

      {facts && facts.length > 0 && (
        // Two columns, so the second starts under the third number (four cells, two
        // columns). Filled down, so a page lists its facts by kind, a column each.
        <dl
          className="text-body border-border-subtle grid gap-x-10 gap-y-3 border-t px-5 py-4 @xl/main:grid-flow-col @xl/main:grid-cols-2 @xl/main:grid-rows-[repeat(var(--rows),auto)]"
          style={{ "--rows": Math.ceil(facts.length / 2) } as CSSProperties}
        >
          {facts.map(({ label, value, Icon }) => (
            <div key={label} className="flex items-center gap-2.5">
              <Icon size={16} aria-hidden className="text-ink-meta size-4 shrink-0" />
              <dt className="text-ink-meta min-w-0 flex-1">{label}</dt>
              <dd className="text-ink font-medium tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </Card>
  );
}

/** A level's glyph in its round chip, or the page's own glyph for it (`icon`). */
export function StateGlyph({ level, icon: Icon }: { level: Level; icon?: Glyph }) {
  const look = LEVELS[level];
  return (
    <span
      className={cn("flex size-8 shrink-0 items-center justify-center rounded-full", look.chip)}
    >
      {Icon ? (
        <Icon size={18} weight="fill" aria-hidden />
      ) : (
        <look.Icon size={18} weight={look.weight} aria-hidden />
      )}
    </span>
  );
}
