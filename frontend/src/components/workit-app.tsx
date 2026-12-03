"use client";

// PrefetchKind is Next's own enum for router.prefetch's `kind` (its public
// PrefetchOptions type names it); `FULL` fetches the whole page, as a
// Link with prefetch={true} does.
import { PrefetchKind } from "next/dist/client/components/router-reducer/router-reducer-types";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useRef, type ReactNode } from "react";

import {
  APP_HOOK,
  appMessages,
  isAppPath,
  sendToAppVia,
  type AppHook,
  type AppMessage,
  type AppMode,
  type SendResult,
} from "@/lib/workit-app";

/**
 * The website inside WorkIt Auto Apply's window, for client components
 * (D36; the rules are in lib/workit-app.ts). The seeker shell reads the mode
 * on the server (lib/workit-app-server.ts) and passes it here, so the
 * server's HTML and the browser's first render agree; outside the shell, or
 * outside the app, it is null and every part draws as it always has.
 */
const AppModeContext = createContext<AppMode | null>(null);

export function AppModeProvider({ mode, children }: { mode: AppMode | null; children: ReactNode }) {
  return <AppModeContext value={mode}>{children}</AppModeContext>;
}

/** The app's mode, or null in a browser. It hides and reroutes; it never grants. */
export function useAppMode(): AppMode | null {
  return useContext(AppModeContext);
}

/** Tells the app something (never throws, never waits). */
export function sendToApp(message: AppMessage): SendResult {
  return sendToAppVia(window, message);
}

/** Its children, only outside the app: for what makes no sense in the
 *  app's window (the Chrome extension's notices and pages). */
export function OutsideApp({ children }: { children: ReactNode }) {
  return useAppMode() ? null : children;
}

/**
 * Tells the app which page shows, in its window: `ready` once the shell
 * first draws a page on a full load, then `page` on each move to another
 * (a link, Back, a redirect), so the app's rail follows and the app draws
 * its own queue on `/auto-apply`. The pathname only: a query can hold a
 * search's words. Draws nothing.
 */
export function AppPageReport() {
  const mode = useAppMode();
  const pathname = usePathname();
  const told = useRef<string | null>(null);
  useEffect(() => {
    if (!mode || told.current === pathname) return;
    const first = told.current === null;
    told.current = pathname;
    sendToApp(first ? appMessages.ready(pathname) : appMessages.page(pathname));
  }, [mode, pathname]);
  return null;
}

/**
 * Lets the app move this page the way a link does (2026-12-03): in its
 * window, `window.__workitApp` (`APP_HOOK`) holds `go(path)`, which moves
 * the page with Next's router, and `prefetch(path)`, which fetches a page
 * ahead of a click, for the app's rail. The app called a full load of the
 * page's address for every row it pressed (apply-agent's site_view.py): the
 * whole page drew again each time, its scripts and shell included, and every
 * press showed a skeleton (0.8 to 3.2 s, measured that day). With the
 * router, a page seen in the last minutes draws at once (next.config.ts's
 * staleTimes) and the shell stays.
 *
 * Only the app's way into the page, never out of it: the app calls these;
 * nothing here tells the app anything (the website's messages to the app
 * stay `sendToApp`'s, which ask it nothing). Each takes only a path of this
 * site (`isAppPath`) and answers whether it took it, so the app loads the
 * address itself when it did not. Present only in the app's mode, gone with
 * the shell.
 */
export function AppNavigation() {
  const mode = useAppMode();
  const router = useRouter();
  useEffect(() => {
    if (!mode) return;
    const hook: AppHook = Object.freeze({
      go(path: unknown) {
        if (!isAppPath(path)) return false;
        router.push(path);
        return true;
      },
      prefetch(path: unknown) {
        if (!isAppPath(path)) return false;
        router.prefetch(path, { kind: PrefetchKind.FULL });
        return true;
      },
    });
    Object.defineProperty(window, APP_HOOK, { value: hook, configurable: true });
    return () => {
      delete (window as unknown as Record<string, unknown>)[APP_HOOK];
    };
  }, [mode, router]);
  return null;
}
