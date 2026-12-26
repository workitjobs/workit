import {
  ArrowSquareOutIcon,
  CheckCircleIcon,
  FileArrowDownIcon,
  FileTextIcon,
  StarIcon,
  XIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType, ReactNode } from "react";

import { EllipsisIcon, PdfIcon, PencilIcon, SearchIcon, TrashIcon } from "@/components/icons";
import { cn } from "@/lib/cn";

import { FaviconLogo } from "../../favicon-logo";
import { candidate, matchingFeature } from "../../feature-data";
import { Keyword } from "./keyword";
import { Line, LineBullet, LineName, LineRow, PageSection, Sheet } from "./resume-page";
import { Act, During, Frame, Moves, Pointer, Scene, Typed } from "./scene";
import { SwitchTabs } from "./switch-tabs";

/** When each thing happens, in seconds, one at a time. */
const T = {
  shift: 0.8,
  arrive: 1.1,
  set: 2.9,
  search: 4.6,
  type: 4.8,
  found: 5.9,
  menu: 7.3,
  pick: 8.5,
  file: 8.7,
  clear: 11.3,
  back: 11.5,
};
const SLIDE = 0.5;

/** A line of a page: a bullet's width; a title's and its date's; or the line
 *  a keyword stands in, with the words either side of it. */
type Row = number | [number, number] | { word: string; before: number; after: number };
type Section = [head: string, rows: Row[]];
type Job = { title: string; company: string; domain: string };
type Resume = { name: string; date: string; job?: Job };

const [spotify, stripe, roblox, databricks, duolingo] = matchingFeature.jobs;

/** A tailored resume's name, as the app makes it (`_name` in the API's
 *  tailor.py): the student, the company and the title. */
const nameFor = (job: Job) => `${candidate.name} ${job.company} ${job.title} Resume`;
const tailored = (job: Job, date: string): Resume => ({ name: nameFor(job), date, job });

/** The one picture 3 tailors, and its page, with the three skills it ends
 *  with. */
const MADE = tailored(stripe, "Oct 1");
const MADE_PAGE: Section[] = [
  ["Projects", [[4.2, 1.9], { word: "User Research", before: 0.8, after: 0.5 }, 7.6]],
  ["Technical Skills", [[9.2, 0], { word: "AWS", before: 3.6, after: 2.1 }]],
  ["Experience", [[4.8, 2.1], { word: "Data Analysis", before: 1, after: 0.7 }, 8.1]],
  [
    "Education",
    [
      [5.2, 2],
      [6.6, 1.5],
    ],
  ],
];

/** The rest, in the app's order: the primary one first, then the newest. */
const OTHERS: Resume[] = [
  { name: "Resume #1", date: "Sep 5" },
  tailored(databricks, "Sep 27"),
  tailored(duolingo, "Sep 23"),
  tailored(spotify, "Sep 14"),
  tailored(roblox, "Sep 9"),
  { name: "Alex_Morgan_Resume.pdf", date: "Sep 3" },
];

/** The page's own rows, from the window's top, and the table's. Its columns
 *  are `.tool-shelf`'s in landing.css. */
const TABS = { y: 0.8, h: 2.1 };
const BAR = { y: 3.8, h: 2.1 };
const TABLE = 6.8;
const HEADS = 2;
const ROW = 3.3;
/** How high the new row is held before it is set down. */
const LIFT = 0.6;

/** A place on the page, on the canvas, for the pointer: `x` from the table's
 *  left edge, `y` from the table's top. */
const at = (x: string, y: number) => ({
  x: `calc(15em - var(--half) + 1.55em + ${x})`,
  y: 1.65 + TABLE + y,
});
/** Where it waits: off the first rows, and where it ends, so the loop joins. */
const REST = at("var(--in) * 0.45", 21);
const SEARCH_Y = BAR.y + BAR.h / 2 - TABLE;
/** The menu under the first row's ⋮. */
const MENU = { y: HEADS + ROW / 2 + 0.9, row: 1.6 };

/**
 * Every version of a resume in one place, each labelled with its job
 * (2026-12-24): the app's Documents page. The resume picture 3 tailored
 * arrives under the primary one, its job beside it; the student searches for
 * the company, only that resume is left, and they download it. Then the
 * search is cleared and every version is back.
 *
 * It was the page's Grid View for a day, two or four cards of first pages to
 * a row, until the app archived that view (`GRID_VIEW_LIVE`,
 * (seeker)/resumes/view.ts). Before that, three tilted cards fanned over a
 * main resume, a thing the app never shows.
 *
 * The page is the app's (resumes/header.tsx, resume-list.tsx and `ResumeCard`
 * in resume-row.tsx): its tabs, search and Generate Resume, then the table: a
 * resume's name, its Target Job, the day it changed and ⋮, which holds the
 * same five actions. Left out for room, since few columns with air between
 * them read best (tracker-parts.tsx): the Type column, the select boxes, the
 * row of Sort, Type and All Filters, and, in a narrow box, the day. The
 * downloaded file is the browser's, not the app's.
 */
export function VersionsVisual() {
  return (
    <Scene>
      <div className="tool-shelf absolute inset-0">
        <Frame className="inset-x-[calc(15em-var(--half))] top-[1.1em] -bottom-[2em]">
          <Header />
          <div className="absolute inset-x-[1em] bottom-0" style={{ top: `${TABLE}em` }}>
            <Edge />
            <Headings />
            <div className="absolute inset-x-0" style={{ top: `${HEADS}em` }}>
              {/* All but the new one, which stands under the first. */}
              <Act leave at={T.found} length={0.3} className="absolute inset-0">
                {OTHERS.map((resume, i) => (
                  <Place key={resume.name} i={i && i + 1} steps={i ? [[T.shift, i, i + 1]] : []}>
                    <ResumeRow resume={resume} primary={i === 0} />
                    <Rule />
                  </Place>
                ))}
              </Act>
              <Act at={T.back} length={0.4} className="absolute inset-0">
                {OTHERS.map((resume, i) => (
                  <Place key={resume.name} i={i && i + 1}>
                    <ResumeRow resume={resume} primary={i === 0} />
                    <Rule />
                  </Place>
                ))}
              </Act>
              <Place
                i={1}
                steps={[
                  [T.found + 0.15, 1, 0],
                  [T.back, 0, 1],
                ]}
              >
                <NewRow />
              </Place>
            </div>
            <Download />
            <Menu />
          </div>
        </Frame>
        <Pointer
          stops={[
            { ...REST, at: 0 },
            {
              ...at("var(--search) * 0.6", SEARCH_Y),
              at: T.search - 0.8,
              leg: 0.8,
              press: true,
              over: "text",
            },
            {
              ...at("var(--in) - 1.35em", HEADS + ROW / 2),
              at: T.menu - 0.8,
              leg: 0.8,
              press: true,
              over: "hand",
            },
            {
              ...at("var(--in) - 3em", MENU.y + 0.35 + MENU.row * 2.55),
              at: T.pick - 0.6,
              press: true,
              over: "hand",
              then: "arrow",
            },
            {
              ...at("var(--search) - 1.1em", SEARCH_Y),
              at: T.clear - 0.7,
              leg: 0.7,
              press: true,
              over: "hand",
              then: "arrow",
            },
            { ...REST, at: T.back + 0.5, leg: 0.8 },
          ]}
        />
      </div>
    </Scene>
  );
}

/** A row in its place in the table; each step is when it leaves one place
 *  for another. */
function Place({
  i,
  steps = [],
  children,
}: {
  i: number;
  steps?: [at: number, from: number, to: number][];
  children: ReactNode;
}) {
  return (
    <div className="absolute inset-x-0" style={{ top: `${i * ROW}em` }}>
      <Moves
        steps={steps.map(([at, from, to]) => ({
          at,
          length: SLIDE,
          from: `translateY(${(from - to) * ROW}em)`,
        }))}
      >
        {children}
      </Moves>
    </div>
  );
}

/** The table's card: down off the page's foot, or round the one row the
 *  search finds. */
function Edge() {
  const card = "border-border-surface absolute inset-x-0 top-0 border";
  const whole = <div className={cn(card, "bottom-0 rounded-t-[0.8em] border-b-0")} />;
  return (
    <>
      <Act leave at={T.found} length={0.3} className="absolute inset-0">
        {whole}
      </Act>
      <During from={T.found + 0.1} to={T.back} className="absolute inset-0">
        <div className={cn(card, "rounded-[0.8em]")} style={{ height: `${HEADS + ROW}em` }} />
      </During>
      <Act at={T.back} length={0.4} className="absolute inset-0">
        {whole}
      </Act>
    </>
  );
}

const COLUMNS = "grid grid-cols-(--cols) items-center px-[0.9em]";
const Rule = () => <div className="bg-border-subtle absolute inset-x-0 bottom-0 h-px" />;

function Headings() {
  const heading = "text-ink-meta text-[0.64em] font-medium whitespace-nowrap";
  return (
    <div className={cn(COLUMNS, "relative")} style={{ height: `${HEADS}em` }}>
      <span className={heading}>Name</span>
      <span className={heading}>Target Job</span>
      <span className="tool-wide">
        <span className={heading}>Date Modified</span>
      </span>
      <Rule />
    </div>
  );
}

function ResumeRow({ resume, primary }: { resume: Resume; primary?: boolean }) {
  const { name, date, job } = resume;
  return (
    <div className={cn(COLUMNS, "relative")} style={{ height: `${ROW}em` }}>
      <span className="flex min-w-0 items-center gap-[0.5em] pr-[1em]">
        <span className="min-w-0 truncate text-[0.74em] leading-[1.4] font-medium">{name}</span>
        {primary && (
          <span className="bg-brand-tint text-brand flex shrink-0 items-center gap-[0.25em] rounded-full px-[0.55em] py-[0.18em]">
            <StarIcon weight="fill" className="size-[0.7em]" />
            <span className="text-[0.62em] leading-[1.4] font-medium">Primary</span>
          </span>
        )}
      </span>
      {job ? <JobLabel job={job} /> : <span className="text-ink-subtle text-[0.72em]">—</span>}
      <span className="tool-wide">
        <span className="text-[0.7em] whitespace-nowrap">{date}</span>
      </span>
      <EllipsisIcon className="size-[1.15em] justify-self-end" />
    </div>
  );
}

/** The new resume: it comes in whole, its job beside it, held over the gap
 *  long enough to read, then is set down in it. */
function NewRow() {
  return (
    <>
      {/* No rule while it is held, nor while it is the one row found. */}
      <Act leave at={T.found} length={0} className="absolute inset-0">
        <Act at={T.set + 0.3} length={0.1} className="h-full">
          <Rule />
        </Act>
      </Act>
      <Act at={T.back} length={0.2} className="absolute inset-0">
        <Rule />
      </Act>
      <Act at={T.arrive} length={SLIDE} from="translateY(-2em)">
        <Act shown at={T.set} length={0.35} from={`translateY(-${LIFT}em)`} className="relative">
          <Act leave at={T.set + 0.1} length={0.25} className="absolute inset-0">
            <div className="absolute -inset-x-[0.45em] inset-y-0 rounded-[0.8em] bg-white shadow-[var(--pipe-lift)]" />
          </Act>
          <ResumeRow resume={MADE} />
        </Act>
      </Act>
    </>
  );
}

/** Documents' tabs, then its search and Generate Resume. */
function Header() {
  return (
    <div className="absolute inset-x-[1em] top-0">
      <div className="absolute" style={{ top: `${TABS.y}em` }}>
        <SwitchTabs names={["Resumes", "Cover Letters"]} />
      </div>
      <div
        className="absolute inset-x-0 flex items-center gap-[0.6em]"
        style={{ top: `${BAR.y}em`, height: `${BAR.h}em` }}
      >
        <Search />
        <span className="bg-brand ml-auto flex h-full items-center gap-[0.35em] rounded-[0.6em] px-[0.8em] whitespace-nowrap text-white">
          <FileTextIcon className="size-[0.95em]" />
          <span className="text-[0.7em] font-medium">Generate</span>
          <span className="tool-wide -ml-[0.12em]">
            <span className="text-[0.7em] font-medium">Resume</span>
          </span>
        </span>
      </div>
    </div>
  );
}

function Search() {
  const words = "absolute top-1/2 left-[2.4em] -translate-y-1/2 whitespace-nowrap";
  const empty = <span className="text-ink-meta block text-[0.7em]">Search by name or job</span>;
  return (
    <div className="relative h-full w-(--search) rounded-full bg-white shadow-[inset_0_0_0_1px_var(--color-border-control)]">
      <During from={T.search} to={T.clear + 0.9} className="absolute inset-0">
        <span className="block h-full rounded-full shadow-[inset_0_0_0_0.14em_var(--color-brand)]" />
      </During>
      <SearchIcon className="text-ink-meta absolute top-1/2 left-[0.9em] size-[0.95em] -translate-y-1/2" />
      <div className={words}>
        <Act leave at={T.type} length={0}>
          {empty}
        </Act>
      </div>
      <div className={words}>
        <Act at={T.clear} length={0}>
          {empty}
        </Act>
      </div>
      <div className={words}>
        <Act leave at={T.clear} length={0}>
          {/* Hidden until then: the browser drew the first letter early. */}
          <Act at={T.type} length={0} className="text-[0.7em]">
            <Typed at={T.type} each={0.13}>
              stripe
            </Typed>
          </Act>
        </Act>
      </div>
      <During
        from={T.type}
        to={T.clear + 0.1}
        className="absolute inset-y-0 right-[0.7em] grid items-center"
      >
        <span className="grid h-full place-items-center">
          <XIcon className="text-ink-meta size-[0.8em]" />
        </span>
      </During>
    </div>
  );
}

/** The job a resume was made for: the company's logo, then the role over the
 *  company. */
function JobLabel({ job }: { job: Job }) {
  return (
    <span className="flex min-w-0 items-center gap-[0.55em] pr-[0.6em]">
      <FaviconLogo eager domain={job.domain} className="size-[1.9em] rounded-[0.4em]" />
      <span className="grid min-w-0">
        <span className="truncate text-[0.68em] leading-[1.45] font-medium">{job.title}</span>
        <span className="text-ink-meta truncate text-[0.66em] leading-[1.45]">{job.company}</span>
      </span>
    </span>
  );
}

const ACTIONS: [ComponentType<{ className?: string }>, string][] = [
  [ArrowSquareOutIcon, "Open"],
  [PencilIcon, "Rename"],
  [FileArrowDownIcon, "Download PDF"],
  [StarIcon, "Make Primary"],
  [TrashIcon, "Delete"],
];

function Menu() {
  return (
    <div className="absolute right-[0.5em] w-[8.6em]" style={{ top: `${MENU.y}em` }}>
      <During from={T.menu + 0.05} to={T.pick + 0.15}>
        <div className="rounded-[0.7em] bg-white p-[0.35em] shadow-[var(--pipe-lift)]">
          {ACTIONS.map(([Icon, label], i) => (
            <div key={label}>
              {i === 4 && <span className="bg-border-subtle mx-[0.3em] my-[0.25em] block h-px" />}
              <div
                className={cn("relative flex items-center", i === 4 && "text-danger")}
                style={{ height: `${MENU.row}em` }}
              >
                {i === 2 && (
                  <Act
                    at={T.pick - 0.25}
                    length={0.1}
                    className="bg-hover absolute inset-0 rounded-[0.45em]"
                  />
                )}
                <Icon className="relative ml-[0.5em] size-[0.95em]" />
                <span className="relative ml-[0.5em] text-[0.7em] font-medium whitespace-nowrap">
                  {label}
                </span>
              </div>
            </div>
          ))}
        </div>
      </During>
    </div>
  );
}

/** How far the file falls as it goes. Its own place is the end of that fall,
 *  so it stands this much higher until then. */
const DROP = 6;

/** The file, out of its row into the room the search left: its name, then its
 *  page, down past the box's foot. It drops out of the window as the search
 *  is cleared. */
function Download() {
  const gone = T.clear - 0.55;
  return (
    <div
      className="absolute left-[calc(50%-var(--file)/2)] w-(--file)"
      style={{ top: `${HEADS + ROW + 1.1 + DROP}em` }}
    >
      <Act leave at={gone} length={0.35}>
        <Act shown at={gone} length={0.35} from={`translateY(-${DROP}em)`}>
          <Act
            at={T.file}
            length={0.7}
            from="translate(4em, -3em) scale(0.8)"
            className="border-border-surface origin-top-right overflow-hidden rounded-[0.8em] border bg-white shadow-[var(--pipe-lift)]"
          >
            <div className="border-border-subtle flex h-[2.6em] items-center gap-[0.45em] border-b px-[0.8em]">
              <PdfIcon className="size-[1.2em] shrink-0" />
              <span className="min-w-0 flex-1 truncate text-[0.7em] font-medium">
                {MADE.name}.pdf
              </span>
              <Act at={T.file + 0.75} length={0.25} from="scale(0.4)">
                <CheckCircleIcon weight="fill" className="text-positive size-[1.1em]" />
              </Act>
            </div>
            <div className="relative" style={{ fontSize: "calc(var(--file) / 13)" }}>
              <div className="relative overflow-hidden" style={{ height: `${(13 * 11) / 8.5}em` }}>
                <Page sections={MADE_PAGE} />
              </div>
            </div>
          </Act>
        </Act>
      </Act>
    </div>
  );
}

/** A resume from its top, on a page 13em wide: larger rows than the editor's
 *  page, since the file shows it small. */
function Page({ sections }: { sections: Section[] }) {
  return (
    <Sheet className="inset-0 h-full px-[1em] pt-[0.9em] shadow-none!">
      <LineName name={candidate.name} h={2.5} />
      {sections.map(([head, rows]) => (
        <div key={head} className="pb-[0.25em]">
          <PageSection>{head}</PageSection>
          <div className="pt-[0.12em]">
            {rows.map((row, i) => (
              <PageRow key={i} row={row} strong={i === 0} />
            ))}
          </div>
        </div>
      ))}
    </Sheet>
  );
}

function PageRow({ row, strong }: { row: Row; strong: boolean }) {
  if (typeof row === "number") return <LineBullet w={row} h={0.72} />;
  if (Array.isArray(row))
    return <LineRow left={row[0]} right={row[1] || undefined} strong={strong} h={0.74} />;
  return (
    <div className="flex h-[1.5em] items-center gap-[0.35em] pl-[0.6em]">
      <span className="size-[0.26em] shrink-0 rounded-full bg-slate-400" />
      <Line w={row.before} />
      <span className="grid shrink-0 text-[0.95em] leading-[1.35]">
        <Keyword>{row.word}</Keyword>
      </span>
      <Line w={row.after} />
    </div>
  );
}
