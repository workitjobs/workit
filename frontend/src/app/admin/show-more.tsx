"use client";

import { CaretDownIcon } from "@phosphor-icons/react/ssr";
import { type ReactNode, useState } from "react";

import { cn } from "@/lib/cn";

import { count } from "./format";

/**
 * The admin pages' one expand control (KAN-1010): a quiet text button with
 * a caret that turns over when open. Scrape Health had three (the browser's
 * own "▶" triangles on its lists, "Show All 13 ⌄" on the systems card, and
 * a chevron on each sidebar row), each drawn its own way.
 */
export function ExpandButton({
  open,
  onToggle,
  closed,
  opened,
  className,
}: {
  open: boolean;
  onToggle: () => void;
  /** Its words while closed: "See 5 More", "Show All 13". */
  closed: string;
  /** Its words while open: "See Fewer". */
  opened: string;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-expanded={open}
      className={cn(
        "text-label text-ink-muted hover:text-ink focus-visible:ring-brand-ring rounded-control inline-flex items-center gap-1.5 px-2 py-1 focus-visible:ring-2 focus-visible:outline-none",
        className,
      )}
    >
      {open ? opened : closed}
      <CaretDownIcon
        size={16}
        aria-hidden
        className={cn(
          "transition-transform duration-150 motion-reduce:transition-none",
          open && "rotate-180",
        )}
      />
    </button>
  );
}

/**
 * A list's first rows, then the rest behind See More. A list in a card never
 * scrolls inside it: a scroll box takes the mouse wheel from the page
 * (docs/design.md, KAN-828).
 */
export function ShowMore({ shown, children }: { shown: number; children: ReactNode[] }) {
  const [open, setOpen] = useState(false);
  const rest = children.length - shown;
  return (
    <>
      <ul>{open ? children : children.slice(0, shown)}</ul>
      {rest > 0 && (
        <div className="border-border-subtle border-t px-3 py-2">
          <ExpandButton
            open={open}
            onToggle={() => setOpen(!open)}
            closed={`See ${count(rest)} More`}
            opened="See Fewer"
          />
        </div>
      )}
    </>
  );
}
