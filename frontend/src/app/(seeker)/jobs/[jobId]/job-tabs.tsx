"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { useShallowParams } from "@/components/shallow-routing";
import { TabLinks } from "@/components/ui/tabs";

/**
 * A job's Overview and Company (KAN-519, after Simplify's job page), in ?tab= as
 * the application page's tabs are (../../applications/[jobId]/tab-panes.tsx,
 * which says why): they move in place, since the server drew both panes. They
 * keep the rest of the query, so on the split view's /jobs a tab keeps the
 * list's filters. They are tabs (`TabLinks`, KAN-766), not the switcher
 * they were: they move between two different panes, not two looks of one.
 */
function useCompanyTab() {
  return useShallowParams().get("tab") === "company";
}

/** The tabs, under the job's header card on the page's ground, ruled
 *  (`JobPanel`'s `tabs`): a row that heads the cards it switches, as
 *  Documents' tabs head its lists (2026-12-15). The header stays whichever
 *  tab is open, so the tabs belong with what is under them: at the card's
 *  foot, its edge their rule (a draft of the same day, and on the job
 *  panel's rule from KAN-1029), they read as part of the header. They sat
 *  in the action bar beside Back until KAN-1029 (2026-12-05): Back leaves
 *  the page and the tabs stay on it, yet 10px apart they read as one row
 *  of three choices. The application page's tabs sit in the same place
 *  (../../applications/[jobId]/tab-panes.tsx). */
export function JobTabs() {
  const company = useCompanyTab();
  const params = new URLSearchParams(useShallowParams());
  const path = usePathname();
  params.delete("tab");
  const overview = params.toString();
  params.set("tab", "company");
  return (
    <TabLinks
      shallow
      ruled
      label="Job Tabs"
      value={company ? "company" : "overview"}
      options={[
        {
          value: "overview",
          label: "Overview",
          href: overview ? `${path}?${overview}` : path,
        },
        { value: "company", label: "Company", href: `${path}?${params}` },
      ]}
    />
  );
}

/** The pane for the tab shown, of the two the server drew. */
export function JobTabPanes({ overview, company }: { overview: ReactNode; company: ReactNode }) {
  return useCompanyTab() ? company : overview;
}
