"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

import { cn } from "@/lib/cn";

import { SEEKER_BLEED, SEEKER_GUTTER } from "../../gutter";
import { BackToJobs } from "./page-actions";

/**
 * The bar over a job (its own page, the split view's pane and an
 * application's page): Back on the left, and, once the header card's own
 * buttons have scrolled away, the job's logo, title and company with the
 * same buttons (`condensed`, ./job-view.tsx's JobBarSummary). Held at the
 * top of the page from md while the description scrolls under it, so a
 * seeker can apply or tailor from anywhere in a long posting (2026-10-17).
 *
 * THE BUTTONS LIVE IN THE CARD (2026-12-15). From 2026-10-17 they lived
 * here, on the page's ground over the card, and in the split view they read
 * as controls of the page, not of the job under them. Now the header card
 * draws them under the title (`data-job-buttons`), and this bar shows them
 * only while that row is out of view, beside the job's name, as job sites'
 * detail panes do (Glassdoor, LinkedIn). Hidden, they are `inert`, so Tab
 * and a screen reader meet one set of buttons at a time.
 *
 * Drawn the way the Jobs page's own header is (`../feed-header.tsx`): the
 * page's ground so the text vanishes under it, across the page's side
 * gutters (SEEKER_BLEED), taking over the page's top padding (-mt-6 pt-6) so
 * Back sits where it did, and a hairline that fades in once something is
 * under it. Above the page's layers, below every popup, which is portaled.
 *
 * `back` replaces Back to the Jobs page: the application's own page
 * (/applications/[jobId], KAN-256) draws this bar too, and goes back to
 * Applications. Neither page puts its tabs here: they head the cards they
 * switch, under the header card (./job-tabs.tsx).
 *
 * BELOW md IT SCROLLS AWAY, and shows no buttons: a phone's 812px screen
 * has no room to hold them, and the Jobs page stopped holding its heading
 * on a phone for the same reason.
 */
export function JobActionBar({
  back,
  condensed,
}: {
  back?: ReactNode;
  /** The job and its buttons (JobBarSummary), shown once the header's own
   *  buttons have scrolled out of view. */
  condensed?: ReactNode;
}) {
  const barRef = useRef<HTMLDivElement>(null);
  const [stuck, setStuck] = useState(false);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const bar = barRef.current;
    const scroller = bar?.closest("[data-job-scroller], main");
    if (!bar || !scroller) return;
    // Stuck once the page has scrolled and the bar sits at its sticky top,
    // counted from inside the <main>'s border (clientTop), as the feed's is.
    const check = () => {
      const offset =
        bar.getBoundingClientRect().top -
        (scroller.getBoundingClientRect().top + scroller.clientTop);
      setStuck(
        scroller.scrollTop > 0 && getComputedStyle(bar).position === "sticky" && offset <= 0.5,
      );
    };
    check();
    scroller.addEventListener("scroll", check, { passive: true });
    window.addEventListener("resize", check);
    return () => {
      scroller.removeEventListener("scroll", check);
      window.removeEventListener("resize", check);
    };
  }, []);

  // The header's buttons gone under the bar: they have left the scroller's
  // view above the bar's foot. Below it (never, at the page's top) they
  // still count as shown.
  useEffect(() => {
    const bar = barRef.current;
    const scroller = bar?.closest("[data-job-scroller], main");
    const buttons = scroller?.querySelector("[data-job-buttons]");
    if (!condensed || !bar || !scroller || !buttons) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        const top = entry.rootBounds?.top ?? 0;
        setShown(!entry.isIntersecting && entry.boundingClientRect.bottom <= top);
      },
      { root: scroller, rootMargin: `-${bar.offsetHeight}px 0px 0px 0px` },
    );
    observer.observe(buttons);
    return () => observer.disconnect();
  }, [condensed]);

  return (
    <div
      ref={barRef}
      data-stuck={stuck || undefined}
      className={cn(
        "bg-app relative z-10 -mt-6 mb-3 flex items-center gap-4 pt-6 pb-3 md:sticky md:top-0",
        "after:bg-border-subtle after:absolute after:inset-x-0 after:bottom-0 after:h-px after:opacity-0 after:transition-opacity after:duration-200 data-stuck:after:opacity-100",
        SEEKER_BLEED,
        SEEKER_GUTTER,
        // In the split view: 60px, the list heading's height, on the page's
        // ground, and the job's first card right under it, level with the
        // list's first row (2026-12-15). From 2026-11-03 it was the white
        // panel's band, with a rule across the pane that ran on as the list
        // heading's, which went with the panel.
        "in-data-split:@4xl/main:mx-0! in-data-split:@4xl/main:mb-0 in-data-split:@4xl/main:min-h-15 in-data-split:@4xl/main:px-0! in-data-split:@4xl/main:pt-3",
      )}
    >
      {/* The split view's list is Back's list, already on screen. */}
      {back ?? <BackToJobs className="group/back in-data-split:@4xl/main:hidden" />}
      {condensed && (
        <div
          data-shown={shown || undefined}
          inert={!shown}
          className="flex min-w-0 flex-1 translate-y-1 items-center gap-4 opacity-0 transition-[opacity,translate] duration-200 ease-out data-shown:translate-y-0 data-shown:opacity-100 motion-reduce:transition-none max-md:hidden"
        >
          {condensed}
        </div>
      )}
    </div>
  );
}
