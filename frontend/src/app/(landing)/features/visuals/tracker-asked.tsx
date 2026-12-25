import { CheckIcon } from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { PdfIcon, TailorIcon, UploadIcon } from "@/components/icons";
import { cn } from "@/lib/cn";

import { FaviconLogo } from "../../favicon-logo";
import { candidate, followedJob } from "../../feature-data";
import { Act, Change, During, LIFTED, Moves, Pointer, Scene } from "./scene";
import { JOBS_POINTS, JobsPage } from "./tracker-jobs";
import {
  APPLICATIONS,
  ApplicationRow,
  Band,
  Browser,
  EDGE,
  FilterRow,
  fromLeft,
  GLASS,
  H,
  Headings,
  PAGE_Y,
  RULE,
  TAB,
  Table,
  TabName,
  WorkItMark,
} from "./tracker-parts";

/** When each thing happens, in seconds, one at a time: the job is saved on the
 *  Jobs page, lands on the Tracker, is applied to in a tab of its own, and is
 *  marked. The list shows for a moment before the dialog opens over it and
 *  again once it has closed, so it is seen to be one page all along. */
const T = {
  save: 1.1,
  saved: 1.5,
  view: 3,
  land: 3.45,
  open: 5.4,
  site: 5.55,
  submit: 7,
  back: 8.2,
  ask: 8.85,
  yes: 10.9,
  close: 11.4,
  mark: 12,
  move: 12.35,
};

/** The company's form and the dialog are laid out on fixed heights, so the
 *  pointer finds their buttons. In em on the page under the tabs. */
const FORM = { wide: 23.6, button: 20.7 };
const ASKED = { top: 2.8, wide: 23, high: 19.3 };

const RESUME = `${candidate.name} ${followedJob.company} ${followedJob.title} Resume`;

/**
 * One job, from saved to applied, with nothing typed (2026-12-24). The student
 * saves it on the Jobs page (tracker-jobs.tsx) and it lands on the Tracker
 * under Saved; they open it, submit on the company's own site and go back to
 * WorkIt's tab. "Did You Apply?" opens over the list, on the resume tailored
 * to the job; they click Yes, I Applied, the dialog closes on the same list,
 * and the job's row turns to Applied and moves down to its group. It began at
 * the company's site until the user asked for the save and the landing: the
 * list fills itself in twice, and the picture showed it once. A row comes and
 * goes whole, in one move: filled a cell at a time, it was a show of loading
 * for something the app does at once (the user).
 *
 * **One page from the dialog's opening to the end** (the user: the dialog
 * "doesn't look like it opened over the screen that will appear right after"):
 * it stood over the Jobs page and closed on the Tracker, a cut nobody could
 * follow. **One page of the app is left out**, the saved job's own page in the
 * Tracker: there the toast's View and a click on the row open it, its Apply
 * Now opens the company's site, and the dialog opens over it, not over the
 * list. The messy spreadsheet this replaces is in the problems
 * section (problem-scenes.tsx), so it is not drawn again.
 */
export function AskedVisual() {
  return (
    <Scene>
      <div className="tracker absolute inset-0">
        <Browser tabs={<Tabs />} opens={T.site}>
          <Tracker />
          <Act leave at={T.close} length={0.25} className="absolute inset-0">
            <Act at={T.ask} length={0.25} className="bg-ink/32 absolute inset-0" />
            <Act at={T.ask} length={0.3} from="translateY(0.8em)" className="absolute inset-0">
              <Asked />
            </Act>
          </Act>
          <Act leave at={T.back + 0.05} length={0.15} className="absolute inset-0">
            <Act at={T.site} length={0.15} className="absolute inset-0">
              <CompanySite />
            </Act>
          </Act>
          <Act leave at={T.view + 0.1} length={0.2} className="absolute inset-0">
            <JobsPage save={T.save} saved={T.saved} />
          </Act>
        </Browser>
        <MovedRow />
        <Act leave at={T.yes + 0.45} length={0.2}>
          <Pointer
            stops={[
              { x: 17, y: 17, at: 0 },
              {
                ...JOBS_POINTS.save,
                at: T.save - 0.7,
                leg: 0.6,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                ...JOBS_POINTS.view,
                at: T.view - 0.7,
                leg: 0.6,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                x: fromLeft(GLASS + 9),
                y: `calc(${PAGE_Y}em + var(--zoom) * ${H.filters + H.heads + H.band + H.row * 0.6}em)`,
                at: T.open - 0.75,
                leg: 0.65,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                x: `calc(15em - ${FORM.wide / 2 - 8.4}em)`,
                y: PAGE_Y + FORM.button + 1.7,
                at: T.submit - 0.65,
                leg: 0.55,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                x: fromLeft(TAB.x + TAB.wide * 0.55),
                y: PAGE_Y - 0.9,
                at: T.back - 0.6,
                leg: 0.6,
                press: true,
              },
              {
                x: `calc(15em + ${ASKED.wide / 2 - 4.2}em)`,
                y: PAGE_Y + ASKED.top + ASKED.high - 2.2,
                at: T.yes - 0.6,
                leg: 0.6,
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

/** WorkIt's tab, which takes each page's name, and the company's, which opens
 *  beside it. The white one slides to the tab in front. */
function Tabs() {
  const width = { width: `${TAB.wide}em` };
  return (
    <div className="relative flex">
      <Moves
        className="absolute inset-y-0 left-0"
        steps={[
          { at: T.site, length: 0.2, from: `translateX(-${TAB.wide}em)` },
          { at: T.back, length: 0.25, from: `translateX(${TAB.wide}em)` },
        ]}
      >
        <div className="h-[2em] rounded-t-[0.6em] bg-white" style={width} />
      </Moves>
      <div className="relative" style={width}>
        <Act leave at={T.view + 0.1} length={0} className="absolute inset-0">
          <TabName icon={<WorkItMark />}>Jobs</TabName>
        </Act>
        <Act at={T.view + 0.1} length={0}>
          <TabName icon={<WorkItMark />}>Application Tracker</TabName>
        </Act>
      </div>
      <Act at={T.site} length={0.2} className="relative" style={width}>
        <TabName
          icon={
            <FaviconLogo
              domain={followedJob.domain}
              className="size-[1.4em] bg-transparent shadow-none"
            />
          }
        >
          {`${followedJob.company} Careers`}
        </TabName>
      </Act>
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-[0.7em] leading-[1.6] font-medium">{label}</p>
      <div className="flex h-[2.2em] items-center gap-[0.4em] rounded-[0.4em] bg-white px-[0.7em] ring-1 ring-slate-900/20 ring-inset">
        {children}
      </div>
    </div>
  );
}

/** The company's own site: the student's form, sent. */
function CompanySite() {
  const value = (text: string) => <span className="text-[0.74em] whitespace-nowrap">{text}</span>;
  return (
    <div className="absolute inset-0 bg-white">
      <div className="flex h-[2.9em] items-center gap-[0.55em] border-b border-slate-900/10 px-[1.1em]">
        <FaviconLogo domain={followedJob.domain} className="size-[1.6em] rounded-[0.4em]" />
        <span className="text-[0.95em] font-semibold">{followedJob.company}</span>
        <span className="text-ink-meta text-[0.76em]">Careers</span>
      </div>
      <div
        className="absolute top-[4.4em] left-1/2 -translate-x-1/2"
        style={{ width: `${FORM.wide}em` }}
      >
        <p className="text-[1.25em] leading-[1.3] font-semibold">{followedJob.title}</p>
        <p className="text-ink-meta text-[0.76em]">Your application</p>
        <div className="mt-[1em] grid grid-cols-2 gap-x-[1em] gap-y-[0.8em]">
          <Field label="First name">{value("Alex")}</Field>
          <Field label="Last name">{value("Morgan")}</Field>
          <div className="col-span-2">
            <Field label="Resume">
              <PdfIcon className="size-[1.2em] shrink-0" />
              {value(`${RESUME}.pdf`)}
            </Field>
          </div>
          <div className="col-span-2">
            <Field label={`Why do you want to work at ${followedJob.company}?`}>
              {value("I want to build the tools businesses run their money on.")}
            </Field>
          </div>
        </div>
      </div>
      <div
        className="absolute left-1/2 -translate-x-1/2"
        style={{ top: `${FORM.button}em`, width: `${FORM.wide}em` }}
      >
        <Act leave at={T.submit + 0.1} length={0.15} className="absolute">
          <span className="bg-ink grid h-[2.6em] w-[10em] place-items-center rounded-[0.5em] text-white">
            <span className="text-[0.82em] font-medium">Submit Application</span>
          </span>
        </Act>
        <Act
          at={T.submit + 0.2}
          length={0.25}
          from="translateY(0.4em)"
          className="absolute flex h-[2.6em] items-center gap-[0.55em]"
        >
          <span className="bg-positive-ink grid size-[1.6em] place-items-center rounded-full text-white">
            <CheckIcon weight="bold" className="size-[0.9em]" />
          </span>
          <span className="text-[0.9em] font-semibold whitespace-nowrap">Application sent</span>
        </Act>
      </div>
    </div>
  );
}

function Choice({
  picked,
  high,
  badge,
  detail,
  children,
}: {
  picked?: boolean;
  high: number;
  badge?: ReactNode;
  detail: ReactNode;
  children: string;
}) {
  return (
    <div
      className={cn(
        "flex items-center gap-[0.7em] rounded-[0.6em] px-[0.7em]",
        picked && "bg-brand-tint",
      )}
      style={{ height: `${high}em` }}
    >
      <span
        className={cn(
          "grid size-[1.05em] shrink-0 place-items-center rounded-full ring-1 ring-inset",
          picked ? "bg-brand ring-brand" : "ring-border-control bg-white",
        )}
      >
        {picked && <span className="size-[0.4em] rounded-full bg-white" />}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[0.78em] leading-[1.3] font-medium">{children}</p>
        <p className="text-ink-meta text-[0.68em] leading-[1.5]">{detail}</p>
      </div>
      {badge && (
        <span className="bg-inert-tint text-ink-meta flex h-[1.5em] items-center gap-[0.3em] rounded-full px-[0.6em]">
          {badge}
        </span>
      )}
    </div>
  );
}

/** "Did You Apply?", the app's own dialog. Its last line, that WorkIt moves
 *  the job to the Tracker, is left out: here the job is on it already. */
function Asked() {
  return (
    <div
      className="absolute left-1/2 -translate-x-1/2 rounded-[1em] bg-white p-[1.1em] shadow-[var(--pipe-lift)]"
      style={{ top: `${ASKED.top}em`, width: `${ASKED.wide}em`, height: `${ASKED.high}em` }}
    >
      <p className="text-[1.2em] leading-[1.3] font-semibold">Did You Apply?</p>
      <p className="text-ink-meta mt-[0.4em] text-[0.74em] leading-[1.45]">
        If you sent your application for {followedJob.title}, check the resume you sent and mark it
        applied.
      </p>
      <div className="mt-[0.8em] -mr-[0.3em] -ml-[0.4em]">
        <Choice
          picked
          high={3.9}
          detail={
            <>
              Made Oct 1 · For <span className="text-brand font-medium">This Job</span>
            </>
          }
          badge={
            <>
              <TailorIcon className="size-[0.8em]" />
              <span className="text-[0.64em] font-medium">Tailored</span>
            </>
          }
        >
          {RESUME}
        </Choice>
        <Choice
          high={2.9}
          detail="Uploaded Sep 12"
          badge={
            <>
              <UploadIcon className="size-[0.8em]" />
              <span className="text-[0.64em] font-medium">Uploaded</span>
            </>
          }
        >
          {`${candidate.name} Resume`}
        </Choice>
        <Choice high={2.9} detail="You sent this application without a resume.">
          No Resume
        </Choice>
      </div>
      <div className="absolute right-[1.1em] bottom-[1.1em] flex gap-[0.6em]">
        <span className="border-border-surface flex h-[2.2em] items-center rounded-[0.6em] border px-[1em]">
          <span className="text-[0.78em] font-medium">Not Yet</span>
        </span>
        <Change
          at={T.yes + 0.1}
          className="w-[7.4em] text-white"
          before={
            <span className="bg-brand grid h-[2.2em] place-items-center rounded-[0.6em]">
              <span className="text-[0.78em] font-medium">Yes, I Applied</span>
            </span>
          }
          after={
            <span className="bg-brand grid h-[2.2em] place-items-center rounded-[0.6em]">
              <span className="text-[0.78em] font-medium">Saving…</span>
            </span>
          }
        />
      </div>
    </div>
  );
}

/** The move's length: long enough to see the row pass the saved job. */
const MOVE = 0.9;
/** Where the row lands, from the page's top: under Saved, the job still in
 *  it, and Applied. It starts one row and one band higher. */
const LANDS = H.filters + H.heads + 2 * H.band + H.row;

/** A group's count, at each second it changes. */
const Count = ({ first, then }: { first: number; then: { at: number; to: number }[] }) =>
  then.reduce<ReactNode>(
    (before, { at, to }) => (
      <Change at={at} before={before} after={<span className="bg-[#fafafa]">{to}</span>} />
    ),
    <span>{first}</span>,
  );

/** The Tracker. Finished, it has the row's room at the head of Applied; until
 *  the move that room is at the head of Saved with the job in it, and until
 *  the job lands there is none: the list slides down off the job's row, whose
 *  tint fades. */
function Tracker() {
  const { stripe, lyft, databricks, duolingo, spotify, roblox } = APPLICATIONS;
  const lands = { at: T.land, length: 0.55, from: `translateY(-${H.row}em)` };
  return (
    <div className="tracker-page absolute inset-0">
      <FilterRow />
      <Table>
        <Headings />
        <Band
          stage="saved"
          count={
            <Count
              first={1}
              then={[
                { at: T.land, to: 2 },
                { at: T.mark, to: 1 },
              ]}
            />
          }
        />
        <div className="relative">
          <Act leave at={T.move} length={0} className="absolute inset-x-0 top-0">
            <Act at={T.land} length={0} className="relative">
              <Act
                leave
                at={T.land + 0.8}
                length={0.9}
                className="bg-brand-tint absolute inset-0"
              />
              <During from={T.open - 0.3} to={T.back} className="absolute inset-0">
                <div className="bg-well h-full" />
              </During>
              <div className="relative">
                <ApplicationRow
                  app={{ ...stripe, stage: "saved", date: undefined }}
                  className={RULE}
                />
              </div>
            </Act>
          </Act>
          <Moves
            steps={[lands, { at: T.move, length: MOVE, from: `translateY(${H.row}em)` }]}
            className="relative"
          >
            <ApplicationRow app={lyft} className={cn(RULE, "bg-white")} />
            <Band stage="applied" count={<Count first={2} then={[{ at: T.mark, to: 3 }]} />} />
          </Moves>
        </div>
        <Act shown {...lands} style={{ marginTop: `${H.row}em` }}>
          <ApplicationRow app={databricks} className={cn(RULE, "border-t")} />
          <ApplicationRow app={duolingo} className={RULE} />
          <Band stage="interviewing" count={1} />
          <ApplicationRow app={spotify} className={RULE} />
          <Band stage="rejected" count={1} />
          <ApplicationRow app={roblox} className={RULE} />
        </Act>
      </Table>
    </div>
  );
}

/** The job's row once it is marked: it rises off the list where it stood,
 *  Applied and tinted, moves to its group, and the tint fades as it settles. */
function MovedRow() {
  return (
    <Act at={T.mark} length={0.25}>
      <Act
        shown
        at={T.move}
        length={MOVE}
        from={`translateY(calc(var(--zoom) * -${H.row + H.band}em))`}
        className={cn(LIFTED, "rounded-[0.8em]")}
        style={{
          top: `calc(${PAGE_Y}em + var(--zoom) * ${LANDS}em)`,
          insetInline: `calc(${fromLeft(GLASS)} + var(--zoom) * ${EDGE - 0.35}em)`,
        }}
      >
        <Act
          leave
          at={T.move + MOVE}
          length={1.2}
          className="bg-brand-tint/50 absolute inset-0 rounded-[inherit]"
        />
        <div className="tracker-page relative px-[0.35em]">
          <ApplicationRow app={APPLICATIONS.stripe} />
        </div>
      </Act>
    </Act>
  );
}
