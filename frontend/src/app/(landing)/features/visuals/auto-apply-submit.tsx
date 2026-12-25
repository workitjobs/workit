import { CheckIcon, FilePdfIcon, LockSimpleIcon, UserIcon } from "@phosphor-icons/react/ssr";
import type { CSSProperties, ReactNode } from "react";

import { Logo } from "@/components/logo";
import { cn } from "@/lib/cn";
import { phoneText } from "@/lib/profile-links";

import { FaviconLogo } from "../../favicon-logo";
import { autoApplyFeature, candidate, matchingFeature } from "../../feature-data";
import "./auto-apply.css";
import { BOX, JobHead, when } from "./auto-apply-fill";
import { Act, LIFTED, Pointer, Scene } from "./scene";

/** When each thing happens, in seconds: the student's own Submit, then the one
 *  they leave to WorkIt. */
const T = {
  /** The student presses the company's Submit. */
  submit: 2.4,
  /** WorkIt's card comes up over the other form. */
  asks: 3.9,
  approve: 6.2,
  /** The card goes, and WorkIt presses that form's Submit. */
  clears: 7.7,
  sends: 8.45,
};
/** From a press on Submit to the company's own thanks: longer for WorkIt's
 *  press, which has no pointer to show it. From there to the word Submitted:
 *  WorkIt waits for the site to confirm it. */
const THANKS = [0.45, 0.85];
const SAID = 0.45;

const fields = autoApplyFeature.sections.flatMap((section) => section.fields);
const detail = (id: string) => fields.find((field) => field.id === id)!.value;
const [first, last] = candidate.name.split(" ");
const phone = phoneText(detail("phone"));
const resume = `${first}_${last}.pdf`;
const duolingo = matchingFeature.jobs.find((job) => job.company === "Duolingo")!;

/** `half`: it shares its line. `more`: only where a window is tall. */
type Ask = { label: string; value: string; file?: boolean; half?: boolean; more?: boolean };

/** Two of the applications the second picture left ready to submit, each as
 *  its hiring system asks, names its button and says thanks. */
const JOBS = [
  {
    ...duolingo,
    site: "job-boards.greenhouse.io/duolingo",
    line: "Apply for this job",
    submit: "Submit application",
    shape: "rounded-full",
    thanks: "Thank you for applying.",
    asks: [
      { label: "First Name", value: first, half: true, more: true },
      { label: "Last Name", value: last, half: true, more: true },
      { label: "Email", value: detail("email") },
      { label: "Phone", value: phone, more: true },
      { label: "Resume/CV", value: resume, file: true },
    ] as Ask[],
  },
  {
    company: "AllTrails",
    title: "Software Engineer Intern",
    domain: "alltrails.com",
    site: "jobs.lever.co/alltrails",
    line: "Submit your application",
    submit: "SUBMIT APPLICATION",
    shape: "rounded-[0.25em]",
    thanks: "Application submitted!",
    asks: [
      { label: "Resume/CV", value: resume, file: true },
      { label: "Full name", value: candidate.name, more: true },
      { label: "Email", value: detail("email") },
      { label: "Phone", value: phone, more: true },
    ] as Ask[],
  },
];

/** What WorkIt for Mac says it checked (apply-agent/window/src/view.ts,
 *  `checks`). */
const CHECKS = [
  "Every question answered",
  "Checked against your WorkIt profile",
  "Resume attached",
];

/** A place in a window, in its own em: a measure from auto-apply.css and some
 *  more. */
const y = (measure: string, more = 0) => `calc((var(--${measure}) + ${more}) * 1em)`;

/**
 * Submit it yourself, or let WorkIt (2026-12-24). Two forms stand filled. The
 * student reads one down and presses the company's own Submit. Over the other
 * comes WorkIt's card: they press Approve and submit, the pointer goes, and
 * WorkIt presses that same button on that form. Each company says thanks, and
 * both stand as Submitted, with who pressed it.
 *
 * Side by side where the box is wide, one over the other where it is not.
 *
 * It was the foot of one form with the pointer on its Submit, which told only
 * the first half of the title.
 */
export function SubmitVisual() {
  return (
    <Scene>
      <div className="apply-either absolute inset-x-0 h-[30em]">
        <Application i={0} sent={T.submit} />
        <Application i={1} sent={T.sends} />
        <Student />
      </div>
    </Scene>
  );
}

function Student() {
  const e = (n: number | string) => `${n} * var(--e)`;
  const own = (x: number | string, measure: string, more: number) => ({
    x: `calc(var(--left) + ${e(x)})`,
    y: `calc(var(--top) + (var(--${measure}) + ${more}) * var(--e))`,
  });
  const other = (x: number, measure: string, more: number) => ({
    x: `calc(var(--left) + var(--x2) + ${e(x)})`,
    y: `calc(var(--top) + var(--y2) + (var(--${measure}) + ${more}) * var(--e))`,
  });
  return (
    <Act leave at={T.approve + 0.12} length={0.15} className="absolute inset-0 z-20">
      <Pointer
        stops={[
          { ...own(11.5, "asks", 0.4), at: 0.2 },
          { ...own(10.5, "submit", -1.2), at: 0.45, leg: 1.1 },
          { ...own(5.2, "submit", 1.8), at: T.submit - 0.6, leg: 0.6, press: true, over: "hand" },
          { ...own("var(--rest)", "submit", 1), at: T.submit + 0.75, leg: 0.6 },
          {
            ...other(6.8, "approve", 1.85),
            at: T.approve - 0.85,
            leg: 0.85,
            press: true,
            over: "hand",
          },
        ]}
      />
    </Act>
  );
}

/** One company's window, from its filled form to its thanks. */
function Application({ i, sent }: { i: number; sent: number }) {
  const job = JOBS[i];
  const thanks = sent + THANKS[i];
  return (
    <div
      className="absolute w-(--col) text-[length:var(--e)]"
      style={{
        left: i ? "calc(var(--left) + var(--x2))" : "var(--left)",
        top: i ? "calc(var(--top) + var(--y2))" : "var(--top)",
        height: "calc(var(--tall) * var(--e))",
      }}
    >
      <div className="absolute inset-0 overflow-hidden rounded-[1.1em] bg-white shadow-(--pipe-lift)">
        <Bar {...job} />
        <Status mine={!i} said={thanks + SAID} />
        <Act leave at={thanks - 0.15} length={0.15} className="absolute inset-0">
          <div className="absolute inset-x-0 bottom-0" style={{ top: y("page") }}>
            <JobHead {...job} />
          </div>
          <div
            className="apply-asks absolute inset-x-[1em] grid gap-x-[0.7em] gap-y-[0.45em]"
            style={{ top: y("asks") }}
          >
            {job.asks.map((ask) => (
              <Field key={ask.label} {...ask} />
            ))}
          </div>
          <Submit shape={job.shape} at={sent} ours={!!i}>
            {job.submit}
          </Submit>
        </Act>
        <Thanks at={thanks} {...job} />
      </div>
      {i > 0 && <Approval />}
    </div>
  );
}

/** The window's tab, and its address where it has the height. */
function Bar({ company, domain, site }: { company: string; domain: string; site: string }) {
  return (
    <>
      <div className="absolute inset-x-0 top-0 h-[2.3em] bg-slate-200/80">
        <span className="absolute bottom-0 left-[0.5em] flex h-[1.95em] items-center gap-[0.3em] rounded-t-[0.6em] bg-white pr-[0.9em] pl-[0.4em]">
          <FaviconLogo domain={domain} className="size-[1.6em] bg-transparent shadow-none" />
          <span className="text-[0.74em] font-medium">{company}</span>
        </span>
      </div>
      <span className="apply-site text-ink-meta absolute inset-x-[0.6em] top-[2.65em] h-[1.4em] items-center gap-[0.35em] rounded-full bg-slate-100 px-[0.7em]">
        <LockSimpleIcon weight="fill" className="size-[0.65em] shrink-0" />
        <span className="truncate text-[0.66em]">{site}</span>
      </span>
    </>
  );
}

const PILL = "flex h-[1.65em] items-center gap-[0.35em] rounded-full whitespace-nowrap";
const Word = ({ children }: { children: string }) => (
  <span className="text-[0.7em] font-semibold">{children}</span>
);

/** The queue's own words for the job (auto-apply/queue-table.tsx,
 *  `TAB_STATUS`; Submitting is WorkIt for Mac's), on the window's bar. The
 *  last says who pressed Submit: the student, or WorkIt. */
function Status({ mine, said }: { mine: boolean; said: number }) {
  const place = "absolute top-[0.33em] right-[0.5em]";
  const starts = T.approve + 0.2;
  return (
    <>
      {/* WorkIt's card says the same words as it comes, so the label goes. */}
      <Act leave at={mine ? said : T.asks + 0.15} length={0.2} className={place}>
        <span className={cn(PILL, "bg-positive-tint text-positive-ink px-[0.65em]")}>
          <CheckIcon weight="bold" className="size-[0.8em]" />
          <Word>Ready to Submit</Word>
        </span>
      </Act>
      {!mine && (
        <Act leave at={said} length={0.12} className={place}>
          <Act at={starts} length={0.3} from="scale(0.7)" className="apply-spring">
            <span className={cn(PILL, "bg-brand-tint text-brand px-[0.65em]")}>
              <span
                className="apply-turn border-brand/25 border-t-brand size-[0.85em] rounded-full border-[0.15em]"
                style={when(starts, said - starts, { "--turns": 3 })}
              />
              <Word>Submitting</Word>
            </span>
          </Act>
        </Act>
      )}
      <Act at={said + 0.1} length={0.4} from="scale(0.7)" className={cn(place, "apply-spring")}>
        <span className={cn(PILL, "bg-brand-tint text-brand pr-[0.7em] pl-[0.2em]")}>
          <span className="bg-brand grid size-[1.25em] place-items-center rounded-full text-white">
            {mine ? (
              <UserIcon className="size-[0.85em]" />
            ) : (
              <Logo size="mark" decorative className="h-[0.62em] [&_g]:text-white" />
            )}
          </span>
          <Word>Submitted</Word>
        </span>
      </Act>
    </>
  );
}

function Field({ label, value, file, half, more }: Ask) {
  return (
    <div className={cn(!half && "apply-whole", more && "apply-more")}>
      <p className="text-ink-muted flex h-[1.1em] items-start">
        <span className="text-[0.66em] leading-[1.3] font-medium whitespace-nowrap">{label}</span>
      </p>
      <span className={cn(BOX, "flex h-[1.85em] items-center gap-[0.35em] px-[0.55em]")}>
        {file && <FilePdfIcon className="text-danger size-[1em] shrink-0" />}
        <span className="truncate text-[0.74em]">{value}</span>
      </span>
    </div>
  );
}

/** The company's own button. It gives under a press; WorkIt's press rings it
 *  in Auto Apply's gold, with no pointer near. */
function Submit({
  shape,
  at,
  ours,
  children,
}: {
  shape: string;
  at: number;
  ours: boolean;
  children: string;
}) {
  return (
    <span className="absolute left-[1em] h-[2.1em]" style={{ top: y("submit") }}>
      {ours && (
        <>
          <span className={cn("apply-halo absolute inset-0", shape)} style={when(at + 0.1, 0.75)} />
          <span
            className={cn(
              "apply-glow absolute inset-0",
              shape,
              "shadow-[0_0_0_0.2em_var(--color-gold)]",
            )}
            style={when(at - 0.05, 1)}
          />
        </>
      )}
      <span
        className={cn("apply-give bg-ink flex h-full items-center px-[1.1em] text-white", shape)}
        style={when(at, 0.45)}
      >
        <span
          className={cn(
            "font-semibold whitespace-nowrap",
            children === children.toUpperCase() ? "text-[0.64em]" : "text-[0.74em]",
          )}
        >
          {children}
        </span>
      </span>
    </span>
  );
}

/** The company's own page once the form has gone in. */
function Thanks({
  at,
  domain,
  thanks,
  title,
}: {
  at: number;
  domain: string;
  thanks: string;
  title: string;
}) {
  return (
    <div
      className="absolute inset-x-0 bottom-0 flex flex-col items-center justify-center text-center"
      style={{ top: y("page") }}
    >
      <Act
        at={at}
        length={0.4}
        from="translateY(1em) scale(0.9)"
        className="apply-spring apply-thanks-logo relative"
      >
        <FaviconLogo domain={domain} className="size-[4em] rounded-[1em]" />
        <Act
          at={at + 0.18}
          length={0.35}
          from="scale(0.3)"
          className="apply-spring bg-positive absolute -right-[0.55em] -bottom-[0.45em] grid size-[1.7em] place-items-center rounded-full text-white shadow-[0_0_0_0.2em_white]"
        >
          <CheckIcon weight="bold" className="size-[1em]" />
        </Act>
      </Act>
      <Act
        at={at + 0.06}
        length={0.35}
        from="translateY(0.6em)"
        className="apply-thanks mt-[1.1em]"
      >
        <p className="leading-[1.3]">
          <span className="text-[1.12em] font-semibold">{thanks}</span>
        </p>
        <p className="text-ink-meta leading-[1.4]">
          <span className="text-[0.76em]">{title}</span>
        </p>
      </Act>
    </div>
  );
}

/** WorkIt for Mac's Submit card (apply-agent/window/src/cards.tsx, `Submit`
 *  and `Decide`), over the form it is about. Its buttons give way to the
 *  app's own line while it submits, then the card drops out of the box. */
function Approval() {
  const pressed = T.approve + 0.12;
  return (
    <div
      className="apply-away absolute inset-x-[0.4em] bottom-[0.45em]"
      style={{ top: y("card"), ...when(T.clears, 0.5) }}
    >
      <Act
        shown
        at={T.asks}
        length={0.75}
        from="translateY(26em)"
        className={cn(LIFTED, "apply-rise inset-0")}
      >
        <p className="absolute top-[0.8em] left-[0.95em] flex h-[1.6em] items-center gap-[0.45em]">
          <Logo size="mark" decorative className="text-brand h-[0.95em]" />
          <span className="text-[1.02em] font-semibold">Ready to submit</span>
        </p>
        <ul className="absolute left-[0.95em]" style={{ top: y("checks") }}>
          {CHECKS.map((line, i) => (
            <li
              key={line}
              className="text-ink-muted flex items-center gap-[0.45em]"
              style={{ height: y("line") }}
            >
              <Act
                at={T.asks + 0.55 + i * 0.16}
                length={0.3}
                from="scale(0.3)"
                className="apply-spring bg-positive-tint text-positive-ink grid size-[1.2em] place-items-center rounded-full"
              >
                <CheckIcon weight="bold" className="size-[0.75em]" />
              </Act>
              <span className="text-[0.72em] whitespace-nowrap">{line}</span>
            </li>
          ))}
        </ul>
        <div className="absolute inset-x-[0.95em]" style={{ top: y("act") }}>
          <Act leave at={pressed} length={0.15} className="apply-decide">
            <Press at={T.approve}>Approve and submit</Press>
            <span className="border-border-surface flex h-[2.2em] items-center rounded-[0.6em] border bg-white px-[1em]">
              <span className="text-[0.76em] font-medium whitespace-nowrap">Review form</span>
            </span>
          </Act>
          <Act leave at={T.clears + 0.6} length={0} className="absolute inset-x-0 top-[0.2em]">
            <Act at={pressed + 0.1} length={0.25} from="translateY(0.4em)">
              <p className="text-ink-muted flex leading-[1.4]">
                <span className="text-[0.76em] font-medium text-pretty">
                  Submitting. We’ll mark it applied once the job site confirms it.
                </span>
              </p>
            </Act>
          </Act>
        </div>
      </Act>
    </div>
  );
}

function Press({ at, children }: { at: number; children: ReactNode }) {
  return (
    <span
      className="apply-give bg-brand flex h-[2.2em] items-center rounded-[0.6em] px-[1em] text-white"
      style={when(at, 0.4) as CSSProperties}
    >
      <span className="text-[0.76em] font-semibold whitespace-nowrap">{children}</span>
    </span>
  );
}
