import type { Metadata } from "next";

import { getScrapeHealth } from "@/lib/fill-report-queries";
import { windowOf } from "@/lib/scrape-status";

import { refuse } from "../refuse";
import { lookOf } from "./draft-looks";
import { ScrapeView } from "./view";

export const metadata: Metadata = { title: "Scrape Health" };

/**
 * The scraper's health (KAN-879), the admins' page, drawn by `./view.tsx`.
 * The window controls in the title row set the days it shows, held in the
 * address.
 *
 * It asks the API for the period's days, so every part of the page, the
 * failed reads by reason too, covers the period the control shows. It
 * asked for all 90 days and cut them itself until KAN-1010, so the API
 * kept one answer whatever the period, but the reasons, which cannot be
 * cut by day, covered 90 days under a control that said 14. The API keeps
 * each period's answer for 10 minutes, and the page says when it was read
 * and has no Refresh. Only WorkIt's admins
 * (the API's WORKIT_ADMINS) see it; anyone else gets the 404, as
 * /admin/fill-health.
 */
export default async function ScrapeHealthPage({
  searchParams,
}: PageProps<"/admin/scrape-health">) {
  const params = await searchParams;
  const window = windowOf(params);
  const { data: all, status } = await getScrapeHealth(window.days);
  if (!all) refuse(status);
  return <ScrapeView all={all} window={window} look={lookOf(params.look)} />;
}
