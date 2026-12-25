import type { CSSProperties, ReactNode } from "react";

import { Cursor, type CursorShape } from "@/components/cursor";
import { cn } from "@/lib/cn";

/**
 * A product picture that fills its box, plays and loops (2026-12-24, the
 * user: the still pictures "look too generic", and showed no tools). It is
 * drawn on a 30 × 30em canvas whose em comes from the box's height
 * (`.tool-stage` in landing.css; a wider box is room beside it), so it is one picture at every size and
 * its words stay sharp.
 *
 * **Drawn finished.** Every piece's own place and look are the last frame;
 * `Act` says where a piece comes from. So the server's HTML, a browser
 * without script and reduced motion all show the finished picture, and
 * nothing has to be undone. It plays when its box says so (`data-play`, the
 * home page's open row or the feature page's panel as it arrives), rests on
 * its last frame, and starts again (`useReplay`, hooks.ts). A scene is as
 * long as its story needs, 6 to 16 seconds, and its section's `turn` keeps
 * its row open for it.
 */
export function Scene({ children }: { children: ReactNode }) {
  return (
    <div aria-hidden="true" className="tool-scene">
      <div className="tool-stage">{children}</div>
    </div>
  );
}

/** One piece's move: it starts `from` a transform, `at` a second of the
 *  scene, and takes `length`. It fades in as it comes unless it is `shown`
 *  from the start. `leave` is a piece that goes: it is not in the finished
 *  picture. */
export function Act({
  at,
  length = 0.35,
  from = "none",
  shown,
  leave,
  className,
  style,
  children,
}: {
  at: number;
  length?: number;
  from?: string;
  shown?: boolean;
  leave?: boolean;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
}) {
  return (
    <div
      className={cn(leave ? "act act-leave" : "act", className)}
      style={
        {
          "--at": `${at}s`,
          "--for": `${length}s`,
          "--from": from,
          "--hide": shown ? 1 : 0,
          ...style,
        } as CSSProperties
      }
    >
      {children}
    </div>
  );
}

/** A piece that comes and goes: there `from` one second `to` another, and not
 *  in the finished picture. */
export function During({
  from,
  to,
  className,
  children,
}: {
  from: number;
  to: number;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <Act leave at={to} length={0.2} className={className}>
      <Act at={from} length={0.2} className="h-full">
        {children}
      </Act>
    </Act>
  );
}

/** A piece that moves more than once, each step `from` where it was. Each is
 *  a wrapper, so the steps add up and it ends in its own place. */
export function Moves({
  steps,
  className,
  children,
}: {
  steps: { at: number; from: string; length?: number }[];
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={className}>
      {steps.reduceRight<ReactNode>(
        (inner, step) => (
          <Act shown at={step.at} length={step.length ?? 0.3} from={step.from}>
            {inner}
          </Act>
        ),
        children,
      )}
    </div>
  );
}

/** Words typed letter by letter, from `at`. */
export function Typed({
  at,
  each = 0.022,
  children,
}: {
  at: number;
  /** Seconds for each letter. */
  each?: number;
  children: string;
}) {
  return (
    <span
      className="act-type inline-block"
      style={
        {
          "--at": `${at}s`,
          "--for": `${children.length * each}s`,
          "--steps": children.length,
        } as CSSProperties
      }
    >
      {children}
    </span>
  );
}

/** What a piece becomes, laid over what it was, in one cell: `after` is
 *  opaque and covers `before`. */
export function Change({
  at,
  before,
  after,
  className,
}: {
  at: number;
  before: ReactNode;
  after: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("grid *:[grid-area:1/1]", className)}>
      {before}
      <Act at={at} length={0.25} className="grid">
        {after}
      </Act>
    </div>
  );
}

/** `x` and `y` in em, or a CSS length for a place that moves with the box. */
type Stop = {
  x: number | string;
  y: number | string;
  /** When the pointer leaves for it. */
  at: number;
  /** How long the way there takes, when not the pointer's own `leg`. */
  leg?: number;
  /** Something is dragged there. */
  drag?: boolean;
  /** Pressed on arrival, or at this second. */
  press?: boolean | number;
  /** The cursor's shape there: what it is over. */
  over?: CursorShape;
  /** Its shape once the press has taken that away. */
  then?: CursorShape;
};
const len = (n: number | string) => (typeof n === "number" ? `${n}em` : n);

/** Each shape the cursor takes, and when, as a computer's own would: an arrow
 *  on its way, the stop's own as it gets there, a closed hand while it drags.
 *  Over text it stays a text cursor from one line to the next. */
function shapesOf(stops: Stop[], leg: number) {
  const shapes = [{ shape: stops[0].over ?? "arrow", from: stops[0].at }];
  const take = (shape: CursorShape, from: number) => {
    if (shapes[shapes.length - 1].shape !== shape) shapes.push({ shape, from });
  };
  for (const stop of stops.slice(1)) {
    const took = stop.leg ?? leg;
    const over = stop.over ?? "arrow";
    if (stop.drag) take("grabbing", stop.at - 0.15);
    else if (over !== "text" || shapes[shapes.length - 1].shape !== "text")
      take("arrow", stop.at + 0.05);
    take(over, stop.at + took * (stop.drag ? 1.05 : 0.55));
    if (stop.then) take(stop.then, pressedAt(stop, leg) + 0.35);
  }
  return shapes;
}
const pressedAt = (stop: Stop, leg: number) =>
  typeof stop.press === "number" ? stop.press : stop.at + (stop.leg ?? leg);

/** The student's pointer, moving from stop to stop (in em on the canvas),
 *  leaving for each at its second; where it presses, the hand dips and a ring
 *  spreads. It rests at the last. **A stop on a button is low on it, under its
 *  words**: the hand hangs below its fingertip, so at a button's middle it
 *  covered them. Each leg is a wrapper that starts one leg
 *  back, so the legs add up with no keyframes of their own. */
export function Pointer({ stops, leg = 0.5 }: { stops: Stop[]; leg?: number }) {
  const last = stops[stops.length - 1];
  const presses = stops.filter((stop) => stop.press);
  const shapes = shapesOf(stops, leg);
  const cursor = shapes.map(({ shape, from }, i) => {
    const next = shapes[i + 1];
    const glyph = (
      <Act shown={i === 0} at={from} length={0}>
        <Cursor shape={shape} />
      </Act>
    );
    return next ? (
      <Act key={from} leave at={next.from} length={0}>
        {glyph}
      </Act>
    ) : (
      <div key={from}>{glyph}</div>
    );
  });
  const dipping = presses.reduce<ReactNode>(
    (inner, stop) => (
      <div
        className="act-press size-0"
        style={{ "--at": `${pressedAt(stop, leg) - 0.08}s` } as CSSProperties}
      >
        {inner}
      </div>
    ),
    cursor,
  );
  return (
    <>
      {presses.map((stop) => (
        <span
          key={stop.at}
          className="act-ping border-ink/60 absolute -mt-[1.1em] -ml-[1.1em] size-[2.2em] rounded-full border-[0.12em]"
          style={
            {
              left: len(stop.x),
              top: len(stop.y),
              "--at": `${pressedAt(stop, leg)}s`,
            } as CSSProperties
          }
        />
      ))}
      <Act
        at={stops[0].at}
        length={0.2}
        className="absolute"
        style={{ left: len(last.x), top: len(last.y) }}
      >
        {stops.slice(1).reduceRight<ReactNode>((inner, stop, i) => {
          const back = stops[i];
          return (
            <Act
              shown
              at={stop.at}
              length={stop.leg ?? leg}
              from={`translate(calc(${len(back.x)} - ${len(stop.x)}), calc(${len(back.y)} - ${len(stop.y)}))`}
            >
              {inner}
            </Act>
          );
        }, dipping)}
      </Act>
    </>
  );
}

/** A white card in a glass frame, as the home page's four small pictures
 *  have (`.pipe-glass`). `className` places it, `inner` styles the card. */
export function Frame({
  className,
  inner,
  children,
}: {
  className?: string;
  inner?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("pipe-glass absolute rounded-[1.5em] p-[0.55em]", className)}>
      <div className={cn("relative h-full overflow-hidden rounded-[1em] bg-white", inner)}>
        {children}
      </div>
    </div>
  );
}

/** The one piece a picture is about, out over the frame's edge on its one
 *  strong shadow. */
export const LIFTED = "absolute rounded-[1em] bg-white shadow-[var(--pipe-lift)]";
