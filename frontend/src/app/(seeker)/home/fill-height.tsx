"use client";

import type { ReactNode } from "react";

import { useFillPage } from "@/components/fill-page";

/**
 * A box that sets
 * `--fill-height` to the room from its top to the page's foot
 * (`useFillPage`, ../../../components/fill-page.ts), for Home's two columns
 * (./frame.tsx) to take as their height. The frame is a server component
 * and the hook is the browser's, so the frame draws this box around them.
 */
export function FillHeight({ className, children }: { className?: string; children: ReactNode }) {
  const ref = useFillPage();
  return (
    <div ref={ref} className={className}>
      {children}
    </div>
  );
}
