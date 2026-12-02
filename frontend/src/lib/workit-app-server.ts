import "server-only";

import { cookies, headers } from "next/headers";

import { appModeOf, DEV_APP_COOKIE, type AppMode } from "./workit-app";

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
  if (process.env.NODE_ENV !== "development") return appModeOf(userAgent);
  const dev = (await cookies()).get(DEV_APP_COOKIE)?.value;
  return appModeOf(dev ? `${userAgent} ${decodeURIComponent(dev)}` : userAgent);
}
