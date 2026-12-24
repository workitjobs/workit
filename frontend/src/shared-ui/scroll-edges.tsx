"use client";

import { useEffect, useRef, type ComponentProps } from "react";

import { cn } from "./cn.ts";

/** For the frame of a dialog's scroller, and the room inside it: with nothing
 *  under it (a list with no buttons) it runs to the sheet's own foot, where a
 *  line would say nothing. */
export const TO_FOOT = "group/scroll last-of-type:-mb-(--dialog-pad) last-of-type:after:hidden";
export const FOOT_ROOM = "group-last-of-type/scroll:pb-(--dialog-pad)";

/** Says on the frame which of its scroller's edges hide more content. */
function mark(frame: HTMLElement | null) {
  const box = frame?.firstElementChild;
  if (!frame || !box) return;
  frame.toggleAttribute("data-above", box.scrollTop > 1);
  frame.toggleAttribute("data-below", box.scrollTop + box.clientHeight < box.scrollHeight - 1);
}

/**
 * The frame around a box that scrolls (its one child): a hairline at its top
 * or its foot only while content runs past that edge (KAN-1138). A fixed
 * rule cut every dialog in two, scrolled or not. A script, not a scroll
 * timeline: Safari has those only since 26 (`frontend/CLAUDE.md`, Browsers),
 * and without the line a cut-off row met the buttons with nothing between.
 */
export function ScrollEdges({ className, children, ...props }: ComponentProps<"div">) {
  const frame = useRef<HTMLDivElement>(null);

  // The box and what it holds, seen again after each render: either growing
  // can put content past an edge with no scroll.
  useEffect(() => {
    const box = frame.current?.firstElementChild;
    if (!box) return;
    const sizes = new ResizeObserver(() => mark(frame.current));
    for (const element of [box, ...box.children]) sizes.observe(element);
    return () => sizes.disconnect();
  });

  return (
    <div
      ref={frame}
      // A scroll does not bubble, but an ancestor sees it on the way down.
      onScrollCapture={() => mark(frame.current)}
      className={cn(
        "relative flex min-h-0 flex-col",
        "before:bg-border-surface before:pointer-events-none before:absolute before:inset-x-0 before:top-0 before:z-3 before:h-px before:opacity-0 before:transition-opacity before:duration-150 data-above:before:opacity-100",
        "after:bg-border-surface after:pointer-events-none after:absolute after:inset-x-0 after:bottom-0 after:z-3 after:h-px after:opacity-0 after:transition-opacity after:duration-150 data-below:after:opacity-100",
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}
