import {
  ArrowsDownUpIcon,
  CaretDownIcon,
  CheckIcon,
  ClockIcon,
  FilePdfIcon,
  LockSimpleIcon,
  RadioButtonIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType, CSSProperties, ReactNode } from "react";

import { LightningRoundedIcon } from "@/components/custom-icons";
import { FilterIcon, TableSettingsIcon, TrashIcon } from "@/components/icons";
import { MatchGlyph } from "@/components/match-badge";
import { cn } from "@/lib/cn";
import { phoneText } from "@/lib/profile-links";

import { FaviconLogo } from "../../favicon-logo";
import { autoApplyFeature, candidate, matchingFeature } from "../../feature-data";
import "./auto-apply.css";
import { Act, Frame, Pointer, Scene } from "./scene";

/** When each thing happens, in seconds. The student does two things, picks
 *  and presses; after that every form fills at once, and they are ready one
 *  after another, 1.7s apart. */
const T = {
  /** Each picked row's tick, in the order the student goes down the list. */
  tick: [0.95, 1.55, 2.25],
  press: 3.1,
  /** The logos lift off their rows. */
  go: 3.3,
  /** The picks and their bar go, as in the app. */
  clear: 3.4,
  ready: [6.4, 8.1, 9.8],
};
const LIFT = 0.18;
const FLY = 0.6;
/** Each logo leaves a little after the one before it. */
const STAGGER = 0.1;
const landsAt = (i: number) => T.go + i * STAGGER + LIFT + FLY;

const when = (at: number, length: number, more?: Record<string, string | number>) =>
  ({ "--at": `${at}s`, "--for": `${length}s`, ...more }) as CSSProperties;
const u = (n: number) => `${n} * var(--u)`;

const fields = autoApplyFeature.sections.flatMap((section) => section.fields);
const detail = (id: string) => fields.find((field) => field.id === id)!.value;
const [first, last] = candidate.name.split(" ");
const phone = phoneText(detail("phone"));
const [, , roblox, , duolingo] = matchingFeature.jobs;
const sample = (company: string) => autoApplyFeature.grid.find((job) => job.company === company)!;

type Job = { title: string; company: string; domain: string; score: number };

/** The queue, oldest first, as the app has it. The student leaves the weak
 *  match out. */
const QUEUE: (Job & { added: string; pick?: number })[] = [
  { ...sample("Ramp"), added: "Oct 1", pick: 0 },
  { ...duolingo, added: "Oct 2", pick: 1 },
  { ...roblox, added: "Oct 2" },
  {
    title: "Software Engineer Intern",
    company: "AllTrails",
    domain: "alltrails.com",
    score: 82,
    added: "Oct 4",
    pick: 2,
  },
  { ...sample("Lyft"), added: "Oct 5" },
  { ...sample("Datadog"), added: "Oct 6" },
];

type Ask = { label: string; value: string; kind?: "file" | "pick"; half?: "left" | "right" };
const RESUME = `${first}_${last}.pdf`;

/** The three applications, each on the hiring system the company is on
 *  (scraper/boards.csv: Ashby, Greenhouse, Lever), which asks in its own
 *  order and names its button its own way. The buttons are all ink: in the
 *  companies' colours they stood out over what the queue says of each. */
const FORMS: { site: string; submit: string; button: string; asks: Ask[] }[] = [
  {
    site: "jobs.ashbyhq.com",
    submit: "Submit Application",
    button: "inset-x-[0.7em] justify-center rounded-[0.4em]",
    asks: [
      { label: "Name", value: candidate.name },
      { label: "Email", value: detail("email") },
      { label: "Resume", value: RESUME, kind: "file" },
      { label: "Need visa sponsorship?", value: detail("sponsorship"), kind: "pick" },
    ],
  },
  {
    site: "job-boards.greenhouse.io",
    submit: "Submit application",
    button: "left-[0.7em] rounded-full",
    asks: [
      { label: "First Name", value: first, half: "left" },
      { label: "Last Name", value: last, half: "right" },
      { label: "Email", value: detail("email") },
      { label: "Phone", value: phone },
      { label: "Resume/CV", value: RESUME, kind: "file" },
    ],
  },
  {
    site: "jobs.lever.co",
    submit: "SUBMIT APPLICATION",
    button: "left-[0.7em] rounded-[0.2em]",
    asks: [
      { label: "Resume/CV", value: RESUME, kind: "file" },
      { label: "Full name", value: candidate.name },
      { label: "Email", value: detail("email") },
      { label: "Phone", value: phone },
    ],
  },
];

/** The queue's page on the canvas, down from the box's top: the frame, then
 *  the page's own rows. */
const PAGE = { top: 1.4, rim: 0.55, tabs: 2.9, bar: 3.3, heads: 1.9, band: 2, row: 3.5 };
const ROWS = PAGE.top + PAGE.rim + PAGE.tabs + PAGE.bar + PAGE.heads + PAGE.band;
const rowY = (row: number) => ROWS + PAGE.row * (row + 0.5);
/** A row's select box and its logo, in from the frame's left edge. */
const BOX_X = 2.78;
const LOGO_X = 4;
const LOGO = 2;
/** The selection bar's Auto Apply, in from there, and its middle. */
const APPLY = { x: 1.35, wide: 7 };
const BAR_Y = PAGE.top + PAGE.rim + PAGE.tabs + PAGE.bar / 2;

/** A company's window: its height, and how far down it things stand. */
const WINDOW = { tall: 24.8, strip: 2.2, site: 1.8, pad: 0.7, head: 5.55, asks: 7.4, ask: 3.45 };
/** The windows' top, from the canvas's: they stand in the box's middle, with
 *  their labels hanging off the foot. */
const TOP = `50cqh - ${u(WINDOW.tall / 2 + 0.55)}`;
const columnX = (i: number) => `var(--left) + ${i} * (var(--col) + var(--gap))`;

/**
 * Applications side by side (2026-12-24). The student ticks jobs in their own
 * queue, leaves the weak match, and presses Auto Apply, then the pointer goes:
 * the rest is WorkIt's. Each job's logo leaves its row and opens into that
 * company's own application, and the forms fill at the same time, each at its
 * own pace, until each is ready for the student to submit.
 *
 * It was a still queue with a word beside each job, so nothing ran, and
 * nothing was side by side. No number says how many (the selection bar's
 * "3 selected" is left out): the site never counts applications.
 */
export function QueueVisual() {
  const picked = QUEUE.filter((job) => job.pick !== undefined);
  return (
    <Scene>
      <div className="apply-queue absolute inset-0">
        <Queue />
        {picked.map((job, i) => (
          <Application key={job.company} job={job} i={i} row={QUEUE.indexOf(job)} />
        ))}
        <Student />
      </div>
    </Scene>
  );
}

function Student() {
  const x = (em: number) => `calc(var(--left) + ${u(em)})`;
  const ticks = QUEUE.flatMap((job, row) => (job.pick === undefined ? [] : [row]));
  const leg = 0.45;
  return (
    <Act leave at={T.press + 0.75} length={0.25} className="absolute inset-0 z-20 text-[1em]">
      <Pointer
        leg={leg}
        stops={[
          { x: x(17), y: 25, at: 0.15 },
          ...ticks.map((row, i) => ({
            x: x(BOX_X),
            y: rowY(row),
            at: T.tick[i] - leg - (i ? 0 : 0.15),
            leg: i ? leg : leg + 0.15,
            press: true,
            over: "hand" as const,
          })),
          {
            x: x(APPLY.x + APPLY.wide * 0.55),
            y: BAR_Y + 0.15,
            at: T.press - 0.6,
            leg: 0.6,
            press: true,
            over: "hand",
          },
          { x: x(24), y: 27, at: T.press + 0.3, leg: 0.7 },
        ]}
      />
    </Act>
  );
}

/** Auto Apply's Queue in the app. It steps back as its jobs go and is gone only
 *  once their windows stand: gone before, it left three small logos in an empty
 *  box. */
function Queue() {
  return (
    <div className="apply-recede absolute inset-0" style={when(T.go + 0.1, 0.75)}>
      <Frame className="top-[1.4em] bottom-[1.4em] left-(--left) w-(--wide)">
        <div
          className="border-border-subtle mx-[0.8em] flex items-end gap-[1.5em] border-b"
          style={{ height: `${PAGE.tabs}em` }}
        >
          <span className="relative flex h-[2.2em] items-center">
            <span className="text-[0.82em] font-semibold">Queue</span>
            <span className="bg-brand absolute inset-x-0 -bottom-px h-[0.14em] rounded-full" />
          </span>
          <span className="text-ink-meta flex h-[2.2em] items-center">
            <span className="text-[0.82em] font-medium whitespace-nowrap">Application Info</span>
          </span>
        </div>
        <div className="relative mx-[0.8em]" style={{ height: `${PAGE.bar}em` }}>
          <Act leave at={T.tick[0] + 0.05} length={0.15} className="absolute inset-0">
            <Filters />
          </Act>
          <Act leave at={T.clear} length={0.2} className="absolute inset-0">
            <Act
              at={T.tick[0] + 0.08}
              length={0.25}
              from="translateY(0.3em)"
              className="absolute inset-0 flex items-center"
            >
              <SelectionBar />
            </Act>
          </Act>
        </div>
        <div
          className="border-border-surface absolute inset-x-[0.8em] bottom-0 overflow-hidden rounded-t-[0.8em] border border-b-0"
          style={{ top: `${PAGE.tabs + PAGE.bar}em` }}
        >
          <div
            className={cn(COLUMNS, "border-border-subtle text-ink-meta border-b")}
            style={{ height: `${PAGE.heads}em` }}
          >
            <span className="flex items-center gap-[0.7em] pl-[0.9em]">
              <PickBox />
              <Heading>Job</Heading>
            </span>
            <span className="justify-self-center">
              <Heading>Match</Heading>
            </span>
            <span className="apply-date">
              <Heading>Date Added</Heading>
            </span>
          </div>
          <div
            className="border-border-subtle flex items-center gap-[0.45em] border-b bg-[#fafafa] px-[0.9em]"
            style={{ height: `${PAGE.band}em` }}
          >
            <CaretDownIcon className="text-ink-meta size-[0.75em]" />
            <ClockIcon className="text-ink-meta size-[0.95em]" />
            <span className="text-[0.76em] font-semibold">Queued</span>
          </div>
          {QUEUE.map((job) => (
            <Row key={job.company} {...job} />
          ))}
        </div>
      </Frame>
    </div>
  );
}

const COLUMNS = "grid grid-cols-(--cols) items-center";
const Heading = ({ children }: { children: string }) => (
  <span className="block text-[0.64em] font-medium whitespace-nowrap">{children}</span>
);

function Row({ title, company, domain, score, added, pick }: (typeof QUEUE)[number]) {
  const at = pick === undefined ? undefined : T.tick[pick];
  return (
    <div
      className={cn(COLUMNS, "border-border-subtle relative border-b")}
      style={{ height: `${PAGE.row}em` }}
    >
      {at !== undefined && (
        <Act leave at={T.clear} length={0.2} className="absolute inset-0">
          <Act at={at} length={0.2} className="bg-brand-tint absolute inset-0" />
        </Act>
      )}
      <div className="relative flex min-w-0 items-center pl-[0.9em]">
        <PickBox at={at} />
        {/* A picked job's logo is the one that flies (`Application`). */}
        <span className="ml-[0.7em] size-[2em] shrink-0">
          {pick === undefined && (
            <FaviconLogo domain={domain} className="size-full rounded-[0.5em]" />
          )}
        </span>
        <div className="ml-[0.6em] min-w-0">
          <p className="truncate text-[0.76em] leading-[1.35] font-semibold">{title}</p>
          <p className="text-ink-meta text-[0.66em] leading-[1.4]">{company}</p>
        </div>
      </div>
      <span className="border-border-surface relative flex h-[1.5em] items-center gap-[0.25em] justify-self-center rounded-full border bg-white px-[0.45em]">
        <MatchGlyph score={score} className="size-[0.85em]" />
        <span className="text-[0.68em] font-medium tabular-nums">{score}%</span>
      </span>
      <span className="apply-date relative">
        <span className="block text-[0.72em] whitespace-nowrap">{added}</span>
      </span>
    </div>
  );
}

/** A select box, ticked `at` a second. */
function PickBox({ at }: { at?: number }) {
  return (
    <span className="relative size-[1.05em] shrink-0">
      <span className="border-ink-meta absolute inset-0 rounded-[0.28em] border bg-white" />
      {at !== undefined && (
        <Act leave at={T.clear} length={0.2} className="absolute inset-0">
          <Act
            at={at}
            length={0.3}
            from="scale(0.5)"
            className="apply-spring bg-brand absolute inset-0 grid place-items-center rounded-[0.28em] text-white"
          >
            <CheckIcon weight="bold" className="size-[0.75em]" />
          </Act>
        </Act>
      )}
    </span>
  );
}

const PILL = "border-border-surface flex h-[1.8em] items-center rounded-full border bg-white";

function Filters() {
  const facet = (Icon: ComponentType<{ className?: string }>, label: string) => (
    <span className={cn(PILL, "gap-[0.4em] px-[0.75em] whitespace-nowrap")}>
      <Icon className="text-ink-meta size-[0.9em]" />
      <span className="text-[0.7em] font-medium">{label}</span>
      <CaretDownIcon className="text-ink-meta size-[0.7em]" />
    </span>
  );
  return (
    <div className="flex h-full items-center gap-[0.5em]">
      {facet(ArrowsDownUpIcon, "Queue Order")}
      {facet(RadioButtonIcon, "Status")}
      {[FilterIcon, TableSettingsIcon].map((Icon, i) => (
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

/** What the app lays over the filters while a row is picked. */
function SelectionBar() {
  return (
    <div className="border-border-surface flex h-[2.2em] items-stretch overflow-hidden rounded-[0.6em] border bg-white shadow-[0_0.5em_1em_-0.4em_rgb(15_23_42/0.35)]">
      <span
        className="relative flex items-center justify-center gap-[0.4em]"
        style={{ width: `${APPLY.wide}em` }}
      >
        <Act at={T.press - 0.2} length={0.15} className="bg-hover absolute inset-0" />
        <LightningRoundedIcon className="relative size-[1em]" />
        <span className="relative text-[0.8em] font-semibold whitespace-nowrap">Auto Apply</span>
      </span>
      <span className="border-border-subtle text-ink grid w-[2.3em] place-items-center border-l">
        <TrashIcon className="size-[1em]" />
      </span>
    </div>
  );
}

/** One job's way: its logo off its row to its own place, the company's window
 *  that opens out of it, the form filling, and what the queue says of it. */
function Application({ job, i, row }: { job: Job; i: number; row: number }) {
  const { site, submit, button, asks } = FORMS[i];
  const opens = landsAt(i) - 0.12;
  const ready = T.ready[i];
  /** The first field a moment after the window stands, the last a moment
   *  before it is ready, the rest between, not quite evenly. */
  const start = landsAt(i) + 0.55;
  const step = (ready - 0.55 - start) / (asks.length - 1);
  const fills = (n: number) =>
    start + step * (n + (n && n < asks.length - 1 ? (n % 2 ? -0.14 : 0.12) : 0));
  /** Two halves stand on one line. */
  const lineOf = (n: number) => asks.slice(1, n + 1).filter((ask) => ask.half !== "right").length;
  return (
    <>
      <div
        className="absolute w-(--col)"
        style={{ left: `calc(${columnX(i)})`, top: `calc(${TOP})`, height: `${WINDOW.tall}em` }}
      >
        <div
          className="apply-open relative h-full overflow-hidden rounded-[0.9em] bg-white shadow-(--pipe-lift)"
          style={{
            ...when(opens, 0.55),
            transformOrigin: `${WINDOW.pad + LOGO / 2}em ${WINDOW.head}em`,
          }}
        >
          <div className="relative bg-slate-200/80" style={{ height: `${WINDOW.strip}em` }}>
            <span className="absolute bottom-0 left-[0.4em] flex h-[1.8em] items-center rounded-t-[0.5em] bg-white px-[0.8em]">
              <span className="text-[0.7em] font-medium whitespace-nowrap">{job.company}</span>
            </span>
          </div>
          <span
            className="text-ink-meta mx-[0.4em] mt-[0.35em] flex items-center justify-center gap-[0.3em] rounded-full bg-slate-100"
            style={{ height: `${WINDOW.site - 0.45}em` }}
          >
            <LockSimpleIcon weight="fill" className="apply-lock size-[0.6em]" />
            <span className="text-[0.58em] whitespace-nowrap">{site}</span>
          </span>
          <div
            className="absolute flex h-[2.4em] items-center"
            style={{
              top: `${WINDOW.head - 1.2}em`,
              left: `${WINDOW.pad + LOGO + 0.5}em`,
              right: "0.4em",
            }}
          >
            <span className="text-[0.72em] leading-[1.25] font-semibold text-balance">
              {job.title}
            </span>
          </div>
          {asks.map((ask, n) => (
            <Field key={ask.label} {...ask} line={lineOf(n)} at={fills(n)} />
          ))}
          <span
            className={cn(
              "bg-ink absolute flex h-[1.7em] items-center px-(--pad) text-white",
              button,
            )}
            style={{ top: `${WINDOW.asks + 4 * WINDOW.ask + 0.1}em` }}
          >
            <span
              className={cn(
                "font-semibold whitespace-nowrap",
                submit === submit.toUpperCase() ? "text-[0.55em]" : "text-[0.64em]",
              )}
            >
              {submit}
            </span>
          </span>
        </div>
        <Status at={opens + 0.3} ready={ready} />
      </div>
      <Flight i={i} row={row} domain={job.domain} />
    </>
  );
}

/** A company's logo, off its row and over to the window it opens. */
function Flight({ i, row, domain }: { i: number; row: number; domain: string }) {
  const at = T.go + i * STAGGER;
  const x = `${columnX(i)} + ${u(WINDOW.pad)}`;
  const y = `${TOP} + ${u(WINDOW.head)}`;
  return (
    <div
      className="absolute z-10"
      style={
        {
          left: `calc(${x})`,
          top: `calc(${y} - ${u(LOGO / 2)})`,
          ...when(at, LIFT + FLY, {
            "--lift": `${LIFT}s`,
            "--fly": `${FLY}s`,
            "--dx": `calc(var(--left) + ${u(LOGO_X)} + 1px - (${x}))`,
            "--dy": `calc(${u(rowY(row))} - (${y}))`,
            "--size": 1,
          }),
        } as CSSProperties
      }
    >
      <div className="apply-fly-y">
        <div className="apply-fly-x">
          <div className="apply-fly-lift" style={{ transformOrigin: "50% 50%" }}>
            <FaviconLogo domain={domain} className="size-[2em] rounded-[0.5em]" />
          </div>
        </div>
      </div>
    </div>
  );
}

/** A field with its label over it, and its value pressed into it `at` a
 *  second: the way a detail lands in the first picture, with no trip. */
function Field({ label, value, kind, half, line, at }: Ask & { line: number; at: number }) {
  const side = `(var(--col) - ${u(2 * WINDOW.pad + 0.5)}) / 2`;
  return (
    <div
      className="absolute"
      style={{
        top: `${WINDOW.asks + line * WINDOW.ask}em`,
        left: half === "right" ? `calc(${u(WINDOW.pad + 0.5)} + ${side})` : `${WINDOW.pad}em`,
        width: half ? `calc(${side})` : `calc(var(--col) - ${u(2 * WINDOW.pad)})`,
      }}
    >
      <p className="text-ink-muted flex h-[1.1em] items-start">
        <span className="text-[0.62em] leading-[1.35] font-medium whitespace-nowrap">{label}</span>
      </p>
      <span className="relative block h-[1.75em]">
        <span className="apply-give absolute inset-0" style={when(at, 0.45)}>
          <span className="absolute inset-0 rounded-[0.35em] bg-white shadow-[inset_0_0_0_1px_rgb(15_23_42/0.2)]" />
          <span
            className="apply-glow bg-gold-tint absolute inset-0 rounded-[0.35em] shadow-[inset_0_0_0_0.09em_color-mix(in_srgb,var(--color-gold)_75%,white)]"
            style={when(at, 1.1)}
          />
        </span>
        {kind === "pick" && (
          <CaretDownIcon className="text-ink-meta absolute top-[0.55em] right-[0.5em] size-[0.65em]" />
        )}
        <span
          className="apply-drop absolute inset-0 flex items-center gap-[0.3em] px-[0.45em] whitespace-nowrap"
          style={when(at - 0.12, 0.5)}
        >
          {kind === "file" && <FilePdfIcon className="text-danger size-[0.95em] shrink-0" />}
          <span className="truncate text-[0.68em]">{value}</span>
        </span>
      </span>
    </div>
  );
}

const LABEL =
  "flex h-[1.9em] items-center gap-[0.35em] rounded-full px-[0.8em] whitespace-nowrap shadow-[0_0_0_0.14em_white,0_0.6em_1em_-0.4em_rgb(15_23_42/0.45)]";

/** The queue's own words for the job, on its window's foot: Filling, with the
 *  app's turning ring, then Ready to Submit. */
function Status({ at, ready }: { at: number; ready: number }) {
  const place = "absolute inset-x-0 -bottom-[0.95em] flex justify-center";
  return (
    <>
      <Act leave at={ready} length={0.12} className={place}>
        <Act at={at} length={0.35} from="scale(0.7)" className="apply-spring">
          <span className={cn(LABEL, "bg-advanced-tint text-advanced")}>
            <span
              className="apply-turn border-advanced/25 border-t-advanced size-[0.9em] rounded-full border-[0.16em]"
              style={when(at, ready - at, { "--turns": Math.round((ready - at) * 1.1) })}
            />
            <Said>Filling</Said>
          </span>
        </Act>
      </Act>
      <Act at={ready} length={0.4} from="scale(0.7)" className={cn(place, "apply-spring")}>
        <span className="relative">
          <span
            className="apply-halo apply-halo-ready absolute inset-0 rounded-full"
            style={when(ready + 0.1, 0.7)}
          />
          <span className={cn(LABEL, "bg-positive-tint text-positive-ink relative")}>
            <CheckIcon weight="bold" className="size-[0.85em]" />
            <Said>Ready to Submit</Said>
          </span>
        </span>
      </Act>
    </>
  );
}

const Said = ({ children }: { children: ReactNode }) => (
  <span className="text-[0.72em] font-semibold">{children}</span>
);
