"use client";

// Moved to the shared UI (KAN-944, ../shared-ui/account-menu.tsx), which WorkIt Auto Apply's window draws too. Here
// its links are IntentLink's (next/link prefetched on intent, KAN-1015), and Sign Out first clears the drafts this browser keeps for the student
// (lib/local-drafts.ts): they belong to this student alone.
import Link from "@/components/intent-link";
import type { ComponentProps } from "react";

import { clearLocalDrafts } from "@/lib/local-drafts";

import { AccountMenu as SharedAccountMenu } from "../shared-ui/account-menu.tsx";

export type { AccountMenuItem } from "../shared-ui/account-menu.tsx";

export function AccountMenu({
  onSignOut,
  ...props
}: Omit<
  ComponentProps<typeof SharedAccountMenu>,
  "linkAs" | "signOutNote" | "signOutLabel" | "onOpenChange"
>) {
  return (
    <SharedAccountMenu
      {...props}
      linkAs={Link}
      onSignOut={
        onSignOut &&
        (() => {
          clearLocalDrafts();
          return onSignOut();
        })
      }
    />
  );
}
