import { HandGrabbingIcon, HandIcon, HandPointingIcon } from "@phosphor-icons/react/ssr";

import { cn } from "@/lib/cn";

/** What the student's cursor is doing: nothing, over something to press, over
 *  something to drag, dragging it, over text. */
export type CursorShape = "arrow" | "hand" | "grab" | "grabbing" | "text";

/** Each shape's size and its hot spot (the point that acts: the arrow's tip,
 *  the pointing finger's, the middle of the others), in em from its own top
 *  left corner. */
const SHAPES: Record<CursorShape, { w: number; h: number; x: number; y: number }> = {
  arrow: { w: 1.16, h: 1.66, x: 0.08, y: 0.08 },
  hand: { w: 1.95, h: 1.95, x: 0.88, y: 0.18 },
  grab: { w: 1.95, h: 1.95, x: 0.97, y: 1.02 },
  grabbing: { w: 1.95, h: 1.95, x: 0.97, y: 1.02 },
  text: { w: 0.8, h: 1.6, x: 0.4, y: 0.8 },
};

/**
 * The cursor in a marketing picture: a computer's own, white with a black
 * edge, in the shape the action calls for (the user, 2026-12-24: "more
 * realistic ... while changing to proper states"). It was one solid black
 * arrow whatever it did. Every picture draws this one.
 *
 * It is a point with no size: `className` places the hot spot, and the size
 * follows the font size. The hands are Phosphor's, the outline over the fill,
 * since a glyph has one colour.
 */
export function Cursor({
  shape = "arrow",
  className,
}: {
  shape?: CursorShape;
  className?: string;
}) {
  const { w, h, x, y } = SHAPES[shape];
  return (
    <span aria-hidden="true" className={cn("pointer-events-none absolute block size-0", className)}>
      <span
        className="absolute grid text-black drop-shadow-[0_0.06em_0.08em_rgb(0_0_0/0.35)] *:col-start-1 *:row-start-1 [&>svg]:size-full [&>svg]:overflow-visible"
        style={{ width: `${w}em`, height: `${h}em`, left: `${-x}em`, top: `${-y}em` }}
      >
        <Glyph shape={shape} />
      </span>
    </span>
  );
}

function Glyph({ shape }: { shape: CursorShape }) {
  switch (shape) {
    case "arrow":
      return (
        <svg viewBox="0 0 14 20">
          <path
            d="M1 1v15.5l4.2-4 3 6.6 2.7-1.2-3-6.5H13.5Z"
            fill="white"
            stroke="currentColor"
            strokeWidth="1.3"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "hand":
      return (
        <>
          <HandPointingIcon weight="fill" className="text-white" />
          <HandPointingIcon />
        </>
      );
    case "grab":
      return (
        <>
          <HandIcon weight="fill" className="text-white" />
          <HandIcon />
        </>
      );
    case "grabbing":
      return (
        <>
          <HandGrabbingIcon weight="fill" className="text-white" />
          <HandGrabbingIcon />
        </>
      );
    case "text":
      // A black bar with a white edge, as a computer's is: white alone would
      // be lost on the page.
      return (
        <svg viewBox="0 0 10 20" fill="none" strokeLinecap="round">
          <path d={BAR} stroke="white" strokeWidth="3.4" />
          <path d={BAR} stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
  }
}

const BAR =
  "M2 1.8c1.8 0 3 .6 3 2v12.4c0 1.4-1.2 2-3 2M8 1.8c-1.8 0-3 .6-3 2M8 18.2c-1.8 0-3-.6-3-2";
