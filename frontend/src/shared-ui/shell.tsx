import {
  BriefcaseIcon,
  CalendarDotsIcon,
  FileTextIcon,
  FolderUserIcon,
  HouseIcon,
  ListChecksIcon,
  TrayIcon,
} from "@phosphor-icons/react/ssr";
import type { CSSProperties, ReactNode } from "react";

import type { SidebarNavGroup } from "./app-sidebar.tsx";
import { Avatar } from "./avatar.tsx";
import { cn } from "./cn.ts";
import { LightningRoundedIcon } from "./custom-icons.tsx";
import { PAGE_GUTTER } from "./gutter.ts";
import { UserIcon } from "./icons.tsx";

/**
 * The seeker shell's frame, one copy for the website and WorkIt Auto Apply's
 * window (KAN-944, D36: the app draws the rail and the top bar, and the
 * website's pages fill the area under the bar). The website's
 * (seeker)/layout.tsx builds its shell from these, and the window's app.tsx
 * from the same; the rail itself is ./app-sidebar.tsx. Why each part looks as
 * it does is in (seeker)/layout.tsx, seeker-sidebar.tsx and account-status.tsx,
 * where it was first written.
 */

/** The rail's provider (RailSidebarProvider): white, the window's height, so
 *  only the page scrolls, with the rail's width as --sidebar-width: 88px, or
 *  224px from xl (KAN-1133). The provider sets --rail-width by breakpoint
 *  (RAIL_WIDTH in ./app-sidebar.tsx); this inline style reads it, since
 *  shadcn's provider writes its own 16rem inline, which a class cannot beat. */
export const SHELL_FRAME = "bg-panel h-svh";
export const SHELL_FRAME_STYLE = { "--sidebar-width": "var(--rail-width)" } as CSSProperties;
/** The bar and the page, beside the rail. */
export const SHELL_COLUMN = "flex min-w-0 flex-1 flex-col";
/** The page under the bar, the one scrolling element (SidebarInset's <main>). */
export const SHELL_PAGE =
  "bg-app min-h-0 min-w-0 flex-1 [scrollbar-gutter:stable] overflow-x-clip overflow-y-auto overscroll-y-none focus:outline-none";

/** The top bar's icon buttons: the bell, and Scout's when it is live. A bare
 *  ink glyph on the white bar, 40px, the photo's size. */
export const BAR_ICON = "text-ink hover:bg-well hover:text-ink size-10 rounded-full";

/** The page's title in the top bar: the old page heading's size, a step
 *  smaller on a phone. One line, cut short rather than taller than the bar. */
export const BAR_TITLE = "text-title md:text-heading text-ink truncate";

/**
 * The top bar: 64px with its rule, the rail's logo cell's height, so the rule
 * stops at the rail's edge (a T, never a "+"). `start` is the phone's menu
 * toggle, `title` the page's title (BAR_TITLE), `end` the bell and the
 * account.
 *
 * IT TAKES THE PAGE'S GUTTER (./gutter.ts, KAN-1069), so the title starts
 * where the page's content starts and the account ends where it ends, at
 * every width. Pages fill the space beside the rail, so the two share both
 * edges. Until then pages stopped at 1440px and centred, while the bar ran
 * the full width: on a wide screen, or a laptop zoomed out, the title sat
 * far left of the page and the photo far right of it.
 *
 * `className` adds what only one app's bar needs. The website's adds the
 * page's scroll bar room (its layout.tsx); the window's bar sits over a page
 * whose scroll bar is drawn in another view, so the room is not this file's.
 */
export function TopBar({
  start,
  title,
  end,
  className,
}: {
  start?: ReactNode;
  title: ReactNode;
  end: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "bg-panel border-border-surface flex h-16 shrink-0 items-center gap-3 border-b sm:gap-4",
        PAGE_GUTTER,
        className,
      )}
    >
      {start}
      <div className="min-w-0 flex-1">{title}</div>
      <div className="flex shrink-0 items-center gap-2 sm:gap-3">{end}</div>
    </header>
  );
}

/** A count on a rail tile's icon (the website's Auto Apply queue): 99+ past
 *  99, and `children` says what it counts to a screen reader. */
export function RailCount({ count, children }: { count: number; children: ReactNode }) {
  return (
    <span className="bg-brand text-on-brand text-meta flex h-4.5 min-w-4.5 items-center justify-center rounded-full px-1 leading-none font-semibold tabular-nums">
      {count > 99 ? "99+" : count}
      <span className="sr-only"> {children}</span>
    </span>
  );
}

/**
 * The account menu's trigger in the seeker bar: the 40px photo (initials
 * without one), then the name over the email from lg. Spans, since it sits
 * inside the menu's <button>. With no name (the API did not answer), a person
 * glyph and "Signed In".
 */
export function AccountChip({
  name,
  email,
  src,
}: {
  name?: string;
  email?: string | null;
  src?: string | null;
}) {
  return (
    <>
      {name ? (
        <Avatar name={name} src={src} className="text-label size-10" />
      ) : (
        <span
          aria-hidden="true"
          className="bg-brand-tint text-brand flex size-10 shrink-0 items-center justify-center rounded-full"
        >
          <UserIcon className="size-4" />
        </span>
      )}
      <span className="sr-only min-w-0 lg:not-sr-only">
        <span className="text-label text-ink block max-w-48 truncate font-semibold">
          {name ?? "Signed In"}
        </span>
        {email && <span className="text-note text-ink-meta block max-w-48 truncate">{email}</span>}
      </span>
    </>
  );
}

/**
 * The rail's sections, in the order the work goes (the reasons for each are
 * in (seeker)/seeker-sidebar.tsx): Home, Jobs, Auto Apply, Application Tracker,
 * Experiences, Resumes & Letters, then Inbox and Calendar while they are live, and
 * Profile. One list, so the website's rail and the window's never differ.
 */
export function seekerRail({
  inbox,
  calendar,
}: {
  inbox: boolean;
  calendar: boolean;
}): SidebarNavGroup[] {
  return [
    {
      items: [
        { href: "/home", label: "Home", Icon: HouseIcon },
        { href: "/jobs", also: ["/search"], label: "Jobs", Icon: BriefcaseIcon },
        { href: "/auto-apply", label: "Auto Apply", Icon: LightningRoundedIcon },
        { href: "/applications", label: "Application Tracker", Icon: ListChecksIcon },
        { href: "/experiences", label: "Experiences", Icon: FolderUserIcon },
        {
          href: "/resumes",
          also: ["/cover-letters"],
          label: "Resumes & Letters",
          Icon: FileTextIcon,
        },
        ...(inbox ? [{ href: "/inbox", label: "Inbox", Icon: TrayIcon }] : []),
        ...(calendar ? [{ href: "/calendar", label: "Calendar", Icon: CalendarDotsIcon }] : []),
      ],
    },
  ];
}
