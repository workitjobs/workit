/**
 * What a match score is called, and what colour says so at a glance.
 *
 * Lives here rather than in (seeker)/jobs/data.ts, where it started: the
 * applications board's match badge became its second caller, and the point of
 * one scale is that a score reads the same on both screens.
 *
 * Bands rather than a bare percentage because a number alone invites a reading
 * it has not earned — 76 and 74 are not two different things. The thresholds
 * are a placeholder: whoever owns the matching model sets the real ones, and
 * the labels are the only place the screen states them.
 *
 * Four bands, the `--color-match-*` tokens in globals.css: red for Weak,
 * orange for Fair, yellow for Good and green for Excellent, so a score says
 * good or bad at a glance (KAN-518). They
 * were one magenta ramp until then, picked so a score shared no hue with a
 * stage, but a pink ring said nothing about the fit: the user wanted the
 * colours everyone reads without a legend. So an Offer card can draw two greens;
 * the ring's shape and number keep it apart from the stage's chip. The tokens'
 * note measures every step on white and on the rail's well. Weak drew in
 * neutral ink for a day (KAN-569), since with placeholder thresholds nearly
 * every job scores Weak; the bands came back on 2026-11-03, because a black
 * ring read as a fault rather than a score.
 *
 * The colour only ever paints a stroke, a bar or a glyph. The tier's
 * words are ink-muted wherever they are printed (see `MatchRail`), so no step
 * has to pass as text.
 *
 * Fair Match (40 to 64) is back as its own band (2026-11-10). It folded
 * into Weak, since below Good is all "don't count on this one", but with
 * these placeholder cut-offs nearly every job scores in the 50s, and Weak
 * at 0 to 64 drew a red ring on every card in the feed. Red now says what
 * it should: a poor fit, under 40.
 *
 * Four bands, not five (2026-11-10, the user's call): Strong Match (80 to
 * 89) and Excellent Match (90 up) merged into Excellent Match from 80. Two
 * greens a step apart, and two names for "apply to this one", read as
 * clutter. Home's count of them is Excellent Matches.
 */
const TIERS = [
  { min: 80, label: "Excellent Match", band: "Excellent", color: "var(--color-match-excellent)" },
  { min: 65, label: "Good Match", band: "Good", color: "var(--color-match-good)" },
  { min: 40, label: "Fair Match", band: "Fair", color: "var(--color-match-fair)" },
  { min: 0, label: "Weak Match", band: "Weak", color: "var(--color-match-weak)" },
] as const;

/** The bands' names, best first: Up Next's Group By Match and its Match
 *  filter list them (auto-apply/queue-table.tsx). */
export const MATCH_TIERS = TIERS.map(({ label }) => label);

function tierFor(score: number) {
  return TIERS.find((tier) => score >= tier.min) ?? TIERS[TIERS.length - 1];
}

export function matchTier(score: number) {
  return tierFor(score).label;
}

/** The tier's band alone ("Excellent"), where a ring beside it already says
 *  it is a match: the split view's list card, whose 88px tile "Excellent
 *  Match" (92px at 12px semibold) ran past (2026-12-13). */
export function matchBand(score: number) {
  return tierFor(score).band;
}

/** The colour a match's ring, the match badge and the company Dashboard's
 *  match bar draw in, as a `var()` reference for an inline style or an SVG
 *  stroke. See the note on `TIERS`. */
export function matchColor(score: number) {
  return tierFor(score).color;
}
