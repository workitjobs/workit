import type { Metadata } from "next";

import { getScrapeHealth } from "@/lib/fill-report-queries";
import { HISTORY, windowOf } from "@/lib/scrape-status";

import { refuse } from "../refuse";
import { ScrapeView } from "./view";

export const metadata: Metadata = { title: "Scrape Health" };

/**
 * The scraper's health (KAN-879), the admins' page, drawn by `./view.tsx`.
 * The window controls in the title row set the days it shows, held in the
 * address.
 *
 * It always asks the API for HISTORY days and cuts the window itself, so
 * the API keeps one answer for 10 minutes whatever the window, and the page
 * says when that answer was read and has no Refresh. Only WorkIt's admins
 * (the API's WORKIT_ADMINS) see it; anyone else gets the 404, as
 * /admin/fill-health.
 */
export default async function ScrapeHealthPage({
  searchParams,
}: PageProps<"/admin/scrape-health">) {
  const window = windowOf(await searchParams);
  const { data: all, status } = await getScrapeHealth(HISTORY);
  if (!all) refuse(status);
  return <ScrapeView all={all} window={window} />;
}
