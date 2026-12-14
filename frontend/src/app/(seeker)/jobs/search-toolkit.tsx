"use client";

import { BellRingingIcon, LinkSimpleIcon } from "@phosphor-icons/react/ssr";
import { formatDistanceToNowStrict } from "date-fns";
import Link from "next/link";
import { useState, useSyncExternalStore, type FormEvent } from "react";

import { CompanyLogo } from "@/components/company-logo";
import { ArrowRightIcon, BellIcon, PlusIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { IconButton } from "@/components/ui/icon-button";
import { SectionHeading } from "@/components/ui/section-heading";

import { readViewed, readViewedOnServer, subscribeViewed } from "./recently-viewed";

/*
 * THE SEARCH TOOLKIT, A DRAFT (2026-12-14, the user's pick of five groups):
 * a column beside the Card View's cards with the three moves of a search,
 * bring a job in (a pasted link), run a search again (saved searches, with
 * alerts) and go back to a job (Recently Viewed). It shows only where it
 * fits beside a full 944px card, from 83rem of main (the feed's 1008px, the
 * column's 288px and a 32px gutter after it), so it never narrows a card,
 * which is why the right column of 2026-11-09 was taken out
 * (docs/auto_apply_in_jobs.md). The split view has no column.
 *
 * What is real here: Recently Viewed, kept in this browser
 * (./recently-viewed.ts). What is not: the paste box reads no link, and
 * the saved searches are samples with made-up counts and alerts; Save
 * Search adds the current search to the list for this visit only.
 */

type SavedSearch = {
  name: string;
  summary: string;
  href: string;
  fresh: number;
  alerts: boolean;
};

const SAMPLES: SavedSearch[] = [
  {
    name: "Software Engineering Internships",
    summary: "Software engineer · Internship · Remote",
    href: "/search?q=software+engineer&job_type=internship&work_style=remote",
    fresh: 3,
    alerts: true,
  },
  {
    name: "Data Science, Summer 2027",
    summary: "Data science · Starts summer 2027",
    href: "/search?q=data+science&start_term=summer-2027",
    fresh: 12,
    alerts: false,
  },
  {
    name: "Product Design",
    summary: "Product design · Hybrid",
    href: "/search?q=product+design&work_style=hybrid",
    fresh: 0,
    alerts: false,
  },
];

export function SearchToolkit() {
  return (
    <aside
      aria-label="Search Tools"
      className="sticky top-0 hidden w-80 shrink-0 self-start py-6 pr-8 @min-[83rem]/main:block"
    >
      <div className="flex flex-col gap-4">
        <PasteLink />
        <SavedSearches />
        <RecentlyViewed />
      </div>
    </aside>
  );
}

function PasteLink() {
  const [link, setLink] = useState("");
  const [sent, setSent] = useState(false);
  const valid = /^https?:\/\/\S+\.\S+/.test(link.trim());

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) setSent(true);
  }

  return (
    <Card as="section" aria-labelledby="paste-job">
      <SectionHeading id="paste-job">Add a Job by Link</SectionHeading>
      <p className="text-note text-ink-meta mt-1">
        Found a job somewhere else? Paste its link to save it and see your match.
      </p>
      {/* The page's search pill (ui/search-field.tsx), with its glyph a link
          and a round submit at its end, filled once the text is a link. */}
      <form onSubmit={submit} className="group/paste relative mt-3">
        <label htmlFor="paste-job-link" className="sr-only">
          Job Link
        </label>
        <LinkSimpleIcon
          aria-hidden
          className="text-ink-meta group-focus-within/paste:text-ink pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 transition-colors duration-150"
        />
        <input
          id="paste-job-link"
          type="url"
          inputMode="url"
          autoComplete="off"
          value={link}
          onChange={(event) => {
            setLink(event.target.value);
            setSent(false);
          }}
          placeholder="Paste a job link"
          className="bg-panel border-border-control hover:not-focus-visible:border-ink-meta text-ink sm:text-body placeholder:text-ink-meta focus-visible:border-brand focus-visible:ring-brand-ring h-10 w-full rounded-full border pr-11 pl-9.5 text-base/5 transition-colors duration-150 focus-visible:ring-1 focus-visible:outline-none"
        />
        <button
          type="submit"
          aria-label="Add Job"
          disabled={!valid}
          className="bg-brand text-on-brand hover:bg-brand-hover disabled:bg-inert-tint disabled:text-ink-meta focus-visible:ring-brand-ring absolute top-1/2 right-1 flex size-8 -translate-y-1/2 items-center justify-center rounded-full transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none"
        >
          <ArrowRightIcon className="size-4" />
        </button>
      </form>
      {sent && (
        <p role="status" className="text-note text-ink-meta mt-2">
          Draft: adding a job from a link isn&rsquo;t built yet.
        </p>
      )}
    </Card>
  );
}

function SavedSearches() {
  const [searches, setSearches] = useState(SAMPLES);

  function saveCurrent() {
    const q = new URLSearchParams(location.search).get("q")?.trim();
    const name = q ? q.replace(/\b\w/g, (c) => c.toUpperCase()) : "All Jobs";
    setSearches((kept) => [
      {
        name,
        summary: "Saved just now",
        href: location.pathname + location.search,
        fresh: 0,
        alerts: false,
      },
      ...kept,
    ]);
  }

  function toggleAlerts(index: number) {
    setSearches((kept) =>
      kept.map((search, i) => (i === index ? { ...search, alerts: !search.alerts } : search)),
    );
  }

  return (
    <Card as="section" aria-labelledby="saved-searches">
      <SectionHeading
        id="saved-searches"
        action={
          <Button variant="section" size="section" onClick={saveCurrent}>
            <PlusIcon /> Save Search
          </Button>
        }
      >
        Saved Searches
      </SectionHeading>
      <ul className="mt-1.5 flex flex-col">
        {searches.map((search, i) => (
          <li
            key={`${search.name}-${i}`}
            className="group/saved border-border-subtle relative flex items-center gap-2 border-b py-2.5 last:border-b-0 last:pb-0"
          >
            <div className="min-w-0 flex-1">
              {/* The name takes two lines before it is cut: it is the
                  student's own name for the search. The count of new jobs
                  leads the line under it, in brand, where a tag beside the
                  name cut "Software Engineering Internships" to its first
                  two words. */}
              <Link
                href={search.href}
                className="text-label text-ink group-hover/saved:text-brand focus-visible:ring-brand-ring line-clamp-2 rounded-xs font-semibold transition-colors duration-150 after:absolute after:inset-0 focus-visible:ring-2 focus-visible:outline-none"
              >
                {search.name}
              </Link>
              <p className="text-note text-ink-meta truncate">
                {search.fresh > 0 && (
                  <span className="text-brand font-semibold">{search.fresh} new · </span>
                )}
                {search.summary}
              </p>
            </div>
            <IconButton
              label={search.alerts ? "Turn Off Alerts" : "Turn On Alerts"}
              variant="quiet"
              place="row"
              aria-pressed={search.alerts}
              onClick={() => toggleAlerts(i)}
              className="relative z-1 shrink-0"
            >
              {search.alerts ? <BellRingingIcon className="text-brand" /> : <BellIcon />}
            </IconButton>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function RecentlyViewed() {
  const jobs = useSyncExternalStore(subscribeViewed, readViewed, readViewedOnServer);

  return (
    <Card as="section" aria-labelledby="recently-viewed">
      <SectionHeading id="recently-viewed">Recently Viewed</SectionHeading>
      {jobs.length === 0 ? (
        <p className="text-note text-ink-meta mt-1">
          Jobs you open show up here, so you can find them again.
        </p>
      ) : (
        <ul className="mt-1.5 flex flex-col">
          {jobs.map((job) => (
            <li
              key={job.id}
              className="group/viewed relative flex items-center gap-3 py-2 last:pb-0"
            >
              <CompanyLogo
                name={job.company}
                src={job.logo}
                className="text-note rounded-control size-8 shrink-0"
              />
              <div className="min-w-0 flex-1">
                <Link
                  href={`/jobs/${encodeURIComponent(job.id)}`}
                  className="text-label text-ink group-hover/viewed:text-brand focus-visible:ring-brand-ring block truncate rounded-xs font-semibold transition-colors duration-150 after:absolute after:inset-0 focus-visible:ring-2 focus-visible:outline-none"
                >
                  {job.title}
                </Link>
                <p className="text-note text-ink-meta truncate">
                  {job.company} · {formatDistanceToNowStrict(job.at)} ago
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
