import {
  CaretDownIcon,
  CheckIcon,
  LockSimpleIcon,
  NotebookIcon,
  PlusIcon,
  WarningIcon,
} from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { FaviconLogo } from "../../favicon-logo";
import { autoApplyFeature, matchingFeature } from "../../feature-data";
import "./auto-apply.css";
import { BOX, FIELD, Filled, JobHead, land, Leaving, Lent, Star, when } from "./auto-apply-fill";
import { Act, LIFTED, Pointer, Scene } from "./scene";

/** When each thing happens, in seconds. The student picks and saves; the rest
 *  is WorkIt's: the answer goes into the bank, then into each form that asks. */
const T = {
  pick: 1.55,
  save: 2.55,
  /** The card folds into its row of the bank, and the window steps aside. */
  keep: 2.75,
  /** The row is in its place. */
  kept: 3.35,
  /** The answer goes from the bank into each form. */
  lend: [4.65, 7, 9.2],
  /** The second form comes over the first, then the third over both. */
  next: [6.25, 8.45],
};

const QUESTION = "Which programming language do you want to interview in?";
const ANSWERS = ["Python", "Java", "C++", "JavaScript"];
const [ANSWER] = ANSWERS;

const email = autoApplyFeature.sections
  .flatMap((section) => section.fields)
  .find((field) => field.id === "email")!.value;

const spotify = matchingFeature.jobs.find((job) => job.company === "Spotify")!;

/** Three jobs whose forms ask it in the same words, which is what the bank
 *  goes by, each on the hiring system the company is on (scraper/boards.csv:
 *  Lever, Greenhouse, Ashby). */
const JOBS = [
  { ...spotify, site: "jobs.lever.co/spotify", line: "Submit your application" },
  {
    company: "Databricks",
    title: "Data Engineer Intern",
    domain: "databricks.com",
    site: "job-boards.greenhouse.io/databricks",
    line: "Apply for this job",
  },
  {
    company: "Plaid",
    title: "Software Engineer Intern",
    domain: "plaid.com",
    site: "jobs.ashbyhq.com/plaid",
    line: "Application",
  },
];

/** The bank's other answers, by question from A to Z, as the app sets them:
 *  three before this one, one after. */
const KEPT = [
  { question: "How did you hear about us?", answer: "Online search" },
  { question: "What is your T-shirt size?", answer: "Medium" },
  { question: "Which office do you prefer?", answer: "New York" },
];
const AFTER = { question: "Which team interests you?", answer: "Infrastructure" };

const u = (n: number) => `${n} * var(--u)`;

/** The question's card on the canvas, and how far down it things stand. */
const CARD = { top: 11.3, tall: 16.6, pad: 1.2, options: 7.5, option: 2.6, save: 11, press: 2.2 };
/** The bank's card: where its rows start (each is `--row` tall), the middle of
 *  this answer, and the row after it. */
const BANK = { top: 2.5, tall: 25.4, pad: 1.1, rows: 3.6, answer: 20.1, after: 21.45 };
/** The windows: the front one's top, their height, their page's top, and how
 *  much of one shows over the next. The first, while it is alone, stands that
 *  much higher: in the middle of the box. */
const WINDOW = { top: 7.1, tall: 20.8, page: 4.1, pad: 1, back: 2.4 };
/** The middle of the control the answer goes into, in each window. */
const SLOT = [14.85, 15.45, 14.7];
/** This answer's row, gold: where it starts, down the bank. */
const ROW_TOP = `${BANK.rows + 0.1}em + 3 * var(--row)`;
const ROW_FOOT = BANK.after - 0.3;
/** The question's size on the card and in the bank, and its foot in each. */
const ASKS = { card: 1.08, bank: 0.76, low: CARD.top + 6.85, foot: BANK.top + BANK.answer - 0.7 };
const DECK = "var(--left) + var(--card) + var(--gap)";

/**
 * A question answered once (2026-12-24). A form asks what the profile does
 * not say. The student picks an answer in WorkIt's own card and saves it, and
 * the pointer goes. The answer is then in their Answer Bank, and it goes from
 * there into this form and into each later one that asks the same thing,
 * while the forms already filled stand behind.
 *
 * The answer itself carries the story: the card folds into a gold row of the
 * bank with its question and its answer on it, and the word goes out from
 * there, under each window and into its form. The last frame says it still:
 * one answer kept, three forms that have it.
 *
 * The card used to drop out of the box, cleared of its words first, while the
 * answer flew off it: a bare white card over the bank, and a word on its own
 * over an empty line (2026-12-25).
 *
 * It was the resume row of the extension's panel, which is not about answers.
 */
export function AnswerVisual() {
  return (
    <Scene>
      <div className="apply-once absolute inset-x-0 h-[30em]">
        <Bank />
        {T.lend.map((at) => (
          <Leaving
            key={at}
            at={at}
            x={`var(--left) + ${u(BANK.pad)}`}
            y={`${BANK.top + BANK.answer}em`}
            font={FIELD.font}
            look="font-semibold"
            under={DECK}
          >
            {ANSWER}
          </Leaving>
        ))}
        <Deck />
        <Folding />
        <Asking />
        <Student />
      </div>
    </Scene>
  );
}

const ASK_X = "15 * var(--u) - var(--ask) / 2";
const OPTION = `((var(--ask) - ${u(2 * CARD.pad + 1.5)}) / 4)`;

function Student() {
  const x = (length: string) => `calc(${ASK_X} + ${u(CARD.pad)} + ${length})`;
  return (
    <Act leave at={T.keep - 0.05} length={0.2} className="absolute inset-0 z-20">
      <Pointer
        stops={[
          { x: 25, y: 28.5, at: 0.3 },
          {
            x: x(`${OPTION} * 0.72`),
            y: CARD.top + CARD.options + 2,
            at: T.pick - 0.8,
            leg: 0.8,
            press: true,
            over: "hand",
          },
          {
            x: x(u(3.1)),
            y: CARD.top + CARD.save + 1.85,
            at: T.save - 0.5,
            leg: 0.5,
            press: true,
            over: "hand",
          },
        ]}
      />
    </Act>
  );
}

/** The question as WorkIt for Mac asks it (apply-agent/window/src/cards.tsx,
 *  `Ask`): the job, the question, its options with their keys, Save. It stands
 *  over the first form while that waits (`Deck`). Once the answer is saved the
 *  card folds away under these words (`Folding`): it has the question and the
 *  answer, and the others fade. */
function Asking() {
  const { company, title, domain } = JOBS[0];
  return (
    <div
      className="absolute z-10 w-(--ask)"
      style={{ left: `calc(${ASK_X})`, top: `${CARD.top}em`, height: `${CARD.tall}em` }}
    >
      <Act leave at={T.keep} length={0} className={cn(LIFTED, "inset-0")} />
      <Act leave at={T.keep} length={0.16} className="absolute inset-0">
        <span className="bg-warning-tint text-warning absolute -top-[0.95em] right-[1.2em] flex h-[1.9em] items-center gap-[0.35em] rounded-full px-[0.85em] shadow-[0_0_0_0.14em_white,0_0.5em_0.9em_-0.4em_rgb(138_90_0/0.5)]">
          <WarningIcon weight="fill" className="size-[0.95em]" />
          <span className="text-[0.8em] font-semibold whitespace-nowrap">Needs You</span>
        </span>
        <div className="absolute inset-x-[1.2em] top-[1em] flex items-center gap-[0.6em]">
          <FaviconLogo domain={domain} className="size-[2.1em] rounded-[0.55em]" />
          <div className="leading-[1.3]">
            <p className="text-[0.82em] font-semibold">{company}</p>
            <p className="text-ink-meta text-[0.7em]">{title}</p>
          </div>
        </div>
        <Act
          leave
          at={T.keep}
          length={0}
          className="absolute inset-x-[1.2em] top-[4em] flex h-[2.9em] items-center"
        >
          <p
            className="max-w-[20em] leading-[1.35] font-semibold text-balance"
            style={{ fontSize: `${ASKS.card}em` }}
          >
            {QUESTION}
          </p>
        </Act>
        <div
          className="absolute inset-x-[1.2em] grid grid-cols-4 gap-[0.5em]"
          style={{ top: `${CARD.options}em`, height: `${CARD.option}em` }}
        >
          {ANSWERS.map((answer, i) => (
            <Option key={answer} n={i + 1} picked={i === 0}>
              {answer}
            </Option>
          ))}
        </div>
        <span
          className="bg-brand absolute left-[1.2em] grid w-[5em] place-items-center rounded-[0.6em] text-white"
          style={{ top: `${CARD.save}em`, height: `${CARD.press}em` }}
        >
          <span className="text-[0.84em] font-semibold">Save</span>
          {/* Off until there is a pick, as in the app. */}
          <Act
            leave
            at={T.pick + 0.05}
            length={0.2}
            className="absolute inset-0 rounded-[0.6em] bg-white/50"
          />
        </span>
        <p className="text-ink-meta absolute inset-x-[1.2em] top-[13.95em] flex h-[1.9em] items-center">
          <span className="text-[0.72em] leading-[1.35]">
            You answer this once. <span className="apply-break" />
            We’ll use it on every application that asks.
          </span>
        </p>
      </Act>
    </div>
  );
}

/** One of the card's options; the answer's word leaves it once it is saved. */
function Option({ n, picked, children }: { n: number; picked: boolean; children: string }) {
  const words = (
    <span className="relative flex h-full items-center justify-center gap-[0.35em]">
      <span className="text-ink-meta text-[0.7em]">{n}</span>
      <span className="text-[0.8em] font-medium">
        {picked ? <Lent at={[T.keep]}>{children}</Lent> : children}
      </span>
    </span>
  );
  return (
    <span className="relative rounded-[0.6em] shadow-[inset_0_0_0_1px_rgb(15_23_42/0.16)]">
      {picked && (
        <Act
          at={T.pick}
          length={0.18}
          className="bg-brand-tint absolute inset-0 rounded-[0.6em] shadow-[inset_0_0_0_0.1em_var(--color-brand)]"
        />
      )}
      {words}
    </span>
  );
}

/** The student's Answer Bank (auto-apply/info/answer-bank.tsx). It comes in
 *  whole from the side, over the windows until the first has moved aside, with
 *  a gap for the row the question's card is folding into. */
function Bank() {
  return (
    <div
      className="apply-over absolute left-(--left) w-(--card)"
      style={{
        top: `${BANK.top}em`,
        height: `${BANK.tall}em`,
        ...when(T.keep + 0.85, 0),
      }}
    >
      <Act
        shown
        at={T.keep}
        length={0.5}
        from="translateX(calc(13 * var(--u) - 50cqw - var(--left) - var(--card)))"
        className={cn(LIFTED, "inset-0")}
      >
        <div className="absolute inset-x-[1.1em] top-[1em] flex h-[1.8em] items-center gap-[0.45em]">
          <NotebookIcon className="text-ink-meta size-[1.15em]" />
          <span className="text-[0.92em] font-semibold whitespace-nowrap">Answer Bank</span>
          <span className="bg-well ml-auto grid size-[1.7em] place-items-center rounded-full">
            <PlusIcon className="size-[0.85em]" />
          </span>
        </div>
        {KEPT.map((kept, i) => (
          <Kept key={kept.question} {...kept} y={`calc(${BANK.rows}em + ${i} * var(--row))`} />
        ))}
        <Kept {...AFTER} y={`${BANK.after}em`} />
        <Act at={T.kept} length={0} className="absolute inset-0">
          <div
            className="bg-gold-tint absolute inset-x-[0.45em] rounded-[0.7em]"
            style={{ top: `calc(${ROW_TOP})`, bottom: `${BANK.tall - ROW_FOOT}em` }}
          />
          <Question foot={BANK.tall - ASKS.foot + BANK.top} />
          <div
            className="absolute left-[1.1em] flex h-[1.4em] items-center"
            style={{ top: `${BANK.answer - 0.7}em` }}
          >
            <span
              className="apply-word font-semibold"
              style={{ fontSize: `${FIELD.font}em`, ...when(T.kept, 0.5) }}
            >
              <Lent at={T.lend}>{ANSWER}</Lent>
            </span>
          </div>
        </Act>
      </Act>
    </div>
  );
}

/** The question as its row of the bank has it, `foot` up from the bottom. */
function Question({ foot }: { foot: number }) {
  return (
    <p className="absolute inset-x-[1.1em] flex" style={{ bottom: `${foot}em` }}>
      <span
        className="leading-[1.35] font-medium text-balance"
        style={{ fontSize: `${ASKS.bank}em` }}
      >
        {QUESTION}
      </span>
    </p>
  );
}

function Kept({ question, answer, y }: { question: string; answer: string; y: string }) {
  return (
    <div className="absolute inset-x-[1.1em]" style={{ top: y }}>
      <div className="border-border-subtle border-t pt-[0.6em] leading-[1.45]">
        <p className="flex">
          <span className="truncate text-[0.72em] font-medium">{question}</span>
        </p>
        <p className="text-ink-muted">
          <span className="text-[0.72em]">{answer}</span>
        </p>
      </div>
    </div>
  );
}

/** The three windows, the last in front. Each new one comes up over the ones
 *  before it, which go one step back. It comes solid, from under the box: faded
 *  in on its way, two forms' words stood on each other. The first starts large,
 *  under WorkIt's card, and takes its place once the card has its answer. */
function Deck() {
  return JOBS.map((job, i) => {
    const page = (
      <div className="absolute inset-0 overflow-hidden rounded-[1.1em] bg-white shadow-(--pipe-lift)">
        <Bar {...job} />
        <Done at={land(T.lend[i]) + 0.35} />
        <div className="absolute inset-x-0 bottom-0" style={{ top: `${WINDOW.page}em` }}>
          <JobHead {...job} />
          <Form i={i} />
        </div>
      </div>
    );
    return (
      <div
        key={job.company}
        className="absolute w-(--deck)"
        style={{ left: `calc(${DECK})`, top: `${WINDOW.top}em`, height: `${WINDOW.tall}em` }}
      >
        {T.next.slice(i).reduce<ReactNode>(
          (inner, at) => (
            <div
              key={at}
              className="apply-back absolute inset-0"
              style={when(at, 0.7, {
                "--back": `-${WINDOW.back}em`,
                "--rests": i || at > T.next[0] ? 0 : `-${WINDOW.back}em`,
              })}
            >
              {inner}
            </div>
          ),
          i ? (
            <Act
              shown
              at={T.next[i - 1]}
              length={0.8}
              from="translateY(26em)"
              className="apply-rise absolute inset-0"
            >
              {page}
            </Act>
          ) : (
            <div className="apply-settle absolute inset-0" style={when(T.keep, 0.75)}>
              {page}
            </div>
          ),
        )}
      </div>
    );
  });
}

/** A window's tab and address. */
function Bar({ company, domain, site }: { company: string; domain: string; site: string }) {
  return (
    <div className="absolute inset-x-0 top-0 h-[2.3em] bg-slate-200/80">
      <span className="absolute bottom-0 left-[0.5em] flex h-[1.95em] items-center gap-[0.3em] rounded-t-[0.6em] bg-white pr-[0.9em] pl-[0.4em]">
        <FaviconLogo domain={domain} className="size-[1.6em] bg-transparent shadow-none" />
        <span className="text-[0.74em] font-medium">{company}</span>
      </span>
      <span className="text-ink-meta absolute inset-x-[0.6em] top-[2.65em] flex h-[1.4em] items-center gap-[0.35em] rounded-full bg-slate-100 px-[0.7em]">
        <LockSimpleIcon weight="fill" className="size-[0.65em] shrink-0" />
        <span className="truncate text-[0.66em]">{site}</span>
      </span>
    </div>
  );
}

/** The app's word for a form it is through with, on the window's own bar, so
 *  it still shows once the window stands behind another. */
function Done({ at }: { at: number }) {
  return (
    <Act
      at={at}
      length={0.35}
      from="scale(0.6)"
      className="apply-spring absolute top-[0.35em] right-[0.5em]"
    >
      <span className="bg-positive-tint text-positive-ink flex h-[1.6em] items-center gap-[0.3em] rounded-full px-[0.6em]">
        <CheckIcon weight="bold" className="size-[0.75em]" />
        <span className="text-[0.68em] font-semibold">Filled</span>
      </span>
    </Act>
  );
}

/** What each form asks here, laid out as its hiring system does it. */
function Form({ i }: { i: number }) {
  const at = T.lend[i];
  /** From the window's own measure to its page's. */
  const slot = SLOT[i] - WINDOW.page;
  const control = { top: `${slot - FIELD.tall / 2}em` };
  if (i === 0)
    return (
      <>
        <Given label="Email" y={4.95} beside>
          {email}
        </Given>
        <Asked y={6.85} />
        <div className="absolute inset-x-[1em] flex" style={control}>
          <Filled at={at}>{ANSWER}</Filled>
          <Act
            leave
            at={at + 0.3}
            length={0.15}
            className="text-ink-meta absolute inset-0 flex items-center px-[0.55em]"
          >
            <span className="text-[0.78em]">Select…</span>
          </Act>
          <CaretDownIcon className="text-ink-meta absolute top-[0.6em] right-[0.6em] size-[0.8em]" />
        </div>
        <Send className="left-[1em] rounded-[0.25em]" small>
          SUBMIT APPLICATION
        </Send>
      </>
    );
  if (i === 1)
    return (
      <>
        <Given label="Email" y={5.35}>
          {email}
        </Given>
        <Asked y={7.45} />
        <div className="absolute inset-x-[1em] flex" style={control}>
          <Filled at={at}>{ANSWER}</Filled>
        </div>
        <Send className="left-[1em] rounded-full">Submit application</Send>
      </>
    );
  return (
    <>
      <Given label="Email" y={5.1}>
        {email}
      </Given>
      <Asked y={7.1} />
      <div
        className="absolute inset-x-[1em] grid grid-cols-2 gap-y-[0.15em]"
        style={{ top: `${slot - 0.75}em` }}
      >
        {ANSWERS.map((answer, n) => (
          <Choice key={answer} at={n ? undefined : land(at)}>
            {answer}
          </Choice>
        ))}
      </div>
      <Send className="inset-x-[1em] justify-center rounded-[0.45em]">Submit Application</Send>
    </>
  );
}

/** One of Ashby's round options, chosen `at` a second. */
function Choice({ at, children }: { at?: number; children: string }) {
  return (
    <span className="relative flex h-[1.5em] items-center">
      {at !== undefined && (
        <span
          className="apply-glow bg-gold-tint absolute inset-y-0 -left-[0.35em] w-[5.2em] rounded-[0.4em] shadow-[inset_0_0_0_0.09em_color-mix(in_srgb,var(--color-gold)_75%,white)]"
          style={when(at, 1)}
        />
      )}
      <span className="relative size-[1em] shrink-0 rounded-full shadow-[inset_0_0_0_1px_rgb(15_23_42/0.35)]">
        {at !== undefined && (
          <Act
            at={at}
            length={0.35}
            from="scale(0.3)"
            className="apply-spring bg-ink absolute inset-0 grid place-items-center rounded-full"
          >
            <span className="size-[0.4em] rounded-full bg-white" />
          </Act>
        )}
      </span>
      <span
        className={cn("relative ml-[0.4em] whitespace-nowrap", at !== undefined && "apply-word")}
        style={{ fontSize: "1em", ...(at !== undefined && when(at, 0.5)) }}
      >
        <span className="relative block" style={{ fontSize: `${FIELD.font}em` }}>
          {children}
        </span>
      </span>
    </span>
  );
}

function Asked({ y }: { y: number }) {
  return (
    <p className="absolute inset-x-[1em] flex h-[2.3em] items-center" style={{ top: `${y}em` }}>
      <span className="max-w-[18em] text-[0.8em] leading-[1.35] font-semibold text-balance">
        {QUESTION}
        <Star />
      </span>
    </p>
  );
}

/** A field that was filled before the picture starts; `y` is its middle. */
function Given({
  label,
  y,
  beside,
  children,
}: {
  label: string;
  y: number;
  beside?: boolean;
  children: string;
}) {
  const field = (
    <span className={cn(BOX, "flex-1")}>
      <span className="absolute inset-0 flex items-center px-[0.55em]">
        <span className="truncate" style={{ fontSize: `${FIELD.font}em` }}>
          {children}
        </span>
      </span>
    </span>
  );
  return beside ? (
    <div className="absolute inset-x-[1em] flex items-center" style={{ top: `${y - 1}em` }}>
      <span className="text-ink-muted flex w-[4em] shrink-0">
        <span className="text-[0.68em] font-medium whitespace-nowrap">{label}</span>
      </span>
      {field}
    </div>
  ) : (
    <div className="absolute inset-x-[1em]" style={{ top: `${y - 1.6}em` }}>
      <p className="text-ink-muted flex h-[1.2em] items-start">
        <span className="text-[0.7em] leading-[1.3] font-medium">
          {label}
          <Star />
        </span>
      </p>
      <div className="flex">{field}</div>
    </div>
  );
}

function Send({
  className,
  small,
  children,
}: {
  className: string;
  small?: boolean;
  children: string;
}) {
  return (
    <span
      className={cn(
        "bg-ink absolute bottom-[0.95em] flex h-[1.9em] items-center px-[0.95em] text-white",
        className,
      )}
    >
      <span
        className={cn("font-semibold whitespace-nowrap", small ? "text-[0.62em]" : "text-[0.74em]")}
      >
        {children}
      </span>
    </span>
  );
}

/** The question's card on its way into the bank: it draws in to its row there,
 *  and its question and answer go with it, on it all the way. Not in the
 *  finished picture, where the row is the bank's own. */
function Folding() {
  /** The word's own start in its button, whose words are centred: measured. */
  const word = `${ASK_X} + ${u(CARD.pad)} + ${OPTION} / 2 - ${u(0.99)}`;
  const left = `var(--left) + ${u(BANK.pad)}`;
  const fold = (vars: Record<string, string | number>) => when(T.keep, T.kept - T.keep, vars);
  return (
    <Act leave at={T.kept} length={0} className="absolute inset-0 z-10">
      <Act at={T.keep} length={0} className="absolute inset-0">
        <div
          className="apply-fold bg-gold-tint absolute rounded-[0.7em]"
          style={{
            left: `calc(var(--left) + ${u(0.45)})`,
            top: `calc(${BANK.top}em + ${ROW_TOP})`,
            width: `calc(var(--card) - ${u(0.9)})`,
            height: `calc(${ROW_FOOT}em - (${ROW_TOP}))`,
            ...fold({
              "--x": `calc(${ASK_X})`,
              "--y": `${CARD.top}em`,
              "--w": "var(--ask)",
              "--h": `${CARD.tall}em`,
            }),
          }}
        />
        <div
          className="apply-carry absolute inset-y-0 w-(--card)"
          style={{
            left: "var(--left)",
            transformOrigin: `1.1em ${ASKS.foot}em`,
            ...fold({
              "--dx": `calc(${ASK_X} + ${u(CARD.pad)} - (${left}))`,
              "--dy": `${ASKS.low - ASKS.foot}em`,
              "--size": ASKS.card / ASKS.bank,
              "--weight": 600,
            }),
          }}
        >
          <Question foot={30 - ASKS.foot} />
        </div>
        <div
          className="apply-carry absolute flex h-[2em] items-center"
          style={{
            left: `calc(${left})`,
            top: `${BANK.top + BANK.answer - 1}em`,
            transformOrigin: "0 50%",
            ...fold({
              "--dx": `calc(${word} - (${left}))`,
              "--dy": `${CARD.top + CARD.options + CARD.option / 2 - BANK.top - BANK.answer}em`,
              "--size": 0.8 / FIELD.font,
              "--weight": 500,
            }),
          }}
        >
          <span className="font-semibold" style={{ fontSize: `${FIELD.font}em` }}>
            {ANSWER}
          </span>
        </div>
      </Act>
    </Act>
  );
}
