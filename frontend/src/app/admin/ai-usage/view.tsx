import { type AiUsage, reachableOnly, statusOf } from "@/lib/ai-usage";
import { cn } from "@/lib/cn";
import { datesOf, type Window } from "@/lib/scrape-status";

import { ADMIN_FRAME } from "../panel";
import { WindowControls } from "../scrape-health/window-controls";
import { AccountsTable } from "./accounts-table";
import { Features, Now, Pools, TokensPerDay, UsesPerDay } from "./parts";

/**
 * The AI Usage page drawn from one answer of the API (KAN-439), apart from
 * the page's read so it can be drawn from any answer.
 *
 * Four groups, 32px apart, with 16px inside a group, as Resume Reading's:
 * the summary card, the features (uses per day beside today's pools), the
 * Model route (the features' table beside its tokens per day, the split
 * mirrored so the page does not repeat one shape), and the accounts. A
 * period with no use is the summary card alone.
 *
 * The feature counts are kept 30 days (`features_kept`), so in a longer
 * period the feature cards show those days and say so; the Model route's
 * are kept 90, the longest period.
 *
 * Only the features a student can reach show (`reachableOnly`, by Scout's
 * switches): today that is Resume Upload alone. The status reads the same cut,
 * so a hidden feature never turns the page red.
 */
export function AiUsageView({ usage: answer, window }: { usage: AiUsage; window: Window }) {
  const usage = reachableOnly(answer);
  /** The newest day the page shows: the day (UTC) the API's answer was read. */
  const today = usage.read_at.slice(0, 10);
  const dates = datesOf(window, today);
  const cut = window.days > usage.features_kept;
  const featureDates = cut ? datesOf({ days: usage.features_kept }, today) : dates;
  const status = statusOf(usage);

  return (
    <main className={cn("@container/main", ADMIN_FRAME)}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-heading text-ink">AI Usage</h1>
        <WindowControls window={window} path="/admin/ai-usage" />
      </div>

      <div className="mt-8 flex flex-col gap-8">
        <Now status={status} usage={usage} />
        {status.level !== "none" && (
          <>
            {/* `*:min-w-0`: a grid item is at least as wide as its content, so a table pushed its card past a phone's edge. */}
            <div className="grid gap-4 *:min-w-0 @4xl/main:grid-cols-3">
              <UsesPerDay
                usage={usage}
                dates={featureDates}
                cut={cut}
                className="@4xl/main:col-span-2"
              />
              <Pools usage={usage} />
            </div>
            <div className="grid gap-4 *:min-w-0 @4xl/main:grid-cols-3">
              <Features usage={usage} cut={cut} />
              <TokensPerDay usage={usage} dates={dates} className="@4xl/main:col-span-2" />
            </div>
            <AccountsTable
              rows={usage.accounts}
              featuresNote={cut ? `Feature uses: last ${usage.features_kept} days` : undefined}
            />
          </>
        )}
      </div>
    </main>
  );
}
