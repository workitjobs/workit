"use client";

import { useRef } from "react";

import { cn } from "@/lib/cn";

import { useFitToWindow } from "../resumes/[resumeId]/fit-to-window";
import { DESK, DESK_BAR, DESK_FIT, DESK_PAGES, DESK_SCROLL } from "../resumes/[resumeId]/slim-bar";
import { FIT, useZoomView, Zoom, zoomWidth } from "../resumes/[resumeId]/zoom";

/** A letter on the resume editor's desk, as an upload's page draws a PDF
 *  (../resumes/uploaded/[id]/viewer.tsx): the bar holds the zoom, and the
 *  paper is 8.5 by 11 with 1in margins and 11pt words, all in the page's own
 *  width (`cqw`), so a zoom scales it as it does a PDF. Under @md there is no
 *  bar, and the words keep a size a phone can read. */
export function LetterPaper({ children }: { children: string }) {
  const pages = useRef<HTMLDivElement>(null);
  const { zoom, shown, room, zoomTo } = useZoomView(pages);
  const fitDesk = useFitToWindow();
  return (
    <div ref={fitDesk} className={cn(DESK, DESK_FIT)}>
      <div className={cn(DESK_BAR, "@max-md/main:hidden")}>
        <div className="ml-auto">
          <Zoom zoom={zoom} shown={shown} room={room} onZoom={(to) => zoomTo(to)} />
        </div>
      </div>
      <div data-page-scroll className={cn(DESK_SCROLL, zoom !== FIT && DESK_PAGES)}>
        <div
          ref={pages}
          className="@container mx-auto w-full"
          style={{ maxWidth: zoomWidth(zoom) }}
        >
          <article
            aria-label="Letter"
            data-page-frame
            className="bg-panel ring-border-subtle shadow-panel text-body text-ink aspect-[8.5/11] w-full px-6 py-8 leading-relaxed whitespace-pre-wrap ring-1 @md/main:p-[11.76cqw] @md/main:text-[1.8cqw]"
          >
            {children}
          </article>
        </div>
      </div>
    </div>
  );
}
