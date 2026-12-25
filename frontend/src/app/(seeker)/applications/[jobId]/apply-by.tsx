"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { DateField } from "@/components/date-field";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";

import { setApplyBy } from "../actions";

/**
 * Change, on a saved job's headline: the student's own day to apply by
 * (KAN-429). It is theirs, not the posting's: a student applies well before
 * a closing date, and most scraped postings publish none. The headline says
 * the day and the days left (./steps.ts), so this is only the control that
 * opens WorkIt's calendar, never the day a second time in a field
 * (KAN-1162; it was a labelled field until then).
 *
 * Saved on a pick (no Save button), and cleared with the picker's Clear.
 * Each save or clear says so in a toast with Undo, which writes the day
 * before back (KAN-818): it acts at once, so it never asks first
 * (docs/design.md, "A write that cannot be taken back asks first or offers
 * Undo").
 */
export function ApplyBy({
  jobId,
  applyBy,
}: {
  jobId: string;
  /** "YYYY-MM-DD", or null while none is set. */
  applyBy: string | null;
}) {
  const router = useRouter();
  const toast = useToast();
  const [pending, start] = useTransition();
  const value = applyBy ?? "";

  function save(next: string) {
    if (next === value) return;
    start(async () => {
      const { error } = await setApplyBy(jobId, next || null);
      if (error) {
        toast.show({ message: `Couldn't save your Apply By day. ${error}` });
        return;
      }
      router.refresh();
      toast.show({
        message: next ? "Your Apply By day is saved." : "Your Apply By day is cleared.",
        action: { label: "Undo", onClick: restore },
      });
    });
  }

  /** The toast's Undo: the day before the pick, or none, written back. */
  async function restore() {
    const { error } = await setApplyBy(jobId, applyBy);
    if (error) {
      toast.show({ message: `Couldn't put your Apply By day back. ${error}` });
      return;
    }
    router.refresh();
  }

  return (
    <DateField
      id="apply-by"
      label="Apply By"
      value={value}
      onValueChange={save}
      clearable
      disabled={pending}
      trigger={
        <Button
          variant="ghost"
          className="text-brand hover:text-brand-hover align-baseline"
          aria-label={value ? "Change your Apply By day" : undefined}
        >
          {value ? "Change" : "Pick a Day"}
        </Button>
      }
    />
  );
}
