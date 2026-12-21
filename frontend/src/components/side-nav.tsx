"use client";

import Link from "@/components/intent-link";
import { useEffect, useRef, type ComponentType, type MouseEvent } from "react";

import { cn } from "@/lib/cn";

export type SideNavItem = {
  key: string;
  label: string;
  href: string;
  Icon: ComponentType<{ className?: string }>;
  /** How many things the part holds, at the item's end (Experiences'
   *  sections). */
  count?: number;
  /** A group's name, over this item and the ones after it, from `sm` up
   *  (Settings' Application Info, 2026-12-21). The phone's row has no
   *  room for it. */
  group?: string;
};

/**
 * A page's own menu of its parts, each with its own address (2026-11-11,
 * from Settings' menu): a column beside the part from `sm`, every item a
 * glyph and a label, the open one in the brand tint, the rest muted ink
 * that fills grey under the pointer; on a phone, a row that scrolls
 * sideways above the part, since long labels do not fit equal widths.
 * Used by Settings (settings/settings-nav.tsx, which switches its part in
 * place with `onSelect`, Application Info's parts among them) and
 * Experiences. The column
 * stays put while the page scrolls (`sticky`), so a menu never leaves the
 * screen.
 *
 * AN ITEM IS BODY SIZE (14px, with an 18px glyph, 2026-11-23). It was the
 * label size (13px, 16px glyph), which the user found small on Application
 * Info, under 16px tabs and beside 16px card titles: a page's menu is
 * navigation, and reads at the size of the text it leads to.
 */
export function SideNav({
  label,
  items,
  active,
  onSelect,
  className,
}: {
  /** The menu's name for a screen reader. */
  label: string;
  items: readonly SideNavItem[];
  active: string;
  /** A plain click switches the part in place, with no navigation; a
   *  modified click still opens the address in a new tab. */
  onSelect?: (key: string) => void;
  className?: string;
}) {
  const current = useRef<HTMLAnchorElement>(null);
  const row = useRef<HTMLUListElement>(null);

  // On a phone the row scrolls sideways, and a part near its end opened out
  // of view. Sideways only: `scrollIntoView` moves the page too, and
  // Application Info marks a part as the page scrolls, which pulled the
  // page back up to the menu.
  useEffect(() => {
    const box = row.current;
    const item = current.current;
    if (!box || !item) return;
    const frame = box.getBoundingClientRect();
    const at = item.getBoundingClientRect();
    if (at.left < frame.left) box.scrollLeft -= frame.left - at.left + 8;
    else if (at.right > frame.right) box.scrollLeft += at.right - frame.right + 8;
  }, [active]);

  return (
    // min-w-0: in a grid or flex row the menu would grow to its row's full
    // width on a phone, and the page, not the row, scrolled sideways.
    <nav aria-label={label} className={cn("min-w-0 sm:sticky sm:top-6 sm:self-start", className)}>
      <ul
        ref={row}
        className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1 sm:mx-0 sm:flex-col sm:overflow-visible sm:px-0"
      >
        {items.map(({ key, label: name, href, Icon, count, group }) => {
          const isCurrent = key === active;
          const select = onSelect
            ? (event: MouseEvent) => {
                if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                event.preventDefault();
                onSelect(key);
              }
            : undefined;
          return (
            <li key={key} className="shrink-0">
              {group && (
                <p className="text-note text-ink-meta border-border-subtle mt-2 mb-1 hidden border-t px-3 pt-3 font-medium sm:block">
                  {group}
                </p>
              )}
              <Link
                href={href}
                ref={isCurrent ? current : undefined}
                aria-current={isCurrent ? "page" : undefined}
                onClick={select}
                className={cn(SIDE_NAV_ITEM, isCurrent ? SIDE_NAV_CURRENT : SIDE_NAV_IDLE)}
              >
                <Icon className="size-4.5 shrink-0" />
                {name}
                {count !== undefined && (
                  <span className="text-ink-meta ml-auto pl-2 font-normal tabular-nums">
                    {count}
                    <span className="sr-only"> {count === 1 ? "item" : "items"}</span>
                  </span>
                )}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** An item's look. */
const SIDE_NAV_ITEM =
  "rounded-control text-body focus-visible:ring-brand-ring flex items-center gap-2.5 px-3 py-2 whitespace-nowrap transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none";
const SIDE_NAV_CURRENT = "bg-brand-tint text-brand font-semibold";
const SIDE_NAV_IDLE = "text-ink-muted hover:bg-hover hover:text-ink font-medium";
