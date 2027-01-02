import Link from "@/components/intent-link";
import { Card } from "@/components/ui/card";
import { SectionHeading } from "@/components/ui/section-heading";

import { CompactJobCard } from "../../jobs/compact-job-card";
import { getCompanyJobs } from "../../jobs/listings";

/** How many show; past them, See All opens the search. */
const SHOWN = 3;

/**
 * The company's other open jobs, newest first (KAN-1162): a next step for a
 * student who waits or was turned down, and the way on from a posting that
 * closed. Jobs already on their tracker are left out, as the Jobs page does.
 *
 * THE JOBS PAGE'S OWN CARDS (`CompactJobCard`, the user's call, 2026-12-25),
 * ruled apart in one card as its list is on a phone, so each one's match,
 * pay and Save are where a student looks for them. They were a title over one
 * grey line.
 *
 * NOTHING WHEN THERE ARE NONE, and nothing when the read fails: about a
 * quarter of tracked jobs have no other (2026-12-25), and a heading over
 * "none" would only take room.
 */
export async function MoreJobs({ company, jobId }: { company: string; jobId: string }) {
  const jobs = await getCompanyJobs(company, jobId, SHOWN + 1);
  if (jobs.length === 0) return null;

  return (
    <Card as="section" padding="none" aria-labelledby="application-more">
      <div className="px-5 pt-5 pb-2">
        <SectionHeading
          id="application-more"
          action={
            jobs.length > SHOWN && (
              <Link
                href={`/search?${new URLSearchParams({ q: company })}`}
                className="text-label text-brand hover:text-brand-hover focus-visible:ring-brand-ring relative shrink-0 rounded-xs after:absolute after:-inset-2 hover:underline focus-visible:ring-2 focus-visible:outline-none"
              >
                See All<span className="sr-only"> jobs at {company}</span>
              </Link>
            )
          }
        >
          More Jobs at {company}
        </SectionHeading>
      </div>
      {/* 4px in, so a card's own 16px starts its logo on the heading's edge. */}
      <ul className="divide-border-subtle divide-y px-1 pb-1">
        {jobs.slice(0, SHOWN).map((job) => (
          <li key={job.id}>
            {/* Not on the tracker, so not saved: its read leaves those out. */}
            <CompactJobCard job={job} stage={null} />
          </li>
        ))}
      </ul>
    </Card>
  );
}
