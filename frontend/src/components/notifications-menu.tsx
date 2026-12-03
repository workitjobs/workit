"use client";

// Moved to the shared UI (KAN-944, ../shared-ui/notifications-menu.tsx), which WorkIt Auto Apply's window draws too.
// Its rows link with IntentLink here (KAN-1015).
import Link from "@/components/intent-link";
import type { ComponentProps } from "react";

import { NotificationsMenu as SharedNotificationsMenu } from "../shared-ui/notifications-menu.tsx";

export type { NotificationItem } from "../shared-ui/notifications-menu.tsx";

export function NotificationsMenu(
  props: Omit<ComponentProps<typeof SharedNotificationsMenu>, "linkAs">,
) {
  return <SharedNotificationsMenu {...props} linkAs={Link} />;
}
