import { CheckIcon } from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { CalendarIcon, PinIcon } from "@/components/icons";
import { cn } from "@/lib/cn";
import { matchTier } from "@/lib/match";

import { FaviconLogo } from "../../favicon-logo";
import { followedJob } from "../../feature-data";
import { MatchRing } from "./matching-ring";
import "./matching.css";
import { Dot } from "./resume-page";
import { Act, Frame, LIFTED, Scene } from "./scene";

/** When each thing happens, in seconds. A reason has 1.3 s to be read
 *  before the next. */
const EACH = 1.3;
const NEXT = 6.2;

type Reason = { text: string; met: boolean };
type Job = {
  company: string;
  domain: string;
  title: string;
  posted: string;
  facts: [Fact, Fact];
  score: number;
  /** When its ring starts to fill. */
  at: number;
  reasons: Reason[];
};
type Fact = { icon: typeof PinIcon; name: string; value: string; asked?: boolean };

/**
 * The reasons are the labels the API writes (backend
 * services/matching/highlights.py), and these two jobs would get these: the
 * intern role shares a word with a title the student has held, so it "Fits
 * your major"; the design role shares none, so it does not say so, and with
 * three years asked of a student its score can only be Fair. An internship
 * never asks for years (it shows a start date), so the second is a new-grad
 * role.
 */
const JOBS: Job[] = [
  {
    ...followedJob,
    posted: "2 days ago",
    facts: [
      { icon: PinIcon, name: "Location", value: "Seattle, WA" },
      { icon: CalendarIcon, name: "Start Date", value: "Summer 2027" },
    ],
    at: 0.5,
    reasons: [
      { text: "Uses 3 of your skills", met: true },
      { text: "Fits your major", met: true },
      { text: "Strong overall fit", met: true },
    ],
  },
  {
    company: "Spotify",
    domain: "spotify.com",
    title: "New Grad Designer",
    posted: "5 days ago",
    facts: [
      { icon: PinIcon, name: "Location", value: "Boston, MA" },
      { icon: CalendarIcon, name: "Experience", value: "3+ years", asked: true },
    ],
    score: 46,
    at: NEXT + 0.8,
    reasons: [
      { text: "Uses your Figma skill", met: true },
      { text: "Asks for 3+ years", met: false },
    ],
  },
];
const reasonAt = (job: Job, i: number) => job.at + 1.7 + i * EACH;

/**
 * Why a job fits, and why another does not (2026-12-24): two cards of the
 * Jobs page. The first one's match fills and its reasons are ticked one at a
 * time; then the list moves up to a second job, whose match stops at Fair
 * and whose card says what it asks for that the student lacks. Until a reason
 * comes its row is a dot and a bar, as the app's own tile is before a job
 * has a score (`(seeker)/jobs/match-rail.tsx`).
 *
 * The card's buttons and its other four facts are left out: the picture is
 * about the reasons.
 */
export function ReasonsVisual() {
  return (
    <Scene>
      <div className="match-pair">
        <Act shown at={NEXT} length={0.7} from="translateY(var(--below))">
          {JOBS.map((job) => (
            <div key={job.company} className="match-card">
              <Card job={job} />
            </div>
          ))}
        </Act>
      </div>
    </Scene>
  );
}

function Card({ job }: { job: Job }) {
  return (
    <Frame className="inset-0" inner="overflow-visible">
      <div className="match-head">
        <FaviconLogo
          domain={job.domain}
          className="size-[2.7em] rounded-[0.55em] [grid-area:logo]"
        />
        <p className="text-[0.92em] whitespace-nowrap [grid-area:company]">
          <span className="font-medium">{job.company}</span>
          <span className="text-ink-meta"> · {job.posted}</span>
        </p>
        <p className="text-[1.2em] leading-[1.3] font-semibold whitespace-nowrap [grid-area:title]">
          {job.title}
        </p>
      </div>
      <div className="match-facts border-border-subtle mx-[1.25em] mt-[1em] w-[16em] grid-cols-[7.6em_1fr] border-t pt-[0.9em]">
        {job.facts.map((fact) => (
          <FactValue key={fact.name} {...fact} at={reasonAt(job, job.reasons.length - 1) - 0.5} />
        ))}
      </div>
      <div className={cn(LIFTED, "match-tile flex items-center gap-[1.1em] px-[1.2em]")}>
        <MatchRing waits steps={[job]} className="size-[5.6em]" />
        <div>
          <Swap at={job.at + 0.8} bar="w-[7em]">
            <span className="text-[1.12em] font-semibold">{matchTier(job.score)}</span>
          </Swap>
          <ul className="mt-[0.25em]">
            {job.reasons.map(({ text, met }, i) => (
              <li key={text}>
                <Swap at={reasonAt(job, i)} bar={BARS[i]} dot>
                  <Act at={reasonAt(job, i)} length={0.3} from="scale(0.3)">
                    {met ? (
                      <CheckIcon weight="bold" className="text-positive-ink size-[1.1em]" />
                    ) : (
                      <Dot className={POINT} />
                    )}
                  </Act>
                  <span className={cn(!met && "text-ink-muted")}>{text}</span>
                </Swap>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Frame>
  );
}
/** A line's point, in as much room as the check that may take its place. */
const POINT = "text-ink-meta m-0 block size-[1.1em] [--r:max(0.21em,2px)]";
const BARS = ["w-[8.6em]", "w-[6.6em]", "w-[7.6em]"];

/** One of the job's facts. What the student lacks is marked just before the
 *  match says so. */
function FactValue({ icon: Icon, name, value, asked, at }: Fact & { at: number }) {
  return (
    <div className="whitespace-nowrap">
      <p className="text-ink-meta flex items-center gap-[0.35em] text-[0.8em]">
        <Icon className="size-[1.1em]" />
        {name}
      </p>
      <div className="relative mt-[0.15em] w-fit text-[0.95em]">
        {asked && (
          <Act
            shown
            at={at}
            length={0.35}
            from="scaleX(0)"
            className="match-asked absolute -inset-x-[0.35em] -inset-y-[0.1em] origin-left rounded-[0.35em]"
          />
        )}
        <span className="relative">{value}</span>
      </div>
    </div>
  );
}

/** A line of the tile: a bar until its words come. */
function Swap({
  at,
  bar,
  dot,
  children,
}: {
  at: number;
  bar: string;
  dot?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="grid h-[1.65em] items-center whitespace-nowrap *:[grid-area:1/1]">
      <Act leave at={at} length={0.12} className="flex items-center gap-[0.5em]">
        {dot && <Dot className={POINT} />}
        <span className={cn("bg-border-strong h-[0.5em] rounded-full", bar)} />
      </Act>
      <Act at={at} length={0.3} from="translateX(-0.4em)" className="flex items-center gap-[0.5em]">
        {children}
      </Act>
    </div>
  );
}
