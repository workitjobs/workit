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
 * null, nothing offers a file that does not exist: /login's
 * download button stays hidden, and the public
 * `/download` page, which stays public with the header's Download link (the
 * user's call, 2026-11-19), says "Mac coming soon" on a grey button with
 * no link, as it says of Windows today. The Auto Apply
 * feature page names the app either way. The beta's
 * daily model limit is not guarded here: a public link lets anyone
 * download, so a limit on who may use the app belongs at its sign-in.
 */
export const DESKTOP_DOWNLOAD_URL: string | null =
  "https://downloads.workitjobs.ai/WorkIt-Auto-Apply.dmg";

/** The page that offers the app: the marketing site's Download
 *  (app/(landing)/download/, KAN-933). */
export const DESKTOP_PAGE = "/download";

/** What the app needs (D17, D18 and W8 of the design doc) and its price
 *  (D6: a free beta with a daily Usage cap), for the Download page. */
export const DESKTOP_NEEDS = {
  /** The line under the hero's buttons ends on it; Google Chrome is the FAQ's. */
  mac: "Apple Silicon Macs on macOS 13 or later",
  /** The same line's start. */
  price: "Free during the beta, with a daily usage limit",
} as const;

/**
 * Who presses Submit, the question both the Download page and the Auto
 * Apply page answer, in one place so they never disagree (the user's copy
 * review, 2026-12-24). In the browser it is always the student: the
 * extension never submits, and has no setting for it. The desktop app
 * waits for the student's approval (ADR 0006).
 *
 * AUTO-SUBMIT IS LEFT OUT UNTIL ITS BUILD IS PUBLISHED: the switch
 * (KAN-1037, apply.auto_submit) merged on 2026-12-23, and the app at
 * DESKTOP_DOWNLOAD_URL was built on 2026-12-21, without it. Once a build
 * that has it is there, the answer goes on: "By default, each one waits for
 * your approval first. Turn on Auto-submit in Settings, and forms with
 * nothing left to check are sent after a short wait, unless you cancel."
 */
export const WHO_SUBMITS = {
  question: "Does WorkIt submit applications for me?",
  answer: {
    desktop: "Yes, once you approve it. Each filled form waits for you to check it first.",
    browser: "No. The extension fills in the form, and you press Submit.",
  },
} as const;
