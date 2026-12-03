"use client";

import Link from "@/components/intent-link";

import { getNotifications, markNotificationsRead } from "@/lib/notification-actions";

import { NotificationsBell } from "../../shared-ui/notifications-bell.tsx";

/**
 * The seeker bar's bell, fed for the first time (KAN-298) — the one caller
 * of NotificationsMenu's items/unreadCount/onRead/onMarkAllRead props; the company
 * bar still renders the shared component bare, so its own "nothing feeds it
 * yet" behavior is untouched.
 *
 * Fetched on mount, not lazily on first open: the unread badge has to show
 * without the student opening the bell first, or it could never earn the
 * click that would reveal it. Opening a row marks it read, with its
 * group's repeats, and Mark All Read marks the rest (KAN-829); opening the
 * popover marked everything read until then. The badge and the rows' tint
 * change at once rather than waiting on the round trip.
 */
export function SeekerNotificationsBell({ className }: { className?: string }) {
  // Its rows and their marking are the shared bell's (../../shared-ui/notifications-bell.tsx), which WorkIt Auto
  // Apply's window draws too; here it reads through the server actions and links with IntentLink (KAN-1015).
  return (
    <NotificationsBell
      load={getNotifications}
      markRead={markNotificationsRead}
      className={className}
      linkAs={Link}
    />
  );
}
