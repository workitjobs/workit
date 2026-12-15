import "server-only";

import { cookies, headers } from "next/headers";

import { APP_HANDLER, appModeOf, DEV_APP_COOKIE, FAKE_APP_KEY, type AppMode } from "./workit-app";

/**
 * The mode this request asks for (./workit-app.ts): the user agent's
 * `WorkItAutoApply/<version>` token, or null outside WorkIt Auto Apply.
 *
 * A request-time read, so only a page or layout that is per request already
 * may call it (the seeker shell, which reads the session). Never the root
 * layout or the root not-found (frontend/CLAUDE.md: they stay static).
 *
 * In development only, the `workit-dev-app` cookie adds its text to the
 * user agent, so the fake app (/dev/app-host) can try the mode in a normal
 * browser. A production build never reads it.
 */
export async function getAppMode(): Promise<AppMode | null> {
  const userAgent = (await headers()).get("user-agent") ?? "";
  const dev = await devToken();
  return appModeOf(dev ? `${userAgent} ${dev}` : userAgent);
}

/**
 * The fake app's stand-in for WebKit's handler, as a script for the seeker
 * shell to put before any of the page's own: in development only, while the
 * fake app's cookie is set, on a page framed by it, and only where no real
 * `workitApp` handler exists. It hands each message to the frame's parent
 * (/dev/app-host) with postMessage. WebKit adds the real handler before a
 * page's scripts run, so the shell's `ready` reaches the app; a shim added
 * on the frame's load came too late for it.
 */
export async function getFakeAppShim(): Promise<string | null> {
  if (!(await devToken())) return null;
  return `(function(){if(window.parent===window)return;var w=window.webkit=window.webkit||{};var h=w.messageHandlers=w.messageHandlers||{};if(h[${JSON.stringify(APP_HANDLER)}])return;h[${JSON.stringify(APP_HANDLER)}]={postMessage:function(m){window.parent.postMessage({${FAKE_APP_KEY}:m},location.origin)}}})();`;
}

/** The fake app's cookie text, in development only. */
async function devToken(): Promise<string | null> {
  if (process.env.NODE_ENV !== "development") return null;
  const value = (await cookies()).get(DEV_APP_COOKIE)?.value;
  return value ? decodeURIComponent(value) : null;
}
