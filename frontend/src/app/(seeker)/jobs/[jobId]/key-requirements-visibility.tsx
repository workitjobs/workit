"use client";

import { TargetIcon } from "@phosphor-icons/react/ssr";
import { useId, useSyncExternalStore, type ReactNode } from "react";

import { Button } from "@/components/ui/button";

import { JobCard } from "./job-card";

const PREFERENCE_KEY = "workit:key-requirements-hidden";
const CHANGE_EVENT = "workit:key-requirements-visibility";
let fallbackHidden: boolean | null = null;

function subscribe(onChange: () => void) {
  function onStorage(event: StorageEvent) {
    if (event.key !== null && event.key !== PREFERENCE_KEY) return;
    fallbackHidden = null;
    onChange();
  }
  window.addEventListener("storage", onStorage);
  window.addEventListener(CHANGE_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(CHANGE_EVENT, onChange);
  };
}

function getSnapshot() {
  if (fallbackHidden !== null) return fallbackHidden;
  try {
    return window.localStorage.getItem(PREFERENCE_KEY) === "true";
  } catch {
    return false;
  }
}

function getServerSnapshot() {
  return false;
}

export function KeyRequirementsVisibility({ children }: { children: ReactNode }) {
  const hidden = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const contentId = useId();
  const titleId = useId();

  function toggle() {
    fallbackHidden = !hidden;
    try {
      window.localStorage.setItem(PREFERENCE_KEY, String(!hidden));
    } catch {
      // Keep the control usable when the browser blocks persistent storage.
    }
    window.dispatchEvent(new Event(CHANGE_EVENT));
  }

  // A card of the job's (`JobPanel`, ./job-view.tsx), as each of the
  // description's sections is (the draft of 2026-12-15). Its heading is
  // drawn as theirs are (./description.tsx, `Heading`), 20px at 600 beside
  // a 24px grey glyph, since the cards stand one under the other: as a 16px
  // card title above 20px section headings it read upside down (2026-11-10).
  return (
    <JobCard aria-labelledby={titleId}>
      <div className="flex items-center justify-between gap-4">
        <h2 id={titleId} className="text-title text-ink flex items-center gap-2">
          <TargetIcon aria-hidden className="text-ink-meta size-6 shrink-0" />
          Key Requirements
        </h2>
        <Button
          variant="section"
          onClick={toggle}
          aria-expanded={!hidden}
          aria-controls={contentId}
          aria-label={hidden ? "Show Key Requirements" : "Hide Key Requirements"}
        >
          {hidden ? "Show" : "Hide"}
        </Button>
      </div>
      <div id={contentId} hidden={hidden}>
        {children}
      </div>
    </JobCard>
  );
}
