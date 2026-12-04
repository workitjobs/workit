"use client";

import { useState } from "react";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Button } from "@/components/ui/button";
import { Radio } from "@/components/ui/radio-row";
import type { BankResume } from "@/lib/bank-actions";
import { cn } from "@/lib/cn";

import { pickRowClasses, ResumeLists, type Choice } from "../jobs/resume-picker";
import { ALL, type Pick } from "./holdings";

const TYPE = { uploaded: "Uploaded", base: "Base", tailored: "Tailored" } as const;

/** What All Experiences holds, under its name in the dialog. */
const ALL_NOTE = "Everything from your resumes and what you added, with copies shown once";

/** The bank's resumes as the shared list's cards. */
function choicesOf(resumes: BankResume[]): Choice[] {
  return resumes.map((r) => ({
    key: keyOf(r),
    label: r.name,
    type: TYPE[r.kind],
    forThisJob: false,
    tailoredFor: r.posting,
    at: r.edited_at,
    madeAt: r.kind === "uploaded" ? null : r.created_at,
    source: r.kind === "uploaded" ? { uploadedResumeId: r.id } : { builtResumeId: r.id },
    isDefault: r.primary,
  }));
}

const keyOf = (r: BankResume) => `${r.kind === "uploaded" ? "uploaded" : "built"}:${r.id}`;

/**
 * Choose a Resume to Show: the shared list, mounted only while open, so
 * each opening starts on the current pick. All Experiences sits over the
 * list, in the same radio group, since it is no resume and the shared list
 * holds resumes only. A click or the arrow keys move the pick; nothing changes
 * on the page until Show Resume, so Cancel leaves it as it was.
 * The resume editor's Experiences picker opens it (KAN-361). The
 * Experiences page itself picks in its toolbar's resume filter since the
 * design review of 2026-12-03 (./resume-filter.tsx), which replaced the
 * Showing card that opened this dialog.
 */
export function ChooseResume({
  resumes,
  value,
  onShow,
  onCancel,
}: {
  resumes: BankResume[];
  value: Pick;
  onShow: (pick: Pick) => void;
  onCancel: () => void;
}) {
  const choices = choicesOf(resumes);
  const current = resumes.find((r) => r.id === value);
  const start = current ?? resumes.find((r) => r.primary) ?? resumes[0];
  const [picked, setPicked] = useState<string | null>(
    value === ALL ? ALL : start ? keyOf(start) : null,
  );
  const choice = choices.find((c) => c.key === picked);
  const all = picked === ALL;

  return (
    <Dialog open onOpenChange={(open) => !open && onCancel()}>
      {/* A column, so the footer stays put and the middle scrolls: the
          whole dialog scrolled, and the All Experiences row over the shared
          list's fixed height pushed Cancel and Show past the window */}
      <DialogContent className="flex max-h-[90vh] flex-col overflow-hidden sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Choose a Resume to Show</DialogTitle>
          <DialogDescription>
            Experiences shows the entries and skills this resume holds.
          </DialogDescription>
        </DialogHeader>
        <div className="-mx-1 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-1">
          {/* Drawn as the list's cards are: a pick in the same radio group. */}
          <label className={cn(pickRowClasses(all), "mt-0")}>
            <Radio name="bank-resume" value={ALL} checked={all} onChange={() => setPicked(ALL)} />
            <span className="min-w-0 flex-1">
              <span className="text-label text-ink block">All Experiences</span>
              <span className="text-note text-ink-meta block">{ALL_NOTE}</span>
            </span>
          </label>
          <ResumeLists
            name="bank-resume"
            choices={choices}
            empty="None yet. Generate or upload one on Resumes."
            picked={picked}
            onPick={setPicked}
          />
        </div>
        <DialogFooter>
          <Button variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
          <Button
            onClick={() =>
              all
                ? onShow(ALL)
                : choice &&
                  onShow(
                    "builtResumeId" in choice.source
                      ? choice.source.builtResumeId
                      : choice.source.uploadedResumeId,
                  )
            }
            disabled={!choice && !all}
          >
            {all ? "Show All" : "Show Resume"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
