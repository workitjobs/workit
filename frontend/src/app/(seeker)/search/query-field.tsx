"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Suspense,
  useId,
  useMemo,
  useState,
  useSyncExternalStore,
  type ComponentProps,
} from "react";

import { SearchField } from "@/components/ui/search-field";

import { rememberedJobs } from "../jobs/[jobId]/page-actions";
import {
  readViewed,
  readViewedOnServer,
  subscribeViewed,
  type ViewedJob,
} from "../jobs/recently-viewed";
import { restoreScrollOn } from "../scroll-memory";
import { RecentJobs } from "./recent-jobs";

/**
 * The job search field, holding the query this page was searched with
 * (./job-search.tsx), so on a results page the field still says what was
 * searched for and a second search starts from the first rather than from
 * nothing. On the Jobs page it is empty. Beside a job opened from a search's
 * results in the split view, it holds that search (`query`, KAN-917), since
 * the job's address has no ?q.
 *
 * Its own client component because the Jobs page's split frame is drawn by a
 * layout, and a layout receives no searchParams.
 *
 * Controlled, and reset whenever the URL's query changes (React's "adjust
 * state while rendering" pattern), rather than remounted with a `key`, so on
 * /search the field the seeker just pressed Enter in keeps its focus and caret
 * while the results arrive.
 *
 * Clearing it on /search, or beside a job opened from its results, with the
 * field's cross (or Escape) ends the search: the page goes back to the Jobs
 * list from before it, filters, Load More pages and scroll place and all, as
 * "Back to Jobs" does (asked for 2026-10-13, KAN-228). Only the cross: it empties the field with an input
 * event that has no inputType, which typing and deleting always carry, so
 * backspacing to nothing to type a new search stays on the results.
 *
 * RECENTLY VIEWED (KAN-1070): while the box is empty and has focus, a list
 * under it holds the last five jobs the student opened
 * (../jobs/recently-viewed.ts), less the one open beside it. It is a
 * combobox, as SuggestField is (components/ui/suggest-field.tsx): focus
 * stays in the box, Up and Down move through the jobs, Enter opens the one
 * picked (with none picked, Enter searches as ever), Escape closes the list,
 * and typing hides it. A click on a job opens it. With no recent jobs
 * nothing opens. It replaced the Search toolkit column (closed draft PR 857,
 * 2026-12-15), which split the eye between the list and the job and
 * narrowed the split view's job pane.
 */
export function QueryField({
  id,
  autoFocus,
  query,
}: {
  id: string;
  autoFocus?: boolean;
  /** The search to show where the address has none. */
  query?: string;
}) {
  /* useSearchParams suspends on a prerendered route, and a build fails without
     a boundary around it. Every seeker route renders per request today (the
     layout reads cookies), so the fallback, the same field empty, should
     never show; the boundary keeps the build safe if that changes. */
  return (
    <Suspense fallback={<Field id={id} autoFocus={autoFocus} />}>
      <FieldWithQuery id={id} autoFocus={autoFocus} query={query} />
    </Suspense>
  );
}

function FieldWithQuery({
  id,
  autoFocus,
  query: given,
}: {
  id: string;
  autoFocus?: boolean;
  query?: string;
}) {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const router = useRouter();
  const query = pathname === "/search" ? (searchParams.get("q") ?? "") : (given ?? "");

  const [value, setValue] = useState(query);
  const [shown, setShown] = useState(query);
  if (shown !== query) {
    setShown(query);
    setValue(query);
  }

  // The jobs the student opened, less the one open beside the box.
  const viewed = useSyncExternalStore(subscribeViewed, readViewed, readViewedOnServer);
  const openId = pathname.match(/^\/jobs\/([^/]+)$/)?.[1];
  const recent = useMemo(
    () => viewed.filter((job) => encodeURIComponent(job.id) !== openId),
    [viewed, openId],
  );
  const [open, setOpen] = useState(false);
  // -1: no job picked, so Enter searches.
  const [active, setActive] = useState(-1);
  const listId = useId();
  const labelId = useId();
  const listed = open && value === "" && recent.length > 0;

  function close() {
    setOpen(false);
    setActive(-1);
  }

  // The box lets go of focus as the job opens: kept there, the arrow keys
  // and Space moved the caret, not the job's page.
  function openJob(job: ViewedJob) {
    close();
    (document.activeElement as HTMLElement | null)?.blur();
    router.push(`/jobs/${encodeURIComponent(job.id)}`);
  }

  return (
    <div
      className="relative"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) close();
      }}
    >
      <Field
        id={id}
        autoFocus={autoFocus}
        value={value}
        autoComplete="off"
        role="combobox"
        aria-expanded={listed}
        aria-controls={listId}
        aria-autocomplete="none"
        aria-activedescendant={listed && active >= 0 ? `${listId}-${active}` : undefined}
        onFocus={() => setOpen(true)}
        // A click in a box that already has focus opens the list too.
        onClick={() => setOpen(true)}
        onKeyDown={(event) => {
          if (!listed) {
            if (event.key === "ArrowDown" && value === "" && recent.length > 0) {
              event.preventDefault();
              setOpen(true);
              setActive(0);
            }
            return;
          }
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            const step = event.key === "ArrowDown" ? 1 : -1;
            setActive((i) => Math.min(Math.max(i + step, 0), recent.length - 1));
          } else if (event.key === "Enter" && recent[active]) {
            event.preventDefault();
            openJob(recent[active]);
          } else if (event.key === "Escape") {
            event.preventDefault();
            event.stopPropagation();
            close();
          }
        }}
        onChange={(event) => {
          setValue(event.target.value);
          setActive(-1);
          const cleared = !(event.nativeEvent as InputEvent).inputType;
          if ((pathname === "/search" || given) && event.target.value === "" && cleared) {
            const jobs = rememberedJobs();
            restoreScrollOn(jobs);
            router.push(jobs);
          }
        }}
      />
      {listed && (
        <RecentJobs
          id={listId}
          labelId={labelId}
          jobs={recent}
          active={active}
          onPick={openJob}
          onHover={setActive}
        />
      )}
    </div>
  );
}

/** The field itself: everything but the value is the same wherever it is. */
function Field(
  props: { id: string } & Omit<
    ComponentProps<typeof SearchField>,
    "label" | "name" | "placeholder" | "enterKeyHint"
  >,
) {
  return (
    <SearchField
      label="Search Jobs"
      name="q"
      placeholder="Search jobs"
      enterKeyHint="search"
      {...props}
    />
  );
}
