"use client";

import Link from "@/components/intent-link";
import { useState } from "react";

import { isPlainClick, useShallowPush } from "@/components/shallow-routing";
import { cn } from "@/lib/cn";

import { TabLabel, tabClasses } from "../../shared-ui/tabs.tsx";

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
 * and Nielsen Norman Group draw the line the same way; the job page and the
 * application page used the switcher for both until KAN-766, which read as
 * a setting of one view rather than a way to another.
 *
 * Drawn as text with a brand underline on the open tab, not a pill: the
 * pill is the switcher's, so the two never look alike. The underline is
 * `before:`, since `hit-area` (the 24px, and on touch 44px, target) takes
 * `::after`.
 *
 * DISTINCT BESIDE BUTTONS (2026-11-10). A tab is 16px (`text-subtitle`):
 * the open one semibold in brand over a 3px brand underline, the others
 * medium in `ink-meta`, ink with a grey underline under the pointer. At
 * 13px in ink with a 2px underline they read as small print beside the
 * bar's 36px buttons, which the user found overshadowed them. Brand is the
 * colour of what is on or picked (frontend/docs/design.md, icon colour
 * rule). Each label holds the semibold label's width in an invisible copy
 * under it, so a tab never shifts the row when it opens.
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
  /** A rule under the row, the open tab's underline on it: for a row of
   *  tabs heading a page (Documents), not tabs inside a bar. */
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
    <nav
      aria-label={label}
      className={cn("flex items-center gap-7", ruled && "border-border-subtle border-b", className)}
    >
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
            className={tabClasses(open, ruled)}
          >
            <TabLabel label={option.label} />
          </Link>
        );
      })}
    </nav>
  );
}
