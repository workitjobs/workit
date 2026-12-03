/**
 * THE WEBSITE INSIDE WORKIT AUTO APPLY (D36, W14 of
 * docs/desktop_application_auto_apply.md): how a page knows it is in the
 * app's window, and the messages it sends to the app. Pure, so
 * `node --test` runs it (./workit-app.test.ts); the React side is
 * components/workit-app.tsx, and the server's read is ./workit-app-server.ts.
 *
 * THE APP'S WEB VIEW ADDS A TOKEN TO ITS USER AGENT: `WorkItAutoApply/<the
 * app's version>` (`WorkItAutoApply/1` today, set through WKWebView's
 * applicationNameForUserAgent). The app draws the rail and the top bar
 * itself, so the website then draws the page alone; `WorkItFrame/full`
 * beside the token asks for the website's own rail and bar instead. A user
 * agent can be faked, so the mode only hides and reroutes; it never grants
 * anything. What a page may read or write is the API's to decide, on the
 * session, as everywhere.
 *
 * THE MESSAGES ONLY TELL THE APP WHAT HAPPENED; NONE ASKS IT TO ACT (the
 * user's call, 2026-12-02, with the app's handler in
 * apply-agent/src/apply/site_view.py): the website's code comes from the
 * network, which the app does not vet, so no message starts a fill, opens a
 * screen or touches the Mac. The app decides what to do with what it hears:
 * it shows its own queue when the page is `/auto-apply`, and starts a job by
 * its own rule once the queue changed. They go through one WebKit message
 * handler, `workitApp`; each is `{ v: 1, type, ...fields }` with exactly
 * that type's fields, at most 4,096 characters as JSON. The app's handler
 * takes only the main frame on the website's origin and checks the same
 * shapes (`checkAppMessage` here and `read` there). A new type, a new field
 * or a changed meaning changes both sides, and a changed meaning raises `v`.
 */

/** The user agent token the app's web view adds. */
export const APP_TOKEN = "WorkItAutoApply";

/** The token beside it that asks the website for its own rail and top bar. */
export const FULL_FRAME_TOKEN = "WorkItFrame/full";

/** `embedded`: the app draws the rail and the top bar, and the website the
 *  page alone (the app's choice, option (a) in docs/apply-window.md).
 *  `full`: the website draws its own rail and top bar. */
export type AppFrame = "embedded" | "full";

/** The website in the app's window: the app's version and who draws the frame. */
export type AppMode = { version: string; frame: AppFrame };

// The token, as its own word: `Foo-WorkItAutoApply/1` or `WorkItAutoApplyX/1`
// is not it. A version is numbers and dots, with an optional pre-release or
// build part (`1`, `0.9.0-beta.2`, `1.0.0+44`).
const APP_PATTERN =
  /(?:^|[\s(;])WorkItAutoApply\/(\d+(?:\.\d+){0,3}(?:[-+][0-9A-Za-z.-]+)?)(?=$|[\s);])/;
const FULL_PATTERN = /(?:^|[\s(;])WorkItFrame\/full(?=$|[\s);])/;

/** The mode a user agent asks for, or null outside the app. */
export function appModeOf(userAgent: string | null | undefined): AppMode | null {
  if (!userAgent) return null;
  const app = APP_PATTERN.exec(userAgent);
  if (!app) return null;
  return { version: app[1], frame: FULL_PATTERN.test(userAgent) ? "full" : "embedded" };
}

/** The dev-only cookie that stands in for the token in a normal browser
 *  (the fake app at /dev/app-host): its value is user agent text, read only
 *  where NODE_ENV is development (./workit-app-server.ts). */
export const DEV_APP_COOKIE = "workit-dev-app";

/** The key the fake app's stand-in handler wraps each message in, posted
 *  to /dev/app-host (./workit-app-server.ts, `getFakeAppShim`). */
export const FAKE_APP_KEY = "workitFakeApp";

/** The WebKit message handler the app registers. */
export const APP_HANDLER = "workitApp";

/** The messages' version. A new shape is a new version, never a changed one. */
export const APP_MESSAGE_VERSION = 1;

/** A message's most characters, as JSON, and a path's (the app's MAX_MESSAGE, MAX_PATH). */
export const MAX_MESSAGE = 4096;
export const MAX_PATH = 2048;

/**
 * Every message the website sends the app, version 1. Each only tells:
 *
 * - `ready`: the in-the-app mode has drawn a page, on a full load. `path`
 *   is the page's pathname, never its query (a search's words stay out).
 * - `page`: the website moved to another page on its own (a link, Back), so
 *   the app's rail follows. `/auto-apply` is the queue, which the app draws.
 * - `signed-out`: the website lost its session; the app hands it a new one.
 *   No page sends it yet: a lost session lands on /login, which the app's
 *   web view catches itself.
 * - `queue-changed`: the student queued a job, took one out, or undid
 *   either, through WorkIt's API. The app reads its queue again and starts
 *   or drops jobs by its own rule.
 */
export type AppMessage =
  | { v: 1; type: "ready"; path: string }
  | { v: 1; type: "page"; path: string }
  | { v: 1; type: "signed-out" }
  | { v: 1; type: "queue-changed" };

export type AppMessageType = AppMessage["type"];

/** The messages, built the one way. */
export const appMessages = {
  ready: (path: string): AppMessage => ({ v: 1, type: "ready", path }),
  page: (path: string): AppMessage => ({ v: 1, type: "page", path }),
  signedOut: (): AppMessage => ({ v: 1, type: "signed-out" }),
  queueChanged: (): AppMessage => ({ v: 1, type: "queue-changed" }),
};

/** Where the website puts the app's way into the page
 *  (components/workit-app.tsx's `AppNavigation`, 2026-12-03): the window's
 *  `__workitApp`, which apply-agent's `site_view.py` calls by this name. */
export const APP_HOOK = "__workitApp";

/** What the app may ask of the page: move to a path of this site, or fetch
 *  one ahead of a click. Each answers whether it took the path. */
export type AppHook = Readonly<{
  go(path: unknown): boolean;
  prefetch(path: unknown): boolean;
}>;

/** A page's path as the app takes it: from the site's root, not another
 *  site's (`//`), no backslash, no control character, at most MAX_PATH. */
export function isAppPath(value: unknown): value is string {
  return (
    typeof value === "string" &&
    value.length > 0 &&
    value.length <= MAX_PATH &&
    value.startsWith("/") &&
    !value.startsWith("//") &&
    !value.includes("\\") &&
    !/[\x00-\x1f\x7f]/.test(value)
  );
}

/** Each type's fields, besides `v` and `type`, and each field's kind. */
const FIELDS: Record<AppMessageType, Record<string, (value: unknown) => boolean>> = {
  ready: { path: isAppPath },
  page: { path: isAppPath },
  "signed-out": {},
  "queue-changed": {},
};

export type MessageCheck = { ok: true; message: AppMessage } | { ok: false; reason: string };

/**
 * Whether `value` is one of the messages above, exactly: a plain object of
 * at most MAX_MESSAGE characters as JSON, with `v` 1, a known `type`, that
 * type's fields and no others, each of its kind. The website checks each
 * message before it sends it; the app's handler (`read` in
 * apply-agent/src/apply/site_view.py) checks the same, and its reasons are
 * these words.
 */
export function checkAppMessage(value: unknown): MessageCheck {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return { ok: false, reason: "not an object" };
  }
  if (JSON.stringify(value).length > MAX_MESSAGE) return { ok: false, reason: "too long" };
  const record = value as Record<string, unknown>;
  if (record.v !== APP_MESSAGE_VERSION) return { ok: false, reason: "not version 1" };
  const type = record.type;
  if (typeof type !== "string" || !Object.hasOwn(FIELDS, type)) {
    return { ok: false, reason: "no such type" };
  }
  const fields = FIELDS[type as AppMessageType];
  const keys = Object.keys(record);
  const wanted = ["v", "type", ...Object.keys(fields)];
  if (keys.length !== wanted.length || !wanted.every((key) => Object.hasOwn(record, key))) {
    return { ok: false, reason: "not that type's fields" };
  }
  for (const [name, isKind] of Object.entries(fields)) {
    if (!isKind(record[name])) return { ok: false, reason: `${name} is not a ${name}` };
  }
  return { ok: true, message: { ...record } as AppMessage };
}

export type SendResult = { sent: true } | { sent: false; reason: "no_app" | "invalid" | "refused" };

type Handler = { postMessage: (body: unknown) => unknown };

/** The app's handler on this window, or null: `window.webkit.messageHandlers.workitApp`. */
export function appHandlerOf(scope: unknown): Handler | null {
  const handler = (
    scope as { webkit?: { messageHandlers?: Record<string, Partial<Handler> | undefined> } }
  )?.webkit?.messageHandlers?.[APP_HANDLER];
  return typeof handler?.postMessage === "function" ? (handler as Handler) : null;
}

/**
 * Sends one message to the app through `scope`'s handler (the window, in
 * the browser). Checks it first, so a malformed message never leaves the
 * page. Never throws, and never waits: the app answers nothing. `no_app`
 * where there is no handler (a browser with a faked user agent), and the
 * caller then does what the website does outside the app.
 */
export function sendToAppVia(scope: unknown, message: AppMessage): SendResult {
  const check = checkAppMessage(message);
  if (!check.ok) return { sent: false, reason: "invalid" };
  const handler = appHandlerOf(scope);
  if (!handler) return { sent: false, reason: "no_app" };
  try {
    // A plain copy: the handler gets data, never this page's objects.
    const answer = handler.postMessage(JSON.parse(JSON.stringify(check.message)));
    // A handler with a reply returns a promise; nothing waits on it, and
    // its refusal must not surface as an unhandled rejection.
    if (answer && typeof (answer as Promise<unknown>).catch === "function") {
      (answer as Promise<unknown>).catch(() => {});
    }
    return { sent: true };
  } catch {
    return { sent: false, reason: "refused" };
  }
}
