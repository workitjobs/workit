"use client";

import { QuestionIcon } from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/shadcn/popover";
import { cn } from "@/lib/cn";

/**
 * The admin pages' one hover (KAN-439): a white card with a title over a
 * line, the same card as the chart's hover (`ChartTooltipContent`), so
 * every hover on an admin page reads alike. `children` is what the pointer
 * rests on: the "?" (`HelpTip`), a feature's tile or a model's name.
 *
 * A popover that opens on hover, not a `Tip` (2026-12-09, the user's
 * catch: "when I hover, they don't do anything"; again 2026-12-11 on the
 * Models card's feature tiles). `Tip` waits the root TooltipProvider's
 * 600ms, so a pointer that paused for less, as one passing over a 26px
 * tile does, saw nothing, and a tooltip never opens on a tap or a click.
 * This opens after 120ms on hover, stays while the pointer moves into the
 * card, and a click or a tap pins it until a click elsewhere. The card is
 * as wide as its words, up to 16rem.
 */
export function HoverNote({
  title,
  text,
  label,
  className,
  children,
}: {
  title: string;
  text: string;
  /** The trigger's accessible name, when its content has no words. */
  label?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Popover>
      <PopoverTrigger
        openOnHover
        delay={120}
        closeDelay={80}
        aria-label={label}
        className={cn(
          "focus-visible:ring-brand-ring inline-flex cursor-default text-left focus-visible:ring-2 focus-visible:outline-none",
          className,
        )}
      >
        {children}
      </PopoverTrigger>
      <PopoverContent
        side="top"
        sideOffset={6}
        className="bg-panel ring-border-subtle text-note w-max max-w-64 gap-1 rounded-lg px-3 py-2.5 font-normal tracking-normal normal-case shadow-xl"
      >
        <p className="text-ink font-semibold">{title}</p>
        <p className="text-ink-muted">{text}</p>
      </PopoverContent>
    </Popover>
  );
}

/**
 * A "?" beside an admin label that says what the label means (KAN-439, the
 * user's ask), in the admin pages' hover card. The button is 14px drawn
 * and 22px to press (`p-1` inside `-m-1`), so it takes no room in its line.
 */
export function HelpTip({ about, text }: { about: string; text: string }) {
  return (
    <HoverNote
      title={about}
      text={text}
      label={`About ${about}`}
      className="text-ink-meta hover:text-ink data-popup-open:text-ink -m-1 shrink-0 cursor-help items-center justify-center rounded-full p-1"
    >
      <QuestionIcon size={14} aria-hidden className="size-3.5" />
    </HoverNote>
  );
}
