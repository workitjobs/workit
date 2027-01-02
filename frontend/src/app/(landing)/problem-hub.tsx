"use client";

import {
  BrowsersIcon,
  ChatSlashIcon,
  FilesIcon,
  PencilSimpleLineIcon,
  RepeatIcon,
  TableIcon,
} from "@phosphor-icons/react/ssr";
import {
  useEffect,
  useId,
  useRef,
  useState,
  useSyncExternalStore,
  type CSSProperties,
  type ReactNode,
} from "react";

import { cn } from "@/lib/cn";

import { useArrived, useLoopsHeld } from "./hooks";
import { BEFORE_WORKIT, StudioBox, studioGround, TYPE } from "./layout-parts";

type Scene = "boards" | "resumes" | "forms" | "question" | "tracker" | "replies";
type Problem = { scene: Scene; title: string; body: string };

/** Each problem's glyph: the thing it is about (the user's picks,
 *  2026-11-20). The first is two browser windows, many sites open at once
 *  (the user's pick of nine, 2026-11-21): it was a folded map, which read
 *  as tidy where the card is about a mess. The third is the repeat
 *  arrows (the user's pick of seven the same day; it was two stacked
 *  squares, the copy glyph). The fourth is a pencil on a line (the
 *  user's pick of seven; it was an hourglass). The sixth is a message
 *  struck through (the user's pick of seven; it was Phosphor's envelope
 *  with its cross set on the corner, two glyphs put together by hand,
 *  since the library has no rejected letter). All six are single Phosphor
 *  glyphs now. */
const ICONS = {
  boards: BrowsersIcon,
  resumes: FilesIcon,
  forms: RepeatIcon,
  question: PencilSimpleLineIcon,
  tracker: TableIcon,
  replies: ChatSlashIcon,
};

/** How long each row stays open before the next one opens, in ms: as long
 *  as its picture takes to say its piece. A picture that loops (the
 *  browser's four tabs, the three forms, the resume's three rewrites)
 *  makes one pass in its row's turn, so the hub has one speed
 *  (`--board-loop`, landing.css). The forms take longest: each of three is
 *  uploaded to, typed into and answered, four seconds a form. All six were
 *  8 s until 2026-11-23. */
const TURNS: Record<Scene, number> = {
  boards: 8000,
  resumes: 9000,
  forms: 12000,
  question: 8500,
  tracker: 6500,
  replies: 8000,
};

/** Where the list stands beside the picture, and the rows take turns. */
const WIDE = "(min-width: 64rem)";
const watchWide = (onChange: () => void) => {
  const query = window.matchMedia(WIDE);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
};

/**
 * The problems hub (problems.tsx, KAN-923): the six problems of a search in
 * one list, in the order a search meets them, beside one large picture of
 * the open one (the user's call, 2026-12-24). Only the open row shows its
 * line; a rule fills along its foot over its turn (`TURNS`, `.row-fill` in
 * landing.css), and when it is full the next row opens, round again after
 * the sixth. It is the product sections' row (product-accordion.tsx), so a
 * visitor learns it once; the picture is wide where theirs is square, and
 * the heading stands over both.
 *
 * **What it replaced**: three cards on each side of the picture, on a grey
 * band, with a darker grey stage under a dot grid. The eye went left,
 * centre and right, and the open card jumped across the section at the
 * fourth. Three greys a tenth apart read as washed out. The open card had a
 * fill, a shadow, an ink tile, a track and a hairline drawn round it, which
 * read as a loading spinner. Now one colour, one box, one line.
 *
 * **What holds the timer** (the user's catches). It plays while the hub is
 * well on screen, the tab is shown, and neither the mouse nor the
 * keyboard's focus is on the open row (a reader there is reading it). On
 * any other row, or beside the list, it goes on: the hold was once on the
 * whole list, so a mouse nowhere near the open row stopped it. Only focus
 * the keyboard put there holds it (`:focus-visible`): a clicked button
 * keeps focus after the pointer has gone, and the turn never started
 * again. **A click opens a row and the turns go on from it**, its line
 * filled again from empty: stopped for good on a click, the timer vanished
 * and read as broken. A click, a tap or Enter opens a row, never a hover:
 * the picture changed under a passing pointer.
 *
 * **The mouse holds the line and never the picture**: held with it, the
 * browser's pages stopped half way through a slide, and the reader saw a
 * cut-off page. `data-held` stops a looping picture only while nobody sees
 * the hub. A looping picture makes one pass a turn (`--board-loop`).
 *
 * **From lg up only.** Below it the picture stands over the list and
 * nothing turns: a row that opened by itself would move the rest under the
 * reader's thumb. There, and with reduced motion, the open row's line is
 * simply full.
 *
 * Each picture plays once as it shows: the stage carries `data-arrived` as
 * `Arrive` does, "false" until it is well on screen and again for two
 * frames after a switch, so the new picture mounts in its waiting pose and
 * then plays (the `.journey-*` classes); it also mounts afresh once
 * hydrated (its key reads `mounted`). No attribute in the server's HTML, so
 * the first picture shows finished without script.
 *
 * **The list and the picture are one height** from lg up: the rows share
 * out the spare room, so the list's first and last rules stand level with
 * the box's edges. Every line is held to two lines of room (`2lh`), so the
 * list never grows or shrinks as it turns. The box is
 * `clamp(24rem, 100svh - 20rem, 30rem)` tall: what a screen has left under
 * the header, the heading and its line. Change it and the picture's sizes
 * (`.problem-window` in landing.css) together.
 */
export function ProblemHub({
  problems,
  scenes,
}: {
  problems: readonly Problem[];
  scenes: readonly ReactNode[];
}) {
  const [at, setAt] = useState(0);
  const [hold, setHold] = useState(false);
  const stageRef = useRef<HTMLDivElement>(null);
  const mounted = useSyncExternalStore(
    noSubscribe,
    () => true,
    () => false,
  );
  const arrived = useArrived(stageRef, mounted);
  const id = useId();

  // Counts the reader's own picks, so a click starts that row's turn (its
  // line and its picture) again from the start, even on the open row.
  const [picks, setPicks] = useState(0);
  const [inView, setInView] = useState(false);
  // The row under the mouse, and the one with the keyboard's focus.
  const [hovered, setHovered] = useState<number | null>(null);
  const [focused, setFocused] = useState<number | null>(null);
  const hidden = useLoopsHeld();
  const rootRef = useRef<HTMLDivElement>(null);
  const turning = useSyncExternalStore(
    watchWide,
    () => window.matchMedia(WIDE).matches,
    () => false,
  );

  // The turns run only while the hub is well on screen.
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const observer = new IntersectionObserver(([entry]) => setInView(entry.isIntersecting), {
      threshold: 0.35,
    });
    observer.observe(root);
    return () => observer.disconnect();
  }, []);

  const turn = TURNS[problems[at].scene];
  const resting = hovered === at || focused === at;
  // The picture plays while the hub is seen; the line waits for a reader too.
  const showing = inView && arrived && !hold && !hidden;
  const playing = showing && !resting;
  const turnKey = `${at}:${picks}`;

  const openRow = (i: number) => {
    setHold(true);
    setAt(i);
    // Two frames: the new picture paints once in its waiting pose, then plays.
    requestAnimationFrame(() => requestAnimationFrame(() => setHold(false)));
  };
  const pick = (i: number) => {
    setPicks((count) => count + 1);
    openRow(i);
  };

  return (
    <div
      ref={rootRef}
      className="grid gap-y-6 lg:grid-cols-[20rem_minmax(0,1fr)] lg:gap-x-10 xl:grid-cols-[22rem_minmax(0,1fr)] xl:gap-x-16 2xl:grid-cols-[26rem_minmax(0,1fr)] 2xl:gap-x-20"
    >
      <ol className="flex flex-col">
        {problems.map((problem, i) => {
          const open = i === at;
          const bodyId = `${id}-problem-${i}`;
          const Icon = ICONS[problem.scene];
          return (
            <li
              key={problem.title}
              className="relative flex grow flex-col justify-center border-b border-slate-900/10 first:border-t"
              // A mouse only: a touch leaves no pointer behind.
              onPointerEnter={(event) => event.pointerType === "mouse" && setHovered(i)}
              onPointerLeave={() => setHovered((row) => (row === i ? null : row))}
            >
              <h3>
                <button
                  type="button"
                  aria-expanded={open}
                  aria-controls={bodyId}
                  onClick={() => pick(i)}
                  onFocus={(event) => event.target.matches(":focus-visible") && setFocused(i)}
                  onBlur={() => setFocused((row) => (row === i ? null : row))}
                  className={cn(
                    TYPE.item,
                    "flex w-full items-center gap-3 py-3.5 text-left transition-colors",
                    // A closed row is its button to its edges (`after:`).
                    open ? "text-ink" : "text-ink-meta hover:text-ink after:absolute after:inset-0",
                  )}
                >
                  <Icon aria-hidden="true" className="size-5 shrink-0" />
                  {problem.title}
                </button>
              </h3>
              {/* The open row's line, its height eased open; a closed one is
                  inert, so assistive technology skips it. */}
              <div
                id={bodyId}
                inert={!open}
                className={cn(
                  "grid transition-[grid-template-rows,opacity] duration-300 ease-out motion-reduce:transition-none",
                  open ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0",
                )}
              >
                <div className="overflow-hidden">
                  <p className="text-ink-meta mb-4 min-h-[2lh] pl-8 text-pretty md:min-h-0 lg:min-h-[2lh]">
                    {problem.body}
                  </p>
                </div>
              </div>
              {/* The open row's turn. Keyed by it, so each fills from empty. */}
              {open && (
                <span
                  key={turnKey}
                  aria-hidden="true"
                  className={cn(
                    "bg-ink absolute inset-x-0 -bottom-px h-0.5 origin-left",
                    turning && "row-fill",
                  )}
                  style={
                    turning
                      ? {
                          animationDuration: `${turn}ms`,
                          animationPlayState: playing ? "running" : "paused",
                        }
                      : undefined
                  }
                  onAnimationEnd={() => openRow((at + 1) % problems.length)}
                />
              )}
            </li>
          );
        })}
      </ol>
      <StudioBox
        ground={studioGround({ glow: BEFORE_WORKIT })}
        className="order-first h-[22rem] md:h-[27rem] lg:order-none lg:h-auto lg:min-h-[clamp(24rem,calc(100svh-20rem),36rem)]"
      >
        <div
          ref={stageRef}
          data-arrived={mounted ? String(arrived && !hold) : undefined}
          data-held={(turning && !showing) || undefined}
          style={turning ? ({ "--board-loop": `${turn}ms` } as CSSProperties) : undefined}
          className="absolute inset-0"
        >
          {/* Keyed by `mounted` too: the picture mounts afresh once hydrated,
              so a transition the server's HTML would skip plays when seen. */}
          <div key={mounted ? turnKey : "server"} className="absolute inset-0">
            {scenes[at]}
          </div>
        </div>
      </StudioBox>
    </div>
  );
}

const noSubscribe = () => () => {};
