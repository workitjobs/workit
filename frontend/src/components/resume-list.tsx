import type { ReactNode } from "react";

import { useFillPage } from "@/components/fill-page";

import { cn } from "@/lib/cn";

/**
 * The resume list every resume picker draws (KAN-406): the student's
 * resumes in one scroll. Each picker draws its own cards inside it, each
 * with a radio (app/(seeker)/jobs/resume-picker.tsx). It drew a heading
 * per type (KAN-404) until 2026-11-10, when the pickers went flat as the
 * Resumes page had (KAN-766).
 */

/** The resume types, named as the Resumes page's Type filter is. */
export const RESUME_TYPES = [
  { value: "uploaded", label: "Uploaded" },
  { value: "generated", label: "Generated" },
  { value: "tailored", label: "Tailored" },
] as const;

export type ResumeType = (typeof RESUME_TYPES)[number]["value"];

// The search's words and their match: one copy for every page's search (shared-ui/search-words.ts).
export { matches, searchWords } from "../shared-ui/search-words.ts";

/** A dialog's cap: five rows of 54px (`components/dialog-rows.ts`). A row
 *  that changes size changes this too. A list of fewer stops short of it. */
const FIVE_ROWS = "max-h-[calc(5*3.375rem)]";

/** `fill`'s cap: the room `useFillPage` measured, never under five cards
 *  (316px: the list's 4px head, five of 52px each with its 8px top margin,
 *  `RESUME_ROW`, and the list's 12px foot), which also holds until it has
 *  measured (the server's render). */
const FILL_PAGE = "max-h-[max(calc(0.25rem+5*3.75rem+0.75rem),var(--fill-height,0px))]";

/**
 * The list's one scroll, five cards high, not the shared
 * `max-h-scroll-box` (320px) that Add Jobs uses, so a card is never cut
 * at the foot. With `fill`
 * (a page's list: the Resumes page, KAN-434, and Tailor's Pick a Resume,
 * KAN-576) it runs down to the foot of the page instead: five cards left
 * half a laptop screen empty under it, and cut the last card in half. The
 * five-card cap is a dialog's. `below` is what the page holds under the
 * list's own border, in px (Tailor's card: its padding and border).
 */
export function ResumeScroll({
  label,
  fill = false,
  below = 0,
  children,
}: {
  label?: string;
  fill?: boolean;
  below?: number;
  children: ReactNode;
}) {
  const fit = useFillPage(fill, below);
  return (
    // pt-1 and pb-3: the first and last cards' room inside the page's box.
    <ul
      ref={fill ? fit : undefined}
      role="list"
      aria-label={label}
      className={cn(
        "flex flex-col overflow-y-auto",
        fill ? cn(FILL_PAGE, "px-3 pt-1 pb-3") : FIVE_ROWS,
      )}
    >
      {children}
    </ul>
  );
}
