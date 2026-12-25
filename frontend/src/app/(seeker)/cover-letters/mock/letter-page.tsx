"use client";

import { FileArrowDownIcon } from "@phosphor-icons/react/ssr";
import { notFound } from "next/navigation";
import { useRef } from "react";

import { FileIcon } from "@/components/icons";
import { fileType } from "@/components/resume-row";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/cn";

import { BackLink } from "../../back-link";
import { useFitToWindow } from "../../resumes/[resumeId]/fit-to-window";
import { TitleName } from "../../resumes/[resumeId]/resume-title";
import {
  DESK,
  DESK_BAR,
  DESK_FIT,
  DESK_PAGES,
  DESK_SCROLL,
} from "../../resumes/[resumeId]/slim-bar";
import { FIT, useZoomView, Zoom, zoomWidth } from "../../resumes/[resumeId]/zoom";
import { MOCK_LETTERS, useMockOnly } from "./letter-parts";
import { useLetters } from "./letters-store";

/**
 * A cover letter's own page, laid out as the resume editor's (the user's
 * call, 2026-12-25; ../../resumes/[resumeId]/editor.tsx): Back, the name,
 * renamed in place, and Download, the page's one filled button, **with
 * nothing after it**; then the editor's desk, its bar holding the zoom, and
 * the letter on it as a letter-size page.
 *
 * What the editor leaves out on purpose stays out here: the page is the
 * document, and the list is where documents are managed. So the list deletes
 * (its ⋮) and shows the target job and the date, and the Application Tracker
 * holds the application and its status. The first version had all of those,
 * and the applications an upload went with, which the user turned down.
 */
export function LetterPage({ id }: { id: string }) {
  const { letters, setLetters } = useLetters();
  const mockOnly = useMockOnly();
  const letter = letters.find((l) => l.id === id);
  if (!letter) notFound();

  const wordFile = letter.file !== null && fileType(letter.file) !== "PDF";

  return (
    <>
      <BackLink parent={{ href: MOCK_LETTERS, name: "Cover Letters" }} />
      <div className="mt-4 flex flex-col gap-3">
        <div className="flex items-center gap-3">
          <div className="min-w-0 flex-1">
            <TitleName
              as="h1"
              label="Cover letter name"
              name={letter.name}
              onLeave={(name) => {
                if (name) setLetters((all) => all.map((l) => (l.id === id ? { ...l, name } : l)));
              }}
            />
          </div>
          <Button size="sm" onClick={mockOnly}>
            <FileArrowDownIcon aria-hidden className="size-4" />
            <span className="@max-md/main:sr-only">Download</span>
          </Button>
        </div>

        {wordFile ? (
          <EmptyState
            Icon={FileIcon}
            title="This File Can't Be Shown Here"
            action={
              <Button variant="secondary" size="sm" onClick={mockOnly}>
                <FileArrowDownIcon aria-hidden className="size-4" /> Download
              </Button>
            }
          >
            WorkIt shows PDF cover letters on this page. Download {letter.name} to open it.
          </EmptyState>
        ) : (
          <Paper>
            {letter.text ?? "The mock page can't read your file. Its pages will show here."}
          </Paper>
        )}
      </div>
    </>
  );
}

/** The letter on the editor's desk, as an upload's page draws a PDF
 *  (../../resumes/uploaded/[id]/viewer.tsx): the bar holds the zoom, and the
 *  paper is 8.5 by 11 with 1in margins and 11pt words, all in the page's own
 *  width (`cqw`), so a zoom scales it as it does a PDF. Under @md there is no
 *  bar, and the words keep a size a phone can read. */
function Paper({ children }: { children: string }) {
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
