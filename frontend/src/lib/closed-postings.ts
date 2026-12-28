/** How many companies the message names before it counts the rest. */
const NAMED = 3;

const LIST = new Intl.ListFormat("en");

/**
 * Whose postings closed, in one line under "You can no longer apply to these
 * 4 jobs." (components/closed-postings-row.tsx): one job by its title and
 * company, more by their companies, each named once ("Contoso, Fabrikam,
 * Woodgrove, and 2 more companies"). It says companies: a bare "2 more" read
 * as jobs, and then did not add up to the count above it.
 */
export function closedSummary(jobs: { role: string; company: string }[]): string {
  if (jobs.length === 1) return `${jobs[0].role} at ${jobs[0].company}`;
  const companies = [...new Set(jobs.map((job) => job.company))];
  // Never "and 1 more company": its name takes no more room.
  if (companies.length <= NAMED + 1) return LIST.format(companies);
  return LIST.format([...companies.slice(0, NAMED), `${companies.length - NAMED} more companies`]);
}
