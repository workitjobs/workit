import type { Metadata } from "next";

import { versionOf } from "@/lib/fill-health";
import { getFillHealth } from "@/lib/fill-report-queries";
import { easternDay } from "@/lib/admin-time";
import { HISTORY, windowOf } from "@/lib/scrape-status";

import { refuse } from "../refuse";
import { FillView } from "./view";

export const metadata: Metadata = { title: "Fill Health" };

/**
 * Fill numbers (KAN-476), the admins' page: how the extension's fills went,
 * drawn by `./view.tsx`. Its opening counts the window's fills, all of
 * them and per job system. Fills
 * is the table per job system per Eastern day: fills, the share with no
 * failed field, the share of fields left needing the student, and the top
 * error names. A job system that breaks shows as its No Failed Field share
 * dropping. Only WorkIt's admins (the API's WORKIT_ADMINS) see it; anyone
 * else gets the 404, as /admin/fill-reports.
 *
 * It moves through time as Scrape Health does (KAN-879): the page reads all
 * `HISTORY` days once and cuts them to the window in the address, so the
 * periods are links that ask the API nothing new. The engine
 * version is the one filter the API applies, so the address holds it and
 * every window link keeps it.
 */
export default async function FillHealthPage({ searchParams }: PageProps<"/admin/fill-health">) {
  const params = await searchParams;
  const window = windowOf(params);
  const version = versionOf(params.engine_version) ?? "";
  const query = new URLSearchParams({ days: String(HISTORY) });
  if (version) query.set("engine_version", version);
  const { data, status } = await getFillHealth(`?${query}`);
  if (!data) refuse(status);

  // The API has no read time, so the newest day is today (Eastern, as the API counts it).
  const today = easternDay(new Date().toISOString());
  return <FillView data={data} window={window} version={version} today={today} />;
}
