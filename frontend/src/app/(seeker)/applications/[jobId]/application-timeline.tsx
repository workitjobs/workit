"use client";

import { useRouter } from "next/navigation";
import { useRef, useTransition } from "react";

import { ExternalLinkIcon, FileIcon, TrashIcon } from "@/components/icons";
import { Card } from "@/components/ui/card";
import { IconButton } from "@/components/ui/icon-button";
import { SectionHeading } from "@/components/ui/section-heading";
import { TimelineDot, TimelineRail } from "@/components/ui/timeline-rail";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/cn";
import { useKeepFocus } from "@/lib/keep-focus";

import { LocalDate, When } from "../../local-time";
import {
  KIND_ICON,
  KIND_STAGE,
  STAGE_COLOR,
  STAGE_ICON,
  STAGE_LABEL,
  type StageKey,
} from "../../stage-colors";
import type { ApplicationEvent } from "../../tracker";
import { addApplicationEvent, deleteApplicationEvent } from "../actions";
import { CreateEventDialog } from "../create-event";
import type { Step } from "./steps";
import { readdEvent } from "./undo";

/**
 * The application's one timeline (KAN-1162): what is coming, soonest first,
 * then what has happened, latest first (`stepsOf`, ./steps.ts), so the eye
 * starts at now and reads away from it either way. It was two: a horizontal
 * row of dots at the page's top, which scrolled sideways and had no notes,
 * and Interviews & Dates under it, a card with the same events again.
 *
 * A step ahead is a ring round its glyph, a step behind is filled. The day
 * stands at the right end, one column down the list, so the days read as a
 * list of their own.
 *
 * `headlined` is the event the headline already shows with its note and
 * Join Meeting, so its row here is the title and the day alone.
 */
export function ApplicationTimeline({
  jobId,
  stage,
  upcoming,
  past,
  headlined,
}: {
  jobId: string;
  stage: StageKey;
  upcoming: Step[];
  past: Step[];
  headlined?: string;
}) {
  // A deleted event takes its own Delete with it.
  const region = useRef<HTMLElement>(null);
  useKeepFocus(region);
  // Delete's own column, only where some row has it: with none, the days
  // would stand 40px short of the card's edge for no reason on screen.
  const deletable = [...upcoming, ...past].some((step) => step.event);
  const rows = (steps: Step[], ahead: boolean) => (
    <TimelineRail dot="24px" top="12px" bottom="12px" className="mt-3 flex flex-col gap-4">
      {steps.map((step, i) => (
        <StepRow
          key={step.id}
          jobId={jobId}
          stage={stage}
          step={step}
          ahead={ahead}
          brief={step.id === headlined}
          deletable={deletable}
          delay={Math.min(i, 8) * 40}
        />
      ))}
    </TimelineRail>
  );

  return (
    <Card
      ref={region}
      as="section"
      padding="lg"
      tabIndex={-1}
      aria-labelledby="application-timeline"
      className="flex-1 outline-none"
    >
      <SectionHeading id="application-timeline" action={<CreateEventDialog jobId={jobId} />}>
        Timeline
      </SectionHeading>
      {upcoming.length > 0 ? (
        <>
          <h3 className="text-note text-ink-meta mt-2">Upcoming</h3>
          {rows(upcoming, true)}
          <h3 className="text-note text-ink-meta mt-6">So Far</h3>
          {rows(past, false)}
        </>
      ) : (
        rows(past, false)
      )}
    </Card>
  );
}

/** A step's glyph and the stage whose colour it wears. */
function lookOf(step: Step, stage: StageKey) {
  if (step.kind === "stage") return { Glyph: STAGE_ICON[stage], color: STAGE_COLOR[stage] };
  if (step.kind === "saved") return { Glyph: STAGE_ICON.saved, color: STAGE_COLOR.saved };
  if (step.kind === "sent") return { Glyph: FileIcon, color: STAGE_COLOR.applied };
  return { Glyph: KIND_ICON[step.kind], color: STAGE_COLOR[KIND_STAGE[step.kind]] };
}

function StepRow({
  jobId,
  stage,
  step,
  ahead,
  brief,
  deletable,
  delay,
}: {
  jobId: string;
  stage: StageKey;
  step: Step;
  ahead: boolean;
  brief: boolean;
  deletable: boolean;
  delay: number;
}) {
  const { Glyph, color } = lookOf(step, stage);
  return (
    <li
      className="animate-rise relative flex items-start gap-3"
      style={{ animationDelay: `${delay}ms` }}
    >
      <TimelineDot
        className={cn(
          "size-6",
          ahead
            ? cn("bg-panel border-2 border-current", color.onTint)
            : cn(color.fill, "text-white"),
        )}
      >
        <Glyph aria-hidden className={ahead ? "size-3" : "size-3.5"} />
      </TimelineDot>

      <div className="min-w-0 flex-1 pt-0.5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <p className="text-body text-ink min-w-0 font-medium break-words">
            {step.kind === "stage" ? STAGE_LABEL[stage] : step.title}
          </p>
          <p className="text-label text-ink-meta shrink-0 font-normal">
            {step.at == null ? (
              "Current stage"
            ) : step.event || ahead ? (
              <When at={step.at} />
            ) : (
              <LocalDate at={step.at} />
            )}
          </p>
        </div>
        {!brief && step.note && (
          <p className="text-body text-ink-muted mt-0.5 max-w-[68ch] break-words whitespace-pre-line">
            {step.note}
          </p>
        )}
        {!brief && ahead && step.meetingUrl && (
          <a
            href={step.meetingUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-label text-brand hover:text-brand-hover focus-visible:ring-brand-ring mt-1 inline-flex items-center gap-1 rounded-xs hover:underline focus-visible:ring-2 focus-visible:outline-none"
          >
            Join Meeting <ExternalLinkIcon className="size-3.5" />
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        )}
      </div>

      {deletable && (
        <div className="-my-1 flex size-8 shrink-0 items-center justify-center">
          {step.event && <DeleteEvent jobId={jobId} event={step.event} />}
        </div>
      )}
    </li>
  );
}

/**
 * Deletes an event the student added, with Undo in its toast. Deleting one
 * leaves the stage where it is. Undo adds the same event again, with a new
 * id; an interview, offer or rejection moves the stage forward as Create
 * Event does. One read from an email has no Delete: every email stays in
 * the Inbox as a record, and the API refuses it too.
 */
function DeleteEvent({ jobId, event }: { jobId: string; event: ApplicationEvent }) {
  const router = useRouter();
  const toast = useToast();
  const [pending, start] = useTransition();

  async function undo() {
    const added = await addApplicationEvent(jobId, readdEvent(event));
    if (added.error) {
      toast.show({ message: `Couldn't add ${event.title} back. ${added.error}` });
      return;
    }
    router.refresh();
  }

  function remove() {
    start(async () => {
      const { error } = await deleteApplicationEvent(event.id!);
      if (error) {
        toast.show({ message: `Couldn't delete ${event.title}. ${error}` });
        return;
      }
      router.refresh();
      toast.show({
        message: `Deleted ${event.title}.`,
        action: { label: "Undo", onClick: undo },
      });
    });
  }

  return (
    <IconButton
      place="row"
      label={`Delete ${event.title}`}
      tooltip={false}
      disabled={pending}
      onClick={remove}
    >
      <TrashIcon />
    </IconButton>
  );
}
