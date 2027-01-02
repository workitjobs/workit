"use client";

import type { ReactNode } from "react";

import { AppSidebar, type SidebarNavGroup } from "@/components/app-sidebar";

import { seekerRail } from "../../shared-ui/shell.tsx";

import { CALENDAR_LIVE } from "./calendar/live";
import { INBOX_LIVE } from "./inbox/live";

/**
 * The seeker shell's left panel, the rail (see RAIL in
 * @/components/app-sidebar): the hunt itself, the sections a job seeker
 * moves between all through a search, Home first as the home, with no
 * caption over them. These used to be tabs in the top bar.
 *
 * Nothing about the app rather than the work lives here. Settings, Help and
 * Sign Out were a second group, General, under this one; they moved to the
 * menu the bar's photo opens (SeekerAccount in ./account-status.tsx), where
 * people look for them, so the panel holds only the search and each of
 * those has one home. There is no Sign In anywhere in the shell: it only
 * renders for someone signed in, and the layout sends anyone else to
 * /login.
 *
 * There is no Search row. /search is where the Jobs page's field lands a
 * query, and a row beside that field would be a second, contradictory way to
 * reach it; Jobs is lit there (`also`, KAN-917).
 *
 * Auto Apply sits between Jobs and Applications, in the order the work goes:
 * find the jobs, apply to them, track what was sent. It carries the queue's
 * count (./queue-badge.tsx, 2026-11-09), the queue's one status outside its
 * page; the Inbox's count was taken out as out of place, but a queue's is a
 * count of work waiting on the seeker's own pipeline. The desktop app has
 * no row: it was the Auto Apply Desktop row right under this one (KAN-835),
 * a page read one time among the places a student works in, then a tab of
 * Auto Apply (2026-11-23), and since 2026-12-21 the marketing site's
 * /download is its one download page (KAN-1126).
 *
 * Applications' glyph is ListChecks, what the page is for (tracking what was
 * sent), not how it is laid out. It was SquareKanban, the board's shape, and
 * went stale when the list replaced the board (KAN-256, KAN-317). Not
 * ClipboardList: a framed page with lines, it read as FileText, the next
 * row down.
 *
 * Inbox and Calendar sit after Documents (KAN-426): they hold
 * what comes back once applications are out, replies and dated events, so
 * the tools for applying come first and the follow-up after them.
 * Calendar's glyph is CalendarDots, not CalendarBlank: the plain calendar is
 * the Interviewing stage's glyph (../stage-colors.ts), and a nav row wearing
 * it would read as a stage.
 *
 * No Profile row (2026-12-19): My Profile went into Home, whose right rail
 * shows the student's card, and Settings' Personal Details edits it (the
 * photo, the name, the headline and Contact & Links). It was the rail's
 * last row, "My Profile" until 2026-11-05; /profile now forwards to Home.
 *
 * Experiences and Resumes & Letters sit right after the Applications Tracker,
 * beside the work they feed: every application goes out with a resume, and
 * every resume is made from the experiences. Experiences (/experiences,
 * where resume facts are kept, KAN-206) comes first, as the source; its
 * glyph is FolderUser, the student's own file (KAN-1164). It was Stack,
 * which reads as layers in a design tool. Resumes & Letters is one row
 * for its two tabs, Resumes (/resumes, with the resume editor under it) and
 * Cover Letters (/cover-letters), lit on either (`also`); its glyph is
 * FileText, the one on Generate Resume. Resumes and Experiences were two
 * rows (Experience Bank, My Resumes) until KAN-249, one row behind a
 * switcher (Resumes & Experiences) until KAN-766, and two rows again since,
 * with cover letters joining the resumes. The row was Documents until
 * 2026-12-25 (the user's call): a transcript is a document too, and it is
 * uploaded in Settings. "Resumes & Cover Letters" takes three lines on the
 * 88px rail, which shows two.
 *
 * The rows themselves are `seekerRail` in ../../shared-ui/shell.tsx, so
 * WorkIt Auto Apply's window draws the same rail (KAN-944, D36).
 *
 * One set of names (2026-11-05): Application Tracker (Tracker until
 * KAN-1113), Experiences and Resumes & Letters on the rail and on the phone's sheet
 * alike. They were the rail's short names,
 * beside "Applications Tracker", "Resumes & Experiences" and "My Profile"
 * on the sheet, and the user found two names for one section
 * confusing. The bar's title, page titles, Back links and breadcrumbs use
 * the same names.
 */
const GROUPS: SidebarNavGroup[] = seekerRail({ inbox: INBOX_LIVE, calendar: CALENDAR_LIVE });

/**
 * The seeker's rail. It had a Setup ring at its foot (the profile strength
 * card: upload a resume, add a photo), removed on 2026-11-30 at the team's
 * call. A student with no resume is still sent to upload one where it matters,
 * by the Jobs page's bank prompt (./jobs/bank-prompt.tsx).
 */
export function SeekerSidebar({
  queueBadge,
}: {
  /** The Auto Apply row's count (./queue-badge.tsx), streamed in by the
   *  layout, which reads the queue. */
  queueBadge?: ReactNode;
}) {
  const groups = GROUPS.map((group) => ({
    ...group,
    items: group.items.map((item) =>
      "href" in item && item.href === "/auto-apply" ? { ...item, badge: queueBadge } : item,
    ),
  }));
  return <AppSidebar groups={groups} label="Job Search Sections" variant="rail" home="/home" />;
}
