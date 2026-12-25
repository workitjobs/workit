import { Badge } from "@/components/ui/badge";
import { TimelineDot, TimelineRail } from "@/components/ui/timeline-rail";
import { cn } from "@/lib/cn";

import { When } from "../local-time";
import { KIND_ICON, KIND_STAGE, STAGE_COLOR, STAGE_ICON, type StageKey } from "../stage-colors";
import type { TimelineStep } from "../tracker";

/**
 * An application's timeline: one dot per step on one rail, in its kind's
 * stage colour (KIND_STAGE), as Home's Up Next colours it. A step
 * behind, and the one the application is waiting on, is filled with its
 * stage's glyph (STAGE_ICON), the
 * one waiting is marked Next too, and anything further out is an empty
 * ring. Drawn by the archived Calendar's detail panel alone: the
 * application's own page has its own (./[jobId]/application-timeline.tsx,
 * KAN-1162), with each step's note and Delete.
 *
 * It arrives in order: the rail draws down as the steps rise in one after
 * another, from `startDelay`, and the step it is waiting on pulses three
 * times with its Next badge popping in, so the eye lands there.
 */
export function Timeline({
  steps,
  startDelay = 0,
  className,
}: {
  steps: TimelineStep[];
  /** When the first step rises, in ms: after whatever opens it. */
  startDelay?: number;
  className?: string;
}) {
  return (
    // One rail for the whole list through the centre of the 20px dots, the
    // line Experiences' dated sections draw too (ui/timeline-rail.tsx). It
    // starts with the first step.
    <TimelineRail startDelay={startDelay} className={cn("flex flex-col gap-5", className)}>
      {steps.map((step, i) => (
        // 40ms apart, capped so a long timeline never keeps its last steps
        // waiting.
        <Step key={step.id} step={step} delay={startDelay + Math.min(i, 8) * 40} />
      ))}
    </TimelineRail>
  );
}

function Step({ step, delay }: { step: TimelineStep; delay: number }) {
  const stage: StageKey = step.kind === "saved" ? "saved" : KIND_STAGE[step.kind];
  const Glyph = step.kind === "saved" ? STAGE_ICON.saved : KIND_ICON[step.kind];
  const filled = step.state !== "later";
  const next = step.state === "next";

  return (
    <li
      className="animate-rise relative flex items-start gap-3"
      style={{ animationDelay: `${delay}ms` }}
    >
      <TimelineDot
        className={cn(
          "mt-0.5 size-5",
          filled
            ? cn(STAGE_COLOR[stage].fill, "text-white")
            : "bg-panel border-border-control border-2",
        )}
      >
        {/* The step it is waiting on rings out from its dot, once the step
            has risen in, the way the bar's status dot does. */}
        {next && (
          <span
            className={cn(
              "animate-status-ping absolute inset-0 rounded-full",
              STAGE_COLOR[stage].fill,
            )}
            style={{ animationDelay: `${delay + 260}ms` }}
          />
        )}
        {filled && <Glyph aria-hidden className="relative size-3" />}
      </TimelineDot>

      <div className="min-w-0 flex-1">
        <p className={cn("text-label", step.state === "done" ? "text-ink-muted" : "text-ink")}>
          {step.title}
          {next && (
            <span
              className="animate-pop ml-2 inline-flex align-middle"
              style={{ animationDelay: `${delay + 160}ms` }}
            >
              <Badge tone={STAGE_COLOR[stage].tone}>Next</Badge>
            </span>
          )}
          {step.state === "done" && <span className="sr-only">, done</span>}
        </p>
        <p className="text-note text-ink-meta">
          <When at={step.at} />
        </p>
      </div>
    </li>
  );
}
