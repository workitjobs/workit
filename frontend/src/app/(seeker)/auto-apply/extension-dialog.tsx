"use client";

import { useSyncExternalStore } from "react";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import { Button, buttonClasses } from "@/components/ui/button";
import { useAppMode } from "@/components/workit-app";
import { EXTENSION_INSTALL_URL } from "@/lib/autofill-extension";

/**
 * The ask for the Chrome extension, the one thing Auto Apply can't run
 * without, as a dialog at the moment a student presses Auto Apply without
 * it (2026-12-21, the user's call). It was a yellow notice over the queue
 * whenever the extension was missing (`ExtensionNotice`, 2026-11-23, in git's history), which
 * the user found cluttered the page; the press is when the student wants
 * the extension, so the ask waits for it.
 *
 * WHERE IT ASKS. Every way a job starts filling asks the extension to open
 * it (`openNextApplication`), which answers `not_installed` when there is
 * none: a job's Auto Apply on its card, its page or the Jobs page's Apply
 * button (./auto-apply-button.tsx), Add Jobs (./add-jobs-dialog.tsx) and
 * Up Next's Auto Apply (./up-next.tsx). The first two queue the job anyway,
 * so they ask once a tab (`once`): a student without Chrome who queues ten
 * jobs from the feed is asked one time, not ten. Up Next's Auto Apply asks
 * every time, since filling is all it does.
 *
 * ONE DIALOG FOR THE SEEKER PAGES: `askForExtension` opens the one copy
 * the seeker layout draws (`ExtensionDialog`), so a card on the feed needs
 * no dialog of its own. Never in WorkIt Auto Apply's window (D36): the app
 * fills the queue there, and the buttons tell the app instead.
 */
export function askForExtension({ once = false }: { once?: boolean } = {}) {
  if (once) {
    try {
      if (sessionStorage.getItem(ASKED) === "1") return;
      sessionStorage.setItem(ASKED, "1");
    } catch {
      // Storage refused: ask, as on a first press.
    }
  }
  setOpen(true);
}

const ASKED = "workit-extension-asked";

let open = false;
const listeners = new Set<() => void>();
function setOpen(next: boolean) {
  open = next;
  listeners.forEach((listener) => listener());
}
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function ExtensionDialog() {
  const shown = useSyncExternalStore(
    subscribe,
    () => open,
    () => false,
  );
  const inApp = useAppMode() != null;
  if (inApp) return null;
  return (
    <Dialog open={shown} onOpenChange={setOpen}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Add the WorkIt Extension</DialogTitle>
          <DialogDescription>
            Auto Apply fills out your applications with the WorkIt extension for Chrome. Your queued
            jobs wait in Auto Apply until you add it.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="secondary" onClick={() => setOpen(false)}>
            Not Now
          </Button>
          <a
            href={EXTENSION_INSTALL_URL}
            target="_blank"
            rel="noreferrer"
            onClick={() => setOpen(false)}
            className={buttonClasses()}
          >
            Add to Chrome
            <span className="sr-only"> (opens the Chrome Web Store in a new tab)</span>
          </a>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
