import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

/**
 * A still deep-dive scene (KAN-579), left to Scout's page (scout.tsx): the
 * other products' pictures play and fill their box (scene.tsx, 2026-12-24).
 * It draws one piece of the real app, with the home tour's student (Alex
 * Morgan) and employers (feature-data.ts), at one fixed size that
 * `DeepDiveStage` scales to its 4:3 panel. Every scene is decoration beside
 * text that says the same thing, so it is hidden from assistive technology
 * and draws no heading, button or link (design audit, marketing rule 5).
 * Mock UI here may use any size: `Fit` scales it, and nothing in it is
 * reading text. Whole pixels only.
 */
export const VIGNETTE_W = 400;
export const VIGNETTE_H = 300;

export function Vignette({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn("relative flex shrink-0 flex-col justify-center", className)}
      style={{ width: VIGNETTE_W, height: VIGNETTE_H }}
    >
      {children}
    </div>
  );
}
