"use client";

import Link from "@/components/intent-link";
import { useState, type ReactNode } from "react";

import { isPlainClick, useShallowPush } from "@/components/shallow-routing";
import { cn } from "@/lib/cn";

import { itemClass, SIZES, type Size, Thumb, TRACK } from "../../shared-ui/segmented-control.tsx";
import { Tooltip, TooltipContent, TooltipTrigger } from "../../shared-ui/tooltip.tsx";

// The shared segmented control (KAN-944, ../../shared-ui/segmented-control.tsx, which WorkIt Auto Apply's window draws too), and here
// its Next.js link: a shared part takes nothing of Next's (../../shared-ui/CLAUDE.md).
export * from "../../shared-ui/segmented-control.tsx";

export type SegmentedLinkOption = {
  value: string;
  /** Shown, or for an icon option the accessible name and tooltip. */
  label: string;
  href: string;
  /** Draws the option as this glyph alone, named by `label`. A rendered
   *  element, sized by the caller (`size-4`), not a component: a server
   *  page passes these options, and a component is a function, which cannot
   *  cross into a client one. */
  icon?: ReactNode;
};

export function SegmentedLinks({
  label,
  options,
  value,
  shallow = false,
  size = "sm",
  className,
}: {
  /** Names the group for a screen reader: "Calendar View", "Time Range". */
  label: string;
  options: SegmentedLinkOption[];
  value: string;
  /** Move the URL in place rather than navigating: for content the browser
   *  already holds, which then reads the choice from the URL itself. A
   *  choice between two routes is tabs (`ui/tabs.tsx`), not this. */
  shallow?: boolean;
  size?: Size;
  className?: string;
}) {
  // The option clicked, ahead of the URL catching up. Dropped as soon as the
  // page's own `value` changes, which is the navigation confirming it.
  const push = useShallowPush();
  const [pending, setPending] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState(value);
  if (confirmed !== value) {
    setConfirmed(value);
    setPending(null);
  }
  const shown = pending ?? value;

  return (
    <nav aria-label={label} className={cn(TRACK, SIZES[size].track, className)}>
      <Thumb
        index={options.findIndex((option) => option.value === shown)}
        count={options.length}
        size={size}
      />
      {options.map(({ value: optionValue, label: optionLabel, href, icon }) => {
        const link = (
          <Link
            key={optionValue}
            href={href}
            aria-current={optionValue === value ? "true" : undefined}
            aria-label={icon ? optionLabel : undefined}
            prefetch={shallow ? false : undefined}
            onClick={(event) => {
              if (!isPlainClick(event)) return;
              setPending(optionValue);
              if (shallow) {
                event.preventDefault();
                push(href);
              }
            }}
            className={itemClass(size, optionValue === shown, Boolean(icon))}
          >
            {icon ?? optionLabel}
          </Link>
        );

        // An icon says nothing to a sighted reader until it is named, so
        // its name is its tooltip, as IconButton pairs them.
        return icon ? (
          <Tooltip key={optionValue}>
            <TooltipTrigger render={link} />
            <TooltipContent>{optionLabel}</TooltipContent>
          </Tooltip>
        ) : (
          link
        );
      })}
    </nav>
  );
}
