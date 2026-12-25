"use client";

import Link from "@/components/intent-link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { CompanyLogo } from "@/components/company-logo";
import { LightningRoundedIcon } from "@/components/custom-icons";
import { LIST_ROW, listRowFill } from "@/components/dialog-rows";
import { MatchBadge } from "@/components/match-badge";
import { ScrollEdges } from "@/components/scroll-edges";
import { Checkbox } from "@/components/shadcn/checkbox";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Button, ButtonLink } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { openNextApplication } from "@/lib/autofill-extension";
import { cn } from "@/lib/cn";

import { queueJob } from "./actions";
import { askForExtension } from "./extension-dialog";
import { openedNote } from "./opened-note";
import type { LogoSrc } from "@/lib/job-logo";

/** A saved job as Add Jobs lists it: plain data from ./(queue)/page.tsx. */
export type SavedJob = {
  id: string;
  role: string;
  company: string;
  /** Where the job is, as the Jobs page's card prints it; null if unknown. */
  place: string | null;
  logoUrl: LogoSrc;
  match: number | null;
  /** Its hiring system is one auto apply can fill (the API's
   *  `auto_apply`, from backend/app/auto_apply/hosts.py). */
  autoApply: boolean;
};

/**
 * Up Next's Add Jobs (KAN-359): the seeker's saved jobs in a dialog, to pick
 * several and add them to the queue. THE ONE PLACE A SEEKER QUEUES SEVERAL
 * JOBS AT ONCE: the Jobs page and Home keep one click per job, and
 * the Applications Tracker is the record. It was a Ready to Queue section on
 * this page first, which the user found redundant beside the saved jobs, and
 * before that the Tracker's Saved view.
 *
 * A row's checkbox, or a click on the row but its title (the job's link),
 * picks it; Select All picks every job auto apply can fill, and shows only
 * when it can fill two or more (KAN-1138: with one saved job it was a second
 * checkbox for the same pick, over the line "1 of 1 saved jobs can be auto
 * applied to"). The title is no
 * wider than its words: full width, it made the row's blank half open the
 * job. One auto apply can't fill (its hiring system is not in the API's
 * list) can't be picked and says why, on a line of its own outside the
 * dimmed row. No line here names the
 * hiring systems: the list grows in the API, and a sentence that named
 * them ("Greenhouse jobs only") stayed after it did (KAN-826). Each row's
 * second line is the company and the place, so two saved jobs with one
 * title at one company read apart. "Add N
 * to Queue" queues each pick through the same call as a job's own Auto Apply
 * button (queueJob), in the list's order, then asks the extension to open the
 * oldest queued job (openNextApplication), says how many went in with a
 * toast, and redraws the page, so the picks join Up Next. There is no
 * "auto apply all saved jobs": the seeker picks each one, so auto apply
 * still never queues a saved job on its own (frontend/CLAUDE.md). The
 * checkbox takes `border-ink-meta`, as CheckRowBox does: the vendored
 * hairline drew the empty box at 1.19:1.
 */
export function AddJobsDialog({
  jobs,
  open,
  onOpenChange,
}: {
  jobs: SavedJob[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const toast = useToast();
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set());
  const [pending, start] = useTransition();
  const pickable = jobs.filter((job) => job.autoApply);
  const pickedNow = pickable.filter((job) => picked.has(job.id)).map((job) => job.id);
  const allPicked = pickable.length > 0 && pickedNow.length === pickable.length;

  function toggle(id: string) {
    setPicked((now) => {
      const next = new Set(now);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function addToQueue() {
    start(async () => {
      let queued = 0;
      let failed = 0;
      for (const id of pickedNow) {
        const result = await queueJob(id);
        if (result.stage === "queued") queued++;
        else if (!result.stage) failed++;
      }
      setPicked(new Set());
      onOpenChange(false);
      router.refresh();
      if (queued > 0) {
        // The tab opens in the background; only a failure is worth a line,
        // and a missing extension is asked for (./extension-dialog.tsx).
        void openNextApplication().then((result) => {
          if (!result.opened && result.reason === "not_installed") askForExtension({ once: true });
          if (!result.opened && (result.reason === "signed_out" || result.reason === "error")) {
            toast.show({ message: openedNote(result) });
          }
        });
      }
      toast.show({
        message:
          queued === 0
            ? "None of those jobs could be queued. Try again in a moment."
            : `${queued} ${queued === 1 ? "job is" : "jobs are"} queued for Auto Apply.${
                failed > 0 ? ` ${failed} couldn't be queued.` : ""
              }`,
      });
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Add Jobs to the Queue</DialogTitle>
          <DialogDescription>Pick saved jobs for Auto Apply to fill.</DialogDescription>
        </DialogHeader>

        <DialogBody>
          {jobs.length === 0 ? (
            <div className="flex flex-col items-start gap-3">
              <p className="text-body text-ink-meta">
                You have no saved jobs yet. Save jobs from the Jobs page, then add them here.
              </p>
              <ButtonLink href="/jobs?sort=match" variant="secondary" size="sm">
                Find Jobs
              </ButtonLink>
            </div>
          ) : (
            <div className="flex flex-col gap-2">
              {pickable.length === 0 && (
                <p className="text-body text-ink-meta">
                  Auto Apply can&apos;t fill any of your saved jobs yet.
                </p>
              )}
              {pickable.length > 1 && (
                <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                  <label className="text-label text-ink flex w-fit cursor-pointer items-center gap-3 font-medium">
                    <Checkbox
                      className="border-ink-meta"
                      checked={allPicked}
                      indeterminate={pickedNow.length > 0 && !allPicked}
                      disabled={pending}
                      onCheckedChange={() =>
                        setPicked(allPicked ? new Set() : new Set(pickable.map((job) => job.id)))
                      }
                    />
                    Select All
                  </label>
                  {pickable.length < jobs.length && (
                    <span className="text-note text-ink-meta">
                      Auto Apply can fill {pickable.length} of your {jobs.length} saved jobs
                    </span>
                  )}
                </div>
              )}
              {/* The list scrolls under Select All at the scroll-box height,
                  as the resume picker's does; it grew the dialog to 90% of
                  the window before. */}
              <ScrollEdges className="-mx-3">
                <ul className="max-h-scroll-box overflow-y-auto overscroll-none">
                  {jobs.map((job) => (
                    <li
                      key={job.id}
                      onClick={(event) => {
                        // The checkbox picks the job itself. Base UI draws it as a
                        // <span> beside a hidden <input>, never a <button>, so a
                        // guard on "a, button" let its click toggle the row again
                        // and the box never stayed checked.
                        if ((event.target as HTMLElement).closest("a, input, [role=checkbox]"))
                          return;
                        if (job.autoApply && !pending) toggle(job.id);
                      }}
                      className={cn(
                        LIST_ROW,
                        job.autoApply ? listRowFill(picked.has(job.id)) : "cursor-not-allowed",
                      )}
                    >
                      <Checkbox
                        className="border-ink-meta"
                        checked={picked.has(job.id) && job.autoApply}
                        disabled={!job.autoApply || pending}
                        onCheckedChange={() => toggle(job.id)}
                        aria-label={
                          job.autoApply
                            ? `Select ${job.role} at ${job.company}`
                            : `${job.role} at ${job.company}: Auto Apply can't fill this job's site yet`
                        }
                      />
                      <CompanyLogo
                        name={job.company}
                        src={job.logoUrl}
                        className={cn(
                          "text-meta size-8 shrink-0 rounded",
                          !job.autoApply && "opacity-60",
                        )}
                      />
                      <div className="min-w-0 flex-1">
                        <div className={cn(!job.autoApply && "opacity-60")}>
                          <Link
                            href={`/jobs/${encodeURIComponent(job.id)}`}
                            title={job.role}
                            className="text-label text-ink hover:text-brand focus-visible:ring-brand-ring block w-fit max-w-full truncate rounded-xs font-semibold transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none"
                          >
                            {job.role}
                          </Link>
                          <p className="text-note text-ink-meta truncate">
                            {job.place ? `${job.company} · ${job.place}` : job.company}
                          </p>
                        </div>
                        {/* Outside the dimmed block: it is the explanation, and
                          at 60% it fell to about 2.9:1. */}
                        {!job.autoApply && (
                          <p className="text-note text-ink-meta">
                            Auto Apply can&apos;t fill this one
                          </p>
                        )}
                      </div>
                      {job.match != null && <MatchBadge score={job.match} />}
                    </li>
                  ))}
                </ul>
              </ScrollEdges>
            </div>
          )}
        </DialogBody>

        <DialogFooter>
          <Button variant="secondary" onClick={() => onOpenChange(false)} disabled={pending}>
            Cancel
          </Button>
          <Button onClick={addToQueue} disabled={pickedNow.length === 0 || pending}>
            <LightningRoundedIcon aria-hidden className="size-4" />
            {pending
              ? "Adding…"
              : pickedNow.length === 0
                ? "Add to Queue"
                : `Add ${pickedNow.length} to Queue`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
