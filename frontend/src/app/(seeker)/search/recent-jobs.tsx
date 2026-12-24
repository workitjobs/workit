"use client";

import { CompanyLogo } from "@/components/company-logo";
import { cn } from "@/lib/cn";

import { formatPostedShort } from "../jobs/format";
import type { ViewedJob } from "../jobs/recently-viewed";

/**
 * Recently Viewed under the job search box (KAN-1070,
 * ../jobs/recently-viewed.ts): the listbox of the box's combobox
 * (./query-field.tsx), which keeps focus in the box. Drawn in the app's
 * dropdown skin and at the box's width, as SuggestField's list is
 * (components/ui/suggest-field.tsx). A press anywhere in it keeps focus in
 * the box.
 *
 * Each row is two lines, the old Search toolkit column's row: the title,
 * then the company and how long ago it was opened, by a 32px logo. Many
 * jobs share a title ("Software Engineering Intern"), so the company and
 * the logo are what tell two rows apart; on one line, a phone cut most
 * titles and two rows read the same (the user's pick, 2026-12-15). The
 * line under the title has no "Viewed": the heading says it.
 */
export function RecentJobs({
  id,
  labelId,
  jobs,
  active,
  onPick,
  onHover,
}: {
  id: string;
  labelId: string;
  jobs: ViewedJob[];
  active: number;
  onPick: (job: ViewedJob) => void;
  onHover: (index: number) => void;
}) {
  return (
    <div
      onPointerDown={(event) => event.preventDefault()}
      className="bg-popover ring-foreground/10 absolute inset-x-0 top-full z-30 mt-1 flex flex-col rounded-md p-1.5 shadow-md ring-1"
    >
      <p id={labelId} className="text-note text-ink-meta px-2.5 pt-1 pb-1.5 font-medium">
        Recently Viewed
      </p>
      <div id={id} role="listbox" aria-labelledby={labelId} className="flex flex-col">
        {jobs.map((job, i) => (
          <div
            key={job.id}
            id={`${id}-${i}`}
            role="option"
            aria-selected={i === active}
            onClick={() => onPick(job)}
            onPointerMove={() => i !== active && onHover(i)}
            className={cn(
              "flex cursor-pointer items-center gap-3 rounded-md px-2.5 py-2",
              i === active && "bg-accent",
            )}
          >
            <CompanyLogo
              name={job.company}
              src={job.logo}
              className="text-note rounded-control size-8 shrink-0"
            />
            <div className="min-w-0 flex-1">
              <p className="text-body text-ink truncate font-semibold">{job.title}</p>
              <p className="text-note text-ink-meta truncate">
                {job.company} · {formatPostedShort(new Date(job.at).toISOString())}
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
