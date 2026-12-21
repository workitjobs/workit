"use client";

import { type ComponentProps, useCallback, useLayoutEffect, useRef } from "react";

import { grownHeight, lacksFieldSizing } from "@/lib/field-sizing";

/**
 * A <textarea> that grows with its text. Give it the class
 * `field-sizing-content`, as any growing box here has: where the browser has
 * the property (Chrome, and Safari from 26.2) the CSS does the work and this
 * adds nothing. Where it does not (an older WebKit, such as the web view in
 * WorkIt Auto Apply's window), the box is fitted by script instead, on
 * mount, as its value changes, as it is typed in, and as its width changes
 * and the text wraps differently.
 *
 * A growing box that is not one of these shows one row there, and one with
 * `overflow-hidden` (the resume editor's lines) hides the rest of its text.
 */
export function GrowTextarea({ ref, value, ...props }: ComponentProps<"textarea">) {
  const box = useRef<HTMLTextAreaElement | null>(null);
  const fit = useRef<(() => void) | null>(null);

  // Our own ref beside the caller's, which may be a callback with a cleanup
  const attach = useCallback(
    (element: HTMLTextAreaElement | null) => {
      box.current = element;
      if (typeof ref === "function") {
        const cleanup = ref(element);
        return () => {
          box.current = null;
          if (typeof cleanup === "function") cleanup();
          else ref(null);
        };
      }
      if (ref) ref.current = element;
      return () => {
        box.current = null;
        if (ref) ref.current = null;
      };
    },
    [ref],
  );

  useLayoutEffect(() => {
    const element = box.current;
    if (!element || !lacksFieldSizing()) return;
    const fitNow = () => {
      // Shrink first, or a box that lost text would keep its old height
      element.style.height = "auto";
      const css = getComputedStyle(element);
      const borders = parseFloat(css.borderTopWidth) + parseFloat(css.borderBottomWidth);
      element.style.height = `${grownHeight(element.scrollHeight, borders, css.boxSizing === "border-box")}px`;
    };
    fit.current = fitNow;
    fitNow();
    // A new width wraps the text anew; a height change alone must not loop
    let width = element.offsetWidth;
    const resize = new ResizeObserver(() => {
      if (element.offsetWidth === width) return;
      width = element.offsetWidth;
      fitNow();
    });
    resize.observe(element);
    // An uncontrolled box has no `value` to follow
    element.addEventListener("input", fitNow);
    // The web font changes the text's width after the first fit
    void document.fonts?.ready.then(() => {
      if (element.isConnected) fitNow();
    });
    return () => {
      resize.disconnect();
      element.removeEventListener("input", fitNow);
      element.style.height = "";
      fit.current = null;
    };
  }, []);

  // A value that changes without typing (Undo, a rewrite) fires no input event
  useLayoutEffect(() => {
    fit.current?.();
  }, [value]);

  return <textarea {...props} value={value} ref={attach} />;
}
