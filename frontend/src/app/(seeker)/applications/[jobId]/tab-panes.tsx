"use client";

import type { ReactNode } from "react";

import { useShallowParams } from "@/components/shallow-routing";
import { TabLinks } from "@/components/ui/tabs";

import { INBOX_LIVE } from "../../inbox/live";

/**
 * The application page's tabs (./page.tsx), Overview (the application),
 * Emails and Job Details (the posting), kept in ?tab= so a tab can be linked
 * to and survives a reload. They were Your Application and Overview until
 * 2026-12-25 (KAN-1162): "Overview" named the posting, over a description
 * whose first heading is Overview too. Emails is hidden while the Inbox is
 * archived (KAN-428), and its ?tab= opens Overview then.
 *
 * THE TABS MOVE IN PLACE (`shallow`, components/shallow-routing.tsx). The
 * server draws both panes once and hands them to TabPanes, which shows the
 * one the query names. A tab was a link to the server: each click drew the
 * whole page again, the scored tracker read and the job's five reads with
 * it, for content the page already held, and the pane trailed the thumb by
 * that round trip (docs/motion.md: a choice the page can already draw never
 * waits on the server).
 *
 * Both read the tab with useShallowParams, so the thumb and the pane follow
 * the same query, Back and Forward included. A hard load or a reload
 * renders the pane ?tab= names on the server, since the query is the
 * request's there. They are tabs (`TabLinks`, KAN-766), not the switcher
 * they were: each is a different pane, not a look of one.
 */
type Tab = "application" | "emails" | "job";

/** The tab the page is showing. Overview leads: it is what this
 *  page adds to the job's own, so any other ?tab= opens it. */
function useTab(): Tab {
  const tab = useShallowParams().get("tab");
  return tab === "job" || (tab === "emails" && INBOX_LIVE) ? tab : "application";
}

/** The tabs, under the job's header card, ruled, where the job page's sit
 *  (../../jobs/[jobId]/job-tabs.tsx says why): the header stays whichever
 *  tab is open. They sat in the action bar beside Back until 2026-12-15.
 *  `base` is the page's own address, with no query. */
export function ApplicationTabs({ base, className }: { base: string; className?: string }) {
  return (
    <TabLinks
      shallow
      ruled
      className={className}
      label="Application Tabs"
      value={useTab()}
      options={[
        { value: "application", label: "Overview", href: base },
        // Archived with the Inbox (KAN-428, ../../inbox/live.ts).
        ...(INBOX_LIVE ? [{ value: "emails", label: "Emails", href: `${base}?tab=emails` }] : []),
        { value: "job", label: "Job Details", href: `${base}?tab=job` },
      ]}
    />
  );
}

/** The pane for the tab shown, of the two the server drew. */
export function TabPanes({
  application,
  emails,
  job,
}: {
  application: ReactNode;
  emails: ReactNode | null;
  job: ReactNode;
}) {
  const tab = useTab();
  return tab === "job" ? job : tab === "emails" ? emails : application;
}
