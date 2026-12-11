import { easternDay } from "@/lib/admin-time";
import { type AiUsage, callsByDay, featureKeys, statusOf, totals } from "@/lib/ai-usage";
import { cn } from "@/lib/cn";
import { datesOf, rangeOf, type Window } from "@/lib/scrape-status";

import { count } from "../format";
import { AI_USAGE_SECTIONS } from "../pages";
import { ADMIN_FRAME } from "../panel";
import { WindowControls } from "../scrape-health/window-controls";
import { AccountsTable } from "./accounts-table";
import { CallsChart } from "./calls-chart";
import { Features, Models, Now } from "./parts";

/**
 * The AI Usage page drawn from one answer of the API (KAN-439), apart from
 * the page's read so it can be drawn from any answer.
 *
 * Five blocks, 32px apart, each the page's width: the summary card, the
 * calls per day by feature, the features, the models with their limits,
 * and the heaviest accounts. A period with no use is the summary card
 * alone.
 */
export function AiUsageView({
  usage,
  window,
  path = "/admin/ai-usage",
}: {
  usage: AiUsage;
  window: Window;
  /** The address the period's links go to; a local preview passes its own. */
  path?: string;
}) {
  /** The newest day the page shows: the Eastern day the API's answer was read. */
  const today = easternDay(usage.read_at);
  const dates = datesOf(window, today);
  const status = statusOf(usage);
  const keys = featureKeys(usage);

  return (
    <main className={cn("@container/main", ADMIN_FRAME)}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-heading text-ink">AI Usage</h1>
        <WindowControls window={window} path={path} />
      </div>

      <div className="mt-8 flex flex-col gap-8">
        <Now status={status} usage={usage} />
        {status.level !== "none" && (
          <>
            <CallsChart
              section={AI_USAGE_SECTIONS.callsPerDay}
              keys={keys}
              dates={dates}
              values={callsByDay(usage.days, keys)}
              caption={`${count(totals(usage).calls)} AI calls, ${rangeOf(dates)}.`}
            />
            <Features usage={usage} />
            <Models usage={usage} />
            <AccountsTable rows={usage.accounts} />
          </>
        )}
      </div>
    </main>
  );
}
