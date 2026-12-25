import {
  ArrowSquareOutIcon,
  CheckCircleIcon,
  FileArrowDownIcon,
  FileTextIcon,
  ListBulletsIcon,
  SquaresFourIcon,
  StarIcon,
  XIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType, ReactNode } from "react";

import {
  EllipsisIcon,
  PdfIcon,
  PencilIcon,
  SearchIcon,
  TailorIcon,
  TrashIcon,
  UploadIcon,
} from "@/components/icons";
import { cn } from "@/lib/cn";

import { FaviconLogo } from "../../favicon-logo";
import { candidate, matchingFeature } from "../../feature-data";
import { Keyword } from "./keyword";
import { Line, LineBullet, LineName, LineRow, PageSection, Sheet } from "./resume-page";
import { Act, During, Frame, Moves, Pointer, Scene, Typed } from "./scene";

/** When each thing happens, in seconds, one at a time. */
const T = {
  shift: 0.8,
  arrive: 1.1,
  label: 2,
  drop: 3,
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
const LANDED = T.drop + 0.45;

type Kind = "Generated" | "Tailored" | "Uploaded";
const GLYPH: Record<Kind, ComponentType<{ className?: string }>> = {
  Generated: FileTextIcon,
  Tailored: TailorIcon,
  Uploaded: UploadIcon,
};

/** A line of a page: a bullet's width; a title's and its date's; or the line
 *  a keyword stands in, with the words either side of it. */
type Row = number | [number, number] | { word: string; before: number; after: number };
type Section = [head: string, rows: Row[]];
type Job = { title: string; company: string; domain: string };
type Resume = { name: string; kind: Kind; date: string; job?: Job; page: Section[] };

const [spotify, stripe, roblox, databricks, duolingo] = matchingFeature.jobs;

/** A tailored resume's name, as the app makes it (`_name` in the API's
 *  tailor.py): the student, the company and the title. */
const nameFor = (job: Job) => `${candidate.name} ${job.company} ${job.title} Resume`;
const tailored = (job: Job, date: string, page: Section[]): Resume => ({
  name: nameFor(job),
  kind: "Tailored",
  date,
  job,
  page,
});

/** The one picture 3 tailors, with the three skills it ends with. */
const MADE = tailored(stripe, "Oct 1", [
  ["Projects", [[4.2, 1.9], { word: "User Research", before: 0.8, after: 0.5 }, 7.6]],
  ["Technical Skills", [[9.2, 0], { word: "AWS", before: 3.6, after: 2.1 }]],
  ["Experience", [[4.8, 2.1], { word: "Data Analysis", before: 1, after: 0.7 }]],
]);

const SCHOOL: Section = [
  "Education",
  [
    [5.2, 2],
    [6.6, 1.5],
  ],
];

/** The rest, in the app's order: the primary one first, then the newest. Each
 *  tailored one leads with something else, and has one skill of its own. */
const OTHERS: Resume[] = [
  {
    name: "Resume #1",
    kind: "Generated",
    date: "Sep 5",
    page: [SCHOOL, ["Experience", [[4.4, 2.1], 8.6]]],
  },
  tailored(databricks, "Sep 27", [
    ["Experience", [[4.9, 2], { word: "Data Modeling", before: 0.6, after: 0.7 }, 8.2]],
    ["Projects", [[3.8, 1.8], 7.4]],
  ]),
  tailored(duolingo, "Sep 23", [
    ["Projects", [[4, 1.7], 8.3, { word: "A/B Testing", before: 1.4, after: 1.3 }]],
    SCHOOL,
  ]),
  tailored(spotify, "Sep 14", [
    ["Technical Skills", [[9.6, 0], { word: "Microservices", before: 0.6, after: 0.9 }]],
    ["Experience", [[4.6, 2], 8.4]],
  ]),
  tailored(roblox, "Sep 9", [
    ["Projects", [[4.4, 1.8], { word: "Game Design", before: 1.4, after: 0.8 }, 7]],
    SCHOOL,
  ]),
  {
    name: "Alex_Morgan_Resume.pdf",
    kind: "Uploaded",
    date: "Sep 3",
    page: [
      [
        "Summary",
        [
          [9.8, 0],
          [7.2, 0],
        ],
      ],
      SCHOOL,
    ],
  },
];

/** The page's own rows, from the window's top, and a card's foot under its
 *  picture. The grid's widths are `.tool-shelf`'s in landing.css. */
const TABS = 2.7;
const BAR = { y: 3.55, h: 2.1 };
const GRID = 6.5;
const FOOT = { pad: 0.65, name: 1.4, job: 2.1, gap: 0.55 };

/** A card's place: two to a row, or four where `--four` is 1. */
const across = (i: number) => `var(--step) * (${i % 2} + var(--four) * ${(i % 4) - (i % 2)})`;
const down = (i: number) =>
  `var(--row) * (${Math.floor(i / 2)} + var(--four) * ${Math.floor(i / 4) - Math.floor(i / 2)})`;
const between = (from: number, to: number) =>
  `translate(calc(${across(from)} - ${across(to)}), calc(${down(from)} - ${down(to)}))`;
/** A place in the first card, on the canvas, for the pointer. */
const inFirst = (x: string) => `calc(15em - var(--half) + 1.55em + ${x})`;
const underPicture = (em: number) => `calc(${1.65 + GRID + em}em + var(--w) * 0.75)`;
/** Where it waits: off the first row, and where it ends, so the loop joins. */
const REST = { x: inFirst("var(--in) - 3em"), y: 28 };
/** Where the search's × is, from the grid's left. */
const CROSS = "var(--search) - 1.1em";
/** The menu under the first card's ⋮. */
const MENU = { x: "max(-0.6em, var(--w) - 9em)", y: FOOT.pad + FOOT.name + 0.1, row: 1.6 };

/**
 * Every version of a resume in one place, each labelled with its job
 * (2026-12-24): the app's Documents page in Grid View. The resume picture 3
 * tailored arrives beside the primary one and its job lands on it; the student
 * searches for the company, only that resume is left, and they download it.
 * Then the search is cleared and every version is back.
 *
 * It was three tilted cards fanned over a main resume, a thing the app never
 * shows, with nobody doing anything and "Your main resume" for a label the app
 * calls Primary.
 *
 * The page is the app's (resumes/header.tsx, `ResumeGridCard` in
 * resume-row.tsx): its tabs, search, Generate Resume and List or Grid; a card
 * is the top of page 1 at 4:3, the name on one line, the job, the type and the
 * day; ⋮ holds the same five actions. Two columns in a narrow box and four in
 * a wide one, as the app has. Left out for room: the row of Sort, Type and All
 * Filters. The downloaded file is the browser's, not the app's.
 */
export function VersionsVisual() {
  return (
    <Scene>
      <div className="tool-shelf absolute inset-0">
        <Frame className="inset-x-[calc(15em-var(--half))] top-[1.1em] -bottom-[2em]">
          <Header />
          <div className="absolute inset-x-[1em]" style={{ top: `${GRID}em` }}>
            {/* All but the new one, which stands beside the first. */}
            <Act leave at={T.found} length={0.3} className="absolute inset-0">
              {OTHERS.map((resume, i) => (
                <Place key={resume.name} i={i && i + 1} steps={i ? [[T.shift, i, i + 1]] : []}>
                  <Card resume={resume} primary={i === 0} />
                </Place>
              )).reverse()}
            </Act>
            <Act at={T.back} length={0.4} className="absolute inset-0">
              {OTHERS.map((resume, i) => (
                <Place key={resume.name} i={i && i + 1}>
                  <Card resume={resume} primary={i === 0} />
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
              <Act at={T.arrive} length={SLIDE} from="translateY(-2.5em) scale(0.92)">
                <Card resume={MADE} />
              </Act>
            </Place>
            <Landing />
            <Menu />
            <Download />
          </div>
        </Frame>
        <Pointer
          stops={[
            { ...REST, at: 0 },
            {
              x: inFirst("var(--search) * 0.6"),
              y: 1.65 + BAR.y + BAR.h / 2,
              at: T.search - 0.8,
              leg: 0.8,
              press: true,
              over: "text",
            },
            {
              x: inFirst("var(--w) - 1.05em"),
              y: underPicture(FOOT.pad + FOOT.name / 2),
              at: T.menu - 0.8,
              leg: 0.8,
              press: true,
              over: "hand",
            },
            {
              x: inFirst(`${MENU.x} + 7.5em`),
              y: underPicture(MENU.y + 0.35 + MENU.row * 2.55),
              at: T.pick - 0.6,
              press: true,
              over: "hand",
              then: "arrow",
            },
            {
              x: inFirst(CROSS),
              y: 1.65 + BAR.y + BAR.h / 2,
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

/** A card in its place on the grid; each step is when it leaves one place for
 *  another. */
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
    <div
      className="absolute w-(--w)"
      style={{ left: `calc(${across(i)})`, top: `calc(${down(i)})` }}
    >
      <Moves
        steps={steps.map(([at, from, to]) => ({ at, length: SLIDE, from: between(from, to) }))}
      >
        {children}
      </Moves>
    </div>
  );
}

/** Documents' tabs, then its search, Generate Resume and the layout. */
function Header() {
  return (
    <div className="absolute inset-x-[1em] top-0">
      <div
        className="border-border-subtle flex items-end gap-[1.6em] border-b"
        style={{ height: `${TABS}em` }}
      >
        {["Resumes", "Cover Letters"].map((tab, i) => (
          <span
            key={tab}
            className={cn(
              "relative flex h-[2.1em] items-center whitespace-nowrap",
              i ? "text-ink-meta" : "text-brand",
            )}
          >
            <span className={cn("text-[0.8em]", i ? "font-medium" : "font-semibold")}>{tab}</span>
            {!i && (
              <span className="bg-brand absolute inset-x-0 -bottom-px h-[0.17em] rounded-full" />
            )}
          </span>
        ))}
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
        <span className="bg-ink/5 grid h-full grid-cols-2 rounded-full p-[0.2em]">
          {[ListBulletsIcon, SquaresFourIcon].map((Icon, i) => (
            <span
              key={i}
              className={cn(
                "grid w-[1.8em] place-items-center rounded-full",
                i && "bg-white shadow-[0_0.06em_0.25em_rgb(18_26_40/0.18)]",
              )}
            >
              <Icon className={cn("size-[0.95em]", !i && "text-ink-meta")} />
            </span>
          ))}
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

function Card({ resume, primary }: { resume: Resume; primary?: boolean }) {
  const { name, kind, date, job, page } = resume;
  const Glyph = GLYPH[kind];
  return (
    <div className="border-border-surface relative overflow-hidden rounded-[0.8em] border bg-white">
      <div
        className="border-border-subtle relative overflow-hidden border-b"
        style={{ height: "calc(var(--w) * 0.75)" }}
      >
        <div style={{ fontSize: "calc(var(--w) / 13)" }}>
          <Page sections={page} low={primary} />
        </div>
        {primary && (
          <span className="bg-brand-tint text-brand absolute top-[0.5em] right-[0.5em] flex items-center gap-[0.25em] rounded-full px-[0.55em] py-[0.18em] shadow-sm">
            <StarIcon weight="fill" className="size-[0.7em]" />
            <span className="text-[0.62em] leading-[1.4] font-medium">Primary</span>
          </span>
        )}
      </div>
      <div style={{ padding: `${FOOT.pad}em` }}>
        <p className="flex items-center" style={{ height: `${FOOT.name}em` }}>
          <span className="min-w-0 flex-1 truncate text-[0.74em] leading-[1.4] font-semibold">
            {name}
          </span>
          <EllipsisIcon className="-mr-[0.3em] size-[1.15em] shrink-0 rotate-90" />
        </p>
        <div style={{ height: `${FOOT.job}em`, marginTop: `${FOOT.gap}em` }}>
          {job &&
            (resume === MADE ? (
              <Act at={LANDED - 0.1} length={0.15}>
                <JobLabel job={job} />
              </Act>
            ) : (
              <JobLabel job={job} />
            ))}
        </div>
        <p
          className="text-ink-meta flex h-[1.1em] items-center"
          style={{ marginTop: `${FOOT.gap}em` }}
        >
          <Glyph className="size-[0.85em] shrink-0" />
          <span className="text-ink-muted ml-[0.35em] text-[0.64em]">{kind}</span>
          <span className="ml-auto text-[0.64em] whitespace-nowrap">{date}</span>
        </p>
      </div>
    </div>
  );
}

/** The job a resume was made for: the company's logo, then the role over the
 *  company. */
function JobLabel({ job, whole }: { job: Job; whole?: boolean }) {
  return (
    <span className="flex h-[2.1em] items-center gap-[0.5em]">
      <FaviconLogo eager domain={job.domain} className="size-[1.9em] rounded-[0.4em]" />
      <span className={cn("grid", whole ? "whitespace-nowrap" : "min-w-0")}>
        <span className={cn("text-[0.66em] leading-[1.45] font-medium", !whole && "truncate")}>
          {job.title}
        </span>
        <span className={cn("text-ink-meta text-[0.64em] leading-[1.45]", !whole && "truncate")}>
          {job.company}
        </span>
      </span>
    </span>
  );
}

/** The new resume's job, held up large enough to read, then set down on its
 *  card, where the card's own takes over. */
function Landing() {
  return (
    <div
      className="absolute"
      style={{
        left: `calc(${across(1)} + ${FOOT.pad}em)`,
        top: `calc(${down(1)} + var(--w) * 0.75 + ${FOOT.pad + FOOT.name + FOOT.gap}em)`,
      }}
    >
      <Act leave at={LANDED - 0.1} length={0.15}>
        <Act at={T.label} length={0.35} from="translateY(-1.5em)">
          <Act
            shown
            at={T.drop}
            length={LANDED - T.drop}
            from="translate(var(--lift), -5.6em) scale(1.5)"
            className="relative origin-top-left"
          >
            <span className="absolute -inset-x-[0.7em] -inset-y-[0.5em] rounded-[0.7em] bg-white shadow-[var(--pipe-lift)]" />
            <span className="relative block">
              <JobLabel whole job={stripe} />
            </span>
          </Act>
        </Act>
      </Act>
    </div>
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
    <div
      className="absolute w-[8.6em]"
      style={{ left: MENU.x, top: `calc(var(--w) * 0.75 + ${MENU.y}em)` }}
    >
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

/** The file: the whole resume, out of its card into the room the search left.
 *  It goes down out of the window as the search is cleared. */
function Download() {
  const gone = T.clear - 0.55;
  return (
    <div className="absolute top-[6em] left-(--file-x) w-(--file)">
      <Act leave at={gone} length={0.35}>
        <Act shown at={gone} length={0.35} from="translateY(-6em)">
          <Act
            at={T.file}
            length={0.7}
            from="translateX(calc(0em - var(--file-x))) scale(0.7)"
            className="border-border-surface origin-top-left overflow-hidden rounded-[0.8em] border bg-white shadow-[var(--pipe-lift)]"
          >
            <div className="relative" style={{ fontSize: "calc(var(--file) / 13)" }}>
              <div className="relative overflow-hidden" style={{ height: `${(13 * 11) / 8.5}em` }}>
                <Page sections={MADE.page} />
              </div>
            </div>
            <div className="border-border-subtle flex h-[2.4em] items-center gap-[0.45em] border-t px-[0.8em]">
              <PdfIcon className="size-[1.2em] shrink-0" />
              <span className="min-w-0 flex-1 truncate text-[0.7em] font-medium">
                {MADE.name}.pdf
              </span>
              <Act at={T.file + 0.75} length={0.25} from="scale(0.4)">
                <CheckCircleIcon weight="fill" className="text-positive size-[1.1em]" />
              </Act>
            </div>
          </Act>
        </Act>
      </Act>
    </div>
  );
}

/** A resume from its top, on a page 13em wide: larger rows than the editor's
 *  page, since a card shows it small. `low` starts it lower, so the badge on
 *  the page's corner is not over the name. */
function Page({ sections, low }: { sections: Section[]; low?: boolean }) {
  return (
    <Sheet
      className={cn("inset-0 h-full px-[1em] shadow-none!", low ? "pt-[2.5em]" : "pt-[0.9em]")}
    >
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
