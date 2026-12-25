import { useEffect, useState, useSyncExternalStore, type RefObject } from "react";

/**
 * False on the server and while hydrating, true after: React's own way to
 * tell the two apart without a state set in an effect.
 */
export function useMounted(): boolean {
  return useSyncExternalStore(
    noSubscribe,
    () => true,
    () => false,
  );
}
const noSubscribe = () => () => {};

/**
 * Whether a CSS media query matches. Null in the server-rendered HTML and
 * until the component mounts, so the first client render matches the server's.
 */
export function useMediaQuery(query: string): boolean | null {
  const [matches, setMatches] = useState<boolean | null>(null);
  useEffect(() => {
    const list = window.matchMedia(query);
    const update = () => setMatches(list.matches);
    update();
    list.addEventListener("change", update);
    return () => list.removeEventListener("change", update);
  }, [query]);
  return matches;
}

/**
 * True while the page is in a background tab or minimized window. The
 * animations use it to hold timers and loops nobody can see where they
 * are, and go on from there. It also held them for Pause Animations, the
 * button in the footer and the phone menu, until the user had it removed
 * (KAN-923, 2026-11-19).
 */
export function useLoopsHeld(): boolean {
  const [hidden, setHidden] = useState(false);
  useEffect(() => {
    const update = () => setHidden(document.hidden);
    update();
    document.addEventListener("visibilitychange", update);
    return () => document.removeEventListener("visibilitychange", update);
  }, []);
  return hidden;
}

/** How long a picture rests on its finished frame before it plays again. */
const REST = 2500;
const FADE = 300;

/**
 * Plays a picture's CSS moves (`Act`, features/visuals/scene.tsx) again and
 * again while `on` (the user, 2026-12-24: "I don't like how the animations
 * don't loop"): once every move is over it rests on the finished frame, fades
 * out, and starts from its first. Only while half of it is on screen and the
 * tab is shown; out of view it stops on the finished frame, and it goes on
 * from there. With reduced motion there are no moves, so nothing loops.
 */
export function useReplay(ref: RefObject<HTMLElement | null>, on: boolean) {
  const hidden = useLoopsHeld();
  const [watched, setWatched] = useState(false);
  useEffect(() => {
    const box = ref.current;
    if (!box) return;
    const observer = new IntersectionObserver(([entry]) => setWatched(entry.isIntersecting), {
      threshold: 0.5,
    });
    observer.observe(box);
    return () => observer.disconnect();
  }, [ref]);

  const playing = on && watched && !hidden;
  useEffect(() => {
    const box = ref.current;
    if (!box || !playing) return;
    let live = true;
    let rest: ReturnType<typeof setTimeout>;
    let fade: Animation | undefined;
    const loop = async () => {
      while (live) {
        const moves = box
          .getAnimations({ subtree: true })
          .filter((move) => move instanceof CSSAnimation);
        if (!moves.length) return;
        await Promise.all(moves.map((move) => move.finished));
        await new Promise((done) => (rest = setTimeout(done, REST)));
        if (!live) return;
        fade = box.firstElementChild?.animate(
          { opacity: [1, 0] },
          { duration: FADE, fill: "forwards" },
        );
        await fade?.finished;
        if (!live) return;
        moves.forEach((move) => (move.currentTime = 0));
        fade?.cancel();
        box.firstElementChild?.animate({ opacity: [0, 1] }, { duration: FADE });
      }
    };
    // A move that is cancelled (the row closed) ends its loop.
    loop().catch(() => {});
    return () => {
      live = false;
      clearTimeout(rest);
      fade?.cancel();
    };
  }, [ref, playing]);
}

/**
 * Whether `ref` has come up into view: true once it is well on screen
 * (inside `margin`, with `threshold` of it showing), and false again only
 * once it is wholly below the screen, so a reveal plays again after the
 * reader scrolls back above it, never as they scroll on past it or back a
 * little. Two observers: one leaving at the arrival line undid reveals in
 * full view (the footer wordmark emptied after one notch back up). A
 * reveal that plays in time, not scrubbed by the scroll, so it never rests
 * half done (scene-time.ts). Always true when not `enabled`: the still
 * versions show the finished frame.
 */
export function useArrived(
  ref: RefObject<Element | null>,
  enabled: boolean,
  { margin = "0px 0px -15% 0px", threshold = 0 }: { margin?: string; threshold?: number } = {},
): boolean {
  const [arrived, setArrived] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || !enabled) return;
    const arrive = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting && entry.intersectionRatio >= threshold) setArrived(true);
      },
      { rootMargin: margin, threshold },
    );
    const leave = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting && entry.boundingClientRect.top > 0) setArrived(false);
    });
    arrive.observe(el);
    leave.observe(el);
    return () => {
      arrive.disconnect();
      leave.disconnect();
    };
  }, [ref, enabled, margin, threshold]);
  return !enabled || arrived;
}
