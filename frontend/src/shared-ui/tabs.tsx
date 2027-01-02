"use client";

import type { ReactNode } from "react";

import { cn } from "./cn.ts";
import { SIZES, TRACK, Thumb, itemClass } from "./segmented-control.tsx";

/*
 * TABS ARE THE SMALL SLIDER SWITCH (the user's call, 2026-12-21): the
 * switch's 36px track, its equal-width options and its white thumb, which
 * slides to the open tab on --ease-glide (./segmented-control.tsx). They
 * were text over a 3px brand underline from KAN-766, which jumped from tab
 * to tab with no motion; the user found the row plain beside the job's
 * buttons and wanted the switch's slide. Tabs and the switch now look
 * alike; tabs keep their own roles (a `tablist` of `tab`s, or links with
 * `aria-current`), so a screen reader still hears tabs.
 */

/** A tab row's track, the small switch's. */
export function tabRowClasses(className?: string) {
  return cn(TRACK, SIZES.sm.track, className);
}

/** A tab's look, open or not: the small switch's option. */
export function tabClasses(open: boolean) {
  return itemClass("sm", open);
}

/** The thumb under the open tab. `index` -1 hides it. */
export function TabThumb({ index, count }: { index: number; count: number }) {
  return <Thumb index={index} count={count} size="sm" />;
}

/** A row that heads a page or a pane (`ruled`) stands over a hairline as wide
 *  as its parent, as the underline tabs did; `className` then places the
 *  frame, not the track. */
export function TabFrame({
  ruled,
  className,
  children,
}: {
  ruled: boolean;
  className?: string;
  children: ReactNode;
}) {
  if (!ruled) return children;
  return <div className={cn("border-border-subtle border-b pb-3", className)}>{children}</div>;
}

/**
 * `TabLinks`' tabs as buttons, for content one screen switches between and
 * the URL need not hold (the resume editor's side panel, Sections and
 * Format, KAN-586): a `tablist` whose open tab is `aria-selected`, with the
 * arrow keys moving between them. The same look as `TabLinks`.
 */
export function TabButtons<V extends string>({
  label,
  options,
  value,
  onChange,
  ruled = false,
  className,
}: {
  /** Names the tabs for a screen reader. */
  label: string;
  options: { value: V; label: string }[];
  value: V;
  onChange: (value: V) => void;
  ruled?: boolean;
  className?: string;
}) {
  return (
    <TabFrame ruled={ruled} className={className}>
      <div
        role="tablist"
        aria-label={label}
        className={tabRowClasses(ruled ? undefined : className)}
        onKeyDown={(event) => {
          const at = options.findIndex((o) => o.value === value);
          const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
          if (!step) return;
          event.preventDefault();
          const next = options[(at + step + options.length) % options.length];
          onChange(next.value);
          requestAnimationFrame(() =>
            event.currentTarget.querySelector<HTMLElement>(`[data-tab="${next.value}"]`)?.focus(),
          );
        }}
      >
        <TabThumb index={options.findIndex((o) => o.value === value)} count={options.length} />
        {options.map((option) => {
          const open = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              role="tab"
              data-tab={option.value}
              aria-selected={open}
              tabIndex={open ? 0 : -1}
              onClick={() => onChange(option.value)}
              className={tabClasses(open)}
            >
              {option.label}
            </button>
          );
        })}
      </div>
    </TabFrame>
  );
}
