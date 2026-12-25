"use client";

import {
  ChatCircleTextIcon,
  CheckIcon,
  ExclamationMarkIcon,
  EyeIcon,
  PaperPlaneTiltIcon,
} from "@phosphor-icons/react/ssr";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";

import { CompanyLogo } from "@/components/company-logo";
import { Cursor } from "@/components/cursor";
import { cn } from "@/lib/cn";
import { brandfetchLogo } from "@/lib/job-logo";

import "./queue-scene.css";

/**
 * WorkIt Auto Apply's Queue as a product scene (KAN-1126): four jobs of the
 * app's queue, redrawn at marketing size with the window's own words, that
 * go from filling to submitted in one 16 s loop. After Calendly's scenes
 * (2026-12-21: one Rive file per scene, a white card of rows on a gradient
 * box, a pointer doing the one thing the scene is about), in HTML and CSS,
 * so the words stay text and the parts stay the app's. The Auto Apply
 * feature page shows it, in its `onDesktop` section (through
 * app/(landing)/features/animations.tsx); it was first on the signed-in
 * Desktop App tab, removed the same day, since /download sells the app
 * and the feature page explains the feature (2026-12-21).
 *
 * WHAT IT SHOWS is the window's Queue rows (apply-agent/window/src/
 * progress.tsx, `Tile`): a job's logo, role and company, its three steps
 * and its one button. A step's names and looks are `stepsOf` and `Dot`
 * there (STEPS below, one phase each), and the button is the row's act:
 * Watch while WorkIt fills or sends, Answer 1 Question in amber when the
 * form needs the student, Review and Submit in green once it is filled
 * (view.ts, `opensFor`). Change these with the window's, or the scene
 * shows a Queue the app has not got. The one word the window has not got
 * is Applied, the Tracker's stage, where a submitted form goes.
 *
 * THE STORY is the user's ask (2026-12-21: the first version only spun a
 * ring, and it ended mid-run): every job passes through every status, and
 * the loop ends with all four submitted. The student's pointer presses each
 * Review and Submit and the one question, since the app submits only what
 * the student approves (ADR 0006) and the page says so; never a form that
 * sends itself. The timeline is BEATS.
 *
 * HOW IT MOVES: a timer steps the frames (paused off screen and in a hidden
 * tab), and CSS transitions do every swap (queue-scene.css): each place
 * stacks the states it can take and shows one. The server draws the first
 * frame; with reduced motion the scene jumps to the last frame and holds.
 * Sized in em from the box's width, with its own layout in a narrow box.
 * Decoration: `aria-hidden`, with no heading, since the copy beside it says
 * what it shows.
 */

type Phase = "queued" | "filling" | "needs" | "ready" | "submitting" | "submitted";
type Look = "upcoming" | "working" | "needs" | "ready" | "sending" | "done";
type Step = { look: Look; label: string };

const up = (label: string): Step => ({ look: "upcoming", label });
const done = (label: string): Step => ({ look: "done", label });

/** Each phase's steps, as the window's `stepsOf` names them. */
const STEPS: Record<Phase, [Step, Step, Step]> = {
  queued: [up("Fill"), up("Review"), up("Submit")],
  filling: [{ look: "working", label: "Filling" }, up("Review"), up("Submit")],
  needs: [{ look: "needs", label: "Fill" }, up("Review"), up("Submit")],
  ready: [done("Filled"), { look: "ready", label: "Review" }, up("Submit")],
  submitting: [done("Filled"), done("Reviewed"), { look: "sending", label: "Submitting" }],
  submitted: [done("Filled"), done("Reviewed"), done("Submitted")],
};
const PHASES = Object.keys(STEPS) as Phase[];
const keyOf = (s: Step) => `${s.look} ${s.label}`;

/** Every state each step's place takes in the scene, stacked there. */
const VARIANTS = [0, 1, 2].map((i) =>
  PHASES.map((p) => STEPS[p][i]).filter(
    (s, n, all) => all.findIndex((o) => keyOf(o) === keyOf(s)) === n,
  ),
);

type Act = "watch" | "answer" | "review" | "applied";
const ACT: Record<Phase, Act | null> = {
  queued: null,
  filling: "watch",
  needs: "answer",
  ready: "review",
  submitting: "watch",
  submitted: "applied",
};

const ROWS = [
  { company: "Stripe", domain: "stripe.com", role: "Software Engineer Intern" },
  { company: "Figma", domain: "figma.com", role: "Product Design Intern" },
  { company: "Spotify", domain: "spotify.com", role: "Data Science Intern" },
  { company: "Nike", domain: "nike.com", role: "Data Analyst Intern" },
];

// --- The timeline -------------------------------------------------------

/** One frame: each row's phase, the row the pointer is on (null: away),
 *  whether it is over that row's button and pressing it, and whether the
 *  steps are faded for the reset. */
type Frame = { phases: Phase[]; at: number | null; over: boolean; down: boolean; fading: boolean };

const LOOP = 16;
const START: Phase[] = ["filling", "filling", "filling", "queued"];

/** The pointer moves to a row's button, presses it 0.6 s later, and lets go,
 *  which moves the row on. */
const press = (t: number, row: number, to: Phase): [number, (f: Frame) => void][] => [
  [
    t,
    (f) => {
      f.at = row;
      f.over = false;
    },
  ],
  [t + 0.4, (f) => void (f.over = true)],
  [t + 0.6, (f) => void (f.down = true)],
  [
    t + 0.75,
    (f) => {
      f.down = false;
      f.phases[row] = to;
    },
  ],
  // The button has gone.
  [t + 1, (f) => void (f.over = false)],
];
const set =
  (row: number, to: Phase) =>
  (f: Frame): void =>
    void (f.phases[row] = to);

/** Stripe, Figma and Spotify fill at once while Nike waits; each comes back
 *  for the student, who answers Figma's question and approves each one;
 *  all four end submitted, hold, fade and start again. */
const BEATS: [number, (f: Frame) => void][] = [
  [1.2, set(0, "ready")],
  [2.0, set(1, "needs")],
  ...press(2.4, 0, "submitting"),
  [3.4, set(3, "filling")],
  ...press(3.6, 1, "filling"),
  [5.0, set(0, "submitted")],
  [5.4, set(2, "ready")],
  ...press(5.8, 2, "submitting"),
  [7.0, set(1, "ready")],
  ...press(7.4, 1, "submitting"),
  [8.6, set(2, "submitted")],
  [9.0, set(3, "ready")],
  ...press(9.4, 3, "submitting"),
  [10.4, set(1, "submitted")],
  [11.6, set(3, "submitted")],
  [12.0, (f) => void (f.at = null)],
  [14.6, (f) => void (f.fading = true)],
  [15.2, (f) => void (f.phases = [...START])],
];

const FRAMES: { t: number; frame: Frame }[] = BEATS.reduce(
  (all, [t, change]) => {
    const last = all[all.length - 1].frame;
    const next = { ...last, phases: [...last.phases] };
    change(next);
    return [...all, { t, frame: next }];
  },
  [{ t: 0, frame: { phases: START, at: null, over: false, down: false, fading: false } as Frame }],
);
/** The finished frame: all four submitted, the pointer away. */
const FINISHED = FRAMES.findIndex(({ t }) => t === 12.0);

const frameAt = (t: number) => FRAMES.findLastIndex((f) => f.t <= t);

/** The frame to draw: steps through FRAMES in time while the scene is on
 *  screen and the tab is shown; the last frame, held, with reduced motion. */
function useFrame(root: React.RefObject<HTMLElement | null>): {
  frame: Frame;
  held: boolean;
} {
  const [index, setIndex] = useState(0);
  const [onScreen, setOnScreen] = useState(false);
  const [shown, setShown] = useState(true);
  const [still, setStill] = useState(false);
  const time = useRef(0);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const observer = new IntersectionObserver(([entry]) => setOnScreen(entry.isIntersecting));
    observer.observe(el);
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setStill(motion.matches);
    const tab = () => setShown(document.visibilityState === "visible");
    sync();
    tab();
    motion.addEventListener("change", sync);
    document.addEventListener("visibilitychange", tab);
    return () => {
      observer.disconnect();
      motion.removeEventListener("change", sync);
      document.removeEventListener("visibilitychange", tab);
    };
  }, [root]);

  const playing = onScreen && shown && !still;
  useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    const id = window.setInterval(() => {
      const now = performance.now();
      // A long gap (a frozen tab) moves the story on at most a quarter second.
      time.current = (time.current + Math.min(now - last, 250) / 1000) % LOOP;
      last = now;
      setIndex(frameAt(time.current));
    }, 50);
    return () => window.clearInterval(id);
  }, [playing]);

  return { frame: FRAMES[still ? FINISHED : index].frame, held: !playing };
}

// --- The parts ----------------------------------------------------------

/** A step's dot, as the window's `Dot` draws each look, in em. */
function Dot({ look }: { look: Look }) {
  const base = "grid size-[1.25em] place-items-center rounded-full";
  if (look === "done")
    return (
      <span className={cn(base, "bg-brand text-on-brand")}>
        <CheckIcon weight="bold" className="size-[0.75em]" />
      </span>
    );
  if (look === "needs")
    return (
      <span className={cn(base, "bg-warning-button text-ink ring-warning-tint ring-[0.25em]")}>
        <ExclamationMarkIcon weight="bold" className="size-[0.75em]" />
      </span>
    );
  if (look === "ready")
    return (
      <span
        className={cn(
          base,
          "border-positive-ink bg-panel ring-positive-tint border-[0.125em] border-dashed ring-[0.25em]",
        )}
      />
    );
  if (look === "working" || look === "sending")
    return (
      <span
        className={cn(
          base,
          "bg-panel relative ring-[0.25em]",
          look === "working" ? "ring-advanced-tint" : "ring-brand-tint",
        )}
      >
        <span
          className={cn(
            "absolute inset-0 animate-spin rounded-full border-[0.125em]",
            look === "working"
              ? "border-advanced/25 border-t-advanced"
              : "border-brand/25 border-t-brand",
          )}
        />
      </span>
    );
  return <span className={cn(base, "border-border-strong bg-panel border-[0.125em]")} />;
}

/** States share one grid cell, so swapping one for another moves nothing. */
const STACK = "grid [&>*]:[grid-area:1/1]";

/** Where a job stands: Fill, Review and Submit on one rail, as the window's
 *  `FormSteps`, each place holding every state it takes. */
function Steps({ phase }: { phase: Phase }) {
  const now = STEPS[phase];
  return (
    <ol className="qs-steps qs-fade grid w-[13em] shrink-0 grid-cols-3">
      {VARIANTS.map((states, i) => (
        <li key={i} className="flex flex-col items-center gap-[0.375em]">
          <span className={cn(STACK, "justify-items-center")}>
            {states.map((s) => (
              <span
                key={keyOf(s)}
                data-on={keyOf(s) === keyOf(now[i]) || undefined}
                className={cn(
                  "qs-word text-[0.75em] leading-none whitespace-nowrap",
                  s.look === "done"
                    ? "text-ink-muted"
                    : s.look === "upcoming"
                      ? "text-ink-meta"
                      : "text-ink font-semibold",
                )}
              >
                {s.label}
              </span>
            ))}
          </span>
          <span className="relative flex w-full justify-center">
            {/* The rail to the next step: grey, and purple once this step is done. */}
            {i < 2 && (
              <span className="bg-border-subtle absolute top-1/2 left-1/2 h-[0.125em] w-full -translate-y-1/2">
                <span
                  data-on={now[i].look === "done" || undefined}
                  className="qs-rail bg-brand/40 absolute inset-0 origin-left"
                />
              </span>
            )}
            <span className={cn(STACK, "relative")}>
              {states.map((s) => (
                <span
                  key={keyOf(s)}
                  data-on={keyOf(s) === keyOf(now[i]) || undefined}
                  className="qs-dot"
                >
                  <Dot look={s.look} />
                </span>
              ))}
            </span>
          </span>
        </li>
      ))}
    </ol>
  );
}

const ACTS: Record<Act, { icon: ReactNode; label: string; look: string }> = {
  watch: {
    icon: <EyeIcon className="size-[1.125em]" />,
    label: "Watch",
    look: "border-border-surface bg-panel text-ink border",
  },
  answer: {
    icon: <ChatCircleTextIcon weight="bold" className="size-[1.125em]" />,
    label: "Answer 1 Question",
    look: "bg-warning-button text-ink font-semibold",
  },
  review: {
    icon: <PaperPlaneTiltIcon weight="bold" className="size-[1.125em]" />,
    label: "Review and Submit",
    look: "bg-positive-ink text-on-brand font-semibold",
  },
  applied: {
    icon: <CheckIcon weight="bold" className="size-[1.125em]" />,
    label: "Applied",
    look: "bg-brand-tint text-brand-ink font-semibold",
  },
};

/** The row's one button, as the window's `Tile` draws it, every one stacked
 *  so the column keeps the widest's width. */
function Acts({ phase, pressed }: { phase: Phase; pressed: boolean }) {
  return (
    <span className={cn(STACK, "qs-acts qs-fade shrink-0 justify-items-end")}>
      {(Object.keys(ACTS) as Act[]).map((act) => {
        const { icon, label, look } = ACTS[act];
        const on = ACT[phase] === act;
        return (
          <span
            key={act}
            data-act
            data-on={on || undefined}
            data-pressed={(on && pressed) || undefined}
            className={cn(
              "qs-act flex h-[2.25em] items-center justify-center gap-[0.375em] rounded-[0.5em] px-[0.75em] whitespace-nowrap",
              act === "applied" && "rounded-full",
              look,
            )}
          >
            {icon}
            <span className="qs-label text-[0.8125em]">{label}</span>
          </span>
        );
      })}
    </span>
  );
}

/** The student's pointer: an arrow on its way, a hand over a button. */
function Pointer({ over, down, shown }: { over: boolean; down: boolean; shown: boolean }) {
  return (
    <span data-shown={shown || undefined} data-down={down || undefined} className="qs-pointer">
      <Cursor shape={over ? "hand" : "arrow"} className="text-[0.9em]" />
    </span>
  );
}

// --- The scene ----------------------------------------------------------

/** The scene, sized by its parent's width: give it a box. */
export function QueueScene({ className }: { className?: string }) {
  const root = useRef<HTMLDivElement>(null);
  const card = useRef<HTMLDivElement>(null);
  const pointer = useRef<HTMLSpanElement>(null);
  const rows = useRef<(HTMLLIElement | null)[]>([]);
  const { frame, held } = useFrame(root);

  // The pointer goes to the shown button of its row, or rests below the
  // card's right corner; measured, so it finds the button in either layout.
  const at = frame.at;
  useLayoutEffect(() => {
    const place = () => {
      const box = card.current?.getBoundingClientRect();
      const el = pointer.current;
      if (!box || !el) return;
      const row = at == null ? null : rows.current[at];
      const button = row?.querySelector<HTMLElement>("[data-act][data-on]");
      const r = button?.getBoundingClientRect();
      const x = r ? r.left - box.left + r.width * 0.55 : box.width * 0.9;
      const y = r ? r.top - box.top + r.height * 0.55 : box.height + 16;
      el.style.setProperty("--x", `${x}px`);
      el.style.setProperty("--y", `${y}px`);
    };
    place();
    const observer = new ResizeObserver(place);
    if (card.current) observer.observe(card.current);
    return () => observer.disconnect();
  }, [at]);

  return (
    <div
      ref={root}
      data-paused={held || undefined}
      className={cn("qs w-full select-none", className)}
    >
      <div
        ref={card}
        aria-hidden
        className="qs-card bg-panel relative mx-auto max-w-full rounded-[1.25em] p-[1em] shadow-[0_0_0_0.4em_rgb(255_255_255/0.45),0_1.5em_3em_-1em_rgb(15_23_42/0.22)]"
      >
        <ul data-fading={frame.fading || undefined} className="qs-list grid gap-[0.5em]">
          {ROWS.map((row, i) => (
            <li
              key={row.company}
              ref={(el) => void (rows.current[i] = el)}
              className="qs-row border-border-surface flex items-center gap-[0.75em] rounded-[0.75em] border px-[0.875em] py-[0.625em]"
            >
              <CompanyLogo
                name={row.company}
                src={brandfetchLogo(row.domain)}
                className="size-[2.25em] shrink-0 rounded-[0.5em]"
              />
              <span className="qs-job min-w-0 flex-1">
                <span className="text-ink block truncate text-[0.9375em] leading-snug font-medium">
                  {row.role}
                </span>
                <span className="text-ink-meta block truncate text-[0.75em] leading-snug">
                  {row.company}
                </span>
              </span>
              <Steps phase={frame.phases[i]} />
              <Acts phase={frame.phases[i]} pressed={frame.at === i && frame.down} />
            </li>
          ))}
        </ul>
        <span ref={pointer} className="qs-pointer-track">
          <Pointer over={frame.over} down={frame.down} shown={frame.at != null && !frame.fading} />
        </span>
      </div>
    </div>
  );
}
