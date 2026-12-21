/**
 * Top Matches' list frame, shared by its rows (./top-matches-list.tsx)
 * and its skeleton (./top-matches.tsx). A plain module, since a server
 * component cannot read a value out of a "use client" file.
 *
 * THE LIST NEVER SCROLLS INSIDE THE PAGE (KAN-828): it shows the first
 * `SHOWN` rows at every width, and See More, under a rule across the
 * tile's foot, shows the rest in place. From @4xl/main it scrolled inside
 * its tile at `h-scroll-box`, so with the pointer over it the mouse wheel
 * moved the list and not the page, and a swipe that reached its end was
 * trapped; below @4xl/main it already showed five rows and let the page
 * scroll.
 *
 * Since KAN-1107, from @5xl/main the list
 * scrolls inside its section again, but the page around it no longer
 * scrolls (./frame.tsx), so the wheel has one thing to move and nothing
 * to trap. Below @5xl/main KAN-828's rule holds.
 */
export const LIST =
  "border-border-subtle divide-border-subtle -mx-5 mt-4 flex flex-col divide-y border-t"; // grey rows 8px apart until KAN-1107

/** How many cards show where the page scrolls as one (below @5xl/main).
 *  From @5xl/main the section's scroll box holds all of them, the twelve
 *  best. */
// 5 rows until KAN-1107; a card is
// about 241px tall, so five pushed Activity some 1,300px down.
export const SHOWN = 3;

/** The section from @5xl/main: the rest of its column's height, its
 *  heading over a list that takes what is left. */
export const SECTION_FILL = "@5xl/main:flex @5xl/main:min-h-0 @5xl/main:flex-1 @5xl/main:flex-col";

/** The list's scroll box from @5xl/main. Its 12px of side and foot room,
 *  taken back by the margin, holds a card's hover shadow, which the box
 *  would clip, and keeps the scroll bar off the cards' edge. */
export const LIST_SCROLL =
  "@5xl/main:-mx-3 @5xl/main:min-h-0 @5xl/main:flex-1 @5xl/main:overflow-y-auto @5xl/main:overscroll-contain @5xl/main:px-3 @5xl/main:pb-3";

/** The heading's way onward, to the whole Best Match list on the Jobs page:
 *  "View All", as every Home section's is (./section-header.tsx). It read
 *  "See More Matches", one word from the strip's "See More", which opens
 *  the rest in place. */
export const TOP_MATCHES_LINK = {
  href: "/jobs?sort=match",
  text: "View All",
  label: "View all your matches on the Jobs page",
};
