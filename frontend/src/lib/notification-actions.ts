"use server";

import { applicantCall } from "@/lib/applicant-call";

import {
  notificationItems,
  type BellRows,
  type NotificationList,
} from "../shared-ui/notification-items.ts";

/** The bell's data: its rows, newest first, and the unread badge's count.
 *  A failed read says so in the bell's own menu, with Try Again (KAN-1161):
 *  it showed "You're All Caught Up" until then. The rows are
 *  built by the shared `notificationItems`, which WorkIt Auto Apply's
 *  window uses too. */
export async function getNotifications(): Promise<BellRows> {
  const { data } = await applicantCall<NotificationList>("/notifications?limit=20");
  return notificationItems(data);
}

export async function markNotificationsRead(ids?: string[]): Promise<void> {
  await applicantCall<NotificationList>("/notifications/read", {
    method: "POST",
    ...(ids && { body: JSON.stringify({ ids }) }),
  });
}
