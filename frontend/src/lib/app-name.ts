/**
 * The desktop app's name on a page the app itself sent the student to: its
 * Connect page and the sign-in before it (KAN-860). The app opens them in the
 * default browser of the computer it runs on, so the browser's own user agent
 * says which app that is. Android says "Linux" too, and runs no app of ours.
 */
export function appName(userAgent: string | null): "WorkIt for Mac" | "WorkIt for Linux" {
  const linux = /\bLinux\b/.test(userAgent ?? "") && !/\bAndroid\b/.test(userAgent ?? "");
  return linux ? "WorkIt for Linux" : "WorkIt for Mac";
}
