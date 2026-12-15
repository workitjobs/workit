import { cn } from "@/lib/cn";
import type { FillHealth } from "@/lib/fill-health";
import { datesOf, type Window } from "@/lib/scrape-status";

import { ADMIN_FRAME } from "../panel";
import { WindowControls } from "../scrape-health/window-controls";
import { FillsTable } from "./fills-table";
import { FillOpening } from "./opening";

/**
 * Fill Health as drawn from one answer (KAN-1010), so a sample answer draws
 * the same page for a design review with no API. `today` is the newest day
 * it shows (Eastern), YYYY-MM-DD.
 */
export function FillView({
  data,
  window,
  version,
  today,
}: {
  data: FillHealth;
  window: Window;
  /** The engine version in the address, or "". */
  version: string;
  today: string;
}) {
  const dates = datesOf(window, today);
  const rows = data.rows.filter((r) => r.day >= dates[0] && r.day <= dates[dates.length - 1]);

  return (
    <main className={cn("@container/main", ADMIN_FRAME)}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-heading text-ink">Fill Health</h1>
        <WindowControls
          window={window}
          path="/admin/fill-health"
          keep={{ engine_version: version }}
        />
      </div>

      <div className="mt-8 flex flex-col gap-8">
        <FillOpening rows={rows} days={dates.length} />
        <FillsTable rows={rows} versions={data.engine_versions} version={version} window={window} />
      </div>
    </main>
  );
}
