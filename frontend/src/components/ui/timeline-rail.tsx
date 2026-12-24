import type { ComponentProps, CSSProperties, ReactNode } from "react";

import { cn } from "@/lib/cn";

/**
 * A vertical timeline's line (KAN-1129): one 2px rule down a list, drawn by
 * the list itself, through the centre of its dots. It draws itself down once
 * as the list arrives (`animate-draw-y`, from `startDelay`), and at once with
 * reduced motion (globals.css). Two lists draw it: an application's timeline
 * (`applications/timeline.tsx`) and the Experiences page's dated sections
 * (`experiences/timeline-entry.tsx`). A third vertical timeline uses this,
 * never a copy of its classes.
 *
 * The line starts `top` below the list's top and stops `bottom` above its
 * foot, and runs down the centre of a dot column `dot` wide at the list's
 * left edge: an application's 20px dots, or Experiences' 18px column under
 * its heading's glyph. Each value is a length, set as a custom property,
 * since an inline style cannot reach `::before`.
 */
export function TimelineRail({
  startDelay = 0,
  dot = "20px",
  top = "10px",
  bottom = "10px",
  className,
  style,
  children,
  ...rest
}: ComponentProps<"ol"> & {
  /** When the line starts to draw, in ms: with the list's first item. */
  startDelay?: number;
  /** The width of the dot column the line runs through. */
  dot?: string;
  /** Where the line starts, from the list's top: the first dot's centre. */
  top?: string;
  /** Where the line stops, from the list's foot. */
  bottom?: string;
  children: ReactNode;
}) {
  return (
    <ol
      {...rest}
      className={cn(
        "before:bg-border before:animate-draw-y relative before:absolute before:top-(--rail-top) before:bottom-(--rail-bottom) before:left-[calc(var(--rail-dot)/2_-_1px)] before:w-0.5 before:origin-top before:content-[''] before:[animation-delay:var(--rail-delay)]",
        className,
      )}
      style={
        {
          "--rail-delay": `${startDelay}ms`,
          "--rail-dot": dot,
          "--rail-top": top,
          "--rail-bottom": bottom,
          ...style,
        } as CSSProperties
      }
    >
      {children}
    </ol>
  );
}

/**
 * A dot on a timeline's line: a circle in the dot column, its centre on the
 * line. `className` gives its look (a ring, a fill); `children` a glyph in
 * it. A dot hides the line behind it, so a ring needs a fill (`bg-panel`).
 */
export function TimelineDot({ className, children }: { className?: string; children?: ReactNode }) {
  return (
    <span
      aria-hidden="true"
      className={cn("relative flex shrink-0 items-center justify-center rounded-full", className)}
    >
      {children}
    </span>
  );
}
