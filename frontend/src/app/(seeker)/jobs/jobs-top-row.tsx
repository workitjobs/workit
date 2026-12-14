import { JobSearch } from "../search/job-search";
import type { JobsView } from "./view";
import { SearchToolsButton } from "./search-toolkit";
import { ViewSwitch } from "./view-switch";

/** The row over the Jobs page's filters: the job search, with the view at the
 *  right end. Drawn by the page for the large cards and by the split frame for
 *  the split view (./jobs-rail.tsx). The page's title is in the top bar. */
export function JobsTopRow({ view }: { view: JobsView }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <JobSearch />
      <div className="flex shrink-0 items-center gap-2">
        {/* The Search toolkit where its column does not fit
            (./search-toolkit.tsx, a draft). */}
        <SearchToolsButton />
        <ViewSwitch view={view} />
      </div>
    </div>
  );
}
