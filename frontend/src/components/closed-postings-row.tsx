import { useId, type ReactNode } from "react";

import { TableCell, TableRow } from "@/components/shadcn/table";
import { Button } from "@/components/ui/button";
import { closedSummary } from "@/lib/closed-postings";

/**
 * One row that speaks for every closed posting in a table grouped by Status,
 * under its Posting Closed heading (2026-12-25, the user's pick of three):
 * what happened, whose postings, **Review**, which shows the jobs under it to
 * open or remove one at a time, and Remove All. The Tracker's list
 * (applications/list.tsx) and Auto Apply's Up Next (auto-apply/queue-table.tsx)
 * draw it, and each brings its own Remove All: the Tracker's asks first, since
 * a closed job cannot be saved again, and Up Next's has Undo.
 *
 * It replaced a Remove All at the heading's far right, a page's width from
 * the jobs it removed and with nothing to say why to press it. So the
 * buttons stand beside the words here, never at the row's far end. A blur
 * over the jobs with the message on top was turned down: it hides what the
 * student is about to remove and reads as a paywall.
 *
 * THE JOBS ARE HIDDEN UNTIL REVIEW, so a table must never pick a hidden one:
 * Select All and the selection bar leave them out. A search or a filter
 * shows them (`onReview` is then left out), since the student asked for
 * those rows.
 *
 * The cell spans every column, so its content sticks to the left edge while
 * the table scrolls sideways and stays as narrow as the page (`cqw`), as the
 * group heading's does (shared-ui/table-group.tsx).
 */
export function ClosedPostingsRow({
  colSpan,
  jobs,
  reviewing,
  onReview,
  removeAll,
}: {
  colSpan: number;
  jobs: { role: string; company: string }[];
  /** Whether the jobs show under this row. */
  reviewing: boolean;
  onReview?: () => void;
  removeAll: ReactNode;
}) {
  const said = useId();
  return (
    <TableRow className="hover:bg-transparent">
      <TableCell colSpan={colSpan} className="px-4 py-3 whitespace-normal">
        <div className="sticky left-4 flex w-fit max-w-[calc(100cqw-4rem)] flex-wrap items-center gap-x-8 gap-y-3">
          <div className="min-w-0">
            <p id={said} className="text-label text-ink font-medium">
              {jobs.length === 1
                ? "You can no longer apply to this job."
                : `You can no longer apply to these ${jobs.length} jobs.`}
            </p>
            <p className="text-note text-ink-meta mt-0.5 break-words">{closedSummary(jobs)}</p>
          </div>
          {/* Named by the words beside them: "Review" alone says nothing. */}
          <div role="group" aria-labelledby={said} className="flex shrink-0 items-center gap-2">
            {onReview && (
              <Button variant="secondary" aria-expanded={reviewing} onClick={onReview}>
                {reviewing ? "Hide" : "Review"}
              </Button>
            )}
            {removeAll}
          </div>
        </div>
      </TableCell>
    </TableRow>
  );
}

/** Remove All's words, the same on the row and on the notice: the count says
 *  how many go. */
export function removeAllLabel(count: number) {
  return count === 1 ? "Remove" : `Remove All ${count}`;
}
