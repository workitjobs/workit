import type { CSSProperties } from "react";

import { cn } from "@/lib/cn";
import { matchColor } from "@/lib/match";

import "./matching.css";
import { Act } from "./scene";

/** The app's match ring (`(seeker)/jobs/match-rail.tsx`) with its number,
 *  counting up together: to each step's score in turn, in that score's own
 *  colour. One step or three (`.match-count` in matching.css). `className`
 *  gives its size. */
export function MatchRing({
  steps,
  waits,
  className,
}: {
  steps: { at: number; score: number }[];
  /** No number until it starts: a "0%" that stands for seconds reads as the
   *  score. */
  waits?: boolean;
  className: string;
}) {
  const { score } = steps[steps.length - 1];
  const vars = Object.fromEntries(
    steps.flatMap(({ at, score }, i) => [
      [`--at-${i}`, `${at}s`],
      [`--to-${i}`, score],
      [`--tone-${i}`, matchColor(score)],
    ]),
  );
  return (
    <div
      className={cn("match-count relative shrink-0", steps.length === 1 && "match-once", className)}
      style={
        {
          ...vars,
          "--count": score,
          stroke: matchColor(score),
          strokeDasharray: `${score} 100`,
        } as CSSProperties
      }
    >
      <svg viewBox="0 0 64 64" className="size-full -rotate-90">
        <circle {...RING} strokeDasharray="none" className="stroke-border-strong" />
        <circle {...RING} strokeLinecap="round" pathLength={100} />
      </svg>
      <Act
        shown={!waits}
        at={steps[0].at}
        length={0.15}
        className="absolute inset-0 grid place-items-center"
      >
        <span className="text-[1.5em] leading-none font-semibold tabular-nums">
          <span className="match-count-number" />
          <span className="text-ink-meta text-[0.6em] font-normal">%</span>
        </span>
      </Act>
    </div>
  );
}
const RING = { cx: 32, cy: 32, r: 29, fill: "none", strokeWidth: 6 };
