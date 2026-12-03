// A held or ready form's button, as both the Queue's cards (progress.tsx) and the Jobs page's (jobs-ui.tsx, JobActions)
// draw it, so one job's button looks the same wherever it shows (the user's call, 2026-12-03): filled, amber with ink
// words for anything held for the student (white on this amber is 2.1:1), green for Review and Submit, each with the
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

// The fill of an act's button, over a button's own box (shared-ui's Button or ui.tsx's).
export const ACT_LOOK = {
  needs: "border border-transparent bg-warning-fill font-semibold text-ink hover:bg-warning-fill hover:brightness-95 active:brightness-90",
  ready: "border border-transparent bg-positive-ink font-semibold text-on-brand hover:bg-positive-hover active:bg-positive-active",
} as const;
