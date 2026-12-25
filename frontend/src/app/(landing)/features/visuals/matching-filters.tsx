import { ArrowsDownUpIcon, ListMagnifyingGlassIcon } from "@phosphor-icons/react/ssr";
import type { ComponentType, ReactNode } from "react";

import {
  ChevronDownIcon,
  FilterIcon,
  JobTypeIcon,
  PinIcon,
  PlusIcon,
  RoleIcon,
} from "@/components/icons";
import { MatchGlyph } from "@/components/match-badge";
import { cn } from "@/lib/cn";
import { matchBand } from "@/lib/match";

import { FaviconLogo } from "../../favicon-logo";
import { followedJob } from "../../feature-data";
import "./matching.css";
import { Act, During, Frame, LIFTED, Moves, Pointer, Scene } from "./scene";

/** When each thing happens, in seconds. A filter has 1.7 s: it takes its
 *  pick, the job it rules out is marked and goes, and the list closes up. */
const OPEN = 1.4;
const PICK = 2.8;
const FIRST = 3.7;
const EACH = 1.7;
const LANDS = FIRST + 3 * EACH;

/** The saved filter's three picks, in the filter row's own order. */
const PICKS = [
  { icon: PinIcon, field: "Location", value: "Washington" },
  { icon: RoleIcon, field: "Role", value: "Software Engineer" },
  { icon: JobTypeIcon, field: "Job Type", value: "Internship" },
];
const pickAt = (pick: number) => FIRST + pick * EACH;
const marksAt = (pick: number) => pickAt(pick) + 0.45;
const goesAt = (pick: number) => pickAt(pick) + 1;

type Job = {
  company: string;
  domain: string;
  title: string;
  /** Its place, its workplace and its job type, as the card lists them. */
  facts: [string, string, string];
  score: number;
  /** The pick that rules it out, by its place in PICKS. */
  out?: number;
};

/**
 * Best match first. The first three score higher than the job the student
 * wants, and each is wrong in one way a score does not know: its place, its
 * role or its type. Every employer has a company job board that the scraper
 * reads (scraper/boards.csv), and each title is of the role the picture says
 * (role_resolver.py).
 */
const JOBS: Job[] = [
  {
    company: "Cloudflare",
    domain: "cloudflare.com",
    title: "Software Engineer Intern",
    facts: ["Austin, TX", "Hybrid", "Internship"],
    score: 96,
    out: 0,
  },
  {
    company: "Snowflake",
    domain: "snowflake.com",
    title: "Software Engineer, New Grad",
    facts: ["Bellevue, WA", "Hybrid", "Full-Time"],
    score: 94,
    out: 2,
  },
  {
    company: "Nordstrom",
    domain: "nordstrom.com",
    title: "Data Analyst Intern",
    facts: ["Seattle, WA", "On-Site", "Internship"],
    score: 92,
    out: 1,
  },
  { ...followedJob, facts: ["Seattle, WA", "Hybrid", "Internship"] },
  {
    company: "Pinterest",
    domain: "pinterest.com",
    title: "Backend Engineer Intern",
    facts: ["Seattle, WA", "Hybrid", "Internship"],
    score: 87,
  },
  {
    company: "Zillow",
    domain: "zillow.com",
    title: "Mobile Engineer Intern",
    facts: ["Seattle, WA", "Remote", "Internship"],
    score: 82,
  },
  {
    company: "T-Mobile",
    domain: "t-mobile.com",
    title: "Full Stack Engineer Intern",
    facts: ["Bellevue, WA", "On-Site", "Internship"],
    score: 78,
  },
];

/** Each job's last place in the list, and when a job above it goes and it
 *  moves up one. */
const ROWS = JOBS.map((job, i) => {
  const above = JOBS.slice(0, i).flatMap(({ out }) =>
    out !== undefined && (job.out === undefined || out < job.out) ? [out] : [],
  );
  return { job, slot: i - above.length, moves: above.sort() };
});

/**
 * The student's best match is not the highest score (2026-12-24): three jobs
 * above it are in the wrong place, of the wrong role or of the wrong type.
 * They pick their saved filter; its three picks go into the filter row one at
 * a time, each takes out the job it rules out, and the job they want ends at
 * the top.
 *
 * The app sets the three picks at once, and the list narrows in one step. A
 * default saved filter needs no click: a new visit to the Jobs page has it on
 * already (`(seeker)/jobs/saved-filters.tsx`). Workplace is left out of the
 * row, and the row is on two lines.
 */
export function BestMatchVisual() {
  return (
    <Scene>
      <div className="match-list">
        <Frame className="inset-0" inner="overflow-visible">
          <div className="match-rows">
            {ROWS.map(({ job, slot, moves }) => (
              <div
                key={job.company}
                className="match-row"
                style={{ top: `calc(${slot} * var(--row))` }}
              >
                <Moves
                  steps={moves.map((pick) => ({
                    at: goesAt(pick) + 0.12,
                    from: "translateY(var(--row))",
                    length: 0.5,
                  }))}
                >
                  <Row job={job} />
                </Moves>
              </div>
            ))}
          </div>
          <FilterRow />
        </Frame>
        <Pointer
          leg={0.55}
          stops={[
            { x: 19, y: "calc(var(--head) + 1.4 * var(--row))", at: 0.3 },
            { x: 17.3, y: 3.4, at: OPEN - 0.55, press: true, over: "hand" },
            { x: 20.5, y: 6.65, at: PICK - 0.65, leg: 0.4, press: PICK, over: "hand" },
            { x: "calc(var(--w) - 5.4em)", y: 3, at: PICK + 0.35, leg: 0.6 },
            {
              x: 21.6,
              y: "calc(var(--head) + 0.6 * var(--row))",
              at: LANDS + 0.1,
              leg: 0.6,
              over: "hand",
            },
          ]}
        />
      </div>
    </Scene>
  );
}

/** The Jobs page's filter row (`(seeker)/jobs/filters.tsx`). */
function FilterRow() {
  return (
    <div className="match-filters">
      <div className="flex items-center gap-[0.5em]">
        <Chip icon={ArrowsDownUpIcon}>Best Match</Chip>
        <div className="relative">
          <Chip icon={ListMagnifyingGlassIcon} pick="Software Internships" at={PICK + 0.2}>
            Saved Filters
          </Chip>
          <During from={OPEN + 0.1} to={PICK + 0.15} className="absolute top-[2.65em] left-0 z-10">
            <Menu />
          </During>
        </div>
        <span className="bg-well ml-auto grid size-[2.3em] place-items-center rounded-full">
          <FilterIcon className="size-[1.1em]" />
        </span>
      </div>
      <div className="flex gap-[0.4em]">
        {PICKS.map(({ icon, field, value }, i) => (
          <Chip key={field} icon={icon} pick={value} at={pickAt(i)} lit>
            {field}
          </Chip>
        ))}
      </div>
    </div>
  );
}

/** A filter: its field's name, then its pick's, as the app's says
 *  (shared-ui/field-facet.tsx). `lit` is the picture's own: a green edge as
 *  the pick goes in, so the eye finds it. */
function Chip({
  icon: Icon,
  pick,
  at = 0,
  lit,
  children,
}: {
  icon: ComponentType<{ className?: string }>;
  pick?: string;
  at?: number;
  lit?: boolean;
  children: string;
}) {
  const words = "text-[0.86em] whitespace-nowrap";
  return (
    <span className="border-border-surface match-chip relative flex h-[2.3em] items-center rounded-full border bg-white">
      {lit && (
        <During from={at} to={at + 1.2} className="absolute -inset-px">
          <span className="border-positive block h-full rounded-full border-[0.14em]" />
        </During>
      )}
      <Icon className="size-[1.05em] shrink-0" />
      {pick ? (
        <span className="grid *:[grid-area:1/1]">
          <Act leave at={at} length={0.12} className={words}>
            {children}
          </Act>
          <Act at={at} length={0.3} from="translateY(0.35em)" className={cn(words, "font-medium")}>
            {pick}
          </Act>
        </span>
      ) : (
        <span className={cn(words, "font-medium")}>{children}</span>
      )}
      <ChevronDownIcon className="match-caret text-ink-meta size-[0.85em] shrink-0" />
    </span>
  );
}

/** Saved Filters, open. With no filter picked yet the app has Save as New
 *  greyed out. */
function Menu() {
  const row = "relative flex h-[2.4em] items-center rounded-[0.5em] px-[0.7em]";
  return (
    <div className="w-[15em] rounded-[0.8em] bg-white p-[0.4em] whitespace-nowrap shadow-[var(--pipe-lift)]">
      <div className={row}>
        <Act
          at={PICK - 0.35}
          length={0.15}
          className="bg-hover absolute inset-0 rounded-[inherit]"
        />
        <span className="relative text-[0.86em]">Software Internships</span>
        <span className="text-ink-meta relative ml-auto text-[0.74em]">Default</span>
      </div>
      <div className={row}>
        <span className="text-[0.86em]">Remote Data Roles</span>
      </div>
      <div className="bg-border my-[0.35em] h-px" />
      <div className={cn(row, "gap-[0.45em] opacity-50")}>
        <PlusIcon className="size-[1em]" />
        <span className="text-[0.86em]">Save as New</span>
      </div>
    </div>
  );
}

/** One job, as the Jobs page's compact card has it
 *  (`(seeker)/jobs/compact-job-card.tsx`). */
function Row({ job }: { job: Job }) {
  const { out } = job;
  const best = job.company === followedJob.company;
  const card = (
    <div className="relative flex h-(--row) items-center gap-[0.85em] px-[1.05em]">
      <span className="bg-border-subtle absolute inset-x-[1.05em] top-0 h-px" />
      {best && (
        <Act
          at={LANDS}
          length={0.4}
          from="scale(0.98)"
          className={cn(LIFTED, "-inset-x-[0.95em] inset-y-[0.05em]")}
        />
      )}
      <FaviconLogo domain={job.domain} className="relative size-[2.7em] rounded-[0.55em]" />
      <div className="relative min-w-0 flex-1 whitespace-nowrap">
        <div className="text-[1.16em] leading-[1.35] font-semibold">
          <Marked at={out === 1 ? marksAt(1) : undefined}>{job.title}</Marked>
        </div>
        <p className="text-[0.9em] leading-[1.4]">{job.company}</p>
        <div className="text-ink-muted flex text-[0.9em] leading-[1.45]">
          {job.facts.map((fact, i) => (
            <span key={fact}>
              {i > 0 && <span className="mx-[0.35em]">·</span>}
              <Marked at={out !== undefined && out !== 1 && out === i ? marksAt(out) : undefined}>
                {fact}
              </Marked>
            </span>
          ))}
        </div>
      </div>
      <div className="match-score">
        <span className="match-ring relative grid place-items-center">
          <MatchGlyph score={job.score} className="absolute inset-0 size-full" />
          <span className="text-[0.94em] font-semibold tabular-nums">
            {job.score}
            <span className="text-ink-meta text-[0.62em] font-normal">%</span>
          </span>
        </span>
        <span className="match-band text-[0.74em] leading-[1.3] font-semibold">
          {matchBand(job.score)}
        </span>
      </div>
    </div>
  );
  if (out === undefined) return card;
  return (
    <Act leave at={goesAt(out)} length={0.3}>
      {card}
    </Act>
  );
}

/** What a pick rules a job out for, struck through as the pick goes in. */
function Marked({ at, children }: { at?: number; children: ReactNode }) {
  if (at === undefined) return children;
  return (
    <span className="relative inline-block">
      <Act
        at={at}
        length={0.2}
        className="bg-danger-tint absolute inset-x-[-0.3em] inset-y-0 rounded-[0.3em]"
      />
      <span className="relative">{children}</span>
      <Act
        shown
        at={at}
        length={0.35}
        from="scaleX(0)"
        className="bg-danger absolute inset-x-[-0.15em] top-[calc(50%-0.05em)] h-[0.14em] origin-left rounded-full"
      />
    </span>
  );
}
