"use client";

import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useRef, type ReactNode } from "react";

import {
  appMessages,
  sendToAppVia,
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
