"use client";

import { MotionConfig } from "motion/react";
import { useRef, type ReactNode } from "react";
import { Fit } from "../fit";
import { useArrived, useMounted, useReplay } from "../hooks";

/**
 * Wraps a whole feature page, as `ProductTour` wraps the tour: the
 * animations expect `reducedMotion="user"`, which makes their transforms
 * instant for visitors who prefer reduced motion.
 */
export function FeatureMotion({ children }: { children: ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}

/**
 * A feature page's animation, shown large: `Fit` scales the 520px-wide
 * story to the stage's height and width, up to 1.5x, as in the pinned tour.
 */
export function FeatureStage({ children }: { children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  return (
    <div
      ref={box}
      className="flex h-[26rem] items-center justify-center overflow-hidden p-4 sm:h-[36rem] sm:p-6 lg:h-[clamp(36rem,calc(100dvh-9rem),48rem)]"
    >
      <Fit box={box}>{children}</Fit>
    </div>
  );
}

/**
 * A deep dive's visual: its panel on the feature's ground, 4:3 (3:2 from
 * lg, as `PlayedStage`), with `Fit`
 * scaling the still scene (drawn at `VIGNETTE_W` × `VIGNETTE_H`, visuals/)
 * to the panel's height and width, so it fills a laptop's half column and
 * still fits a phone's full width.
 */
export function DeepDiveStage({
  background,
  children,
}: {
  background: string;
  children: ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null);
  return (
    <div
      ref={box}
      className="flex aspect-[4/3] items-center justify-center overflow-hidden rounded-2xl p-4 sm:p-6 lg:aspect-[3/2]"
      style={{ background }}
    >
      <Fit box={box}>{children}</Fit>
    </div>
  );
}

/** A deep dive's picture that fills its panel, plays as the panel comes on
 *  screen (visuals/scene.tsx) and loops (`useReplay`). The box on the home page has the
 *  same shape, so a picture is drawn once. */
export function PlayedStage({ background, children }: { background: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const mounted = useMounted();
  const arrived = useArrived(ref, mounted, ARRIVE);
  useReplay(ref, mounted && arrived);
  return (
    <div
      ref={ref}
      data-play={mounted ? (arrived ? "on" : "wait") : undefined}
      className="relative isolate aspect-square w-full overflow-hidden rounded-2xl sm:aspect-[3/2]"
      style={{ background }}
    >
      {children}
    </div>
  );
}

/** Half of it showing: from the first edge, its moves were over by the time
 *  the reader reached it. */
const ARRIVE = { threshold: 0.5 };
