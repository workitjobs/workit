// A held or ready form's button, as both the Queue's cards (progress.tsx) and the Jobs page's (jobs-ui.tsx, JobActions)
// draw it, so one job's button looks the same wherever it shows (the user's call, 2026-12-03): solid amber for anything
// held for the student, filled green for Review and Submit, each with the
// glyph of what the student will do (the user's picks).
import { ChatCircleTextIcon, EnvelopeSimpleIcon, MagnifyingGlassIcon, PaperPlaneTiltIcon, ShieldCheckIcon, SignInIcon, WrenchIcon } from "@phosphor-icons/react";

import type { Ask } from "./view.ts";

const ICONS = {
  question: ChatCircleTextIcon,
  captcha: ShieldCheckIcon,
  "sign-in": SignInIcon,
  code: EnvelopeSimpleIcon,
  check: MagnifyingGlassIcon,
  submit: PaperPlaneTiltIcon,
} as const;

export function ActIcon({ ask, ready }: { ask?: Ask; ready?: boolean }) {
  const Icon = ready ? PaperPlaneTiltIcon : ask && ask in ICONS ? ICONS[ask as keyof typeof ICONS] : WrenchIcon;
  return <Icon aria-hidden weight="bold" className="size-4" />;
}

// The fill of an act's button, over a button's own box (shared-ui's Button or ui.tsx's). A held form's is the kit's
// solid amber button with ink words (tokens.css's warning-button, the user's pick, 2026-12-03), filled like the green and
// violet acts beside it. Tried that day and dropped: ink on the kit's bright amber read as odd, white on the deeper amber
// read as brown, a true yellow (#facc15) was outside the kit and the loudest thing in the window, and the kit's soft
// amber was the one button in a row of filled ones that wasn't.
export const ACT_LOOK = {
  needs: "border border-transparent bg-warning-button font-semibold text-ink hover:bg-warning-button-hover active:bg-warning-button-hover",
  ready: "border border-transparent bg-positive-ink font-semibold text-on-brand hover:bg-positive-hover active:bg-positive-active",
} as const;
