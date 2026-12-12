import type { Metadata } from "next";

import { getAiUsage } from "@/lib/fill-report-queries";
import { windowOf } from "@/lib/scrape-status";

import { refuse } from "../refuse";
import { AiUsageView } from "./view";

export const metadata: Metadata = { title: "AI Usage" };

/**
 * AI use for admins (KAN-439): every call WorkIt made to a model in the
 * period, by feature, by model and by account, and each model's limits now,
 * from the AI call log (backend queries/ai_usage.py). It answers one
 * question first, whether there is AI left today (lib/ai-usage.ts's
 * `statusOf`), then gives the detail in one scroll (./view.tsx).
 *
 * The period in the title row sets the days, held in the address. The API
 * keeps each period's answer 10 minutes, as Scrape Health's. Only WorkIt's
 * admins (the API's WORKIT_ADMINS) see it; anyone else gets the 404, as
 * /admin/fill-health.
 */
export default async function AiUsagePage({ searchParams }: PageProps<"/admin/ai-usage">) {
  const window = windowOf(await searchParams);
  const { data, status } = await getAiUsage(window.days);
  if (!data) refuse(status);
  return <AiUsageView usage={data} window={window} />;
}
