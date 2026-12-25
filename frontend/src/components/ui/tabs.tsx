"use client";

import Link from "@/components/intent-link";
import { useState } from "react";

import { isPlainClick, useShallowPush } from "@/components/shallow-routing";

import { TabFrame, TabThumb, tabClasses, tabRowClasses } from "../../shared-ui/tabs.tsx";

// The shared tabs (KAN-944, ../../shared-ui/tabs.tsx, which WorkIt Auto Apply's window draws too), and here
// its Next.js link: a shared part takes nothing of Next's (../../shared-ui/CLAUDE.md).
export * from "../../shared-ui/tabs.tsx";

export type TabLink = { value: string; label: string; href: string };

/**
 * Tabs that move between different content on one subject (KAN-766): a
 * job's Overview and Company, an application's own page and its job
 * description, Documents' Resumes and Cover Letters, Auto Apply's three
 * pages. Each is a link, kept in the URL, so a tab can be linked to and
 * survives a reload.
 *
 * TABS OR A SWITCHER. A switcher (`ui/segmented-control.tsx`) changes how
 * the same content looks, or one setting: List or Grid, Week or Month, per
 * hour or per year. Tabs move between different content. Material Design
 * and Nielsen Norman Group draw the line the same way, and the two stay
 * apart in code and in their roles (links with `aria-current`, or a
 * `tablist`).
 *
 * DRAWN AS THE SMALL SWITCH (the user's call, 2026-12-21,
 * ../../shared-ui/tabs.tsx): the 36px track, equal-width options in
 * `ink-meta`, the open one in ink on the white thumb, which slides to it.
 * So the two now look alike, which KAN-766 had kept apart: it drew tabs as
 * 16px text over a 3px brand underline, since the job page and the
 * application page then used the switcher for both and it read as a
 * setting of one view. The user found the underline row plain, with no
 * motion, and picked the switch's slide over five animated underlines.
 * `ruled` keeps the hairline under a row that heads a pane, between a job's
 * header and its content. Documents' and Auto Apply's rows, at a page's
 * top, have none (the user's call, 2026-12-25).
 *
 * `shallow` moves the query in place (components/shallow-routing.tsx), for
 * panes the page already drew, as `SegmentedLinks` does; without it the
 * tab is a link to another route that reads its own data. The tab clicked
 * shows as open at once, ahead of the URL.
 */
export function TabLinks({
  label,
  options,
  value,
  shallow = false,
  ruled = false,
  className,
}: {
  /** Names the tabs for a screen reader: "Job Tabs". */
  label: string;
  options: TabLink[];
  value: string;
  shallow?: boolean;
  /** A rule under the row: for tabs between a header and the content they
   *  switch (a job's page), not tabs at a page's top or inside a bar. */
  ruled?: boolean;
  className?: string;
}) {
  const push = useShallowPush();
  // The tab clicked, ahead of the URL catching up; dropped once `value`
  // changes, which is the navigation confirming it.
  const [pending, setPending] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState(value);
  if (confirmed !== value) {
    setConfirmed(value);
    setPending(null);
  }
  const shown = pending ?? value;

  return (
    <TabFrame ruled={ruled} className={className}>
      <nav aria-label={label} className={tabRowClasses(ruled ? undefined : className)}>
        <TabThumb
          index={options.findIndex((option) => option.value === shown)}
          count={options.length}
        />
        {options.map((option) => {
          const open = option.value === shown;
          return (
            <Link
              key={option.value}
              href={option.href}
              aria-current={option.value === value ? "page" : undefined}
              prefetch={shallow ? false : undefined}
              onClick={(event) => {
                if (!isPlainClick(event)) return;
                setPending(option.value);
                if (shallow) {
                  event.preventDefault();
                  push(option.href);
                }
              }}
              className={tabClasses(open)}
            >
              {option.label}
            </Link>
          );
        })}
      </nav>
    </TabFrame>
  );
}
