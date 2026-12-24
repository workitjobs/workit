/**
 * WorkIt for Mac, the desktop app (KAN-723), as the website offers it
 * (KAN-922). It was WorkIt Auto Apply until 2026-12-21 (KAN-1126): the
 * app is named WorkIt now, and the website calls it WorkIt for Mac.
 *
 * Where the app's DMG (`WorkIt.dmg` as it downloads) comes from, or null while there is no
 * build to download. W8 of docs/desktop_application_auto_apply.md makes the
 * signed, notarized DMG and puts it on Cloudflare R2, always at this one
 * address, so each publish (`.github/workflows/publish-app.yml`) moves the
 * link to the newest build with no change here. Set on 2026-12-22
 * (KAN-1045), after the first notarized build, 202612220306.
 *
 * Set it back to null only to take the app off the website. While it is
 * null, nothing offers a file that does not exist: the home
 * hero's Download for Mac, the Auto Apply page's Mac answer, the app's top
 * bar button and the Auto Apply queue's offer stay hidden, and the public
 * `/download` page and the header's Download link, which stay public (the
 * user's call, 2026-11-19), draw the page's Mac buttons faded with Coming
 * soon on them, with no link. The beta's
 * daily model limit is not guarded here: a public link lets anyone
 * download, so a limit on who may use the app belongs at its sign-in.
 */
export const DESKTOP_DOWNLOAD_URL: string | null =
  "https://downloads.workitjobs.ai/WorkIt-Auto-Apply.dmg";

/**
 * Where WorkIt for Windows' Setup comes from (KAN-1154), or null while
 * there is none: the Download page then draws each Windows button faded
 * with Coming soon on it and no link, as the Mac's were before their build.
 * KAN-859's publish puts the Setup at
 * `https://downloads.workitjobs.ai/windows/WorkIt-Auto-Apply-Setup.exe`
 * (it saves as "WorkIt Setup.exe"), which answered 404 on 2026-12-23. Set
 * this to that address after the first publish; nothing else changes.
 */
export const WINDOWS_DOWNLOAD_URL: string | null = null;

/** The page that offers the app: the marketing site's Download
 *  (app/(landing)/download/, KAN-933). */
export const DESKTOP_PAGE = "/download";

/** What the app needs (D17, D18 and W8 of the design doc) and its price
 *  (D6: a free beta with a daily Usage cap), for the Download page. */
export const DESKTOP_NEEDS = {
  /** The Mac card's line ends on it; Google Chrome is the FAQ's. */
  mac: "Apple Silicon Macs on macOS 13 or later",
  /** The Windows card's. Windows 11 is the one version the team ran the
   *  app on (docs/windows_desktop.md), so no line claims Windows 10. */
  windows: "Windows 11",
  /** The hero's line under its buttons. */
  price: "Free during the beta, with a daily usage limit",
} as const;
