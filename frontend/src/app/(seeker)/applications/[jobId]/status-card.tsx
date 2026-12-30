"use client";

import { ProhibitIcon } from "@phosphor-icons/react/ssr";
import { useRef, useSyncExternalStore, type ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { SectionHeading } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";
import { useKeepFocus } from "@/lib/keep-focus";

import { STAGE_COLOR, STAGE_ICON, type StageKey } from "../../stage-colors";
import { headlineWords, type Headline as Facts, type HeadlineWords } from "./steps";

const noSubscription = () => () => {};

/**
 * The status card (KAN-1162), first in the small column: the stage, which its
 * menu changes, then what this application is waiting on, with its day or its
 * day count in a square beside it, then what the student can do about it. The
 * words are `headlineWords`' (./steps.ts): the next event, else the days since
 * anything happened, else the stage.
 *
 * Read twice, as `<When>` is: the server's words in UTC first, then the
 * viewer's own clock. The snapshot is a string, so a render inside the same
 * minute gives an equal value and React does not loop.
 *
 * IT STANDS BESIDE THE JOB, NOT OVER IT (the user's call, 2026-12-25): the
 * large column is the job as its own page draws it, and what is the student's
 * own is at the right. It was a card across the large column.
 *
 * A WHITE CARD, NEVER THE STAGE'S TINT. The whole card wore it once, with two
 * white tiles inside, so the colour was louder than the words. The stage's
 * colour is on its pill, and on the square's glyph when there is no day to
 * put in it.
 */
export function StatusCard({
  facts,
  stage,
  now,
  menu,
  change,
  note,
  actions,
  children,
}: {
  facts: Facts;
  stage: StageKey;
  /** The request's time, ISO: what the server's words were read against. */
  now: string;
  /** The stage's menu (./tracker-controls.tsx). */
  menu: ReactNode;
  /** A control on the line itself: Change, beside the Apply By day. */
  change?: ReactNode;
  /** The next event's note. */
  note?: string | null;
  /** The next step's button. */
  actions?: ReactNode;
  /** The reply buttons, under a rule at the foot. */
  children?: ReactNode;
}) {
  const { title, line, more, tile } = JSON.parse(
    useSyncExternalStore(
      noSubscription,
      () => JSON.stringify(headlineWords(facts, new Date())),
      () => JSON.stringify(headlineWords(facts, new Date(now), true)),
    ),
  ) as HeadlineWords;
  // The reply buttons go once an offer or a rejection is in: the focus then
  // comes here, and a screen reader reads the new headline.
  const region = useRef<HTMLElement>(null);
  useKeepFocus(region);
  // A closed posting wears the closed pill's own mark, not Saved's.
  const Glyph = facts.kind === "closed" ? ProhibitIcon : STAGE_ICON[stage];

  return (
    <Card
      ref={region}
      as="section"
      padding="lg"
      tabIndex={-1}
      aria-labelledby="application-status application-headline"
      className="@container outline-none"
    >
      <div className="flex min-h-8 items-center justify-between gap-4">
        <SectionHeading id="application-status">Status</SectionHeading>
        {menu}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-4">
        <div className="flex min-w-0 flex-1 basis-60 items-start gap-4">
          <div
            className={cn(
              "rounded-card flex size-16 shrink-0 flex-col items-center justify-center",
              tile ? "bg-well" : cn(STAGE_COLOR[stage].tint, STAGE_COLOR[stage].onTint),
            )}
          >
            {tile ? (
              <>
                <span className="text-title text-ink tabular-nums">{tile.big}</span>{" "}
                <span className="text-note text-ink-meta">{tile.small}</span>
              </>
            ) : (
              <Glyph aria-hidden className="size-7" />
            )}
          </div>
          {/* Live: an event added on this page changes these words, and nothing
              else on screen says that it worked. */}
          <div
            aria-live="polite"
            aria-atomic="true"
            className="flex min-h-16 min-w-0 flex-1 flex-col justify-center"
          >
            <h3 id="application-headline" className="text-title text-ink text-balance break-words">
              {title}
            </h3>
            <p className="text-body text-ink-muted mt-0.5">
              {line}
              {change && <> {change}</>}
              {/* A line of its own: after Change it read as the button's words. */}
              {more && <span className="block"> {more}</span>}
            </p>
          </div>
        </div>
        {actions}
      </div>

      {note && (
        <p className="text-body text-ink mt-4 max-w-[68ch] break-words whitespace-pre-line">
          {note}
        </p>
      )}
      {children && <div className="border-border-subtle mt-5 border-t pt-4">{children}</div>}
    </Card>
  );
}
