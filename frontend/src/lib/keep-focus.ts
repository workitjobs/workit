import { useEffect, type RefObject } from "react";

/** What Tab can stop on. */
const STOPS = ":is(a[href], button, input, select, textarea, [tabindex]):not([tabindex='-1'])";

const usable = (el: Element) =>
  el.isConnected && !el.matches(":disabled") && el.getClientRects().length > 0;

/** Not off the region's side: a focus there would scroll a wide table. */
function inWidth(el: Element, region: Element) {
  const { left, right } = el.getBoundingClientRect();
  const box = region.getBoundingClientRect();
  return left >= box.left - 1 && right <= box.right + 1;
}

/**
 * Keeps a keyboard user's place when the control they pressed goes away: a
 * deleted event's trash, Remove All once the closed jobs are gone, the reply
 * buttons once an offer is in (KAN-1162). The browser then drops the focus on
 * the page's body, so the next Tab starts at the top again and a screen
 * reader says nothing.
 *
 * The focus goes to the nearest control before the lost one that is still
 * there, or to the region itself when none is, which reads its name. So the
 * region takes `tabIndex={-1}`, `outline-none` and a name.
 *
 * A press on the pointer forgets the place, so a click on bare page is never
 * answered with a focus move.
 */
export function useKeepFocus(region: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const root = region.current;
    if (!root) return;
    let last: HTMLElement | null = null;
    let before: HTMLElement[] = [];

    function forget() {
      last = null;
    }
    function remember(event: FocusEvent) {
      const target = event.target as HTMLElement;
      // A dialog hands the focus back to what opened it, but not when both go
      // at once, as the reply buttons do: keep the place while it is open.
      if (!root!.contains(target) && target.closest("[role=dialog]")) return;
      last = target !== root && root!.contains(target) ? target : null;
      if (!last) return;
      const stops = [...root!.querySelectorAll<HTMLElement>(STOPS)];
      before = stops.slice(0, Math.max(0, stops.indexOf(last))).reverse();
    }
    function recover() {
      if (!last || last.isConnected || document.activeElement !== document.body) return;
      last = null;
      (before.find((el) => usable(el) && inWidth(el, root!)) ?? root)?.focus();
    }

    const watch = new MutationObserver(recover);
    watch.observe(root, { childList: true, subtree: true });
    document.addEventListener("focusin", remember);
    document.addEventListener("pointerdown", forget, true);
    return () => {
      watch.disconnect();
      document.removeEventListener("focusin", remember);
      document.removeEventListener("pointerdown", forget, true);
    };
  }, [region]);
}
