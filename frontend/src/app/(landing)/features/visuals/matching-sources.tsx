import { DotsThreeIcon } from "@phosphor-icons/react/ssr";
import type { CSSProperties } from "react";

import { LightningRoundedIcon } from "@/components/custom-icons";
import {
  BookmarkIcon,
  ChevronDownIcon,
  ExternalLinkIcon,
  SearchIcon,
  TailorIcon,
} from "@/components/icons";
import { MatchGlyph } from "@/components/match-badge";
import { cn } from "@/lib/cn";
import { matchBand } from "@/lib/match";

import { FaviconLogo } from "../../favicon-logo";
import { followedJob } from "../../feature-data";
import "./matching.css";
import { Act, Frame, Moves, Pointer, Scene, Typed } from "./scene";

/** When each thing happens, in seconds: the wall, the list, the search and
 *  the way to apply, each done before the next begins. */
const PAGE = 1.6;
const FLY = 1.95;
const LANDS = FLY + 1.2;
const CLICK = 5;
const TYPE = 5.25;
const LETTER = 0.045;
const QUERY = "software engineer intern";
const FOUND = TYPE + QUERY.length * LETTER + 0.35;
const ARROW = FOUND + 1.7;
const PICK = ARROW + 1.35;

type Job = {
  company: string;
  domain: string;
  title: string;
  posted: string;
  score: number;
  /** The search does not name its role. */
  out?: boolean;
};

/** The first jobs in the list, best match first. Every employer is on
 *  scraper/boards.csv. */
const JOBS: Job[] = [
  {
    company: "Figma",
    domain: "figma.com",
    title: "Data Science Intern",
    posted: "1 hour ago",
    score: 93,
    out: true,
  },
  { ...followedJob, posted: "2 hours ago" },
  {
    company: "Capital One",
    domain: "capitalone.com",
    title: "Data Analyst Intern",
    posted: "3 hours ago",
    score: 88,
    out: true,
  },
  {
    company: "Nike",
    domain: "nike.com",
    title: "Software Engineer Intern",
    posted: "5 hours ago",
    score: 86,
  },
  {
    company: "Visa",
    domain: "visa.com",
    title: "Software Engineer Intern",
    posted: "8 hours ago",
    score: 78,
  },
  {
    company: "Disney",
    domain: "disney.com",
    title: "Software Engineer Intern",
    posted: "1 day ago",
    score: 75,
  },
];

/** Each job's last place in the list, and how many above it the search takes
 *  out. */
const ROWS = JOBS.map((job, i) => {
  const gone = JOBS.slice(0, i).filter(({ out }) => out).length;
  return { job, slot: job.out ? i : i - gone, up: job.out ? 0 : gone };
});

/** The wall, a row of six at a time (five in a square box, where the last
 *  has its place too). All are on scraper/boards.csv. */
const WALL = [
  ...["spotify.com", "stripe.com", "nytimes.com", "target.com", "adobe.com", "disney.com"],
  ...["nike.com", "mayoclinic.org", "netflix.com", "figma.com", "goldmansachs.com", "etsy.com"],
  ...["pfizer.com", "visa.com", "duolingo.com", "jnj.com", "nvidia.com", "pinterest.com"],
  ...["mastercard.com", "lyft.com", "capitalone.com", "walmart.com", "spacex.com", "roblox.com"],
  "accenture.com",
];

/** The wall's logos in the list's order: the jobs in view, then the rest,
 *  whose rows run on under the box's foot. */
const LOGOS = [
  ...ROWS.map(({ job, ...row }) => ({ domain: job.domain, out: job.out, ...row })),
  ...WALL.filter((domain) => !JOBS.some((job) => job.domain === domain)).map((domain, i) => ({
    domain,
    out: false,
    slot: JOBS.length + i,
    up: 0,
  })),
];

const gone = FOUND + 0.12;
const above = (up: number) =>
  up ? [{ at: gone, from: `translateY(calc(${up} * var(--step)))`, length: 0.5 }] : [];

/**
 * One list in place of many careers pages (2026-12-24): a wall of employers'
 * logos becomes the Jobs page, each logo going to its job's card and the rest
 * to the list below the box's foot. The student searches it, the list
 * shortens, and the menu beside Auto Apply holds the way to the company's own
 * application.
 *
 * The page is the app's Cards view (`(seeker)/jobs/listing-card.tsx`) with
 * each card's row of facts left out, so that three cards show. In the app a
 * search runs on Enter. The count is what the committed feed snapshot holds
 * for this search (`backend/data/feed.json`, titles).
 */
export function SourcesVisual() {
  return (
    <Scene>
      <div className="match-wall">
        <Act shown at={PAGE} length={0.7} from="translateY(100%)" className="match-jobs">
          <Frame className="inset-0" inner="overflow-visible">
            <SearchRow />
            {ROWS.map(({ job, slot, up }, i) => (
              <div
                key={job.company}
                className="match-job-row"
                style={{ "--slot": slot } as CSSProperties}
              >
                <Moves steps={above(up)}>
                  <Card job={job} reads={LANDS - 0.3 + i * 0.12} />
                </Moves>
              </div>
            ))}
          </Frame>
        </Act>
        {LOGOS.map(({ domain, slot, up, out }, i) => (
          <Logo key={domain} domain={domain} slot={slot} up={up} out={out} order={i} />
        ))}
        <Act at={ARROW + 0.1} length={0.2} from="translateY(-0.4em)" className="match-menu">
          <Menu />
        </Act>
        <Pointer
          leg={0.6}
          stops={[
            { x: "calc(var(--in) + 17em)", y: "calc(var(--list) + 9em)", at: CLICK - 0.9 },
            {
              x: "calc(var(--in) + 15.1em)",
              y: "calc(var(--list) - 2.1em)",
              at: CLICK - 0.6,
              press: true,
              over: "text",
            },
            {
              x: "calc(var(--in) + 9.55em)",
              y: "calc(var(--list) + 6.65em)",
              at: ARROW - 0.65,
              leg: 0.65,
              press: true,
              over: "hand",
            },
            {
              x: "calc(var(--in) + 18.9em)",
              y: "calc(var(--list) + 14.7em)",
              at: PICK - 0.6,
              over: "hand",
            },
          ]}
        />
      </div>
    </Scene>
  );
}

/** One employer: on the wall, then at its job in the list. */
function Logo({
  domain,
  slot,
  up,
  out,
  order,
}: {
  domain: string;
  slot: number;
  up: number;
  out?: boolean;
  order: number;
}) {
  const place = WALL.indexOf(domain);
  const flies = FLY + order * 0.012;
  const tile = (
    <Act
      shown
      at={flies}
      length={LANDS - FLY}
      from="translate(var(--to-wall-x), var(--to-wall-y)) scale(var(--big))"
      className="match-fly relative"
    >
      <Act at={0.1 + ((place * 7) % WALL.length) * 0.03} length={0.4} from="scale(0.6)">
        <Act
          leave
          at={flies + 0.7}
          length={0.4}
          className="absolute inset-0 rounded-[0.55em] shadow-[0_0.5em_0.9em_-0.3em_rgb(15_23_42/0.35)]"
        />
        {/* Drawn over twice its size on the wall, so a sharper copy than the
            component's own. */}
        <FaviconLogo
          src={`https://www.google.com/s2/favicons?domain=${domain}&sz=128`}
          eager
          className="relative size-(--logo) rounded-[0.55em]"
        />
      </Act>
    </Act>
  );
  return (
    <div
      className="match-logo"
      style={
        {
          "--slot": slot,
          // Its place in the list as the wall empties, before the search.
          "--row": slot + up,
          "--c6": place % 6,
          "--r6": Math.floor(place / 6),
          "--c5": place % 5,
          "--r5": Math.floor(place / 5),
        } as CSSProperties
      }
    >
      <Moves steps={above(up)}>
        {out ? (
          <Act leave at={FOUND} length={0.3}>
            {tile}
          </Act>
        ) : (
          tile
        )}
      </Moves>
    </div>
  );
}

/** The page's top row: the search and, once it has run, how many it found
 *  (`(seeker)/search/search-top-row.tsx`). */
function SearchRow() {
  return (
    <div className="absolute inset-x-[0.9em] top-[1em] flex h-[2.7em] items-center gap-[0.8em] whitespace-nowrap">
      <div className="border-border-control relative flex h-full w-[17em] items-center gap-[0.6em] rounded-full border bg-white pl-[1em]">
        <Act
          at={CLICK}
          length={0.15}
          className="border-brand absolute -inset-px rounded-[inherit] border-[0.14em]"
        />
        <SearchIcon className="text-ink-meta size-[1.1em] shrink-0" />
        <span className="grid text-[0.98em] *:[grid-area:1/1]">
          <Act leave at={TYPE} length={0.05} className="text-ink-meta">
            Search jobs
          </Act>
          <Typed at={TYPE} each={LETTER}>
            {QUERY}
          </Typed>
        </span>
      </div>
      <Act
        at={FOUND + 0.2}
        length={0.3}
        from="scale(0.85)"
        className="bg-brand-tint text-ink-muted rounded-full px-[0.8em] py-[0.25em]"
      >
        <span className="text-[0.9em] font-medium tabular-nums">343 Jobs</span>
      </Act>
    </div>
  );
}

/** One job's card. It comes with the page, empty, and its words read in once
 *  its logo is there. */
function Card({ job, reads }: { job: Job; reads: number }) {
  const glyph = "size-[1.15em] text-ink-meta";
  const card = (
    <div className="border-border-surface h-(--card) rounded-[0.9em] border bg-white">
      <Act at={reads} length={0.35} className="flex h-full gap-[0.8em] p-[0.8em]">
        <div className="min-w-0 flex-1 whitespace-nowrap">
          <div className="flex h-(--logo) items-center pl-[calc(var(--logo)+0.6em)]">
            <span className="text-[0.96em] font-medium">{job.company}</span>
            <span className="text-ink-meta ml-[0.4em] text-[0.9em]">· {job.posted}</span>
            <span className="ml-auto flex items-center gap-[0.7em]">
              <BookmarkIcon className={glyph} />
              <DotsThreeIcon className={cn(glyph, "tool-wide")} />
            </span>
          </div>
          <p className="mt-[0.2em] h-[1.65em]">
            <span className="text-[1.2em] leading-[1.35] font-semibold">{job.title}</span>
          </p>
          <div className="mt-[0.45em] flex h-[2.2em] gap-[0.5em]">
            <span className="bg-brand flex items-center rounded-[0.55em] text-white">
              <span className="flex w-[7.6em] items-center justify-center gap-[0.4em]">
                <LightningRoundedIcon className="size-[1.05em]" />
                <span className="text-[0.86em] font-medium">Auto Apply</span>
              </span>
              <span className="grid h-full w-[2.1em] place-items-center border-l border-white/30">
                <ChevronDownIcon className="size-[0.95em]" />
              </span>
            </span>
            <span className="border-border-surface tool-wide items-center gap-[0.4em] rounded-[0.55em] border px-[0.8em]">
              <TailorIcon className="size-[1.05em]" />
              <span className="text-[0.86em] font-medium">Tailor My Resume</span>
            </span>
          </div>
        </div>
        <div className="bg-well flex w-[6em] shrink-0 flex-col items-center justify-center gap-[0.35em] rounded-[0.7em]">
          <span className="relative grid size-[3.9em] place-items-center">
            <MatchGlyph score={job.score} className="absolute inset-0 size-full" />
            <span className="text-[1.1em] font-semibold tabular-nums">
              {job.score}
              <span className="text-ink-meta text-[0.6em] font-normal">%</span>
            </span>
          </span>
          <span className="text-[0.9em] leading-[1.3] font-semibold">{matchBand(job.score)}</span>
        </div>
      </Act>
    </div>
  );
  if (!job.out) return card;
  return (
    <Act leave at={FOUND} length={0.3}>
      {card}
    </Act>
  );
}

/** The menu under Auto Apply's arrow (`(seeker)/jobs/apply-split-button.tsx`),
 *  its two ways to apply in the app's own words. */
function Menu() {
  const row = "relative flex gap-[0.7em] rounded-[0.6em] p-[0.65em]";
  const name = "text-[0.98em] leading-[1.35] font-medium";
  const line = "text-ink-meta text-[0.9em] leading-[1.35]";
  return (
    <div className="w-[20.5em] rounded-[0.8em] bg-white p-[0.4em] shadow-[var(--pipe-lift)]">
      <div className={row}>
        <LightningRoundedIcon className="text-brand mt-[0.1em] size-[1.1em] shrink-0" />
        <div>
          <p className={name}>Auto Apply</p>
          <p className={line}>
            WorkIt fills out the application in Chrome. You review it and submit.
          </p>
        </div>
      </div>
      <div className={row}>
        <Act
          at={PICK - 0.15}
          length={0.15}
          className="bg-hover absolute inset-0 rounded-[inherit]"
        />
        <ExternalLinkIcon className="relative mt-[0.1em] size-[1.1em] shrink-0" />
        <div className="relative">
          <p className={name}>Apply Manually</p>
          <p className={line}>Open the application site and apply yourself.</p>
        </div>
      </div>
    </div>
  );
}
