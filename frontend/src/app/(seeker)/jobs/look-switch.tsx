"use client";

import { useState } from "react";

import { SegmentedToggle } from "@/components/ui/segmented-control";

import { JOBS_LOOK_COOKIE, JOBS_LOOK_ROOT, type JobsLook } from "./look";

/**
 * The trial's switch (./look.ts), pinned to the window's foot, in
 * development only. A pick changes `data-look` on the Jobs pages' root at
 * once, with no request, and keeps it in a cookie for the next draw. The
 * resize tells the job's pinned bar to check again whether its buttons show
 * (./[jobId]/action-bar.tsx).
 */
export function LookSwitch({ look }: { look: JobsLook }) {
  const [shown, setShown] = useState(look);

  function choose(next: JobsLook) {
    setShown(next);
    document.cookie = `${JOBS_LOOK_COOKIE}=${next}; path=/; max-age=31536000; samesite=lax`;
    document.getElementById(JOBS_LOOK_ROOT)?.setAttribute("data-look", next);
    window.dispatchEvent(new Event("resize"));
  }

  return (
    <div className="bg-panel border-border-surface fixed right-4 bottom-4 z-50 flex items-center gap-3 rounded-full border py-1.5 pr-1.5 pl-4 shadow-lg">
      <span className="text-label text-ink">Look</span>
      <SegmentedToggle
        label="Look"
        size="sm"
        value={shown}
        onValueChange={(next) => choose(next as JobsLook)}
        options={[
          { value: "current", label: "Current" },
          { value: "new", label: "New" },
        ]}
      />
    </div>
  );
}
