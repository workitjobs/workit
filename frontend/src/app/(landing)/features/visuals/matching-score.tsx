import { CheckCircleIcon } from "@phosphor-icons/react/ssr";
import type { CSSProperties, ReactNode } from "react";

import { RequirementsIcon } from "@/components/icons";
import { cn } from "@/lib/cn";
import { matchTier } from "@/lib/match";

import { FaviconLogo } from "../../favicon-logo";
import { candidate, followedJob } from "../../feature-data";
import { Keyword } from "./keyword";
import { MatchRing } from "./matching-ring";
import "./matching.css";
import { Line, LineBullet, LineName, LineRow, PageSection, Sheet } from "./resume-page";
import { Act, During, Frame, LIFTED, Scene } from "./scene";

/** One find's turn, in seconds: what the student did lights up on the
 *  resume, a strip runs from it to what the posting asks for, that line is
 *  ticked, and the ring grows. Longer than the pictures' 1.7 s a change:
 *  there are two phrases to read and compare. */
const TURN = 2.1;
const FIRST = 0.8;
const ACROSS = 0.45;
const MET = 0.75;
const GROWS = 1;

/** What the student did, what the posting asks for in other words, and the
 *  score after it: one in each of the app's bands, so the ring's colour and
 *  the band's name move on with the number. */
const FINDS = [
  { did: "Taught a class", asks: "Strong communicator", score: 48 },
  { did: "Built an app", asks: "Ships real products", score: 72 },
  { did: "Led a team of 4", asks: "Takes ownership", score: followedJob.score },
].map((it, i) => ({ ...it, at: FIRST + i * TURN }));
/** When the count has reached a find's band, and its name shows. */
const NAMED = GROWS + 0.45;

/** Both sides are rows of fixed heights, so a line's place on one side is
 *  known from the other. A `find` row is an index in `FINDS`. */
type Row = { h: number; draw?: ReactNode; find?: number };

const did = (find: number, after: number): Row => ({
  h: 1.4,
  find,
  draw: <Did find={find} after={after} />,
});
const PAGE: Row[] = [
  { h: 2.6, draw: <LineName name={candidate.name} /> },
  { h: 1.5, draw: <PageSection>Education</PageSection> },
  { h: 0.8, draw: <LineRow left={6.4} right={2.6} strong /> },
  { h: 0.2 },
  { h: 1.5, draw: <PageSection>Experience</PageSection> },
  { h: 0.8, draw: <LineRow left={5} right={3} strong /> },
  { h: 0.75, draw: <LineBullet w={11.4} /> },
  did(0, 3.4),
  { h: 0.2 },
  { h: 1.5, draw: <PageSection>Projects</PageSection> },
  { h: 0.8, draw: <LineRow left={4.6} right={3.2} strong /> },
  did(1, 5),
  { h: 0.75, draw: <LineBullet w={9.4} /> },
  { h: 0.2 },
  { h: 0.8, draw: <LineRow left={5.6} right={3.4} strong /> },
  { h: 0.75, draw: <LineBullet w={10.6} /> },
  did(2, 2.8),
  { h: 0.2 },
  { h: 1.5, draw: <PageSection>Technical Skills</PageSection> },
  { h: 0.8, draw: <LineRow left={12.8} /> },
  { h: 0.8, draw: <LineRow left={9.6} /> },
];
const PAGE_TOP = 1.3;

const asks = (find: number): Row => ({ h: 1.5, find, draw: <Asks find={find} /> });
const JOB: Row[] = [
  { h: 1.6, draw: <JobHeading icon={RequirementsIcon}>Requirements</JobHeading> },
  { h: 0.3 },
  asks(0),
  { h: 0.9, draw: <Under w={8.6} /> },
  { h: 0.6 },
  asks(1),
  { h: 0.9, draw: <Under w={10.2} /> },
  { h: 0.6 },
  asks(2),
  { h: 0.9, draw: <Under w={7.4} /> },
];
/** Where the posting's sections start: past its frame, header and match. */
const JOB_TOP = 12.95;

/** The middle of each find's row, from the middle of its side, in its em. */
function middles(rows: Row[], top: number, half: number) {
  const found: number[] = [];
  let y = top - half;
  for (const { h, find } of rows) {
    if (find !== undefined) found[find] = y + h / 2;
    y += h;
  }
  return found;
}
const ON_PAGE = middles(PAGE, PAGE_TOP, 11.52);
const ON_JOB = middles(JOB, JOB_TOP, 12.6);

/**
 * What a match score is made of (2026-12-24, the user's pick): the student's
 * resume beside a job posting, compared by what they mean. One line at a
 * time, something the student did lights up on the page, a strip runs from
 * it to what the posting asks for in other words, and the match counts up
 * with its ring, to 91% and Excellent Match after the third. It was three keywords
 * (TypeScript, React, SQL) that each went to the same word in the posting;
 * the user asked for "more authentic matching than just keywords being
 * picked out".
 *
 * **It explains the score; no screen of the app joins lines like this.** The
 * app compares the two texts whole (backend
 * services/matching/embeddings.py) and shows only the finished score. The
 * numbers on the way are made up; the user asked for them in place of a dash
 * held to the end (2026-12-24), and each wears the colour and name its band
 * has in the app.
 * Meaning is the largest of the score's four parts (scoring.py); the skills,
 * the titles and the years asked for are the others. **It reads Experience,
 * Projects and the skills, never the Leadership section** (bank_input.py's
 * `bank_text`), so the team the student led is in a project here: do not
 * draw a find under a section the score leaves out.
 *
 * The posting is laid out as a job's page is on a narrow screen: the logo
 * and company, the title, the match tile (match-rail.tsx), then a section
 * under its own icon (description.tsx).
 */
export function ScoreVisual() {
  return (
    <Scene>
      <div className="match-sides">
        <div className="match-page">
          <Sheet className="inset-0 rounded-[0.3em] px-[1.3em] pt-[1.3em]">
            <Rows rows={PAGE} />
          </Sheet>
        </div>
        <div className="match-job">
          <Posting />
        </div>
        {FINDS.map(({ did, at }, i) => (
          <div
            key={did}
            className="match-link"
            style={
              {
                top: `calc(var(--up) + ${ON_PAGE[i]} * var(--l))`,
                height: `calc(0.278 * var(--lap) + ${ON_JOB[i]} * var(--r) - ${ON_PAGE[i]} * var(--l))`,
                "--at": `${at + ACROSS}s`,
                "--for": "0.3s",
              } as CSSProperties
            }
          >
            <svg
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              className="size-full overflow-visible"
            >
              <path d="M-3 0H0C55 0 45 100 100 100H103" />
            </svg>
          </div>
        ))}
      </div>
    </Scene>
  );
}

function Rows({ rows }: { rows: Row[] }) {
  return rows.map((row, i) => (
    <div key={i} style={{ height: `${row.h}em` }}>
      {row.draw}
    </div>
  ));
}

/** A line of the resume that says something the posting asks for: grey like
 *  the rest until it is read. */
function Did({ find, after }: { find: number; after: number }) {
  const { did, at } = FINDS[find];
  return (
    <div className="relative flex h-full items-center">
      <Act
        shown
        at={at}
        length={0.45}
        from="scaleX(0)"
        className="match-strip left-[-0.35em] rounded-l-[0.4em]"
        style={{ width: "calc(var(--leaves) - 0.95 * var(--l))" }}
      />
      <span className="relative mr-[0.45em] ml-[0.6em] size-[0.26em] shrink-0 rounded-full bg-slate-400" />
      <div className="relative mr-[0.4em] grid items-center *:[grid-area:1/1]">
        <span className="block h-[0.34em] rounded-full bg-slate-300" />
        <Act at={at} length={0.3} from="scale(0.85)">
          <span className="flex text-[0.86em]">
            <Keyword at={at + 0.15}>{did}</Keyword>
          </span>
        </Act>
      </div>
      <div className="relative">
        <Line w={after} />
      </div>
    </div>
  );
}

/** What the posting asks for, in its own words, ticked once the resume shows
 *  it. */
function Asks({ find }: { find: number }) {
  const { asks, at } = FINDS[find];
  return (
    <div className="relative flex h-full items-center">
      <Act
        shown
        at={at + MET}
        length={0.35}
        from="scaleX(0)"
        className="match-strip -inset-x-[0.35em] rounded-r-[0.4em]"
      />
      <span className="relative mr-[0.45em] grid size-[1em] shrink-0 place-items-center *:[grid-area:1/1]">
        <Act leave at={at + MET} length={0.15}>
          <span className="block size-[0.3em] rounded-full bg-slate-400" />
        </Act>
        <Act at={at + MET + 0.1} length={0.3} from="scale(0.4)">
          <CheckCircleIcon
            weight="fill"
            className="text-positive-ink size-[1.15em] rounded-full bg-white"
          />
        </Act>
      </span>
      <span className="relative text-[0.92em] font-medium whitespace-nowrap">{asks}</span>
    </div>
  );
}

/** The rest of a requirement, under its first words. */
function Under({ w }: { w: number }) {
  return (
    <div className="flex h-full items-center pl-[1.45em]">
      <Line w={w} />
    </div>
  );
}

function JobHeading({ icon: Icon, children }: { icon: typeof RequirementsIcon; children: string }) {
  return (
    <div className="flex h-[1.6em] items-center gap-[0.45em]">
      <Icon className="text-ink-meta size-[1.15em] shrink-0" />
      <span className="text-[0.88em] font-semibold">{children}</span>
    </div>
  );
}

function Posting() {
  const { title, company, domain } = followedJob;
  return (
    <Frame className="inset-0" inner="overflow-visible px-[1em] pt-[1em]">
      <div className="flex h-[2.2em] items-center gap-[0.6em]">
        <FaviconLogo domain={domain} className="size-[2.2em] rounded-[0.5em]" />
        <span className="text-ink-meta text-[0.8em]">{company}</span>
      </div>
      <p className="mt-[0.35em] h-[1.6em]">
        <span className="text-[1.12em] leading-[1.4] font-semibold whitespace-nowrap">{title}</span>
      </p>
      <Match />
      <div className="absolute inset-x-[1em]" style={{ top: `${JOB_TOP - 0.55}em` }}>
        <Rows rows={JOB} />
      </div>
    </Frame>
  );
}

/** The match tile, counting up a find at a time. */
function Match() {
  return (
    <div
      className={cn(LIFTED, "inset-x-[-0.95em] top-[5.6em] flex h-[6.1em] items-center px-[1.1em]")}
    >
      <MatchRing
        steps={FINDS.map(({ at, score }) => ({ at: at + GROWS, score }))}
        className="mr-[1em] size-[4.9em]"
      />
      <div className="grid items-center *:[grid-area:1/1]">
        <Act leave at={FINDS[0].at + NAMED} length={0.15}>
          <span className="bg-border-strong block h-[0.5em] w-[6em] rounded-full" />
        </Act>
        {FINDS.map(({ did, at, score }, i) => {
          const band = (
            <span className="text-[1.04em] font-semibold whitespace-nowrap">
              {matchTier(score)}
            </span>
          );
          const next = FINDS[i + 1];
          return next ? (
            <During key={did} from={at + NAMED} to={next.at + NAMED}>
              {band}
            </During>
          ) : (
            <Act key={did} at={at + NAMED} length={0.35} from="translateX(-0.5em)">
              {band}
            </Act>
          );
        })}
      </div>
    </div>
  );
}
