"use server";

import type { NotificationItem } from "@/components/notifications-menu";
import { applicantCall } from "@/lib/applicant-call";

import { notificationItems, type NotificationList } from "../shared-ui/notification-items.ts";

/** The bell's data: its rows, newest first, and the unread badge's count.
 *  A failed read shows the bell's existing empty state rather than an
 *  error — notifications are not worth a broken bar over. The rows are
 *  built by the shared `notificationItems`, which WorkIt Auto Apply's
 *  window uses too. */
export async function getNotifications(): Promise<{
  items: NotificationItem[];
  unreadCount: number;
}> {
  const { data } = await applicantCall<NotificationList>("/notifications?limit=20");
  return notificationItems(data);
}

export async function markNotificationsRead(ids?: string[]): Promise<void> {
  await applicantCall<NotificationList>("/notifications/read", {
    method: "POST",
    ...(ids && { body: JSON.stringify({ ids }) }),
  });
}
