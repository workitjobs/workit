"use client";

import { ProhibitIcon } from "@phosphor-icons/react/ssr";
import Link from "@/components/intent-link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { removeAllLabel } from "@/components/closed-postings-row";
import { TrashIcon } from "@/components/icons";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Button, buttonClasses } from "@/components/ui/button";
import { ConfirmButtons } from "@/components/ui/confirm-buttons";
import { IconButton } from "@/components/ui/icon-button";
import { Notice } from "@/components/ui/notice";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/cn";

import type { Application } from "../tracker";
import { useColumnLayout } from "./column-layout";
import { applicationsHref } from "./query";
import { useApplicationsQuery } from "./view-switcher";
import { unsaveJob } from "../jobs/actions";

/**
 * In place of the stage menu on a closed saved job (`isClosedSaved` in
 * ../tracker.ts, 2026-11-05): a muted
 * "Posting closed", which says why the row's logo is grey, and a trash
 * button that takes the job out of the Tracker.
 *
 * The words carry the meaning, not the grey: colour alone fails WCAG 1.4.1,
 * and a screen reader never hears a faded logo. So the button's name repeats
 * the reason ("Remove Product Designer at Triumph, posting closed").
 *
 * IT ASKS FIRST. The API saves only an open job, so a closed one could not
 * be saved again: there is no Undo to offer, and the app asks first wherever
 * it has none (as the stage menu does before leaving Saved).
 */
export function ClosedSavedControl({
  app,
  className,
  onPage = false,
}: {
  app: Pick<Application, "id" | "role" | "company">;
  className?: string;
  /** On the application's own page, whose headline says the posting closed:
   *  a Remove button alone, and back to the Tracker once the job is gone. */
  onPage?: boolean;
}) {
  const router = useRouter();
  const toast = useToast();
  const [asking, setAsking] = useState(false);
  const [pending, start] = useTransition();

  function remove() {
    setAsking(false);
    start(async () => {
      const { error } = await unsaveJob(app.id);
      if (error) {
        toast.show({ message: `Couldn't remove ${app.role}. ${error}` });
        return;
      }
      toast.show({ message: `Removed ${app.role}.` });
      if (onPage) router.replace("/applications");
      router.refresh();
    });
  }

  const dialog = (
    <Dialog open={asking} onOpenChange={setAsking}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Remove {app.role}?</DialogTitle>
          <DialogDescription>
            Its posting at {app.company} has closed, so you can&apos;t save it again.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <ConfirmButtons act="Remove" onKeep={() => setAsking(false)} onAct={remove} />
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
  if (onPage) {
    return (
      <>
        <Button variant="secondary" size="sm" disabled={pending} onClick={() => setAsking(true)}>
          <TrashIcon />
          Remove From Tracker
        </Button>
        {dialog}
      </>
    );
  }

  return (
    <div className={cn("flex items-center justify-between gap-2", className)}>
      {/* The stage pill's shape and size, so the Status column keeps one
          shape down the table, in solid ink (2026-11-10, the user's call):
          grey, it read as Saved beside Saved's grey pill, and red would
          read as Rejected. No stage is black, so a closed posting stands
          out as the end of the road. */}
      <span className="bg-ink text-on-inverse text-label rounded-full px-2.5 py-1 font-medium whitespace-nowrap">
        Posting Closed
      </span>
      <IconButton
        place="row"
        label={`Remove ${app.role} at ${app.company}, posting closed`}
        tooltip={false}
        disabled={pending}
        onClick={() => setAsking(true)}
      >
        <TrashIcon />
      </IconButton>
      {dialog}
    </div>
  );
}

/**
 * Remove All for the saved jobs whose postings closed: it asks first, as
 * one row's trash does, since a closed job cannot be saved again. The
 * Tracker's closed postings row carries it, bordered beside Review
 * (./list.tsx, components/closed-postings-row.tsx), and so does the notice
 * over the cards, as text (`ClosedNotice`).
 */
export function RemoveClosedButton({
  apps,
  variant = "ghost",
}: {
  apps: Pick<Application, "id" | "role">[];
  variant?: "ghost" | "secondary";
}) {
  const query = useApplicationsQuery();
  const router = useRouter();
  const toast = useToast();
  const [asking, setAsking] = useState(false);
  const [pending, start] = useTransition();
  const count = apps.length;
  const jobs = count === 1 ? "job" : "jobs";

  function removeAll() {
    setAsking(false);
    start(async () => {
      const results = await Promise.all(apps.map((app) => unsaveJob(app.id)));
      const failed = results.filter((result) => result.error).length;
      toast.show({
        message:
          failed === 0
            ? `Removed ${count} closed ${jobs}.`
            : `Removed ${count - failed}. ${failed} couldn't be removed.`,
      });
      if (query.closed) router.push(applicationsHref(query, { closed: false }), { scroll: false });
      router.refresh();
    });
  }

  return (
    <>
      <Button
        variant={variant}
        disabled={pending}
        onClick={() => setAsking(true)}
        className={variant === "secondary" ? "text-danger" : "hover:text-danger"}
      >
        {removeAllLabel(count)}
      </Button>
      <Dialog open={asking} onOpenChange={setAsking}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>
              Remove {count} closed {jobs}?
            </DialogTitle>
            <DialogDescription>
              {count === 1 ? "Its posting has" : "Their postings have"} closed, so you can&apos;t
              save {count === 1 ? "it" : "them"} again.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <ConfirmButtons
              act={`Remove ${count}`}
              onKeep={() => setAsking(false)}
              onAct={removeAll}
            />
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

/**
 * The saved jobs whose postings closed, as a notice over the table, while
 * there are any and the table does not already gather them (2026-11-10):
 * the list grouped by Status gathers them in one row
 * (components/closed-postings-row.tsx), so the notice shows only over the
 * cards or a list grouped another way, where they are spread out. The row's
 * words and actions: **Review** (?closed=1, those alone; Show All undoes it)
 * and **Remove All** (`RemoveClosedButton`).
 * They were scattered through the table, each taken out one at a time.
 * The shared amber notice (components/ui/notice.tsx), as Auto Apply's
 * questions waiting: it was a white card with a black pill of its own until
 * 2026-11-11.
 */
export function ClosedNotice({ apps }: { apps: Pick<Application, "id" | "role">[] }) {
  const query = useApplicationsQuery();
  const layout = useColumnLayout();
  const count = apps.length;
  if (query.view === "list" && layout.group === "status") return null;
  const jobs = count === 1 ? "job" : "jobs";

  return (
    <Notice
      Icon={ProhibitIcon}
      className="mt-4"
      actions={
        <>
          <Link
            href={applicationsHref(query, { closed: !query.closed })}
            scroll={false}
            className={buttonClasses({ variant: "ghost" })}
          >
            {query.closed ? "Show All" : "Review"}
          </Link>
          <RemoveClosedButton apps={apps} />
        </>
      }
    >
      {query.closed
        ? `Showing the ${count} saved ${jobs} whose posting closed.`
        : count === 1
          ? "The posting closed for 1 saved job. You can no longer apply to it."
          : `Postings closed for ${count} saved jobs. You can no longer apply to them.`}
    </Notice>
  );
}
