/**
 * Recently Viewed (KAN-1070): the last five jobs the student opened on a
 * job's own address, newest first, kept in this browser (localStorage) with
 * no request to the API. The Jobs page's search box lists them while it is
 * empty (../search/query-field.tsx). A job the split view opens by itself,
 * the list's first, is not one the student chose, so only `/jobs/[jobId]`
 * records (./[jobId]/remember-viewed.tsx).
 *
 * `readViewed` returns the same array until the next `rememberViewed`, as
 * useSyncExternalStore needs; the server's snapshot is always empty, so the
 * list never draws in the server's HTML.
 */

export type ViewedJob = {
  id: string;
  title: string;
  company: string;
  /** jobLogo's sources, for CompanyLogo. */
  logo: (string | null)[];
  /** When it was opened, in milliseconds. */
  at: number;
};

const KEY = "workit-recently-viewed";
const MAX = 5;
const EMPTY: ViewedJob[] = [];

let value: ViewedJob[] | undefined;
const listeners = new Set<() => void>();

export function readViewed(): ViewedJob[] {
  if (value === undefined) {
    try {
      const kept = JSON.parse(localStorage.getItem(KEY) ?? "[]") as unknown;
      value = Array.isArray(kept) ? (kept as ViewedJob[]) : EMPTY;
    } catch {
      value = EMPTY;
    }
  }
  return value;
}

export function readViewedOnServer(): ViewedJob[] {
  return EMPTY;
}

export function subscribeViewed(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Puts the job first, dropping its older visit and any past the fifth. */
export function rememberViewed(job: ViewedJob) {
  value = [job, ...readViewed().filter((kept) => kept.id !== job.id)].slice(0, MAX);
  try {
    localStorage.setItem(KEY, JSON.stringify(value));
  } catch {
    /* storage off or full: kept in memory for this visit */
  }
  for (const listener of listeners) listener();
}
