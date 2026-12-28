"use client";

import { useId } from "react";

import { CalendarIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";

import { KIND_ICON, KIND_STAGE, STAGE_COLOR } from "../../stage-colors";
import type { NewEventKind } from "../actions";
import { CreateEventDialog } from "../create-event";

/** The four answers an employer gives, in the order a search meets them. */
const REPLIES = [
  { kind: "interview", label: "Interview" },
  { kind: "assessment", label: "Assessment" },
  { kind: "offer", label: "Offer" },
  { kind: "rejection", label: "Rejection" },
] as const satisfies { kind: NewEventKind; label: string }[];

/**
 * What the employer answered, one click each (KAN-1162): every button opens
 * Create Event with its type picked, which adds the step to the timeline
 * and, for all but an assessment, moves the stage. WorkIt reads no email
 * (`INBOX_LIVE`), so a reply reaches the page only if adding it is easy: it
 * was Create Event, then Type, under the fold.
 *
 * The glyph wears its stage's colour, as Create Event's Type list does; the
 * buttons stay neutral, since none is the page's main action.
 */
export function ReplyButtons({ jobId, question }: { jobId: string; question: string }) {
  const id = useId();
  return (
    <div role="group" aria-labelledby={id}>
      <p id={id} className="text-label text-ink-muted font-normal">
        {question}
      </p>
      <div className="mt-2.5 grid grid-cols-2 gap-2 @lg:grid-cols-4">
        {REPLIES.map(({ kind, label }) => {
          const Glyph = KIND_ICON[kind];
          return (
            <CreateEventDialog
              key={kind}
              jobId={jobId}
              defaultKind={kind}
              trigger={
                <Button variant="secondary" size="sm" className="w-full">
                  <Glyph aria-hidden className={STAGE_COLOR[KIND_STAGE[kind]].onTint} />
                  {label}
                </Button>
              }
            />
          );
        })}
      </div>
    </div>
  );
}

/** An offer's one next step: the day the student must answer it by, which
 *  the headline then counts down to. */
export function AddDeadline({ jobId }: { jobId: string }) {
  return (
    <CreateEventDialog
      jobId={jobId}
      defaultKind="other"
      defaultTitle="Answer the Offer"
      trigger={
        <Button variant="secondary" size="sm">
          <CalendarIcon />
          Add a Deadline
        </Button>
      }
    />
  );
}
