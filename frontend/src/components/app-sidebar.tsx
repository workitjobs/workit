"use client";

// The panel moved to the shared UI (KAN-944, ../shared-ui/app-sidebar.tsx), which WorkIt Auto Apply's window draws
// too. What is Next's stays here: the links are next/link's, as IntentLink (./intent-link.tsx: prefetched on the
// student's intent, never because they are in view, KAN-1015), the pathname is the router's, and a row's pending
// navigation is read with useLinkStatus.
import { useLinkStatus } from "next/link";
import Link from "@/components/intent-link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, type ComponentProps } from "react";

import {
  AppSidebar as SharedAppSidebar,
  type PendingMarkProps,
} from "../shared-ui/app-sidebar.tsx";

export {
  RailSidebarProvider,
  type SidebarNavGroup,
  type SidebarNavItem,
} from "../shared-ui/app-sidebar.tsx";

export function AppSidebar(
  props: Omit<ComponentProps<typeof SharedAppSidebar>, "pathname" | "linkAs" | "PendingMark">,
) {
  const pathname = usePathname();
  return (
    <SharedAppSidebar {...props} pathname={pathname} linkAs={Link} PendingMark={PendingMark} />
  );
}

/**
 * Inside a row's <Link> (SidebarMenuButton's render prop keeps its children
 * in the link): tells the menu when that link's navigation starts and ends,
 * through Next's useLinkStatus, which reads the nearest Link's state. Draws
 * nothing. The callback is read from a ref, so a re-render's new function
 * does not report again.
 */
function PendingMark({ onPending }: PendingMarkProps) {
  const { pending } = useLinkStatus();
  const report = useRef(onPending);
  useEffect(() => {
    report.current = onPending;
  });
  useEffect(() => {
    report.current(pending);
  }, [pending]);
  return null;
}
