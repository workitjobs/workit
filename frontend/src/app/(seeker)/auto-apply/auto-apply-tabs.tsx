"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { TabLinks, type TabLink } from "@/components/ui/tabs";
import { useAppMode } from "@/components/workit-app";

import { INFO_ROOT, partHref } from "./info/sections";

const ANSWERS = "/auto-apply/answers";
const ACCOUNTS = "/auto-apply/accounts";

const under = (pathname: string, path: string) =>
  pathname === path || pathname.startsWith(`${path}/`);

/**
 * Auto Apply's tabs (./layout.tsx), Documents' own (`ui/tabs.tsx`, ruled):
 * Queue and Application Info, the section's two pages. They replaced the
 * setup row, three cards over the queue that linked the same pages
 * (2026-11-10 to 2026-11-23): cards that looked alike read as three
 * required steps.
 *
 * NO DESKTOP APP TAB (KAN-1126, the user's call, 2026-12-21). A third tab
 * at /auto-apply/desktop offered the Mac app from 2026-11-23 (before that,
 * the rail's Auto Apply Desktop row, KAN-835). It was a second download
 * page between the marketing site's /download and the Auto Apply feature
 * page, and sold the app and the feature at once, which confused the user.
 * next.config.ts sends its address to /download, the one download page.
 *
 * NO WRITTEN ANSWERS TAB. It was the third tab for a few hours on
 * 2026-11-23, with a count, and the user took it out: the queue is where a
 * student manages each job, a row's status says its questions wait, and
 * the notice over the queue leads to Written Answers (./up-next.tsx). That
 * page is a page under the queue, with its own Back, so the tabs are not
 * drawn on it.
 *
 * ON A PHONE THE ROW MAY SCROLL SIDEWAYS. The scroll is on a wrapper and
 * the tabs keep their own width (`min-w-max`), so the open tab's underline
 * still sits on the rule; with the scroll on the tabs' own row, the rule's
 * line was clipped away. The wrapper's padding leaves the focus ring room.
 * The open tab is scrolled into the row sideways only: `scrollIntoView`
 * moved the page too, on a return to a page scrolled down.
 *
 * IN WORKIT AUTO APPLY'S WINDOW (D36) Queue still opens /auto-apply, where
 * the app draws its own queue once the page tells it where it is (`page`,
 * lib/workit-app.ts). A third tab, Job-Site Accounts, shows only there
 * (2026-12-22, the user's call): the app's own page, as the app's tabs
 * over its Queue have it, which keeps each account's password on the Mac
 * and heads with the general job-site password a run needs
 * (./accounts/page.tsx). Without it, the tabs lost a tab on the way from
 * the app's Queue to the website's Application Info.
 */
const TABS: TabLink[] = [
  { value: "queue", label: "Queue", href: "/auto-apply" },
  { value: "info", label: "Application Info", href: partHref("work-authorization") },
];
const APP_TABS: TabLink[] = [
  ...TABS,
  { value: "accounts", label: "Job-Site Accounts", href: ACCOUNTS },
];

export function AutoApplyTabs() {
  const pathname = usePathname();
  const inApp = !!useAppMode();
  const hidden = under(pathname, ANSWERS);
  const value = under(pathname, INFO_ROOT)
    ? "info"
    : inApp && under(pathname, ACCOUNTS)
      ? "accounts"
      : "queue";

  const row = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const box = row.current;
    const tab = box?.querySelector<HTMLElement>('[aria-current="page"]');
    if (!box || !tab) return;
    const frame = box.getBoundingClientRect();
    const at = tab.getBoundingClientRect();
    if (at.left < frame.left) box.scrollLeft -= frame.left - at.left + 16;
    else if (at.right > frame.right) box.scrollLeft += at.right - frame.right + 16;
  }, [value]);

  if (hidden) return null;
  return (
    // mb-4: Documents' gap between its tabs and its toolbar.
    <div ref={row} className="-mx-1 -mt-1 mb-4 [scrollbar-width:none] overflow-x-auto px-1 pt-1">
      <TabLinks
        ruled
        label="Auto Apply"
        value={value}
        className="min-w-max"
        options={inApp ? APP_TABS : TABS}
      />
    </div>
  );
}
