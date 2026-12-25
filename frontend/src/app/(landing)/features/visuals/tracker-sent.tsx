import { XIcon } from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { candidate } from "../../feature-data";
import { Line, LineBullet, LineName, LineRow, PageSection, Sheet } from "./resume-page";
import { Act, During, Pointer, Scene } from "./scene";
import {
  ApplicationPage,
  Dates,
  HIGH,
  JOB_PAGE,
  JobHeader,
  PageTabs,
  RESUME,
  Sent,
  SENT_HIGH,
  SENT_MARK,
  SENT_ROW,
  Status,
  TO_STATUS,
} from "./tracker-page";
import {
  type Application,
  APPLICATIONS,
  ApplicationRow,
  Band,
  Browser,
  FilterRow,
  fromLeft,
  GLASS,
  H,
  Headings,
  PAGE_Y,
  RULE,
  Table,
  TabName,
  WorkItMark,
} from "./tracker-parts";

/** The story's seconds. */
const T = { open: 1.5, scroll: 2.7, view: 5.3 };

const { stripe, spotify, lyft, databricks, roblox } = APPLICATIONS;
/** The list once the interview is on it (tracker-interview.tsx). */
const GROUPS: { stage: Application["stage"]; apps: Application[] }[] = [
  { stage: "applied", apps: [{ ...lyft, stage: "applied", date: "Oct 8" }, databricks] },
  { stage: "interviewing", apps: [{ ...stripe, stage: "interviewing" }, spotify] },
  { stage: "rejected", apps: [roblox] },
];
/** The middle of Stripe's row, on the page. */
const STRIPE_Y = H.filters + H.heads + 2 * H.band + 2.5 * H.row;

/** The application's page is as tall as its parts and a foot, and the student
 *  scrolls to its end, so What You Sent is on screen at every size. */
const FOOT = 1.3;
const PAGE =
  TO_STATUS + HIGH.status + HIGH.over + HIGH.head + HIGH.under + HIGH.event + SENT_HIGH + FOOT;
/** The resume's row, up from the window's foot. */
const ROW_UP = FOOT + SENT_ROW;

/** View Resume's dialog round its page: its edge, its title, the grey it
 *  shows the page on, and that grey's margin. */
const VIEW = { pad: 0.75, title: 1.5, gap: 0.45, side: 2.05, margin: 0.45 };
const PAGE_TOP = VIEW.pad + VIEW.title + VIEW.gap + VIEW.margin;
const AROUND = PAGE_TOP + VIEW.margin + VIEW.pad;

/**
 * "See exactly what you sent": from the list, the student opens the
 * application they have an interview for, scrolls past where it stands to
 * What You Sent, and opens the resume. The page rises out of its own row and
 * grows until it is the whole of it, a letter page to read before the
 * interview. It rests there, open.
 *
 * **The page is the ending**, so the window it opens in is drawn round it:
 * the app's is as wide as the screen (92% of it), and in this wide a box that
 * was two empty bands beside a resume. In a narrow box it is nearly the app's.
 */
export function SentResumeVisual() {
  return (
    <Scene>
      <div className="tracker tracker-app tracker-sent absolute inset-0">
        <Browser tabs={<Tab />}>
          <ApplicationPage
            at={T.scroll}
            length={1.6}
            up={`calc(${HIGH.bar + PAGE}em - var(--view))`}
          >
            <JobHeader />
            <PageTabs />
            <Status />
            <Dates />
            <Sent over={{ from: T.view - 0.3, to: T.view + 0.3 }} />
          </ApplicationPage>
          <Act leave at={T.open + 0.1} length={0.2} className="absolute inset-0 bg-white">
            <List />
          </Act>
          <Act at={T.view + 0.1} length={0.3} className="bg-ink/32 absolute inset-0" />
          <ViewResume />
        </Browser>
        <Act leave at={T.view + 0.25} length={0.2}>
          <Pointer
            stops={[
              { x: 18, y: 26, at: 0 },
              {
                x: fromLeft(GLASS + 12.9),
                y: `calc(${PAGE_Y}em + var(--zoom) * ${STRIPE_Y + 0.4}em)`,
                at: T.open - 0.75,
                leg: 0.65,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                x: fromLeft(GLASS + 11),
                y: `calc(100cqh - var(--zoom) * ${ROW_UP - 0.4}em)`,
                at: T.view - 0.75,
                leg: 0.65,
                press: true,
                over: "hand",
              },
            ]}
          />
        </Act>
      </div>
    </Scene>
  );
}

/** WorkIt's tab, which takes each page's name. */
const Tab = () => (
  <div className="relative w-[15.8em] rounded-t-[0.6em] bg-white">
    <Act leave at={T.open + 0.1} length={0} className="absolute inset-0">
      <TabName icon={<WorkItMark />}>Application Tracker</TabName>
    </Act>
    <Act at={T.open + 0.1} length={0}>
      <TabName icon={<WorkItMark />}>{JOB_PAGE}</TabName>
    </Act>
  </div>
);

/** The Tracker, by status, with the pointer on Stripe's row. */
const List = () => (
  <div className="tracker-page absolute inset-0">
    <FilterRow />
    <Table>
      <Headings />
      {GROUPS.map(({ stage, apps }) => (
        <div key={stage}>
          <Band stage={stage} count={apps.length} />
          {apps.map((app) => (
            <div key={app.company} className="relative">
              {app.company === stripe.company && (
                <During from={T.open - 0.25} to={T.open + 0.3} className="absolute inset-0">
                  <div className="bg-hover h-full" />
                </During>
              )}
              <ApplicationRow app={app} className={`relative ${RULE}`} />
            </div>
          ))}
        </div>
      ))}
    </Table>
  </div>
);

/** The app's View Resume, and the page on its way there from the row's mark. */
function ViewResume() {
  return (
    <div
      className="absolute inset-x-0 top-0 grid place-items-center"
      style={{ height: "var(--view)" }}
    >
      <div
        className="relative"
        style={{
          width: `calc(var(--page) + ${2 * (VIEW.side + VIEW.pad)}em)`,
          height: `calc(var(--page) * 11 / 8.5 + ${AROUND}em)`,
        }}
      >
        <Act
          at={T.view + 0.15}
          length={0.35}
          from="translateY(0.8em)"
          className="absolute inset-0 flex flex-col rounded-[1em] bg-white shadow-[var(--pipe-lift)]"
          style={{ padding: `${VIEW.pad}em`, gap: `${VIEW.gap}em` }}
        >
          <div
            className="flex items-center justify-between pl-[0.2em]"
            style={{ height: `${VIEW.title}em` }}
          >
            <span className="text-[0.7em] font-semibold whitespace-nowrap">{RESUME}</span>
            <XIcon className="text-ink-meta size-[0.9em] shrink-0" />
          </div>
          <div className="bg-well border-border-subtle flex-1 rounded-[0.6em] border" />
        </Act>
        <Act
          at={T.view + 0.15}
          length={0.95}
          from={`translate(calc(${GLASS}em + var(--zoom) * ${SENT_MARK}em - var(--half)), calc(var(--view) / 2 - var(--zoom) * ${ROW_UP}em - ${PAGE_TOP - AROUND / 2}em)) scale(0.06)`}
          className="absolute"
          style={{ top: `${PAGE_TOP}em`, left: `${VIEW.side + VIEW.pad}em`, width: "var(--page)" }}
        >
          <div className="tool-page">
            <Sheet className="inset-0 rounded-[0.15em]">
              <div className="absolute inset-x-[1.5em] top-[1.25em]">
                <Resume />
              </div>
            </Sheet>
          </div>
        </Act>
      </div>
    </div>
  );
}

/** The resume's rows, which come to the page's foot and no further: 20.5em
 *  between its margins. */
const ROW = { name: 2.6, head: 1.35, title: 0.7, bullet: 0.64, space: 0.28 };

const Heading = ({ children }: { children: ReactNode }) => (
  <div style={{ height: `${ROW.head}em` }}>
    <PageSection>{children}</PageSection>
  </div>
);
/** An entry: its title and dates, where it was, and its bullets. */
const Entry = ({
  title,
  dates,
  place,
  bullets = [],
}: {
  title: number;
  dates: number;
  place?: number;
  bullets?: number[];
}) => (
  <div style={{ marginBottom: `${ROW.space}em` }}>
    <LineRow left={title} right={dates} strong h={ROW.title} />
    {place && <LineRow left={place} right={2} h={ROW.title} />}
    {bullets.map((w) => (
      <LineBullet key={w} w={w} h={ROW.bullet} />
    ))}
  </div>
);
/** Each line of skills: its label, and the skills. */
const SKILLS = [
  [1.7, 9.8],
  [2.2, 8.4],
  [1.9, 6.6],
];

/** The resume tailored to Stripe, its sections in the order Tailor's picture
 *  has them (resume-tailor.tsx), printed: a sent resume marks no keyword. */
const Resume = () => (
  <>
    <LineName name={candidate.name} h={ROW.name} />
    <Heading>Projects</Heading>
    <Entry title={4.6} dates={2.6} bullets={[12.6, 11.4, 8.2]} />
    <Entry title={5.4} dates={2.4} bullets={[12.9, 9.6]} />
    <Heading>Technical Skills</Heading>
    <div style={{ marginBottom: `${ROW.space}em` }}>
      {SKILLS.map(([label, skills]) => (
        <div
          key={label}
          className="flex items-center gap-[0.35em]"
          style={{ height: `${ROW.title}em` }}
        >
          <Line w={label} strong />
          <Line w={skills} />
        </div>
      ))}
    </div>
    <Heading>Experience</Heading>
    <Entry title={5.6} dates={2.6} place={4.4} bullets={[12.8, 12.2, 7.8]} />
    <Heading>Education</Heading>
    <Entry title={6.4} dates={2.2} place={7.4} />
  </>
);
