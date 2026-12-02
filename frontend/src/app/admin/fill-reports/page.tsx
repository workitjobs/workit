import type { Metadata } from "next";

import { listFillReportGroups, listFillReports } from "@/lib/fill-report-queries";
import { countQuery, groupsQuery, reportsQuery, STATUSES } from "@/lib/fill-reports";

import { refuse } from "../refuse";
import { ReportsView } from "./view";

export const metadata: Metadata = { title: "Fill Reports" };

/**
 * Fix reports (KAN-369), the admins' list, drawn by `./view.tsx`. Only
 * WorkIt's admins (the API's WORKIT_ADMINS) see it; anyone else gets the
 * 404, so the page doesn't say it exists.
 */
export default async function FillReportsPage({ searchParams }: PageProps<"/admin/fill-reports">) {
  const params = await searchParams;
  // The summary card's counts: one row per status, for its `total` (`countQuery`).
  const tallied = Promise.all(STATUSES.map((s) => listFillReports(countQuery(params, s))));
  const [{ data, status }, grouped, tallies] = await Promise.all([
    listFillReports(reportsQuery(params)),
    listFillReportGroups(groupsQuery(params)),
    tallied,
  ]);
  if (!data) refuse(status);
  const counts = tallies.every((t) => t.data)
    ? {
        new: tallies[0].data!.total,
        triaged: tallies[1].data!.total,
        fixed: tallies[2].data!.total,
      }
    : null;
  return (
    <ReportsView
      data={data}
      groups={grouped.data?.groups ?? null}
      counts={counts}
      params={params}
    />
  );
}
