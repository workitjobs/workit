"use client";

import Link from "@/components/intent-link";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ComponentType,
  type CSSProperties,
  type MouseEvent,
} from "react";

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
   *  room for it. A `fill` menu's only: the track measures an item from
   *  its `li`, which the name would sit in. */
  group?: string;
};

/** Where a sliding layer stands: an item's top and height in the list. */
type Spot = { top: number; height: number };

/** How far the track's marker stops short of its item's top and foot: a
 *  20px mark on a 36px item, centred on its line. The track stops as short
 *  of the list's top and foot, so its ends meet the mark's on the first
 *  and last items: run edge to edge, it showed 8px of grey past the mark at
 *  the top and 12px at the foot (the list's pb-1 too; the user's catch,
 *  2026-12-21). */
const MARK_INSET = 8;

/**
 * A page's own menu of its parts, each with its own address (2026-11-11,
 * from Settings' menu): a column beside the part from `sm`, every item a
 * glyph and a label; on a phone, a row that scrolls sideways above the
 * part, since long labels do not fit equal widths. Used by Settings
 * (settings/settings-nav.tsx, which switches its part in place with
 * `onSelect`, Application Info's parts among them) and Experiences. The column
 * stays put while the page scrolls (`sticky`), so a menu never leaves the
 * screen.
 *
 * TWO LOOKS. `fill`, the default (Settings, Application Info): the open
 * item in the brand tint, the rest muted ink that fills grey under the
 * pointer. `track` (Experiences, KAN-1129), a page's contents read as it
 * scrolls: a 2px grey track down the list's left edge, the timeline's own
 * line, with a brand mark on it beside the section in view, which glides
 * along the track as the page scrolls or a click jumps (transform only).
 * A grey fill glides under the pointer and the keyboard's focus the same
 * way: it fades in where the pointer enters and glides from item to item,
 * never across the list from where it last stood. The lit item is ink and
 * semibold with a brand glyph, and has no fill: a lavender block in the
 * page's margin was the strongest shape on the page, beside the app's own
 * sidebar lit the same way (the design review of 2026-12-21). An item with
 * a count of 0 is a step lighter, so the full sections lead. On first
 * paint the track draws down and the items rise in turn; the mark takes
 * its place with no glide. Reduced motion ends each at once (globals.css).
 * Below `sm` the track is not drawn and the lit item keeps the tint.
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
  variant = "fill",
  className,
}: {
  /** The menu's name for a screen reader. */
  label: string;
  items: readonly SideNavItem[];
  active: string;
  /** A plain click switches the part in place, with no navigation; a
   *  modified click still opens the address in a new tab. */
  onSelect?: (key: string) => void;
  /** `track` for a page's contents: see above. */
  variant?: "fill" | "track";
  className?: string;
}) {
  const current = useRef<HTMLAnchorElement>(null);
  const row = useRef<HTMLUListElement>(null);
  const track = variant === "track";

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

  // The track's mark: measured beside the lit item, again when the list
  // changes size (a search drops items, a font loads). It glides only once
  // it has stood somewhere, so the page opens with it in place.
  const [mark, setMark] = useState<Spot | null>(null);
  const [glides, setGlides] = useState(false);
  const keys = items.map((item) => item.key).join(",");
  const place = useCallback(() => {
    const item = current.current && spotOf(current.current);
    setMark(item ?? null);
  }, []);
  useLayoutEffect(() => {
    if (track) place();
  }, [track, place, active, keys]);
  useEffect(() => {
    const box = row.current;
    if (!track || !box) return;
    const resize = new ResizeObserver(place);
    resize.observe(box);
    return () => resize.disconnect();
  }, [track, place]);
  useEffect(() => {
    if (!mark || glides) return;
    const frame = requestAnimationFrame(() => setGlides(true));
    return () => cancelAnimationFrame(frame);
  }, [mark, glides]);

  // The fill under the pointer or the keyboard's focus. `jump`: it appears
  // where it is, with no glide from where it last stood.
  // Drawn from the start, hidden, so the first entry fades it in too.
  const [hover, setHover] = useState({ top: 0, height: 0, on: false, jump: true });
  const hoverOn = (el: HTMLElement) =>
    setHover((was) => ({ ...spotOf(el), on: true, jump: !was.on }));
  const hoverOff = () => setHover((was) => ({ ...was, on: false, jump: false }));

  return (
    // min-w-0: in a grid or flex row the menu would grow to its row's full
    // width on a phone, and the page, not the row, scrolled sideways.
    <nav aria-label={label} className={cn("min-w-0 sm:sticky sm:top-6 sm:self-start", className)}>
      {/* The layers are measured against this box (offsetTop), and stand
          behind the links */}
      <div className="relative">
        {track && (
          <>
            <span
              aria-hidden
              className="bg-border animate-draw-y absolute left-0 hidden w-0.5 origin-top rounded-full sm:block"
              style={{ top: MARK_INSET, bottom: MARK_INSET }}
            />
            <span
              aria-hidden
              className={cn(
                "bg-hover rounded-control ease-glide absolute top-0 right-0 left-2 hidden sm:block",
                hover.jump
                  ? "transition-opacity duration-200"
                  : "transition-[transform,height,opacity] duration-200",
                hover.on ? "opacity-100" : "opacity-0",
              )}
              style={{ transform: `translateY(${hover.top}px)`, height: hover.height }}
            />
            {mark && (
              <span
                aria-hidden
                className={cn(
                  // Fades in as the track's line reaches it, never ahead of it
                  "bg-brand animate-fade absolute top-0 left-0 hidden w-0.5 rounded-full [animation-delay:300ms] sm:block",
                  glides && "ease-glide transition-[transform,height] duration-300",
                )}
                style={
                  {
                    transform: `translateY(${mark.top + MARK_INSET}px)`,
                    height: Math.max(mark.height - 2 * MARK_INSET, 0),
                  } as CSSProperties
                }
              />
            )}
          </>
        )}
        <ul
          ref={row}
          onPointerLeave={track ? hoverOff : undefined}
          // pb-1: room under a phone's row for its scroll bar; the track's
          // column needs none, and its line ends on the last item
          className={cn(
            "-mx-1 flex gap-1 overflow-x-auto px-1 pb-1 sm:mx-0 sm:flex-col sm:overflow-visible sm:px-0",
            track && "sm:pb-0",
          )}
        >
          {items.map(({ key, label: name, href, Icon, count, group }, i) => {
            const isCurrent = key === active;
            const select = onSelect
              ? (event: MouseEvent) => {
                  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                  event.preventDefault();
                  onSelect(key);
                }
              : undefined;
            return (
              <li
                key={key}
                className={cn("shrink-0", track && "animate-rise")}
                // In turn, 30ms apart, capped so a long menu never waits
                style={track ? { animationDelay: `${Math.min(i, 8) * 30}ms` } : undefined}
              >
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
                  onPointerEnter={track ? (e) => hoverOn(e.currentTarget) : undefined}
                  onFocus={
                    track
                      ? (e) => {
                          if (e.currentTarget.matches(":focus-visible")) hoverOn(e.currentTarget);
                        }
                      : undefined
                  }
                  onBlur={track ? hoverOff : undefined}
                  className={cn(
                    track ? TRACK_ITEM : SIDE_NAV_ITEM,
                    track
                      ? isCurrent
                        ? TRACK_CURRENT
                        : count === 0
                          ? TRACK_EMPTY
                          : TRACK_IDLE
                      : isCurrent
                        ? SIDE_NAV_CURRENT
                        : SIDE_NAV_IDLE,
                  )}
                >
                  <Icon
                    className={cn(
                      "size-4.5 shrink-0",
                      track && isCurrent && "text-brand transition-colors duration-200",
                    )}
                  />
                  {name}
                  {count !== undefined && (
                    <span
                      // A changed count rises in, as a search narrows the list
                      key={count}
                      className={cn(
                        "text-ink-meta ml-auto pl-2 font-normal tabular-nums",
                        track && "animate-rise",
                      )}
                    >
                      {count}
                      <span className="sr-only"> {count === 1 ? "item" : "items"}</span>
                    </span>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
    </nav>
  );
}

/** Where an item's link stands in the list, measured on its `li`: the
 *  entrance (`animate-rise`, filled forwards) leaves a transform on the
 *  `li`, which made it the link's offset parent, and every link measured
 *  0px, so the mark and the fill never left the first item. The `li`'s own
 *  offset counts from the list's box, the layers' parent. */
function spotOf(link: HTMLElement): Spot {
  const item = link.parentElement ?? link;
  return { top: item.offsetTop, height: link.offsetHeight };
}

/** An item's look: `fill`. */
const SIDE_NAV_ITEM =
  "rounded-control text-body focus-visible:ring-brand-ring flex items-center gap-2.5 px-3 py-2 whitespace-nowrap transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none";
const SIDE_NAV_CURRENT = "bg-brand-tint text-brand font-semibold";
const SIDE_NAV_IDLE = "text-ink-muted hover:bg-hover hover:text-ink font-medium";

/** An item's look: `track`. Its words start 16px in, past the track; the
 *  fills are the layers behind it, but below sm, where there is no track. */
const TRACK_ITEM =
  "rounded-control text-body focus-visible:ring-brand-ring relative flex items-center gap-2.5 px-3 py-2 whitespace-nowrap transition-colors duration-200 focus-visible:ring-2 focus-visible:outline-none sm:pl-4";
const TRACK_CURRENT = "text-ink max-sm:bg-brand-tint max-sm:text-brand font-semibold";
const TRACK_IDLE = "text-ink-muted hover:text-ink max-sm:hover:bg-hover font-medium";
const TRACK_EMPTY = "text-ink-meta hover:text-ink max-sm:hover:bg-hover font-medium";
