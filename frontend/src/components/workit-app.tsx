"use client";

import { createContext, useContext, type ReactNode } from "react";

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

/** Sends one message to the app (never throws, never waits). */
export function sendToApp(message: AppMessage): SendResult {
  return sendToAppVia(window, message);
}

/** Asks the app to show its Auto Apply Queue. True when the app took it,
 *  so the caller skips the website's own queue; false with no app. */
export function showAppQueue(): boolean {
  return sendToApp(appMessages.showQueue()).sent;
}

/** Its children, only outside the app: for what makes no sense in the
 *  app's window (the Chrome extension's notices and pages). */
export function OutsideApp({ children }: { children: ReactNode }) {
  return useAppMode() ? null : children;
}
