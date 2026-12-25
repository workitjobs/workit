import { ChatTextIcon, PlusIcon } from "@phosphor-icons/react/ssr";
import type { ComponentProps, CSSProperties, ReactNode } from "react";

import {
  KIND_ICON,
  STAGE_COLOR,
  STAGE_ICON,
  STAGE_LABEL,
  type StageKey,
} from "@/app/(seeker)/stage-colors";
import {
  ArrowLeftIcon,
  CalendarIcon,
  ChevronDownIcon,
  PdfIcon,
  TrashIcon,
} from "@/components/icons";
import { cn } from "@/lib/cn";

import { FaviconLogo } from "../../favicon-logo";
import { candidate, followedJob } from "../../feature-data";
import { Act, During } from "./scene";
import { JobFacts, LIST, MatchTile } from "./tracker-jobs";
import { EDGE } from "./tracker-parts";

/**
 * An application's own page (applications/[jobId]), which two pictures stand
 * on: an interview is added to it (tracker-interview.tsx), and the resume it
 * went out with is opened from it (tracker-sent.tsx). One drawing, so the
 * second picture's page is the first's as it ended. Every part is drawn as it
 * ends; given its second, it shows how it got there.
 *
 * **Left out of the page**: the two figures under the timeline (Posting, Since
 * You Applied), so the timeline and the dates are on screen together, since
 * one changes the other.
 */

/** The page's heights, in its own em, top to bottom: the bar that stays, the
 *  job's card, the tabs, the status card, and the sections under it, each
 *  `over` the last with a heading and a card. */
export const HIGH = {
  bar: 3,
  job: 13.2,
  tabs: 2.3,
  gap: 0.9,
  status: 13.6,
  over: 1.2,
  head: 1.9,
  under: 0.6,
  event: 3.6,
  sent: 10.5,
};
/** How far down the page the status card is, and Create Event under it. */
export const TO_STATUS = HIGH.job + HIGH.gap + HIGH.tabs + HIGH.gap;
export const CREATE = 7.2;

/** The resume that went out: the name Tailor gives it. */
export const RESUME = `${candidate.name} ${followedJob.company} ${followedJob.title} Resume`;
export const JOB_PAGE = `${followedJob.title} at ${followedJob.company}`;

/** A piece that comes at its second, or is there from the start. */
const Comes = ({ at, ...act }: Omit<ComponentProps<typeof Act>, "at"> & { at?: number }) =>
  at === undefined ? (
    <div className={act.className} style={act.style}>
      {act.children}
    </div>
  ) : (
    <Act at={at} {...act} />
  );

/** One thing in place of another: what was there goes, and what it says now
 *  rises in where it stood. */
const Swap = ({ at, before, after }: { at?: number; before: ReactNode; after: ReactNode }) =>
  at === undefined ? (
    after
  ) : (
    <div className="grid *:[grid-area:1/1]">
      <Act leave at={at} length={0.15}>
        {before}
      </Act>
      <Act at={at + 0.12} length={0.35} from="translateY(0.4em)">
        {after}
      </Act>
    </div>
  );

/** Where the page's parts are cut off as they scroll away: behind the bar,
 *  not level with its top, where the words passing under it showed through a
 *  gap thinner than a pixel. */
const CUT = 1;

/**
 * The page in its tab, and the bar at its head, which stays. Everything under
 * the bar scrolls `up` by that much, starting at its second.
 */
export const ApplicationPage = ({
  at,
  length,
  up,
  children,
}: {
  at: number;
  length: number;
  up: string;
  children: ReactNode;
}) => (
  <div className="tracker-page absolute inset-0">
    <div className="absolute inset-x-0 bottom-0 overflow-hidden" style={{ top: `${CUT}em` }}>
      <Act
        shown
        at={at}
        length={length}
        from={`translateY(${up})`}
        className="absolute"
        style={{ top: `calc(${HIGH.bar - CUT}em - ${up})`, insetInline: `${EDGE}em` }}
      >
        {children}
      </Act>
    </div>
    <div
      className="absolute inset-x-0 top-0 flex items-center bg-white"
      style={{ height: `${HIGH.bar - 0.1}em`, paddingInline: `${EDGE}em` }}
    >
      <span className="border-border-surface flex h-[1.9em] items-center gap-[0.4em] rounded-[0.55em] border px-[0.7em]">
        <ArrowLeftIcon className="size-[0.8em]" />
        <span className="text-[0.7em] font-medium">Back to Application Tracker</span>
      </span>
    </div>
  </div>
);

/** The job, as at the head of its application's page. */
export function JobHeader() {
  const [job] = LIST;
  return (
    <div
      className="border-border-surface flex gap-[1em] rounded-[0.9em] border p-[1.1em]"
      style={{ height: `${HIGH.job}em` }}
    >
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-[0.6em]">
          <FaviconLogo domain={job.domain} className="size-[2.2em] rounded-[0.5em]" />
          <span className="text-[0.84em] font-medium">{job.company}</span>
        </div>
        <p className="mt-[0.5em] text-[1.2em] leading-[1.35] font-semibold whitespace-nowrap">
          {job.title}
        </p>
        <JobFacts job={job} />
      </div>
      <MatchTile score={followedJob.score} />
    </div>
  );
}

/** The application's two tabs, on their rule. */
export const PageTabs = () => (
  <div
    className="border-border-subtle flex items-center gap-[1.5em] border-b"
    style={{ height: `${HIGH.tabs}em`, marginBlock: `${HIGH.gap}em` }}
  >
    <span className="border-brand text-brand flex h-full items-center border-b-[0.12em]">
      <span className="text-[0.76em] font-medium">Your Application</span>
    </span>
    <span className="text-ink-meta text-[0.76em] font-medium">Overview</span>
  </div>
);

const StageName = ({ stage }: { stage: StageKey }) => {
  const Icon = STAGE_ICON[stage];
  return (
    <span className="flex items-center gap-[0.45em]">
      <Icon className={cn("size-[0.95em]", STAGE_COLOR[stage].onTint)} />
      <span className="text-[0.76em]">{STAGE_LABEL[stage]}</span>
    </span>
  );
};

/** Where the application stands, in interviews: its stage's menu, a few words
 *  and its timeline, on the stage's own tint. `turns` is the second it gets
 *  there from Applied, and `joins` the second the interview joins the
 *  timeline. */
export function Status({ turns, joins }: { turns?: number; joins?: number }) {
  const headline = (words: string) => (
    <span className="text-[1.12em] leading-[1.35] font-semibold">{words}</span>
  );
  const panel = "absolute inset-0 rounded-[0.9em] border";
  return (
    <div className="relative p-[1.15em]" style={{ height: `${HIGH.status}em` }}>
      {turns !== undefined && (
        <Act leave at={turns + 0.6} length={0} className={cn(panel, STAGE_COLOR.applied.panel)} />
      )}
      <Comes at={turns} length={0.55} className={cn(panel, STAGE_COLOR.interviewing.panel)} />
      <div className="relative">
        <span className="border-border-control flex h-[2.1em] w-[9.4em] items-center justify-between rounded-[0.5em] border bg-white px-[0.65em]">
          <Swap
            at={turns}
            before={<StageName stage="applied" />}
            after={<StageName stage="interviewing" />}
          />
          <ChevronDownIcon className="text-ink-meta size-[0.8em]" />
        </span>
        <div className="mt-[0.8em]">
          <Swap
            at={turns}
            before={headline("Waiting to Hear Back")}
            after={headline("In Interviews")}
          />
        </div>
        <p className="text-ink-meta mt-[0.15em] text-[0.72em] leading-[1.5] whitespace-nowrap">
          Sent {RESUME}
        </p>
        <div className="mt-[1.2em] grid grid-cols-[repeat(3,minmax(0,10em))]">
          <Step stage="saved" title="Saved" at="Sep 29, 4:12 PM" />
          <Step
            stage="applied"
            title="Applied"
            at="Oct 1, 2:30 PM"
            note="Resume sent"
            rail={joins}
          />
          <Step
            next
            stage="interviewing"
            title="Interview"
            at="Oct 14, 9:00 AM"
            joins={joins && joins + 0.25}
          />
        </div>
      </div>
    </div>
  );
}

/** A step of the timeline: its dot, what it was and when, and the line to the
 *  step after it, drawn at `rail`. `next` is the last one, still to come,
 *  which `joins` at its second. */
function Step({
  stage,
  title,
  at,
  note,
  rail,
  next,
  joins,
}: {
  stage: StageKey;
  title: string;
  at: string;
  note?: string;
  rail?: number;
  next?: boolean;
  joins?: number;
}) {
  const Icon = STAGE_ICON[stage];
  const line = <span className="block h-[0.12em] bg-slate-900/12" />;
  return (
    <div className="relative">
      {!next && (
        <div className="absolute top-[0.54em] right-[0.2em] left-[1.4em]">
          <Comes at={rail} shown length={0.35} from="scaleX(0)" className="origin-left">
            {line}
          </Comes>
        </div>
      )}
      <div className="relative w-fit">
        {joins !== undefined && (
          <span
            className={cn("act-ping absolute inset-0 rounded-full", STAGE_COLOR[stage].fill)}
            style={{ "--at": `${joins + 0.15}s` } as CSSProperties}
          />
        )}
        <Comes at={joins} length={0.3} from="scale(0.3)">
          <span
            className={cn(
              "grid size-[1.2em] place-items-center rounded-full text-white",
              STAGE_COLOR[stage].fill,
            )}
          >
            <Icon className="size-[0.72em]" />
          </span>
        </Comes>
      </div>
      <Comes at={joins && joins + 0.1} length={0.35} from="translateY(0.4em)">
        <div className="mt-[0.45em] whitespace-nowrap">
          <div className="flex items-center gap-[0.4em]">
            <span className={cn("text-[0.7em] font-medium", !next && "text-ink-muted")}>
              {title}
            </span>
            {next && (
              <Comes
                at={joins && joins + 0.3}
                length={0.25}
                from="scale(0.6)"
                className="rounded-full bg-white px-[0.5em] py-[0.05em]"
              >
                <span className="text-warning block text-[0.64em] leading-[1.5] font-medium">
                  Next
                </span>
              </Comes>
            )}
          </div>
          <p className="text-ink-meta text-[0.65em] leading-[1.5]">{at}</p>
          {note && <p className="text-ink-meta text-[0.65em] leading-[1.5]">{note}</p>}
        </div>
      </Comes>
    </div>
  );
}

const CARD = "border-border-surface rounded-[0.9em] border bg-white";

const Title = ({ children }: { children: ReactNode }) => (
  <span className="text-[0.9em] font-semibold">{children}</span>
);

/** Interviews & Dates, with the interview in it; `lands` is the second it
 *  comes, in place of the line that says what goes here. */
export function Dates({ lands }: { lands?: number }) {
  const Icon = KIND_ICON.interview;
  return (
    <div style={{ marginTop: `${HIGH.over}em` }}>
      <div className="flex items-center justify-between" style={{ height: `${HIGH.head}em` }}>
        <Title>Interviews &amp; Dates</Title>
        <span
          className="border-border-surface flex h-full items-center justify-center gap-[0.35em] rounded-[0.55em] border bg-white"
          style={{ width: `${CREATE}em` }}
        >
          <PlusIcon className="size-[0.8em]" />
          <span className="text-[0.72em] font-medium">Create Event</span>
        </span>
      </div>
      <div
        className={cn(CARD, "relative overflow-hidden")}
        style={{ marginTop: `${HIGH.under}em`, height: `${HIGH.event}em` }}
      >
        {lands !== undefined && (
          <Act
            leave
            at={lands - 0.1}
            length={0.15}
            className="absolute inset-0 flex items-center gap-[0.6em] px-[1em]"
          >
            <CalendarIcon className="text-ink-meta size-[1.1em] shrink-0" />
            <span className="text-ink-meta text-[0.7em] leading-[1.45]">
              Add interviews, assessments, offers and replies here. They show on your timeline.
            </span>
          </Act>
        )}
        <Comes at={lands} length={0.4} from="translateY(-1.2em)" className="absolute inset-0">
          {lands !== undefined && (
            <Act leave at={lands + 0.6} length={0.9} className="bg-warning-tint absolute inset-0" />
          )}
          <div className="relative flex h-full items-center gap-[0.7em] px-[1em]">
            <span
              className={cn(
                "grid size-[1.5em] place-items-center rounded-full text-white",
                STAGE_COLOR.interviewing.fill,
              )}
            >
              <Icon className="size-[0.85em]" />
            </span>
            <span className="flex-1">
              <span className="block text-[0.74em] leading-[1.4] font-semibold">Interview</span>
              <span className="text-ink-meta block text-[0.66em] leading-[1.4]">
                Oct 14, 9:00 AM
              </span>
            </span>
            <TrashIcon className="text-ink-meta size-[1em]" />
          </div>
        </Comes>
      </div>
    </div>
  );
}

/** What You Sent, in fixed heights so a picture finds the resume's row: `pad`
 *  is the card's, `label` a heading's, `row` the resume's and `slot` the line
 *  where the answers go. */
const SENT = { over: 1.9, title: 1.35, pad: 0.8, label: 1.5, row: 2.9, gap: 0.9, slot: 2.4 };
/** The section's height, and how far up from its foot the resume's middle is. */
export const SENT_HIGH = SENT.over + SENT.title + HIGH.under + HIGH.sent;
export const SENT_ROW = HIGH.sent - SENT.pad - SENT.label - SENT.row / 2;
/** How far in from the page's edge the row's PDF mark has its middle. */
export const SENT_MARK = EDGE + 1 + 0.55 + 0.55;

/** `over` is when the pointer is on the resume, which lifts as the app's does. */
export function Sent({ over }: { over?: { from: number; to: number } }) {
  const label = (words: string) => (
    <p className="flex items-center" style={{ height: `${SENT.label}em` }}>
      <span className="text-[0.72em] font-semibold">{words}</span>
    </p>
  );
  return (
    <div style={{ marginTop: `${SENT.over}em` }}>
      <div className="flex items-center" style={{ height: `${SENT.title}em` }}>
        <Title>What You Sent</Title>
      </div>
      <div
        className={cn(CARD, "px-[1em]")}
        style={{
          marginTop: `${HIGH.under}em`,
          height: `${HIGH.sent}em`,
          paddingTop: `${SENT.pad}em`,
        }}
      >
        {label("Resume")}
        <div className="relative" style={{ height: `${SENT.row}em` }}>
          {over && (
            <During {...over} className="absolute inset-0">
              <div className="ring-ink-meta shadow-lift h-full rounded-[0.55em] ring-1" />
            </During>
          )}
          <div className="border-border-subtle relative flex h-full items-center gap-[0.6em] rounded-[0.55em] border px-[0.55em]">
            <PdfIcon className="size-[1.1em] shrink-0" />
            <span className="flex-1 whitespace-nowrap">
              <span className="block text-[0.72em] leading-[1.45] font-medium">{RESUME}</span>
              <span className="text-ink-meta block text-[0.65em] leading-[1.45]">
                Sent Oct 1 · PDF
              </span>
            </span>
            <span
              className={cn(
                "tool-wide h-[1.5em] items-center rounded-full px-[0.6em]",
                STAGE_COLOR.applied.tint,
                STAGE_COLOR.applied.onTint,
              )}
            >
              <span className="text-[0.64em] font-medium">{STAGE_LABEL.applied}</span>
            </span>
          </div>
        </div>
        <div style={{ height: `${SENT.gap}em` }} />
        {label("Answers")}
        <div className="flex items-center gap-[0.6em]" style={{ height: `${SENT.slot}em` }}>
          <ChatTextIcon className="text-ink-meta size-[1.1em] shrink-0" />
          <span className="text-ink-meta text-[0.7em] leading-[1.4]">
            WorkIt for Mac keeps the answers of each application it fills here once you submit it.
          </span>
        </div>
      </div>
    </div>
  );
}
