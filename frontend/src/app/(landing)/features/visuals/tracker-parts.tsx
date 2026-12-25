import {
  ArrowsDownUpIcon,
  CaretDownIcon,
  PlusIcon,
  RadioButtonIcon,
  XIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType, ReactNode } from "react";

import { STAGE_COLOR, STAGE_ICON, STAGE_LABEL, type StageKey } from "@/app/(seeker)/stage-colors";
import { FilterIcon, TableSettingsIcon, TailorIcon } from "@/components/icons";
import { Logo } from "@/components/logo";
import { MatchGlyph } from "@/components/match-badge";
import { cn } from "@/lib/cn";

import { FaviconLogo } from "../../favicon-logo";
import { followedJob, matchingFeature } from "../../feature-data";
import { Act, Frame } from "./scene";
import "./tracker.css";

/**
 * What the Application Tracker's pictures share: a browser window with the
 * app's list of applications in it, drawn as the app draws it
 * (applications/list.tsx): the filter row, then one white card with a band
 * for each stage and a rule between rows. **The page and nothing round it**
 * (the user, 2026-12-24): the app's sidebar and title bar were "extra", and
 * the room they took went to the list. Heights are fixed and in em, so a
 * picture can open a row or move one by exactly what it passes.
 */

const [spotify, , roblox, databricks, duolingo] = matchingFeature.jobs;

export type Application = {
  title: string;
  company: string;
  domain: string;
  score: number;
  stage: StageKey;
  /** The day it was applied to; a saved job has none yet. */
  date?: string;
  tailored?: boolean;
};

/** The student's applications: the one the site follows, and five before it. */
export const APPLICATIONS = {
  stripe: { ...followedJob, stage: "applied", date: "Oct 1", tailored: true },
  databricks: { ...databricks, stage: "applied", date: "Sep 28", tailored: true },
  duolingo: { ...duolingo, stage: "applied", date: "Sep 24" },
  spotify: { ...spotify, stage: "interviewing", date: "Sep 15" },
  roblox: { ...roblox, stage: "rejected", date: "Sep 10" },
  lyft: {
    title: "iOS Engineer Intern",
    company: "Lyft",
    domain: "lyft.com",
    score: 76,
    stage: "saved",
  },
} satisfies Record<string, Application>;

/** The window's top on the canvas, its frame's glass, and its tab strip. */
const TOP = 1.1;
export const GLASS = 0.55;
const STRIP = 2.5;
/** Where the page under the tabs starts, on the canvas. */
export const PAGE_Y = TOP + GLASS + STRIP;

/** A place on the canvas, in from the window's left edge. */
export const fromLeft = (em: number) => `calc(15em - var(--half) + ${em}em)`;

/** The browser's window, off the box's foot. `tabs` is its strip, `children`
 *  the page, `opens` the second a last tab opens at: the plus stands one tab
 *  back until then. */
export function Browser({
  tabs,
  opens,
  children,
}: {
  tabs: ReactNode;
  opens?: number;
  children: ReactNode;
}) {
  const plus = <PlusIcon className="text-ink-meta mb-[0.55em] ml-[0.6em] size-[0.8em]" />;
  return (
    <Frame className="inset-x-[calc(15em-var(--half))] top-[1.1em] -bottom-[2em]">
      <div
        className="relative flex items-end bg-slate-200/80 pl-[0.9em]"
        style={{ height: `${STRIP}em` }}
      >
        <span className="mr-[0.9em] flex h-full items-center gap-[0.35em]">
          {["bg-[#ff5f57]", "bg-[#febc2e]", "bg-[#28c840]"].map((light) => (
            <span key={light} className={cn("size-[0.6em] rounded-full", light)} />
          ))}
        </span>
        {tabs}
        {opens === undefined ? (
          plus
        ) : (
          <Act shown at={opens} length={0.2} from={`translateX(-${TAB.wide}em)`}>
            {plus}
          </Act>
        )}
      </div>
      <div className="absolute inset-x-0 bottom-0 bg-white" style={{ top: `${STRIP}em` }}>
        {children}
      </div>
    </Frame>
  );
}

/** A tab's width, and how far in from the window's left edge the first is. */
export const TAB = { wide: 10.1, x: GLASS + 0.9 + 2.5 + 0.9 };

/** What a tab says, over the white tab the picture slides under it. */
export function TabName({ icon, children }: { icon: ReactNode; children: string }) {
  return (
    <span className="flex h-[2em] items-center gap-[0.45em] px-[0.8em] whitespace-nowrap">
      {icon}
      <span className="text-[0.68em] font-medium">{children}</span>
      <XIcon className="text-ink-meta ml-auto size-[0.65em] shrink-0" />
    </span>
  );
}

/** The app's tab, when it is the only one. */
export const AppTab = ({ children }: { children: string }) => (
  <div className="rounded-t-[0.6em] bg-white" style={{ width: `${TAB.wide}em` }}>
    <TabName icon={<WorkItMark />}>{children}</TabName>
  </div>
);

export const WorkItMark = () => <Logo size="mark" decorative className="h-[0.8em]" />;

/** The filter row's height, the headings', a stage's band's and an
 *  application's row's. */
export const H = { filters: 3.2, heads: 1.9, band: 2, row: 3.5 };
/** The table's edge, in from the page's. */
export const EDGE = 0.7;

const PILL = "border-border-surface flex h-[1.8em] items-center rounded-full border bg-white";

/** The row over a list: Sort, a filter, All Filters and, on the Tracker, Table
 *  Settings. The Jobs page's has Saved Filters after Sort. */
export function FilterRow({
  sort = "Date Applied",
  facet = { Icon: RadioButtonIcon, label: "Status" },
  settings = true,
}: {
  sort?: ReactNode;
  facet?: { Icon: ComponentType<{ className?: string }>; label: string };
  settings?: boolean;
}) {
  const pill = (Icon: ComponentType<{ className?: string }>, label: ReactNode) => (
    <span className={cn(PILL, "gap-[0.4em] px-[0.75em] whitespace-nowrap")}>
      <Icon className="text-ink-meta size-[0.9em]" />
      <span className="text-[0.7em] font-medium">{label}</span>
      <CaretDownIcon className="text-ink-meta size-[0.7em]" />
    </span>
  );
  return (
    <div
      className="flex items-center gap-[0.5em]"
      style={{ height: `${H.filters}em`, paddingInline: `${EDGE}em` }}
    >
      {pill(ArrowsDownUpIcon, sort)}
      {pill(facet.Icon, facet.label)}
      {(settings ? [FilterIcon, TableSettingsIcon] : [FilterIcon]).map((Icon, i) => (
        <span
          key={i}
          className={cn(
            "bg-well grid size-[1.8em] place-items-center rounded-full",
            i === 0 && "ml-auto",
          )}
        >
          <Icon className="size-[0.95em]" />
        </span>
      ))}
    </div>
  );
}

/** The table's card, down off the page's foot. */
export function Table({ children }: { children: ReactNode }) {
  return (
    <div
      className="border-border-surface absolute bottom-0 overflow-hidden rounded-t-[0.8em] border border-b-0"
      style={{ top: `${H.filters}em`, insetInline: `${EDGE}em` }}
    >
      {children}
    </div>
  );
}

/** A row of the table: the headings', or an application's. */
export const COLUMNS = "grid grid-cols-(--cols) items-center";
/** Where a cell stands in its column: the status, the match in the middle of
 *  its own, and the date, only where there is room for it. */
export const CELL = { match: "justify-self-center", date: "tool-wide" };

/** A column's heading: its name, and what stands after it. */
export const Heading = ({ children, after }: { children: string; after?: ReactNode }) => (
  <span className="text-ink-meta flex items-center gap-[0.2em] whitespace-nowrap">
    <span className="text-[0.64em] font-medium">{children}</span>
    {after}
  </span>
);

/** The columns' headings. The app marks the one the list is sorted by in the
 *  brand's colour; a picture does only when it is about sorting
 *  (tracker-list.tsx), or the colour draws the eye to nothing (the user). */
export function Headings() {
  return (
    <div
      className={cn(COLUMNS, "border-border-subtle border-b")}
      style={{ height: `${H.heads}em` }}
    >
      <div className="pl-[0.9em]">
        <Heading>Job</Heading>
      </div>
      <div className="pl-[0.45em]">
        <Heading>Status</Heading>
      </div>
      <div className={CELL.date}>
        <Heading>Date Applied</Heading>
      </div>
      <div className={CELL.match}>
        <Heading>Match</Heading>
      </div>
    </div>
  );
}

/** A stage's band: its fold, its glyph in its colour, its name and count. */
export function Band({ stage, count }: { stage: StageKey; count: ReactNode }) {
  const Icon = STAGE_ICON[stage];
  return (
    <div
      className="border-border-subtle flex items-center gap-[0.45em] border-b bg-[#fafafa] px-[0.9em]"
      style={{ height: `${H.band}em` }}
    >
      <CaretDownIcon className="text-ink-meta size-[0.75em]" />
      <Icon className={cn("size-[0.95em]", STAGE_COLOR[stage].onTint)} />
      <span className="text-[0.76em] font-semibold">{STAGE_LABEL[stage]}</span>
      <span className="text-ink-meta text-[0.7em] tabular-nums">{count}</span>
    </div>
  );
}

export function StagePill({ stage }: { stage: StageKey }) {
  const Icon = STAGE_ICON[stage];
  return (
    <span
      className={cn(
        "flex h-[1.65em] w-fit items-center gap-[0.3em] rounded-full pr-[0.4em] pl-[0.45em] whitespace-nowrap",
        STAGE_COLOR[stage].tint,
      )}
    >
      <Icon className={cn("size-[0.85em]", STAGE_COLOR[stage].onTint)} />
      <span className="text-[0.68em] font-medium">{STAGE_LABEL[stage]}</span>
      <CaretDownIcon className="text-ink-meta size-[0.6em]" />
    </span>
  );
}

/** The job: its logo, its title, its company, and the mark of a resume
 *  tailored to it. */
export function JobCell({ app }: { app: Application }) {
  return (
    <div className="flex min-w-0 items-center gap-[0.6em] pl-[0.7em]">
      <FaviconLogo domain={app.domain} className="size-[2em] rounded-[0.5em]" />
      <div className="min-w-0">
        <p className="tracker-title text-[0.76em] leading-[1.25] font-semibold">{app.title}</p>
        <p className="flex items-center gap-[0.45em] whitespace-nowrap">
          <span className="text-ink-meta text-[0.66em] leading-[1.4]">{app.company}</span>
          {app.tailored && (
            <span className="text-brand flex items-center gap-[0.2em]">
              <TailorIcon className="size-[0.75em]" />
              <span className="text-[0.66em] leading-[1.4]">Tailored</span>
            </span>
          )}
        </p>
      </div>
    </div>
  );
}

/** The day it was applied to; a dash before that. */
export const DateText = ({ date }: Pick<Application, "date">) => (
  <span className={cn("text-[0.72em] whitespace-nowrap", !date && "text-ink-subtle")}>
    {date ?? "–"}
  </span>
);

/** The match: the app's ring and its share. */
export const MatchPill = ({ score }: Pick<Application, "score">) => (
  <span className="border-border-surface flex h-[1.5em] items-center gap-[0.25em] rounded-full border bg-white px-[0.45em]">
    <MatchGlyph score={score} className="size-[0.85em]" />
    <span className="text-[0.68em] font-medium tabular-nums">{score}%</span>
  </span>
);

/** An application's row. */
export function ApplicationRow({ app, className }: { app: Application; className?: string }) {
  return (
    <div className={cn(COLUMNS, className)} style={{ height: `${H.row}em` }}>
      <JobCell app={app} />
      <StagePill stage={app.stage} />
      <span className={CELL.date}>
        <DateText date={app.date} />
      </span>
      <span className={CELL.match}>
        <MatchPill score={app.score} />
      </span>
    </div>
  );
}

/** The rule between two rows of a stage. */
export const RULE = "border-border-subtle border-b";
