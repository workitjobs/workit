"use client";

import { useRef, type ReactNode } from "react";

import { useArrived, useMounted } from "./hooks";

/**
 * Marks its box `data-arrived` "false" until it is well on screen, then
 * "true", so the CSS inside (`.journey-in`, `.journey-grow` in landing.css)
 * plays its entrance once, in time (useArrived: it resets only once the box
 * is wholly below the screen). No attribute in the server's HTML and the
 * first render, so the page shows finished without script and hydrates
 * without a mismatch.
 */
export function Arrive({ className, children }: { className?: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const mounted = useMounted();
  const arrived = useArrived(ref, mounted);
  return (
    <div ref={ref} className={className} data-arrived={mounted ? String(arrived) : undefined}>
      {children}
    </div>
  );
}
