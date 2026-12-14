"use client";

import { BellRingingIcon, LinkSimpleIcon, ToolboxIcon } from "@phosphor-icons/react/ssr";
import { formatDistanceToNowStrict } from "date-fns";
import Link from "next/link";
import { useId, useState, useSyncExternalStore, type FormEvent, type ReactNode } from "react";

import { CompanyLogo } from "@/components/company-logo";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/shadcn/popover";
import { ArrowRightIcon, BellIcon, PlusIcon } from "@/components/icons";
import { Card } from "@/components/ui/card";
import { IconButton } from "@/components/ui/icon-button";
import { SectionHeading } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";

import { readViewed, readViewedOnServer, subscribeViewed } from "./recently-viewed";

/*
 * THE SEARCH TOOLKIT, A DRAFT (2026-12-14, the user's pick of five groups):
 * a column beside the Card View's cards with the three moves of a search,
 * bring a job in (a pasted link), run a search again (saved searches, with
 * alerts) and go back to a job (Recently Viewed). It stands at the page's
 * right edge in both views, from a 1280px window up (`SHOWN`), and the cards,
 * the list and the job narrow to make its room (the user's call: "Try to
 * always have the column"). Below that a Tools button in the top row opens
 * the same tools. The right column of 2026-11-09 was taken out because it
 * narrowed the cards (docs/auto_apply_in_jobs.md); this one does on purpose.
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

type Placement = "cards" | "split";

/** The column shows from 74rem of <main> (1184px, a 1280px window), in
 *  both views: the split view's panel then has 832px for the list's
 *  narrowest (320px) and a job of 512px, and the Card View's card is 840px.
 *  Its panels are 256px: at 288px a 1512px window left the list 422px, 21px
 *  short of the width where a list card keeps its grey score box.
 *  Narrower, the job's pane fell under 480px and the column hides for the
 *  Tools button. jobs-rail.tsx narrows the list at the same width, and
 *  list-views.tsx lets the cards grow; change the three together. */
const COLUMN: Record<Placement, string> = {
  cards: "sticky top-0 self-start py-6",
  // Level with the split header's search, 16px under the bar.
  split: "overflow-y-auto pt-4 pb-6",
};

export function SearchToolkit({ placement }: { placement: Placement }) {
  return (
    <aside
      aria-label="Search Tools"
      className={cn("hidden w-72 shrink-0 pr-8 @min-[74rem]/main:block", COLUMN[placement])}
    >
      <div className="flex flex-col gap-4">
        <ToolPanels framed />
      </div>
    </aside>
  );
}

/** The column's tools behind one round button in the top row, beside the
 *  view switch, where the column does not fit: the All Filters button's look
 *  (ui/filter-actions.tsx), opening a popover with the three tools under one
 *  edge, divided by rules, as the bell's list is. */
export function SearchToolsButton() {
  return (
    <Popover>
      <PopoverTrigger
        render={
          <IconButton
            label="Search Tools"
            variant="soft"
            className="size-9 shrink-0 @min-[74rem]/main:hidden"
          >
            <ToolboxIcon className="size-4" />
          </IconButton>
        }
      />
      <PopoverContent
        align="end"
        sideOffset={8}
        className="max-h-[min(40rem,var(--available-height))] w-80 gap-0 overflow-y-auto p-0"
      >
        <div className="divide-border-subtle flex flex-col divide-y">
          <ToolPanels framed={false} />
        </div>
      </PopoverContent>
    </Popover>
  );
}

function ToolPanels({ framed }: { framed: boolean }) {
  return (
    <>
      <PasteLink framed={framed} />
      <SavedSearches framed={framed} />
      <RecentlyViewed framed={framed} />
    </>
  );
}

/** A tool's box: a card in the column, a plain stretch of the popover. */
function ToolSection({
  framed,
  labelledBy,
  children,
}: {
  framed: boolean;
  labelledBy: string;
  children: ReactNode;
}) {
  return framed ? (
    <Card as="section" aria-labelledby={labelledBy}>
      {children}
    </Card>
  ) : (
    <section aria-labelledby={labelledBy} className="p-4">
      {children}
    </section>
  );
}

function PasteLink({ framed }: { framed: boolean }) {
  const id = useId();
  const [link, setLink] = useState("");
  const [sent, setSent] = useState(false);
  const valid = /^https?:\/\/\S+\.\S+/.test(link.trim());

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) setSent(true);
  }

  return (
    <ToolSection framed={framed} labelledBy={id}>
      <SectionHeading id={id}>Add a Job by Link</SectionHeading>
      <p className="text-note text-ink-meta mt-1">
        Found a job somewhere else? Paste its link to save it and see your match.
      </p>
      {/* The page's search pill (ui/search-field.tsx), with its glyph a link
          and a round submit at its end, filled once the text is a link. */}
      <form onSubmit={submit} className="group/paste relative mt-3">
        <label htmlFor={`${id}-link`} className="sr-only">
          Job Link
        </label>
        <LinkSimpleIcon
          aria-hidden
          className="text-ink-meta group-focus-within/paste:text-ink pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 transition-colors duration-150"
        />
        <input
          id={`${id}-link`}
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
    </ToolSection>
  );
}

function SavedSearches({ framed }: { framed: boolean }) {
  const id = useId();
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
    <ToolSection framed={framed} labelledBy={id}>
      <SectionHeading
        id={id}
        action={
          // The Experiences headings' plus (bank-screen.tsx): in the 256px
          // column the words "Save Search" pushed the title to two lines.
          <IconButton place="heading" label="Save This Search" onClick={saveCurrent}>
            <PlusIcon aria-hidden />
          </IconButton>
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
    </ToolSection>
  );
}

function RecentlyViewed({ framed }: { framed: boolean }) {
  const id = useId();
  const jobs = useSyncExternalStore(subscribeViewed, readViewed, readViewedOnServer);

  return (
    <ToolSection framed={framed} labelledBy={id}>
      <SectionHeading id={id}>Recently Viewed</SectionHeading>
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
    </ToolSection>
  );
}
