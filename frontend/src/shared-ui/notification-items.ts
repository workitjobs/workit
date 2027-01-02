import type { NotificationItem } from "./notifications-menu.tsx";

/**
 * The bell's rows from the API's answer (GET /applicants/{id}/notifications),
 * one copy for the website (lib/notification-actions.ts, on the server) and
 * WorkIt Auto Apply's window (its bridge's `notifications`), so the two bells
 * show the same rows and link them to the same pages (KAN-944, D36).
 */

type DigestJob = { job_id: string; title: string; company: string; match: number };

export type NotificationResponse = {
  id: string;
  type: string;
  title: string;
  body: string;
  data: DigestJob[];
  read_at: string | null;
  created_at: string;
};

export type NotificationList = { notifications: NotificationResponse[]; unread_count: number };

/** One row's link. A job_alert digest is several jobs, not one, so the row
 *  points at the Jobs page's own Best Match sort rather than guessing which
 *  job the student meant to click — the same sort the digest itself scored
 *  by. Any other future notification type falls back to the Jobs page too,
 *  until it has a real destination of its own. */
function hrefFor(notification: NotificationResponse): string {
  if (notification.type === "job_alert") return "/jobs?sort=match";
  return "/jobs";
}

/** What the bell loads. `failed` is a read that gave no list: the bell then
 *  says so, never "You're All Caught Up" (KAN-1161). */
export type BellRows = { items: NotificationItem[]; unreadCount: number; failed: boolean };

/** A job alert's title without its day. The API writes "Your 4 Best Matches
 *  Today", which is right in that day's email, but the row stays in the bell
 *  and read "Today" beside "3 days ago" (KAN-1161). Taken off here, so the
 *  rows already saved read right too. */
function titleOf({ type, title }: NotificationResponse): string {
  return type === "job_alert" ? title.replace(/ Today$/, "") : title;
}

export function notificationItems(data: NotificationList | null | undefined): BellRows {
  // No answer, or one that isn't the list (the window's bridge answers a call it can't make with {error}).
  if (!data || !Array.isArray(data.notifications))
    return { items: [], unreadCount: 0, failed: true };
  return {
    items: data.notifications.map((n) => ({
      id: n.id,
      kind: n.type,
      title: titleOf(n),
      body: n.body,
      href: hrefFor(n),
      unread: n.read_at === null,
      createdAt: n.created_at,
    })),
    unreadCount: data.unread_count,
    failed: false,
  };
}
