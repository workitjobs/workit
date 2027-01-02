"use client";

import { useRouter } from "next/navigation";
import { useId, useState, useTransition } from "react";

import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/cn";

import { STAGE_COLOR, STAGE_ICON, STAGE_LABEL, type StageKey } from "../../stage-colors";
import { setApplicationStage, type PickableStage } from "../actions";
import { asksFirst, undoStage } from "./undo";

/**
 * The Applications Tracker's own controls on an application's page
 * (KAN-413, docs/email_tracker.md, "Where it lives"): the stage menu. The
 * dated events are the timeline's (./application-timeline.tsx, KAN-1162).
 * Each write goes through ../actions and then refreshes the page, so the tracker's one read (`getTracker`) draws
 * the change on the card, the timeline, the list, the Calendar and the
 * Home alike; nothing here keeps a second copy of the stage or the
 * events. Each write says it worked in a toast with Undo (KAN-577,
 * ./undo.ts), or asks first where Undo cannot take it back.
 */

const PICKABLE: PickableStage[] = ["applied", "interviewing", "offer", "rejected"];

/**
 * The stage menu: Applied, Interviewing, Offer or Rejected, any way, each
 * in its glyph and colour as the Tracker's Status filter draws it. A saved
 * job has no pick yet ("Move to…"), since saved is a bookmark the menu never
 * goes back to. An interview, offer or rejection added below moves the stage
 * forward by itself; this is for everything else.
 *
 * A pick writes at once and says so in a toast ("Moved to Offer.") whose
 * Undo puts the stage before it back. A saved job's pick asks first: the
 * API never moves a job back to Saved, so it has no Undo. The menu is off
 * while a write runs.
 *
 * The Tracker's list rows and cards carry it too, so a stage changes where
 * the application is seen. Every caller passes "Saved" (`placeholder`), so
 * a saved job's menu names its stage: the application page's did too once
 * it became the card's only mark of the stage (KAN-824). Its id is
 * its own (`useId`): the list and the cards are both on the page at once.
 */
export function StageMenu({
  jobId,
  stage,
  placeholder = "Move to…",
  className = "w-40",
  compact = false,
}: {
  jobId: string;
  stage: StageKey;
  /** What a saved job's menu reads, since Saved is not a pick. */
  placeholder?: string;
  className?: string;
  /** A pill in the stage's tint, 30px tall, as the Tracker's table draws
   *  it (2026-11-10): a 42px bordered field on every row made the table
   *  read as a form, taller than the page's own 36px buttons. */
  compact?: boolean;
}) {
  const id = useId();
  const router = useRouter();
  const toast = useToast();
  const [pending, start] = useTransition();
  const [asking, setAsking] = useState<PickableStage | null>(null);

  function move(next: PickableStage) {
    const back = undoStage(stage);
    start(async () => {
      const { error } = await setApplicationStage(jobId, next);
      if (error) {
        toast.show({ message: `Couldn't change the stage. ${error}` });
        return;
      }
      router.refresh();
      toast.show({
        message: `Moved to ${STAGE_LABEL[next]}.`,
        action: back
          ? {
              label: "Undo",
              onClick: async () => {
                const undone = await setApplicationStage(jobId, back);
                if (undone.error) {
                  toast.show({ message: `Couldn't move it back. ${undone.error}` });
                  return;
                }
                router.refresh();
              },
            }
          : undefined,
      });
    });
  }

  return (
    <>
      <SelectField
        id={id}
        label="Stage"
        hideLabel
        value={stage === "saved" ? "" : stage}
        placeholder={placeholder}
        // Saved is not a pick, so a saved job's menu draws Saved's own glyph
        // beside its placeholder, as every picked stage wears its own.
        placeholderIcon={
          stage === "saved" && placeholder === STAGE_LABEL.saved
            ? { Icon: STAGE_ICON.saved, iconClassName: STAGE_COLOR.saved.onTint }
            : undefined
        }
        options={PICKABLE.map((value) => ({
          value,
          label: STAGE_LABEL[value],
          Icon: STAGE_ICON[value],
          iconClassName: STAGE_COLOR[value].onTint,
        }))}
        disabled={pending}
        triggerClassName={
          compact
            ? cn(
                "hit-area text-label sm:text-label relative w-fit gap-1.5 rounded-full border-transparent py-1 pr-2 pl-2.5 font-medium",
                STAGE_COLOR[stage].tint,
              )
            : undefined
        }
        // The pill is as wide as its own stage: a list held to "Applied"
        // cut "Interviewing" short.
        listClassName={compact ? "w-max max-w-none" : undefined}
        onValueChange={(next) => {
          if (!next || next === stage || pending) return;
          if (asksFirst(stage)) setAsking(next as PickableStage);
          else move(next as PickableStage);
        }}
        className={className}
      />
      <Dialog open={asking != null} onOpenChange={(open) => !open && setAsking(null)}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Move to {asking && STAGE_LABEL[asking]}?</DialogTitle>
            <DialogDescription>
              Once it moves, it can&apos;t go back to Saved. It takes today as its applied date if
              it has none.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose render={<Button variant="secondary">Cancel</Button>} />
            <Button
              onClick={() => {
                if (asking) move(asking);
                setAsking(null);
              }}
            >
              Move to {asking && STAGE_LABEL[asking]}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
