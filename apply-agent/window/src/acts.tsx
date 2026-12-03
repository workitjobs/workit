// A held or ready form's button, as both the Queue's cards (progress.tsx) and the Jobs page's (jobs-ui.tsx, JobActions)
// draw it, so one job's button looks the same wherever it shows (the user's call, 2026-12-03): soft amber for anything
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

// The fill of an act's button, over a button's own box (shared-ui's Button or ui.tsx's). A held form's is the kit's soft
// amber (the user's pick, 2026-12-03, of four in the page): the warning tint, an edge in the warning fill and words in
// the warning ink, 5.26:1. Tried that day and dropped: ink on the kit's bright amber read as odd, white on the deeper
// amber read as brown, and a true yellow (#facc15) was outside the kit and louder than anything in the window.
export const ACT_LOOK = {
  needs: "border border-warning-fill bg-warning-tint font-semibold text-warning hover:bg-warning-tint hover:brightness-97 active:brightness-95",
  ready: "border border-transparent bg-positive-ink font-semibold text-on-brand hover:bg-positive-hover active:bg-positive-active",
} as const;
