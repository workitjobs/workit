"use client";

import type { ReactNode } from "react";

import { useShallowParams } from "@/components/shallow-routing";
import { TabLinks } from "@/components/ui/tabs";
import { cn } from "@/lib/cn";

import {
  APPLICATION_COLUMNS,
  APPLICATION_HEADER,
  APPLICATION_REST,
  APPLICATION_SIDE,
  APPLICATION_STATUS,
  APPLICATION_VIEW,
  FOLLOW,
} from "./page-width";

/** One tab, named by its place in ?tab=. */
export type View = {
  value: "overview" | "company" | "sent" | "emails";
  label: string;
  /** Taller than the screen: the small column stays in view beside it. */
  long: boolean;
  /** Its cards. */
  pane: ReactNode;
};

/**
 * The page's two columns (the user's call, 2026-12-25): the job as its own
 * page draws it (jobs/[jobId]/job-page.tsx), its header card over its
 * Overview and Company tabs, with What You Sent beside them; and the small
 * column (./page-width.ts).
 *
 * THE JOB PAGE'S OWN TABS, ruled as they are there, kept in ?tab= so a tab
 * can be linked to and survives a reload. The one that leads needs no query.
 * They move in place (`shallow`): the server draws every pane once and a
 * click never waits on it.
 *
 * EVERY PANE STAYS MOUNTED, the closed ones `hidden`: unmounted, the resume's
 * page was fetched and drawn again on each return.
 */
export function ApplicationViews({
  base,
  lead,
  views,
  header,
  status,
  rest,
}: {
  /** The page's own address, with no query. */
  base: string;
  /** The tab a plain address opens. */
  lead: View["value"];
  views: View[];
  /** The job's header card. */
  header: ReactNode;
  /** The small column: its first card, then the others. */
  status: ReactNode;
  rest: ReactNode;
}) {
  const tab = useShallowParams().get("tab");
  const open =
    views.find((view) => view.value === tab) ??
    views.find((view) => view.value === lead) ??
    views[0];

  return (
    <div className={APPLICATION_COLUMNS}>
      <div className={APPLICATION_HEADER}>{header}</div>
      <div className={APPLICATION_VIEW}>
        <TabLinks
          shallow
          ruled
          className="mb-4"
          label="Application Tabs"
          value={open.value}
          options={views.map(({ value, label }) => ({
            value,
            label,
            href: value === lead ? base : `${base}?tab=${value}`,
          }))}
        />
        {views.map(({ value, pane }) => (
          <div key={value} hidden={value !== open.value}>
            {pane}
          </div>
        ))}
      </div>
      <div className={cn(APPLICATION_SIDE, open.long && FOLLOW)}>
        <div className={APPLICATION_STATUS}>{status}</div>
        <div className={APPLICATION_REST}>{rest}</div>
      </div>
    </div>
  );
}
