"use client";

import { useEffect, useState, type ElementType } from "react";

import { NotificationsMenu, type NotificationItem } from "./notifications-menu.tsx";

/**
 * The seeker bar's bell with its rows (KAN-298), one copy for the website
 * ((seeker)/seeker-notifications-bell.tsx, which reads through its server
 * actions) and WorkIt Auto Apply's window (through its bridge), KAN-944, D36.
 *
 * Fetched on mount, not lazily on first open: the unread badge has to show
 * without the student opening the bell first, or it could never earn the
 * click that would reveal it. Opening a row marks it read, with its
 * group's repeats, and Mark All Read marks the rest (KAN-829); opening the
 * popover marked everything read until then. The badge and the rows' tint
 * change at once rather than waiting on the round trip.
 */
export function NotificationsBell({
  load,
  markRead,
  className,
  linkAs,
}: {
  /** The rows and the unread count; a failed read gives none. */
  load: () => Promise<{ items: NotificationItem[]; unreadCount: number }>;
  /** Marks these ids read, or every one with none. */
  markRead: (ids?: string[]) => unknown;
  className?: string;
  /** What a row renders as its link (./notifications-menu.tsx). */
  linkAs?: ElementType;
}) {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    let cancelled = false;
    load().then(({ items, unreadCount }) => {
      if (!cancelled) {
        setItems(items);
        setUnreadCount(unreadCount);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [load]);

  function read(ids: string[]) {
    const opened = new Set(ids);
    const newlyRead = items.filter((item) => item.unread && opened.has(item.id)).length;
    setUnreadCount((count) => Math.max(0, count - newlyRead));
    setItems((current) =>
      current.map((item) => (opened.has(item.id) ? { ...item, unread: false } : item)),
    );
    markRead(ids);
  }

  function readAll() {
    setUnreadCount(0);
    setItems((current) => current.map((item) => ({ ...item, unread: false })));
    markRead();
  }

  return (
    <NotificationsMenu
      className={className}
      items={items}
      unreadCount={unreadCount}
      onRead={read}
      onMarkAllRead={readAll}
      linkAs={linkAs}
    >
      New matches and replies from employers will show up here.
    </NotificationsMenu>
  );
}
