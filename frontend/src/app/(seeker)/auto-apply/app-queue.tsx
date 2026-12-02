"use client";

import { LightningRoundedIcon } from "@/components/custom-icons";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { showAppQueue } from "@/components/workit-app";

/**
 * The Queue tab's page in WorkIt Auto Apply's window (D36): the app draws the
 * live queue in its own view, so this page only asks it to (`queue/show`,
 * lib/workit-app.ts), once on arrival, and holds a line and a button in case
 * the student comes back here. The Queue tab and the rail's Auto Apply row
 * ask the app without coming here; this page is for every other way in (a
 * toast's View Queue, Back, an old link). It reads nothing: the website's
 * queue and its Chrome extension notices make no sense in the app.
 */
export function AppQueue() {
  const asked = useRef(false);
  useEffect(() => {
    // Once, though Strict Mode runs an effect twice in development.
    if (asked.current) return;
    asked.current = true;
    showAppQueue();
  }, []);

  return (
    <EmptyState
      Icon={LightningRoundedIcon}
      title="Your Queue Is in WorkIt Auto Apply"
      action={
        <Button variant="secondary" size="sm" onClick={() => showAppQueue()}>
          Show My Queue
        </Button>
      }
    >
      The app fills your queued applications and shows each one as it goes.
    </EmptyState>
  );
}
