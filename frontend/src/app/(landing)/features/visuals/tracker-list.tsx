import { CheckIcon } from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import type { StageKey } from "@/app/(seeker)/stage-colors";
import { SortIcon } from "@/components/icons";
import { cn } from "@/lib/cn";

import { Act, Change, During, Moves, Pointer, Scene } from "./scene";
import {
  AppTab,
  type Application,
  APPLICATIONS,
  Band,
  Browser,
  CELL,
  COLUMNS,
  DateText,
  EDGE,
  FilterRow,
  GLASS,
  H,
  Heading,
  JobCell,
  MatchPill,
  PAGE_Y,
  RULE,
  StagePill,
  Table,
} from "./tracker-parts";

/** The story's seconds. */
const T = {
  sort: 1.5,
  menu: 4.1,
  group: 5.6,
  shut: 7.6,
  lift: 8.9,
  over: 9.75,
  drop: 10.9,
};
/** How long the rows take to their new places, and the dragged heading to each
 *  of its two: over Date Applied, then over Status. In one go it was there
 *  before the eye was. */
const MOVE = 0.75;
const DRAG = 0.75;

const { stripe, databricks, duolingo, spotify, roblox, lyft } = APPLICATIONS;

/** A few weeks on from the first picture's list, latest application first: the
 *  best matches are not at the top, so sorting them shows. A saved job has no
 *  date and comes last, as in the app. */
const BY_DATE: Application[] = [
  { ...lyft, stage: "applied", date: "Oct 8" },
  { ...roblox, date: "Oct 5" },
  stripe,
  { ...databricks, stage: "interviewing" },
  { ...duolingo, stage: "interviewing" },
  { ...spotify, stage: "rejected" },
  {
    title: "Product Manager Intern",
    company: "Plaid",
    domain: "plaid.com",
    score: 83,
    stage: "saved",
  },
];
const BY_MATCH = [...BY_DATE].sort((a, b) => b.score - a.score);
/** The groups Status makes, in the app's order, each best match first. */
const GROUPS = (["saved", "applied", "interviewing", "rejected"] satisfies StageKey[]).map(
  (stage) => ({ stage, apps: BY_MATCH.filter((app) => app.stage === stage) }),
);
/** How far down the list a group starts, and a row in it. */
const bandY = (group: number) =>
  GROUPS.slice(0, group).reduce((y, { apps }) => y + H.band + apps.length * H.row, 0);
const rowY = (app: Application) => {
  const group = GROUPS.findIndex(({ apps }) => apps.includes(app));
  return bandY(group) + H.band + GROUPS[group].apps.indexOf(app) * H.row;
};

/** How far each column came when Match was dropped in front of Status. */
const FROM = {
  match: "translateX(calc(var(--status) + var(--date)))",
  rest: "translateX(calc(var(--match) * -1))",
};
/** A cell that slides with its column as the heading is dropped. */
const Slid = ({
  from,
  className,
  children,
}: {
  from: string;
  className?: string;
  children: ReactNode;
}) => (
  <Act shown at={T.drop} length={0.5} from={from} className={className}>
    {children}
  </Act>
);

/**
 * "Sort it, group it, make it yours": one list, changed three times by the
 * student, each by the control the app has for it. A click on the Match
 * heading brings the best matches to the top; Status under Group By, in Table
 * Settings, moves the rows under Saved, Applied and Interviewing; the Match
 * heading dragged along its row, a violet bar showing where it lands, takes
 * its column next to Job.
 *
 * **The rows are the picture**: each is one piece that goes from place to
 * place, never one that fades out here and in there, so the reader can follow
 * Stripe from third to first to the head of Applied. The menu is the app's
 * own, long enough to run off the window, and its Shown Columns are the
 * body's "Choose your columns".
 */
export function ListVisual() {
  return (
    <Scene>
      <div className="tracker tracker-list absolute inset-0">
        <Browser tabs={<AppTab>Application Tracker</AppTab>}>
          <div className="tracker-page absolute inset-0">
            <FilterRow
              sort={
                <Change
                  at={T.sort}
                  before={<span>Date Applied</span>}
                  after={<span className="bg-white">Best Match</span>}
                />
              }
            />
            <Table>
              <SortHeadings />
              <div className="relative">
                {GROUPS.map(({ stage, apps }, i) => (
                  <Act
                    key={stage}
                    at={T.group + 0.15}
                    length={0.4}
                    className="absolute inset-x-0"
                    style={{ top: `${bandY(i)}em` }}
                  >
                    <Band stage={stage} count={apps.length} />
                  </Act>
                ))}
                {/* The best match last, so it passes over the others. */}
                {[...BY_MATCH].reverse().map((app) => (
                  <Row key={app.company} app={app} />
                ))}
              </div>
            </Table>
            <Act leave at={T.shut} length={0.15} className="absolute inset-0 z-2">
              <Act at={T.menu} length={0.2} from="translateY(-0.4em)" className="absolute inset-0">
                <SettingsMenu />
              </Act>
            </Act>
          </div>
        </Browser>
        <Act leave at={T.drop + 0.8} length={0.2}>
          <Pointer
            stops={[
              { x: 15, y: 19, at: 0 },
              {
                ...HEADING,
                at: T.sort - 0.75,
                leg: 0.65,
                press: true,
                over: "hand",
                then: "arrow",
              },
              { ...SETTINGS, at: T.menu - 0.75, leg: 0.65, press: true, over: "hand" },
              { ...STATUS, at: T.group - 0.75, leg: 0.65, press: true, over: "hand" },
              { ...SETTINGS, at: T.shut - 0.75, leg: 0.65, press: true, over: "hand" },
              { ...GRIP, at: T.lift - 0.75, leg: 0.55, over: "grab" },
              { ...HALFWAY, at: T.lift, leg: DRAG, drag: true, over: "grabbing" },
              { ...LANDING, at: T.over, leg: DRAG, drag: true, over: "grabbing" },
            ]}
          />
        </Act>
      </div>
    </Scene>
  );
}

/** The menu's place, its width and its rows' heights, in the page's em. */
const MENU = { top: H.filters - 0.4, wide: 11.6, pad: 0.35, title: 1.9, label: 1.4, row: 1.75 };

/** Places for the pointer, in from the page's right edge and down it. */
const place = (right: string, down: number) => ({
  x: `calc(15em + var(--half) - ${GLASS}em - var(--zoom) * (${EDGE}em + ${right}))`,
  y: `calc(${PAGE_Y}em + var(--zoom) * ${down}em)`,
});
/** On a heading, under its name, which the hand would hide. */
const HEADS_Y = H.filters + H.heads * 0.95;
const HEADING = place("var(--match) * 0.4", HEADS_Y);
const GRIP = place("var(--match) * 0.2", HEADS_Y);
const HALFWAY = place("var(--match) * 0.2 + var(--hop)", HEADS_Y);
const LANDING = place("var(--match) * 0.2 + var(--status) + var(--date)", HEADS_Y);
const SETTINGS = place("0.9em", H.filters / 2 + 0.1);
const STATUS = place(
  `${MENU.wide - 4}em`,
  MENU.top + MENU.pad + MENU.title + MENU.label + MENU.row * 0.55,
);

/** An application, from its place by date to its place by match to its place
 *  in its group. */
function Row({ app }: { app: Application }) {
  const byDate = BY_DATE.indexOf(app) * H.row;
  const byMatch = BY_MATCH.indexOf(app) * H.row;
  const grouped = rowY(app);
  return (
    <div className="absolute inset-x-0" style={{ top: `${grouped}em` }}>
      <Moves
        steps={[
          { at: T.sort + 0.1, length: MOVE, from: `translateY(${byDate - byMatch}em)` },
          { at: T.group + 0.1, length: MOVE, from: `translateY(${byMatch - grouped}em)` },
        ]}
      >
        <div className={cn(COLUMNS, RULE, "bg-white")} style={{ height: `${H.row}em` }}>
          <JobCell app={app} />
          <Slid from={FROM.match} className={cn(CELL.match, "relative z-1")}>
            <MatchPill score={app.score} />
          </Slid>
          <Slid from={FROM.rest}>
            <StagePill stage={app.stage} />
          </Slid>
          <Slid from={FROM.rest} className={CELL.date}>
            <DateText date={app.date} />
          </Slid>
        </div>
      </Moves>
    </div>
  );
}

/** The glyph after a heading: grey, or the brand's while the list is sorted by
 *  its column, as in the app. */
const Unsorted = () => <SortIcon className="size-[0.72em]" />;
const Sorted = () => <SortIcon direction="desc" className="text-brand size-[0.72em]" />;
/** The glyph as the sort moves from one column to another. */
const Resorted = ({ before, after }: { before: ReactNode; after: ReactNode }) => (
  <span className="grid *:[grid-area:1/1]">
    <Act leave at={T.sort} length={0}>
      {before}
    </Act>
    <Act at={T.sort} length={0}>
      {after}
    </Act>
  </span>
);

/** The headings: each sorts by its column, and all but Job drag. */
function SortHeadings() {
  const bar = "bg-brand absolute inset-y-[0.2em] w-[0.16em] -translate-x-1/2 rounded-full";
  return (
    <div
      className={cn(COLUMNS, "border-border-subtle relative z-1 border-b")}
      style={{ height: `${H.heads}em` }}
    >
      <div className="pl-[0.9em]">
        <Heading after={<Unsorted />}>Job</Heading>
      </div>
      <Slid from={FROM.match} className="relative grid h-full place-items-center">
        {/* Under the pointer, and faint while its copy is dragged. */}
        <During from={T.sort - 0.3} to={T.sort + 1.6} className="absolute inset-0">
          <div className="bg-hover h-full" />
        </During>
        <During from={T.lift - 0.3} to={T.lift} className="absolute inset-0">
          <div className="bg-hover h-full" />
        </During>
        <div className="relative">
          <Heading after={<Resorted before={<Unsorted />} after={<Sorted />} />}>Match</Heading>
        </div>
        <During from={T.lift} to={T.drop} className="absolute inset-0">
          <div className="h-full bg-white/50" />
        </During>
      </Slid>
      <Slid from={FROM.rest} className="pl-[0.45em]">
        <Heading after={<Unsorted />}>Status</Heading>
      </Slid>
      <Slid from={FROM.rest} className={CELL.date}>
        <Heading after={<Resorted before={<Sorted />} after={<Unsorted />} />}>
          Date Applied
        </Heading>
      </Slid>
      {/* Where it would land: before Date Applied, then before Status. */}
      <During from={T.lift + 0.15} to={T.over + 0.1} className="absolute inset-0">
        <span
          className={cn(bar, "tool-wide")}
          style={{ right: "calc(var(--match) + var(--date))" }}
        />
      </During>
      <During from={T.over + 0.1} to={T.drop} className="absolute inset-0">
        <span
          className={bar}
          style={{ right: "calc(var(--match) + var(--date) + var(--status))" }}
        />
      </During>
      <Act
        leave
        at={T.drop}
        length={0.15}
        className="absolute inset-y-0"
        style={{ right: "calc(var(--status) + var(--date))", width: "var(--match)" }}
      >
        <Act at={T.lift} length={0.1}>
          <Moves
            steps={[
              { at: T.lift, length: DRAG, from: "translateX(var(--hop))" },
              {
                at: T.over,
                length: DRAG,
                from: "translateX(calc(var(--status) + var(--date) - var(--hop)))",
              },
            ]}
          >
            <div
              className="ring-border-subtle shadow-lift grid place-items-center rounded-[0.4em] bg-white ring-1"
              style={{ height: `${H.heads}em` }}
            >
              <Heading>Match</Heading>
            </div>
          </Moves>
        </Act>
      </Act>
    </div>
  );
}

/** Table Settings, open under its button: Group By, whose tick goes from None
 *  to Status, and the columns to show. */
function SettingsMenu() {
  const row = "relative flex items-center justify-between rounded-[0.4em] px-[0.5em]";
  const label = (text: string) => (
    <p className="flex items-center px-[0.5em]" style={{ height: `${MENU.label}em` }}>
      <span className="text-ink-meta text-[0.62em] font-medium">{text}</span>
    </p>
  );
  const tick = <CheckIcon className="size-[0.85em]" />;
  return (
    <div
      className="ring-ink/10 absolute rounded-[0.6em] bg-white shadow-[0_0.9em_2.2em_-0.6em_rgb(15_23_42/0.35)] ring-1"
      style={{
        top: `${MENU.top}em`,
        right: `${EDGE}em`,
        width: `${MENU.wide}em`,
        padding: `${MENU.pad}em`,
      }}
    >
      <p className="flex items-center px-[0.5em]" style={{ height: `${MENU.title}em` }}>
        <span className="text-[0.76em] font-semibold">Table Settings</span>
      </p>
      {label("Group By")}
      {["Status", "Job Type", "Workplace", "None"].map((name) => (
        <div key={name} className={row} style={{ height: `${MENU.row}em` }}>
          {name === "Status" && (
            <Act at={T.group - 0.3} length={0.15} className="absolute inset-0">
              <div className="bg-well h-full rounded-[0.4em]" />
            </Act>
          )}
          <span className="relative text-[0.74em]">{name}</span>
          {name === "Status" && (
            <Act at={T.group} length={0.15} className="relative">
              {tick}
            </Act>
          )}
          {name === "None" && (
            <Act leave at={T.group} length={0.15}>
              {tick}
            </Act>
          )}
        </div>
      ))}
      <div className="bg-border-subtle -mx-[0.35em] my-[0.3em] h-px" />
      {label("Shown Columns")}
      {SHOWN.map((name) => (
        <div key={name} className={row} style={{ height: `${MENU.row}em` }}>
          <span className={cn("text-[0.74em] font-medium", name === "Job" && "opacity-50")}>
            {name}
          </span>
          <span
            className={cn(
              "bg-primary grid size-[1em] place-items-center rounded-[0.25em] text-white",
              name === "Job" && "opacity-50",
            )}
          >
            <CheckIcon className="size-[0.8em]" />
          </span>
        </div>
      ))}
    </div>
  );
}

/** The app's columns, all shown until the student hides one. Job always is. */
const SHOWN = [
  "Job",
  "Status",
  "Date Applied",
  "Match",
  "Job Type",
  "Location",
  "Workplace",
  "Salary",
  "Resume",
];
