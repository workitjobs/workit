import type { ComponentType } from "react";

import { cn } from "./cn.ts";
import { MATCH_TIERS, matchColor, matchTier } from "./match.ts";

/**
 * A match score as a pill, on the Applications page and Auto Apply's Live
 * Activity: a small ring, then the percentage.
 *
 * The small version of the Jobs screen's match rail, coloured by the same bands
 * through `matchColor`, so a score reads the same on both screens. It used to
 * show the stage's progress in the stage's accent, which put one number on
 * every card in a column.
 *
 * A ring rather than a bar because a card in a column has no width to spare,
 * and it shares the card's ruled footer with the meta text, where a bar would
 * have to compete for the same row. The arc starts at twelve o'clock, which is what the
 * rotation is for: SVG circles begin at three.
 *
 * The ring is decorative. The band its colour stands for is spelled out for a
 * screen reader after the number.
 *
 * The figure is ink at the 12px note size, medium weight: in 11px meta grey it was
 * too hard to read for the one number a seeker scans the list for (KAN-256).
 *
 * The pill is edged in `border-surface`, as every button is (2026-11-09): it
 * opens a modal that explains the score. In `border-subtle` it read as a
 * faint smudge on a tinted card, and in the dark `border-control` as too
 * strong.
 */
const RADIUS = 5.4;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/**
 * The badge's ring on its own: a 14px circle whose arc fills to the score
 * in the band's colour, from twelve o'clock; the home hero's lit tiles
 * draw it too (KAN-923). Decorative: the caller spells out the band.
 */
export function MatchGlyph({ score, className }: { score: number; className?: string }) {
  return (
    <svg viewBox="0 0 14 14" aria-hidden="true" className={cn("size-3.5 shrink-0", className)}>
      <circle
        cx="7"
        cy="7"
        r={RADIUS}
        fill="none"
        strokeWidth="1.7"
        className="stroke-border-strong"
      />
      <circle
        cx="7"
        cy="7"
        r={RADIUS}
        fill="none"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeDasharray={CIRCUMFERENCE}
        strokeDashoffset={CIRCUMFERENCE * (1 - score / 100)}
        transform="rotate(-90 7 7)"
        style={{ stroke: matchColor(score) }}
      />
    </svg>
  );
}

/** Where a filter's option or a group heading names a match band rather than a
 *  score (Group By Match, the Match filter's dropdown and All Filters' chips):
 *  the badge's ring, filled to the middle of the band (Excellent 90, Good 72,
 *  Fair 52, Weak 20), so the bands read by how full the ring is as well as by
 *  its colour. Not Scored is the empty ring, with no arc. The user's call
 *  (2026-12-03): a dot in the band's colour said less than the ring every
 *  score already wears. */
const BAND_SCORE: Record<string, number> = {
  "Excellent Match": 90,
  "Good Match": 72,
  "Fair Match": 52,
  "Weak Match": 20,
};
type BandGlyph = ComponentType<{ className?: string }>;
function EmptyRing({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 14 14" aria-hidden="true" className={cn("size-3.5 shrink-0", className)}>
      <circle
        cx="7"
        cy="7"
        r={RADIUS}
        fill="none"
        strokeWidth="1.7"
        className="stroke-border-strong"
      />
    </svg>
  );
}
export const NOT_SCORED_BAND = "Not Scored";
export const MATCH_BAND_GLYPH: Record<string, BandGlyph> = {
  ...Object.fromEntries(
    MATCH_TIERS.map((band): [string, BandGlyph] => {
      const score = BAND_SCORE[band] ?? 50;
      const Ring = ({ className }: { className?: string }) => (
        <MatchGlyph score={score} className={className} />
      );
      Ring.displayName = `MatchBand(${band})`;
      return [band, Ring];
    }),
  ),
  [NOT_SCORED_BAND]: EmptyRing,
};

export function MatchBadge({ score }: { score: number }) {
  return (
    <span className="border-border-surface text-note text-ink inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 font-medium tabular-nums">
      <MatchGlyph score={score} />
      {score}%<span className="sr-only">, {matchTier(score)}</span>
    </span>
  );
}
