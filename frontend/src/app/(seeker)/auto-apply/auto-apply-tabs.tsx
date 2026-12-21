"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { TabLinks, type TabLink } from "@/components/ui/tabs";
import { useAppMode } from "@/components/workit-app";

import { DESKTOP_APP_LIVE } from "./desktop/live";

const ANSWERS = "/auto-apply/answers";
const DESKTOP = "/auto-apply/desktop";

const under = (pathname: string, path: string) =>
  pathname === path || pathname.startsWith(`${path}/`);

/**
 * Auto Apply's tabs (./layout.tsx), Documents' own (`ui/tabs.tsx`, ruled):
 * Queue and Desktop App while that page is shown. **None are drawn today**
 * (2026-12-21, the user's call): Application Info moved into Settings
 * (../settings/application-info/sections.ts) and Desktop App is archived
 * (./desktop/live.ts), so the queue stands alone and a row of one tab
 * would say nothing. The tabs replaced the setup row, three cards over the
 * queue that linked the same pages (2026-11-10 to 2026-11-23), and the
 * rail's Auto Apply Desktop row (KAN-835): cards that looked alike read as
 * three required steps, and a download page is not a place a student works
 * in.
 *
 * NO WRITTEN ANSWERS TAB. It was the third tab for a few hours on
 * 2026-11-23, with a count, and the user took it out: the queue is where a
 * student manages each job, a row's status says its questions wait, and
 * the notice over the queue leads to Written Answers (./up-next.tsx). That
 * page is a page under the queue, with its own Back, so the tabs are not
 * drawn on it.
 *
 * ON A PHONE THE ROW MAY SCROLL SIDEWAYS. The scroll is on a wrapper and
 * the tabs keep their own width (`min-w-max`), so the rule under them
 * runs as wide as the row; with the scroll on the tabs' own row, the rule's
 * line was clipped away. The wrapper's padding leaves the focus ring room.
 * The open tab is scrolled into the row sideways only: `scrollIntoView`
 * moved the page too, on a return to a page scrolled down.
 *
 * IN WORKIT AUTO APPLY'S WINDOW (D36) Desktop App, the page that offers the
 * app, is gone. Queue still opens /auto-apply, where the app draws its own
 * queue once the page tells it where it is (`page`, lib/workit-app.ts).
 */
function tabs(inApp: boolean): TabLink[] {
  const queue: TabLink = { value: "queue", label: "Queue", href: "/auto-apply" };
  if (inApp || !DESKTOP_APP_LIVE) return [queue];
  return [queue, { value: "desktop", label: "Desktop App", href: DESKTOP }];
}

export function AutoApplyTabs() {
  const pathname = usePathname();
  const inApp = useAppMode() != null;
  const options = tabs(inApp);
  // One tab says nothing; Written Answers is a page under the queue.
  const hidden = options.length < 2 || under(pathname, ANSWERS);
  const value = under(pathname, DESKTOP) ? "desktop" : "queue";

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
      <TabLinks ruled label="Auto Apply" value={value} className="min-w-max" options={options} />
    </div>
  );
}
