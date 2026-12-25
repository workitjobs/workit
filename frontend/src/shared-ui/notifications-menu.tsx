"use client";

import { formatDistanceToNowStrict } from "date-fns";
import { useState, type ElementType, type ReactNode } from "react";

import { CloudSlashIcon } from "@phosphor-icons/react/ssr";

import { BellIcon } from "./icons.tsx";
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from "./popover.tsx";
import { Button } from "./button.tsx";
import { EmptyState } from "./empty-state.tsx";
import { IconButton } from "./icon-button.tsx";
import { cn } from "./cn.ts";
import { groupRepeats } from "./notification-groups.ts";

/** One row the bell can show — kept generic (never ATS- or job-alert-
 *  specific) so a company's own future notification type fits the same
 *  shape. `href` is the whole row's link, since every notification this
 *  feature has today points somewhere. `kind` is the API's `type`
 *  ("job_alert"): neighbouring items of one kind show as one row. */
export type NotificationItem = {
  id: string;
  kind: string;
  title: string;
  body: string;
  href: string;
  unread: boolean;
  createdAt: string;
};

/**
 * The top bar's bell, shared by both shells. The company shell still
 * passes nothing but `children` (the empty-state line) — nothing feeds its
 * bell yet, so it behaves exactly as before. The seeker shell
 * ((seeker)/seeker-notifications-bell.tsx) is the one caller that passes
 * `items`/`unreadCount`/`onRead`/`onMarkAllRead` (KAN-298, KAN-829), fetched there rather
 * than in this shared component, which stays presentational.
 *
 * A 32px circle with a 16px glyph and the hover fill, unless the shell passes
 * its own circle: the seeker bar fills it light grey with no border, at 40px,
 * matching its phone search magnifier and the account photo. It shows at
 * every width in both shells (KAN-570): hidden below sm, a phone could never
 * read a notification, so the seeker's phone bar dropped its logo mark for
 * the room instead.
 *
 * The popup opens on its title, "Notifications" (a Popover.Title, which
 * also names it for a screen reader), with Mark All Read on its right while
 * anything is unread (KAN-829). Opening the bell marked everything read
 * until then, so the list had no title and nothing to mark. Now opening a
 * row marks it read (`onRead`), and the unread dot stays until every row
 * is read or Mark All Read is pressed (`onMarkAllRead`).
 *
 * REPEATS ARE ONE ROW (KAN-829, lib/notification-groups.ts): a run of
 * neighbouring items of one kind shows its newest, with a line that counts
 * the earlier ones. A week of daily job alerts stacked seven near-identical
 * "Your 4 Best Matches Today" rows, each opening the same page. The row is
 * unread while any of its items is, and opening it marks them all read.
 *
 * A ROW'S PARTS (KAN-1161): the title, with a violet dot at its right end
 * while it is unread ("Unread" to a screen reader), the body, then its time
 * and its earlier alerts in one grey line. Unread was a 5% violet tint on the
 * row, which measured 1.07:1 on white and said nothing to a screen reader,
 * and the time was a grey pill beside the title, which read as a button and
 * took a third of the title's line.
 *
 * It never says "You're All Caught Up" for rows it could not read: `status`
 * tells it apart (KAN-1161).
 *
 * Each item is a `Link` with IconButton's focus ring (inset, since the list
 * clips what reaches past it) and its time ("5 minutes ago"). It was a plain `<a>` with no ring and no time, so a keyboard user
 * could not see which item was focused and a click loaded the whole app
 * again. The popover is held open here so a click on an item can close it:
 * a client navigation leaves the bar, and the popover with it, in place.
 * The time is worked out in render, which is safe because the seeker bell
 * fetches its items in an effect, after hydration.
 *
 * Shared with WorkIt Auto Apply's window (KAN-944, D36): a row's link is
 * `linkAs`, next/link's `Link` on the website
 * (components/notifications-menu.tsx), an anchor that opens the page in the
 * window.
 *
 * A client component because PopoverTrigger has to clone the IconButton
 * itself. Written in a server layout, the IconButton would arrive already
 * rendered as its Tooltip, and the trigger's click and ref would land on that
 * rather than on the button, so the popover would never open.
 */
export function NotificationsMenu({
  children,
  className,
  items = [],
  unreadCount = 0,
  onRead,
  onMarkAllRead,
  status = "ready",
  onRetry,
  linkAs: LinkAs = "a",
}: {
  children: ReactNode;
  /** The seeker bar draws it as a grey-filled 40px circle (see
   *  (seeker)/bar.ts);
   *  the company bar keeps the bare 32px glyph. */
  className?: string;
  items?: NotificationItem[];
  unreadCount?: number;
  /** A row was opened: its items' ids, the earlier repeats included. */
  onRead?: (ids: string[]) => void;
  /** Mark All Read; the button shows only with this and something unread. */
  onMarkAllRead?: () => void;
  /** Whether the rows were read; without rows, what the menu says. */
  status?: "loading" | "failed" | "ready";
  /** Try Again, after a failed read. */
  onRetry?: () => void;
  /** What a row renders as its link (see above). */
  linkAs?: ElementType;
}) {
  const [open, setOpen] = useState(false);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <IconButton
            tooltip={false}
            label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : "Notifications"}
            className={cn("group/bell hover:bg-hover relative size-8 rounded-full", className)}
          >
            {/* Swings on its hook once as the pointer arrives. 24px, the sidebar
                icons' size: with no circle round it, 16px read as too small. */}
            <BellIcon className="group-hover/bell:animate-swing size-6 origin-[50%_15%]" />
            {unreadCount > 0 && (
              <span
                aria-hidden
                className="bg-brand ring-surface absolute top-1.5 right-1.5 size-2 rounded-full ring-2"
              />
            )}
          </IconButton>
        }
      />
      <PopoverContent
        align="end"
        sideOffset={8}
        className="w-80 max-w-[calc(100vw-1rem)] gap-0 p-0"
      >
        <div className="border-border-subtle flex items-baseline justify-between gap-4 border-b px-4 py-3">
          <PopoverTitle className="text-subtitle text-ink font-semibold">
            Notifications
          </PopoverTitle>
          {onMarkAllRead && unreadCount > 0 && (
            <Button variant="ghost" onClick={onMarkAllRead}>
              Mark All Read
            </Button>
          )}
        </div>
        {status === "loading" ? (
          <p role="status" className="text-body text-ink-meta px-4 py-6 text-center">
            Loading your notifications…
          </p>
        ) : status === "failed" ? (
          <EmptyState
            compact
            Icon={CloudSlashIcon}
            title="Notifications Aren't Loading Right Now"
            action={
              onRetry && (
                <Button variant="secondary" size="sm" onClick={onRetry}>
                  Try Again
                </Button>
              )
            }
          >
            Check your connection, then try again.
          </EmptyState>
        ) : items.length === 0 ? (
          <EmptyState compact Icon={BellIcon} title="You're All Caught Up">
            {children}
          </EmptyState>
        ) : (
          <ul className="divide-border-subtle max-h-96 divide-y overflow-y-auto overscroll-none rounded-b-xl">
            {groupRepeats(items).map(([item, ...earlier]) => {
              const unread = item.unread || earlier.some((repeat) => repeat.unread);
              return (
                <li key={item.id}>
                  <LinkAs
                    href={item.href}
                    onClick={() => {
                      setOpen(false);
                      if (unread) onRead?.([item, ...earlier].map(({ id }) => id));
                    }}
                    className="hover:bg-hover focus-visible:ring-brand-ring flex flex-col gap-1 px-4 py-3 no-underline transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none focus-visible:ring-inset"
                  >
                    <span className="flex items-center justify-between gap-3">
                      <span className="text-label text-ink font-semibold">{item.title}</span>
                      {unread && (
                        <span className="bg-brand size-2 shrink-0 rounded-full">
                          <span className="sr-only">Unread</span>
                        </span>
                      )}
                    </span>
                    <span className="text-note text-ink-muted">{item.body}</span>
                    <span className="text-note text-ink-meta">
                      {formatDistanceToNowStrict(new Date(item.createdAt), { addSuffix: true })}
                      {earlier.length > 0 &&
                        ` · ${earlier.length} earlier ${earlier.length === 1 ? "alert" : "alerts"}`}
                    </span>
                  </LinkAs>
                </li>
              );
            })}
          </ul>
        )}
      </PopoverContent>
    </Popover>
  );
}
