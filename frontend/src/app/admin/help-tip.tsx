"use client";

import { QuestionIcon } from "@phosphor-icons/react/ssr";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/shadcn/popover";

/**
 * A "?" beside an admin label that says what the label means (KAN-439, the
 * user's ask): a white card with the label over its meaning, the same card
 * as the chart's hover (`ChartTooltipContent`), so every hover on an admin
 * page reads alike.
 *
 * A popover that opens on hover, not a `Tip` (2026-12-09, the user's
 * catch: "when I hover, they don't do anything"). `Tip` waits the root
 * TooltipProvider's 600ms, so a pointer that paused on the mark for less
 * saw nothing, and a tooltip never opens on a tap or a click. This opens
 * after 120ms on hover, stays while the pointer moves into the card, and a
 * click or a tap pins it until a click elsewhere. The button is 14px drawn
 * and 22px to press (`p-1` inside `-m-1`), so it takes no room in its line.
 */
export function HelpTip({ about, text }: { about: string; text: string }) {
  return (
    <Popover>
      <PopoverTrigger
        openOnHover
        delay={120}
        closeDelay={80}
        aria-label={`About ${about}`}
        className="text-ink-meta hover:text-ink data-popup-open:text-ink focus-visible:ring-brand-ring -m-1 inline-flex shrink-0 cursor-help items-center justify-center rounded-full p-1 focus-visible:ring-2 focus-visible:outline-none"
      >
        <QuestionIcon size={14} aria-hidden className="size-3.5" />
      </PopoverTrigger>
      <PopoverContent
        side="top"
        sideOffset={6}
        className="bg-panel ring-border-subtle text-note w-64 gap-1 rounded-lg px-3 py-2.5 font-normal tracking-normal normal-case shadow-xl"
      >
        <p className="text-ink font-semibold">{about}</p>
        <p className="text-ink-muted">{text}</p>
      </PopoverContent>
    </Popover>
  );
}
