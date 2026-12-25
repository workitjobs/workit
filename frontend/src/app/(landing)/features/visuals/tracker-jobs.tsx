import {
  CheckIcon,
  DotsThreeIcon,
  ListMagnifyingGlassIcon,
  XIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType, ReactNode } from "react";

import { LightningRoundedIcon } from "@/components/custom-icons";
import {
  BookmarkIcon,
  CalendarIcon,
  ChevronDownIcon,
  CoinIcon,
  JobTypeIcon,
  LevelIcon,
  PinIcon,
  TailorIcon,
  workStyleIcon,
} from "@/components/icons";
import { MatchGlyph } from "@/components/match-badge";
import { matchTier } from "@/lib/match";

import { streams } from "../../data";
import { FaviconLogo } from "../../favicon-logo";
import { Act, Change } from "./scene";
import { EDGE, FilterRow, GLASS, H, PAGE_Y } from "./tracker-parts";

/**
 * The Jobs page, where the Application Tracker's first picture starts
 * (tracker-asked.tsx): the filter row and the list in Best Match order, each
 * job the app's own card (components/job-posting-card.tsx) with its facts,
 * its buttons and its match tile. A click on the bookmark saves the job, the
 * app's toast says where it went, and the card leaves the list, as it does
 * there: a saved job is on the Tracker and off this page.
 */

/** A card's places, in the page's em: its padding, its first line, the glyphs
 *  at that line's end, and the gap between two cards. */
const CARD = { pad: 1.1, line: 2.2, gap: 0.7, glyph: 1.1 };
/** The toast, in its own em: each part is as wide as said, so the pointer
 *  finds View. */
const TOAST = { high: 3, pad: 0.6, gap: 0.45, view: 3.1, undo: 3.3, close: 1.3 };
/** How far in from the page's right edge and up from the box's foot it is. */
const TOAST_IN = 0.9;

/** Where the pointer goes on this page, on the canvas. */
export const JOBS_POINTS = {
  save: {
    x: `calc(15em + var(--half) - ${GLASS}em - var(--zoom) * (var(--tile) + ${EDGE + CARD.pad + 1 + CARD.glyph * 1.5 + 0.8}em))`,
    y: `calc(${PAGE_Y}em + var(--zoom) * ${H.filters + CARD.pad + CARD.line / 2}em)`,
  },
  view: {
    x: `calc(15em + var(--half) - ${GLASS + TOAST_IN}em - var(--zoom) * ${TOAST.pad + TOAST.close + TOAST.undo + TOAST.view / 2 + 2 * TOAST.gap}em)`,
    y: `calc(100cqh - ${TOAST_IN}em - var(--zoom) * ${TOAST.high / 2 - 0.75}em)`,
  },
};

/** The site's own sample postings (data.ts), best match first. */
export const LIST = [streams.Greenhouse[0], streams.Ashby[2], streams.Ashby[0]];

export function JobsPage({ save, saved }: { save: number; saved: number }) {
  const [first, ...rest] = LIST;
  return (
    <div className="absolute inset-0 overflow-hidden bg-white">
      <div className="tracker-page absolute inset-0">
        <FilterRow
          sort="Best Match"
          facet={{ Icon: ListMagnifyingGlassIcon, label: "Saved Filters" }}
          settings={false}
        />
        <div className="absolute" style={{ top: `${H.filters}em`, insetInline: `${EDGE}em` }}>
          <Act leave at={saved} length={0.25} className="absolute inset-x-0 top-0">
            <JobCard job={first} save={save} />
          </Act>
          <Act
            shown
            at={saved + 0.1}
            length={0.5}
            from={`translateY(calc(var(--card) + ${CARD.gap}em))`}
            className="grid"
            style={{ gap: `${CARD.gap}em` }}
          >
            {rest.map((job) => (
              <JobCard key={job.company} job={job} />
            ))}
          </Act>
        </div>
      </div>
      {/* The window runs past the box's foot, so its foot is not the page's. */}
      <div
        className="absolute"
        style={{ right: `${TOAST_IN}em`, bottom: `calc(${2 - GLASS + TOAST_IN}em)` }}
      >
        <Act at={saved} length={0.3} from="translateY(0.8em)" className="tracker-page">
          <Toast />
        </Act>
      </div>
    </div>
  );
}

export type Posting = (typeof LIST)[number];

/** One job's card. The one saved (`save`) has its tailored resume already, as
 *  its row and the dialog say later. */
function JobCard({ job, save }: { job: Posting; save?: number }) {
  const score = job.card?.score ?? 0;
  const glyph = "size-[1.1em] text-ink-meta";
  return (
    <div
      className="border-border-surface flex h-(--card) gap-[1em] rounded-[0.9em] border bg-white"
      style={{ padding: `${CARD.pad}em` }}
    >
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-[0.6em]" style={{ height: `${CARD.line}em` }}>
          <FaviconLogo domain={job.domain} className="size-[2.2em] rounded-[0.5em]" />
          <span className="text-[0.84em] font-medium whitespace-nowrap">{job.company}</span>
          <span className="text-ink-meta -ml-[0.2em] text-[0.74em] whitespace-nowrap">
            · 2 hours ago
          </span>
          <span className="ml-auto flex items-center gap-[0.8em]">
            {save === undefined ? (
              <BookmarkIcon className={glyph} />
            ) : (
              <Change
                at={save}
                before={<BookmarkIcon className={glyph} />}
                after={
                  <span className="bg-white">
                    <BookmarkIcon filled className="text-brand size-[1.1em]" />
                  </span>
                }
              />
            )}
            <DotsThreeIcon className={glyph} />
          </span>
        </div>
        <p className="mt-[0.35em] h-[1.7em]">
          <span className="text-[1.14em] leading-[1.45] font-semibold whitespace-nowrap">
            {job.title}
          </span>
        </p>
        <div className="mt-[0.7em] flex h-[2.1em] gap-[0.5em] whitespace-nowrap">
          <span className="bg-brand flex items-center rounded-[0.55em] text-white">
            <LightningRoundedIcon className="ml-[0.8em] size-[1em]" />
            <span className="mx-[0.5em] text-[0.74em] font-medium">Auto Apply</span>
            <span className="grid h-full w-[1.8em] place-items-center border-l border-white/30">
              <ChevronDownIcon className="size-[0.85em]" />
            </span>
          </span>
          <span className="border-border-surface tool-wide items-center gap-[0.4em] rounded-[0.55em] border px-[0.8em]">
            <TailorIcon className="size-[0.95em]" />
            <span className="text-[0.74em] font-medium">
              {save === undefined ? "Tailor My Resume" : "Tailored Resume"}
            </span>
          </span>
        </div>
        <JobFacts job={job} />
      </div>
      <MatchTile score={score} />
    </div>
  );
}

/** A job's facts, under a rule, as its card and its own page have them. */
export function JobFacts({ job }: { job: Posting }) {
  const { location, facts } = job.card ?? { location: "", facts: ["", ""] };
  const [workplace, salary] = facts;
  return (
    <div className="border-border-subtle mt-[0.95em] grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1.2fr)] gap-x-[0.6em] gap-y-[0.7em] border-t pt-[0.85em]">
      <JobFact Icon={PinIcon} label="Location" value={location} />
      <JobFact Icon={JobTypeIcon} label="Job Type" value="Internship" />
      <JobFact Icon={CoinIcon} label="Salary" value={salary} />
      <JobFact Icon={workStyleIcon(workplace)} label="Workplace" value={workplace} />
      <JobFact Icon={LevelIcon} label="Level" value="Student" />
      <JobFact Icon={CalendarIcon} label="Start Date" value="Summer 2027" />
    </div>
  );
}

function JobFact({
  Icon,
  label,
  value,
}: {
  Icon: ComponentType<{ className?: string }>;
  label: string;
  value: string;
}) {
  return (
    <div className="min-w-0 whitespace-nowrap">
      <p className="text-ink-meta flex items-center gap-[0.3em]">
        <Icon className="size-[0.75em] shrink-0" />
        <span className="text-[0.64em] leading-[1.5]">{label}</span>
      </p>
      <p className="truncate text-[0.74em] leading-[1.5]">{value}</p>
    </div>
  );
}

/** The card's match, as match-rail.tsx draws it: the ring over its band, and
 *  the reasons where the box has room for them. */
export function MatchTile({ score }: { score: number }) {
  return (
    <div className="bg-well flex w-(--tile) shrink-0 flex-col items-center justify-center gap-[0.55em] rounded-[0.7em]">
      <span className="relative grid size-[4.3em] place-items-center">
        <MatchGlyph score={score} className="absolute inset-0 size-full" />
        <span className="text-[1.15em] font-semibold tabular-nums">
          {score}
          <span className="text-ink-meta text-[0.6em] font-normal">%</span>
        </span>
      </span>
      <span className="text-[0.76em] font-semibold whitespace-nowrap">{matchTier(score)}</span>
      <span className="tool-wide flex-col gap-[0.3em]">
        {["Uses 3 of your skills", "Fits your major"].map((reason) => (
          <span key={reason} className="flex items-center gap-[0.35em] whitespace-nowrap">
            <CheckIcon weight="bold" className="text-positive-ink size-[0.75em]" />
            <span className="text-[0.66em]">{reason}</span>
          </span>
        ))}
      </span>
    </div>
  );
}

/** The app's toast (ui/toast.tsx), in the page's bottom right corner. */
function Toast() {
  const action = (wide: number, name: ReactNode) => (
    <span
      className="border-on-inverse/50 grid h-[1.9em] place-items-center rounded-[0.5em] border"
      style={{ width: `${wide}em` }}
    >
      <span className="text-[0.74em] font-medium">{name}</span>
    </span>
  );
  return (
    <div
      className="bg-inverse text-on-inverse flex items-center rounded-[0.8em] whitespace-nowrap shadow-[var(--pipe-lift)]"
      style={{ height: `${TOAST.high}em`, gap: `${TOAST.gap}em`, paddingRight: `${TOAST.pad}em` }}
    >
      <span className="mr-[1em] ml-[1.2em] text-[0.8em]">Saved to your Tracker.</span>
      {action(TOAST.view, "View")}
      {action(TOAST.undo, "Undo")}
      <span className="grid place-items-center" style={{ width: `${TOAST.close}em` }}>
        <XIcon className="size-[0.75em]" />
      </span>
    </div>
  );
}
