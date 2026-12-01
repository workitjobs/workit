import type { Metadata } from "next";

import { listFillReportGroups, listFillReports } from "@/lib/fill-report-queries";
import { groupsQuery, reportsQuery } from "@/lib/fill-reports";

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
  const [{ data, status }, grouped] = await Promise.all([
    listFillReports(reportsQuery(params)),
    listFillReportGroups(groupsQuery(params)),
  ]);
  if (!data) refuse(status);
  return <ReportsView data={data} groups={grouped.data?.groups ?? null} params={params} />;
}
