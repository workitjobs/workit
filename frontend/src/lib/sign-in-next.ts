import { EXTENSION_STEP_PATH } from "../app/onboarding/applicant/steps.ts";

/**
 * Where a sign-in started from another page goes back to: `/login?next=`, and
 * the Google and LinkedIn sign-ins started there, through their callbacks.
 * Only the connector's consent page (KAN-377), the desktop app's sign-in page
 * (KAN-723) and onboarding's extension step, reached today through
 * `/extension-setup`'s "I Already Have One" button (KAN-495), so the parameter
 * can't make the sign-in page an open redirect. Null for anything else.
 */
export function signInNext(next: unknown): string | null {
  if (typeof next !== "string" || next.includes("//") || next.includes("\\")) return null;
  return next.startsWith("/connect/claude?") ||
    next.startsWith("/app-sign-in?") ||
    next === EXTENSION_STEP_PATH
    ? next
    : null;
}

/**
 * The desktop app's sign-in page, for the way back through /login. It keeps
 * `code=1`, the app's request for a code to paste: without it, a browser that
 * was signed out opened an app link that no app takes, and showed no code
 * (KAN-1093).
 */
export function appSignInPath(challenge: string, wantsCode: boolean): string {
  return `/app-sign-in?challenge=${challenge}${wantsCode ? "&code=1" : ""}`;
}

/**
 * The link between /login and /signup that keeps where the visitor is going
 * back to (KAN-934): the desktop app's Create a WorkIt Account opens /signup
 * with its sign-in page as `next`, and a visitor who switches to the other
 * card keeps it. Only a `next` that `signInNext` allows rides along.
 */
export function withNext(path: "/login" | "/signup", next: unknown): string {
  const back = signInNext(next);
  return back ? `${path}?next=${encodeURIComponent(back)}` : path;
}
