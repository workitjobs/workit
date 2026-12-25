import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { RESUME_FACE } from "../../resume-face";

/** A resume page as WorkIt prints it (Jake's Resume), in the pictures'
 *  em. Each row's height is a number, so a picture can move a line by
 *  exactly the lines it passes. */

export function Sheet({
  face = RESUME_FACE,
  className,
  children,
}: {
  face?: string;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <div
      className={cn("absolute bg-white lining-nums", className)}
      style={{ fontFamily: face, boxShadow: "0 0 0 1px rgb(15 23 42 / 0.09)" }}
    >
      {children}
    </div>
  );
}

export function PageSection({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-[1.35em] items-end border-b border-slate-900/70">
      <span className="text-[0.82em] leading-[1.25] [font-variant-caps:small-caps]">
        {children}
      </span>
    </div>
  );
}

/** A line of the page as a pill, `w` in the page's em. **What a resume says
 *  is drawn as pills in every picture** (the user, 2026-12-24): the page is
 *  read as a shape, with only its name and headings in words. */
export function Line({ w, strong, tone }: { w: number; strong?: boolean; tone?: string }) {
  return (
    <span
      className={cn(
        "tool-line block shrink-0 origin-left rounded-full",
        strong ? "h-[0.42em] bg-slate-400" : "h-[0.34em] bg-slate-300",
        tone,
      )}
      style={{ width: `${w}em` }}
    />
  );
}

export function LineRow({
  left,
  right,
  strong,
  h = 0.8,
}: {
  left: number;
  right?: number;
  strong?: boolean;
  h?: number;
}) {
  return (
    <div className="flex items-center justify-between" style={{ height: `${h}em` }}>
      <Line w={left} strong={strong} />
      {right && <Line w={right} tone="origin-right" />}
    </div>
  );
}

/** `tone` colours a line the picture is about. */
export function LineBullet({ w, h = 0.75, tone }: { w: number; h?: number; tone?: string }) {
  return (
    <div className="flex items-center gap-[0.45em] pl-[0.6em]" style={{ height: `${h}em` }}>
      <span className={cn("size-[0.26em] rounded-full bg-slate-400", tone)} />
      <Line w={w} tone={tone} />
    </div>
  );
}

/** The name in words over a line of contact details. */
export function LineName({ name, h = 2.6 }: { name: string; h?: number }) {
  return (
    <div
      className="grid content-start justify-items-center gap-[0.35em]"
      style={{ height: `${h}em` }}
    >
      <span className="text-[1.4em] leading-[1.1] font-bold whitespace-nowrap">{name}</span>
      <Line w={8.6} tone="origin-center" />
    </div>
  );
}
