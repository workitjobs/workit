import {
  ArrowUUpLeftIcon,
  CheckIcon,
  PencilSimpleIcon,
  PlusIcon,
  XIcon,
} from "@phosphor-icons/react/ssr";
import type { CSSProperties, ReactNode } from "react";

import { SparkleIcon } from "@/components/icons";
import { cn } from "@/lib/cn";
import { matchColor } from "@/shared-ui/match";

import { FaviconLogo } from "../../favicon-logo";
import { candidate, followedJob } from "../../feature-data";
import { RESUME_FACE } from "../../resume-face";
import { Keyword } from "./keyword";
import { Line, LineBullet, LineName, LineRow, PageSection, Sheet } from "./resume-page";
import { Act, Change, During, Frame, Moves, Pointer, Scene } from "./scene";

/** When each thing happens, in seconds, one at a time. */
const T = {
  pick: [0.95, 1.7, 2.45, 3.2],
  tailor: 4.4,
  page: 4.6,
  /** When each picked skill leaves the panel for its line. */
  add: [6, 7.7, 9.4, 11.1],
  undo: 13.4,
};
/** A skill's way from the panel to its line. */
const FLY = 0.8;
const landed = (i: number) => T.add[i] + FLY;
const GONE = T.undo + 0.1;
/** When the pointer comes over the change it undoes. */
const OVER = T.undo - 0.35;

/** What the student picks: a mix, not languages alone (the user, 2026-12-24),
 *  and never a soft skill, which the app's keyword reader leaves out. In the
 *  order the page has them, as the panel lists them; `wide` is the tag's
 *  width in its own em, so a flight ends on the pixel. Each goes to one
 *  place on the resume, once. */
const [RESEARCH, CLOUD, AGILE, ANALYSIS] = [
  { word: "User Research", wide: 8.1 },
  { word: "AWS", wide: 3.4 },
  { word: "Agile", wide: 3.5 },
  { word: "Data Analysis", wide: 7.65 },
];
const PICKED = [RESEARCH, CLOUD, AGILE, ANALYSIS];

/** A chip on Choose Keywords: its size, and where the picked ones stand, from
 *  the first one's left and the window's top. */
const CHIP = { font: 1.05, h: 2.7, gap: 0.6, left: 2.35 };
const CARD_TOP = 4.6;
const GROUPS = { shown: 0.95, first: 4, second: 7.3, required: 11.2, preferred: 16.9, chips: 1.9 };
const CHIPS = [
  { x: 0, y: GROUPS.first, wide: 10.5 },
  { x: 10.5 + CHIP.gap, y: GROUPS.first, wide: 5.55 },
  { x: 0, y: GROUPS.required + GROUPS.chips, wide: 5.65 },
  { x: 0, y: GROUPS.second, wide: 10 },
];

/** The page in its own em, as resume-editor.tsx lays its page out: a letter
 *  page, its rows on fixed heights, so a line moves by what it passes. A line
 *  with a skill in it is taller, for the word to be read. */
const PAGE = { w: 17.8, h: (17.8 * 11) / 8.5, x: 1.45, y: 1 };
const NAME = 2.6;
const HEAD = 1.38;
const TITLE = 0.73;
const ROW = 0.68;
const TALL = 1.4;
const SPACE = 0.35;
/** A tag's size on the page, and the room round it there. */
const KEY = { font: 0.86, gap: 0.35 };
const wideOnPage = (i: number) => PICKED[i].wide * KEY.font;
/** Where a bullet's words start, after its dot. */
const WORDS = 1.31;
/** The words before each tag in its line. */
const BEFORE = [2.5, 4.3, 5.2, 4.2];
/** What each line grows by as its tag comes. */
const GROWS = [TALL - ROW, TALL - TITLE, TALL - TITLE, TALL - ROW];

/** Each line's top on the page, at the moment its tag lands. */
const BULLET = PAGE.y + NAME + HEAD + TITLE;
const SKILLS = BULLET + TALL + ROW * 2 + SPACE + HEAD;
const JOB = SKILLS + TALL * 2 + TITLE + SPACE + HEAD + TITLE * 2;
const LINES = [
  { x: WORDS + BEFORE[0], y: BULLET },
  { x: BEFORE[1], y: SKILLS },
  { x: BEFORE[2], y: SKILLS + TALL + TITLE },
  { x: WORDS + BEFORE[3], y: JOB },
];

/** The window's inside on the canvas: its top, and in from either side. */
const INSIDE = 1.65;
const fromLeft = (em: number) => `15em - var(--half) + ${em}em`;
const fromRight = (em: number) => `15em + var(--half) - ${em}em`;
/** The page's top on the canvas. */
const TOP = 2.65;

/** The panel's rows, on fixed heights, so a skill leaves from its own row and
 *  the pointer finds the third one's Undo. */
const LIST = { top: 3.1, row: 4.7, pad: 0.8, name: 1.5, tag: 0.86, in: 2.7 };
const rowTop = (i: number) => INSIDE + LIST.top + LIST.row * i + LIST.pad;
const UNDONE = PICKED.indexOf(AGILE);

const down = (em: number) => `translateY(${em}em)`;

/**
 * Tailoring a resume to one posting, from the pick to the undo (2026-12-24).
 * On Choose Keywords the student picks the skills they have used and leaves
 * the rest; one click on Tailor Resume, and the picked ones stand in the
 * Suggestions panel beside the resume. Each then leaves the panel for its own
 * line: the line makes room, the tag lands, and that line alone is tinted.
 * Then the student undoes one, and its line closes again.
 *
 * **What the user asked for on seeing it** (2026-12-24): no step bar over it
 * (it began at step 2 of 3); a mix of skills, not languages alone; the skills
 * come out of a panel on the right, never from a stack on the page's corner;
 * each skill lands once; and no line is tinted but one that takes a skill.
 *
 * **A picked skill is the one thing in colour and in words** (the user:
 * "keywords can look a little more special in terms of design to stand out").
 * What the resume says is grey pills; a picked skill is one solid tag
 * (`Keyword`) from its chip to the panel to its line, and there is only ever
 * one of it: its row keeps a pale print of the word. The ones not picked
 * never leave the first screen, which is what "never invented" means.
 *
 * The screens are the app's (tailor-screen.tsx, tailor-suggestions.tsx): the
 * groups of keywords and the match beside them, then the page and the panel,
 * a reworded line tinted blue and an added skill green. The app makes its
 * changes in one run and lists each picked skill under Skills as well; the
 * picture makes them one at a time, each in one place.
 */
export function TailorVisual() {
  return (
    <Scene>
      <div className="tool-editor tool-tailor absolute inset-0">
        <Frame
          className="inset-x-[calc(15em-var(--half))] top-[1.1em] -bottom-[2em]"
          inner="bg-slate-100"
        >
          {/* The canvas again, inside the window, so all is cut at its edge. */}
          <Canvas>
            <Act
              at={T.page}
              length={0.55}
              from={down(5)}
              className="absolute left-(--x2)"
              style={{ top: `${TOP}em` }}
            >
              <div
                className="relative"
                style={{ fontSize: "calc(1em * var(--s2))", fontFamily: RESUME_FACE }}
              >
                <Page />
              </div>
            </Act>
          </Canvas>
          <Act leave at={T.tailor} length={0.3} className="absolute inset-0">
            <ChooseKeywords />
          </Act>
          <Suggestions />
          <Canvas>
            {PICKED.map(({ word }, i) => (
              <Flying key={word} i={i} />
            ))}
          </Canvas>
        </Frame>
        <Pointer
          stops={[
            { x: `calc(${fromLeft(17)})`, y: 25, at: 0 },
            ...[0, 1, 3, 2].map((i, turn) => ({
              x: `calc(${fromLeft(CHIP.left + CHIPS[i].x + CHIPS[i].wide * 0.74)})`,
              y: INSIDE + CARD_TOP + CHIPS[i].y + 1.8,
              at: T.pick[turn] - 0.5,
              press: true,
              over: "hand" as const,
            })),
            {
              x: `calc(${fromRight(3.4)})`,
              y: INSIDE + 2.7,
              at: T.tailor - 0.65,
              leg: 0.65,
              press: true,
              over: "hand",
              then: "arrow",
            },
            // On the panel's empty foot, off all that changes.
            { x: `calc(${fromRight(5.2)})`, y: 26.4, at: T.page + 0.3, leg: 0.7 },
            // A little under the arrow, so the finger does not hide it.
            {
              x: `calc(${fromRight(1.9)})`,
              y: rowTop(UNDONE) + LIST.name / 2 + 0.3,
              at: T.undo - 0.7,
              leg: 0.7,
              press: true,
              over: "hand",
              then: "arrow",
            },
            { x: `calc(${fromRight(5.2)})`, y: 26.4, at: T.undo + 0.7, leg: 0.6 },
          ]}
        />
      </div>
    </Scene>
  );
}

function Canvas({ children }: { children: ReactNode }) {
  return <div className="absolute -top-[1.65em] left-[calc(0em-var(--desk))]">{children}</div>;
}

/** A picked skill on its way, in two flights, each a tag of its own in the
 *  same place as the one before it: off its chip to its row as the panel
 *  comes in, then from its row to its line, where the page's own takes over. */
function Flying({ i }: { i: number }) {
  const { word, wide } = PICKED[i];
  const chip = CHIPS[i];
  const line = LINES[i];
  const row = {
    x: `${fromRight(0.55 - LIST.in)} - var(--panel)`,
    y: rowTop(i) + LIST.name + 0.35,
  };
  const page = {
    x: `var(--x2) + ${PAGE.x + line.x + KEY.gap}em * var(--s2)`,
    y: `${TOP}em + ${line.y + (TALL - 1.35 * KEY.font) / 2}em * var(--s2)`,
  };
  const chipX = fromLeft(CHIP.left + chip.x + 1.62);
  const chipY = INSIDE + CARD_TOP + chip.y + (CHIP.h - 1.35 * CHIP.font) / 2;
  const tag = "absolute grid origin-top-left leading-[1.35]";
  return (
    <>
      <Act leave at={T.add[i]} length={0}>
        <Act at={T.tailor} length={0}>
          <Act
            shown
            at={T.page + i * 0.08}
            length={0.65}
            from={`translate(calc((${chipX}) - (${row.x})), ${chipY - row.y}em) scale(${CHIP.font / LIST.tag})`}
            className={tag}
            style={{ left: `calc(${row.x})`, top: `${row.y}em` }}
          >
            <span className="grid" style={{ fontSize: `${LIST.tag}em` }}>
              <Keyword wide={wide}>{word}</Keyword>
            </span>
          </Act>
        </Act>
      </Act>
      <Act leave at={landed(i)} length={0}>
        <Act at={T.add[i]} length={0}>
          <Act
            shown
            at={T.add[i]}
            length={FLY}
            from={`translate(calc((${row.x}) - (${page.x})), calc(${row.y}em - (${page.y}))) scale(calc(${LIST.tag / KEY.font} / var(--s2)))`}
            className={tag}
            style={{ left: `calc(${page.x})`, top: `calc(${page.y})` }}
          >
            <span className="grid" style={{ fontSize: `calc(${KEY.font}em * var(--s2))` }}>
              <Keyword wide={wide}>{word}</Keyword>
            </span>
          </Act>
        </Act>
      </Act>
    </>
  );
}

/** A `Change` whose first state goes: `after` covers it, but the edge of a
 *  button's corner still showed under it, as an outline of the old one. */
function Becomes({
  at,
  before,
  after,
  className,
}: {
  at: number;
  before: ReactNode;
  after: ReactNode;
  className?: string;
}) {
  return (
    <Change
      at={at}
      className={className}
      before={
        <Act leave at={at + 0.05} length={0.2} className="grid">
          {before}
        </Act>
      }
      after={after}
    />
  );
}

const CARD = "rounded-t-[0.9em] bg-white shadow-[0_0_0_1px_rgb(15_23_42/0.08)]";

/** The first screen: what the posting asks for and this resume lacks, in the
 *  app's groups, and beside it what the resume shows today. Tailor Resume
 *  stands top right, as in the app, without the app's step bar round it. */
function ChooseKeywords() {
  return (
    <div className="absolute inset-0 bg-slate-100 px-[0.7em] pt-[1em]">
      <p className="pl-[0.2em] text-[1em] leading-[1.35] font-semibold whitespace-nowrap">
        Add the Keywords You Have Used
      </p>
      <p className="mt-[0.35em] flex h-[1.2em] items-center gap-[0.4em] pl-[0.2em]">
        <FaviconLogo domain={followedJob.domain} className="size-[1.1em] rounded-[0.3em]" />
        <span className="text-ink-muted text-[0.72em] whitespace-nowrap">
          <span className="text-ink font-medium">{followedJob.title}</span> · {followedJob.company}
        </span>
      </p>
      <span className="bg-brand absolute top-[1.1em] right-[0.7em] flex h-[2.3em] w-[8em] items-center justify-center gap-[0.35em] rounded-[0.6em] text-white">
        <SparkleIcon className="size-[0.95em]" />
        <span className="text-[0.74em] font-medium whitespace-nowrap">Tailor Resume</span>
      </span>
      <div
        className="absolute inset-x-[0.7em] bottom-0 flex gap-[0.7em]"
        style={{ top: `${CARD_TOP}em` }}
      >
        <div className={cn(CARD, "relative flex-1")}>
          <Label top={GROUPS.shown} note="You've shown these, but this resume leaves them out.">
            In Your Experiences
          </Label>
          <Label top={GROUPS.required}>Required</Label>
          <Label top={GROUPS.preferred}>Preferred</Label>
          {/* The picked ones, in the order of the clicks. */}
          {[0, 1, 3, 2].map((i, turn) => (
            <Chip key={i} {...CHIPS[i]} at={T.pick[turn]}>
              {PICKED[i].word}
            </Chip>
          ))}
          <Chip x={CHIPS[2].wide + CHIP.gap} y={CHIPS[2].y}>
            Kubernetes
          </Chip>
          <Chip x={0} y={GROUPS.preferred + GROUPS.chips} wide={6.15}>
            Figma
          </Chip>
          <Chip x={6.15 + CHIP.gap} y={GROUPS.preferred + GROUPS.chips}>
            GraphQL
          </Chip>
        </div>
        <div className={cn(CARD, "tool-wide w-[10.4em] flex-col items-center p-[1em]")}>
          <Match />
        </div>
      </div>
    </div>
  );
}

/** A group's name, `top` down its card, and the app's note under it. */
function Label({ top, note, children }: { top: number; note?: string; children: string }) {
  return (
    <div className="absolute left-[1.1em] whitespace-nowrap" style={{ top: `${top}em` }}>
      <p className="h-[1.3em] leading-[1.3]">
        <span className="text-[0.82em] font-semibold">{children}</span>
      </p>
      {note && (
        <p className="text-ink-meta flex h-[1.4em] items-center">
          <span className="text-[0.68em]">{note}</span>
        </p>
      )}
    </div>
  );
}

/** One keyword the posting asks for; `at` is when the student picks it. */
function Chip({
  x,
  y,
  wide,
  at,
  children,
}: {
  x: number;
  y: number;
  wide?: number;
  at?: number;
  children: string;
}) {
  const chip = "flex items-center gap-[0.4em] rounded-full px-[0.85em] whitespace-nowrap";
  const size: CSSProperties = {
    fontSize: `${CHIP.font}em`,
    height: `${CHIP.h / CHIP.font}em`,
    width: wide && `${wide / CHIP.font}em`,
  };
  const open = (
    <span className={cn(chip, "bg-white shadow-[inset_0_0_0_1px_rgb(15_23_42/0.18)]")} style={size}>
      <PlusIcon weight="bold" className="text-ink-meta size-[0.8em]" />
      <span className="font-medium">{children}</span>
    </span>
  );
  return (
    <div className="absolute" style={{ left: `${1.1 + x}em`, top: `${y}em` }}>
      {at === undefined ? (
        open
      ) : (
        <Becomes
          at={at}
          before={open}
          after={
            <span className={cn(chip, "tool-key text-white")} style={size}>
              <CheckIcon weight="bold" className="size-[0.8em]" />
              <span className="font-semibold">{children}</span>
            </span>
          }
        />
      )}
    </div>
  );
}

/** What the resume shows of the posting before the run (`MatchPanel`). A pick
 *  never moves it, there or here. */
const MATCHED = ["Python", "SQL", "Git", "Unit Testing", "Linux"];
const ASKED = MATCHED.length + PICKED.length + 3;
const SHARE = Math.round((MATCHED.length / ASKED) * 100);
function Match() {
  const round = 2 * Math.PI * 42;
  return (
    <>
      <div className="relative size-[6em]">
        <svg viewBox="0 0 100 100" className="size-full -rotate-90">
          <circle cx="50" cy="50" r="42" fill="none" strokeWidth="9" className="stroke-slate-200" />
          <circle
            cx="50"
            cy="50"
            r="42"
            fill="none"
            strokeWidth="9"
            strokeLinecap="round"
            strokeDasharray={`${(round * SHARE) / 100} ${round}`}
            style={{ stroke: matchColor(SHARE) }}
          />
        </svg>
        <span className="absolute inset-0 grid place-items-center">
          <span className="text-[1.4em] font-semibold tabular-nums">{SHARE}%</span>
        </span>
      </div>
      <p className="mt-[0.6em] text-center">
        <span className="block text-[0.82em] font-semibold">Keyword Match</span>
        <span className="text-ink-muted text-[0.7em]">
          {MATCHED.length} of {ASKED} keywords
        </span>
      </p>
      <div className="mt-[1em] w-full border-t border-slate-900/10 pt-[0.8em]">
        <p className="text-ink-meta leading-[1.2]">
          <span className="text-[0.68em]">Already on Your Resume</span>
        </p>
        <div className="mt-[0.5em] flex flex-wrap gap-[0.35em]">
          {MATCHED.map((skill) => (
            <span
              key={skill}
              className="text-ink-muted flex h-[1.6em] items-center rounded-[0.4em] bg-slate-100 px-[0.5em]"
            >
              <span className="text-[0.68em]">{skill}</span>
            </span>
          ))}
        </div>
      </div>
    </>
  );
}

/** The tint a changed line wears, drawn along it as its skill lands. */
function Tint({ i, wide, className }: { i: number; wide: number; className: string }) {
  return (
    <Act
      shown
      at={landed(i) - 0.1}
      length={0.45}
      from="scaleX(0)"
      className={cn(
        "absolute inset-y-[0.02em] -left-[0.25em] -z-10 origin-left rounded-[0.35em]",
        className,
      )}
      style={{ width: `${wide + 0.5}em` }}
    />
  );
}

/** The page's own tag, from the moment it lands. */
function Landed({ i }: { i: number }) {
  return (
    <Act at={landed(i)} length={0} className="grid shrink-0">
      <span className="grid leading-[1.35]" style={{ fontSize: `${KEY.font}em` }}>
        <Keyword wide={PICKED[i].wide} at={landed(i)}>
          {PICKED[i].word}
        </Keyword>
      </span>
    </Act>
  );
}

const LINE = "relative isolate flex w-fit items-center";
const tall = { height: `${TALL}em`, gap: `${KEY.gap}em` };

/** The words after a tag, which part from those before it as it comes. */
function After({ i, w }: { i: number; w: number }) {
  return (
    <Act shown at={T.add[i]} from={`translateX(${-wideOnPage(i) - KEY.gap}em)`} length={0.4}>
      <Line w={w} />
    </Act>
  );
}

/** A bullet that takes a skill: the only kind of line on the page that is
 *  tinted, with the skills themselves. */
function TakesSkill({ i, after }: { i: number; after: number }) {
  return (
    <Act
      shown
      at={T.add[i]}
      from={down(-GROWS[i] / 2)}
      className="flex items-center"
      style={{ height: `${TALL}em` }}
    >
      <span className="mr-[0.45em] ml-[0.6em] size-[0.26em] rounded-full bg-slate-400" />
      <div className={LINE} style={tall}>
        <Tint
          i={i}
          wide={BEFORE[i] + wideOnPage(i) + after + KEY.gap * 2}
          className="bg-advanced/15"
        />
        <Line w={BEFORE[i]} />
        <Landed i={i} />
        <After i={i} w={after} />
      </div>
    </Act>
  );
}

/** A skill among the Skills, on its own green. */
function Added({ i }: { i: number }) {
  return (
    <div className={LINE}>
      <Tint i={i} wide={wideOnPage(i)} className="bg-positive/35 -inset-y-[0.12em]" />
      <Landed i={i} />
    </div>
  );
}

function Page() {
  /** What is under a line that takes a skill moves down as it does. */
  const under = (i: number) => ({ at: T.add[i], from: down(-GROWS[i]), length: 0.4 });
  return (
    <>
      <Sheet className="top-0 left-0">
        <div style={{ width: `${PAGE.w}em`, height: `${PAGE.h}em` }} />
      </Sheet>
      <div
        className="absolute top-0 left-0"
        style={{ width: `${PAGE.w}em`, padding: `${PAGE.y}em ${PAGE.x}em 0` }}
      >
        <LineName name={candidate.name} h={NAME} />
        <Heading>Projects</Heading>
        <LineRow left={4.6} right={2.6} strong h={TITLE} />
        <TakesSkill i={0} after={2.4} />
        <Moves steps={[under(0)]}>
          <LineBullet w={11.4} h={ROW} />
          <LineBullet w={8.2} h={ROW} />
          <div style={{ height: `${SPACE}em` }} />
          <Heading>Technical Skills</Heading>
          <Act
            shown
            at={T.add[1]}
            from={down(-GROWS[1] / 2)}
            className="flex items-center"
            style={{ ...tall }}
          >
            <Line w={1.7} strong />
            <Line w={BEFORE[1] - 1.7 - KEY.gap} />
            <Added i={1} />
            <After i={1} w={2.8} />
          </Act>
          <Moves steps={[under(1)]}>
            {/* A line between the two, so their tags never touch. */}
            <LineRow left={9.4} h={TITLE} />
            <Undone />
            <Moves steps={[under(2), { at: GONE, from: down(GROWS[2]), length: 0.4 }]}>
              <div style={{ height: `${SPACE}em` }} />
              <Heading>Experience</Heading>
              <LineRow left={5.6} right={2.6} strong h={TITLE} />
              <LineRow left={4.4} h={TITLE} />
              <TakesSkill i={3} after={1.3} />
              <Moves steps={[under(3)]}>
                <LineBullet w={12.2} h={ROW} />
                <div style={{ height: `${SPACE}em` }} />
                <Heading>Education</Heading>
                <LineRow left={6.4} right={2.2} strong h={TITLE} />
                <LineRow left={7.4} h={TITLE} />
              </Moves>
            </Moves>
          </Moves>
        </Moves>
      </div>
    </>
  );
}

/** The skills line that takes the third skill and loses it again: it is drawn
 *  as it ends, without it. Outlined while the pointer is on its Undo. */
function Undone() {
  const middle = GROWS[UNDONE] / 2;
  return (
    <div className="relative" style={{ height: `${TITLE}em` }}>
      <Moves
        steps={[
          { at: T.add[UNDONE], from: down(-middle), length: 0.4 },
          { at: GONE, from: down(middle), length: 0.4 },
        ]}
      >
        <div className="relative flex items-center" style={{ height: `${TITLE}em`, gap: tall.gap }}>
          <Line w={2.2} strong />
          <Line w={BEFORE[UNDONE] - 2.2 - KEY.gap} />
          <Act leave at={GONE} length={0.25} className="shrink-0">
            <div className="relative">
              <Added i={UNDONE} />
              <During from={OVER} to={GONE} className="absolute -inset-[0.32em]">
                <div className="ring-ink/60 h-full rounded-[0.6em] ring-[0.1em]" />
              </During>
            </div>
          </Act>
        </div>
      </Moves>
    </div>
  );
}

function Heading({ children }: { children: ReactNode }) {
  return (
    <div style={{ height: `${HEAD}em` }}>
      <PageSection>{children}</PageSection>
    </div>
  );
}

/** The review's panel: what the student picked, each with the change it makes
 *  and its Undo. */
function Suggestions() {
  return (
    <Act
      at={T.page}
      length={0.6}
      from="translateX(100%)"
      className="absolute inset-y-0 right-0 w-(--panel) bg-white px-[0.85em] shadow-[0_0_0_1px_rgb(15_23_42/0.1),-0.8em_0_1.6em_-1em_rgb(15_23_42/0.25)]"
    >
      <div className="flex items-center gap-[0.45em]" style={{ height: `${LIST.top}em` }}>
        <span className="text-[0.95em] font-semibold">Suggestions</span>
        <Becomes at={GONE} before={<Count n={4} />} after={<Count n={3} />} />
        <span className="tool-wide ml-auto">
          <XIcon className="text-ink-muted size-[0.85em]" />
        </span>
      </div>
      <div className="relative">
        <Suggestion i={0} />
        <Suggestion i={1} />
        <Act leave at={GONE} length={0.25} className="absolute inset-x-0">
          <Suggestion i={UNDONE} />
        </Act>
        <Moves steps={[{ at: GONE + 0.15, from: down(LIST.row), length: 0.4 }]}>
          <Suggestion i={3} />
        </Moves>
      </div>
    </Act>
  );
}

/** How many changes the panel holds, in the app's grey pill. */
function Count({ n }: { n: number }) {
  return (
    <span className="grid bg-white">
      <span className="text-ink-muted grid h-[1.35em] min-w-[1.35em] place-items-center rounded-full bg-slate-100">
        <span className="text-[0.72em] leading-none font-semibold tabular-nums">{n}</span>
      </span>
    </span>
  );
}

const REWORDED = {
  name: "Reworded bullet",
  badge: "bg-advanced-tint text-advanced",
  icon: <PencilSimpleIcon weight="bold" className="size-[0.72em]" />,
};
const ADDED = {
  name: "Added skill",
  badge: "bg-positive-tint text-positive-ink",
  icon: <PlusIcon weight="bold" className="size-[0.72em]" />,
};
const KINDS = [REWORDED, ADDED, ADDED, REWORDED];

/** One change. Its skill stands in it until it leaves for the resume; then a
 *  pale print of the word says which one the row was. */
function Suggestion({ i }: { i: number }) {
  const { name, badge, icon } = KINDS[i];
  const undone = i === UNDONE;
  const lit = [
    { from: T.add[i] - 0.3, to: landed(i) + 0.3 },
    ...(undone ? [{ from: OVER, to: GONE }] : []),
  ];
  return (
    <div className="relative border-t border-slate-900/10" style={{ height: `${LIST.row}em` }}>
      {lit.map((time) => (
        <During key={time.from} {...time} className="absolute -inset-x-[0.4em] inset-y-[0.3em]">
          <div className="bg-ink/[0.05] h-full rounded-[0.6em]" />
        </During>
      ))}
      <div className="relative" style={{ paddingTop: `calc(${LIST.pad}em - 1px)` }}>
        <div className="flex items-center gap-[0.45em]" style={{ height: `${LIST.name}em` }}>
          <span className={cn("grid size-[1.4em] place-items-center rounded-full", badge)}>
            {icon}
          </span>
          <span className="text-[0.74em] font-semibold whitespace-nowrap">{name}</span>
          <span className="relative ml-auto grid size-[1em] place-items-center">
            {undone && (
              <During from={OVER} to={GONE} className="absolute -inset-[0.45em]">
                <div className="bg-ink/10 h-full rounded-[0.5em]" />
              </During>
            )}
            <ArrowUUpLeftIcon className="relative size-[1em]" />
          </span>
        </div>
        <Act
          at={T.add[i]}
          length={0.4}
          className="mt-[0.35em] flex leading-[1.35]"
          style={{ paddingLeft: `${LIST.in - 0.85}em` }}
        >
          <span className="grid" style={{ fontSize: `${LIST.tag}em` }}>
            <span
              className="bg-advanced/10 text-advanced inline-flex h-[1.35em] items-center justify-center rounded-[0.42em] font-medium whitespace-nowrap"
              style={{ width: `${PICKED[i].wide}em` }}
            >
              {PICKED[i].word}
            </span>
          </span>
        </Act>
      </div>
    </div>
  );
}
