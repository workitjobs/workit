/**
 * THE WEBSITE INSIDE WORKIT AUTO APPLY (D36, W14 of
 * docs/desktop_application_auto_apply.md): how a page knows it is in the
 * app's window, and the messages it sends to the app. Pure, so
 * `node --test` runs it (./workit-app.test.ts); the React side is
 * components/workit-app.tsx, and the server's read is ./workit-app-server.ts.
 *
 * THE APP'S WEB VIEW ADDS A TOKEN TO ITS USER AGENT: `WorkItAutoApply/<the
 * app's version>`, and `WorkItFrame/embedded` beside it when the app draws
 * the rail and the top bar itself. A user agent can be faked, so the mode
 * only hides and reroutes; it never grants anything. What a page may read
 * or write is the API's to decide, on the session, as everywhere.
 *
 * THE MESSAGES go through one WebKit message handler, `workitApp`, which the
 * app checks (origin, main frame, shape, version). Each is `{ v: 1, type,
 * ...fields }` with exactly the fields below, nothing more; a new field or
 * a changed meaning is a new `v`. The app's handler checks the same shapes
 * (the note option-b-in-app-mode.md in the session notes lists them for
 * apply-agent). The website only sends: no message asks for an answer, and
 * none carries anything but WorkIt job ids, which the app reads again from
 * WorkIt itself.
 */

/** The user agent token the app's web view adds. */
export const APP_TOKEN = "WorkItAutoApply";

/** The token beside it that asks the website for no rail and no top bar. */
export const EMBEDDED_TOKEN = "WorkItFrame/embedded";

/** `full`: the website draws its own rail and top bar. `embedded`: the app
 *  draws them, and the website draws only the page. */
export type AppFrame = "full" | "embedded";

/** The website in the app's window: the app's version and who draws the frame. */
export type AppMode = { version: string; frame: AppFrame };

// The token, as its own word: `Foo-WorkItAutoApply/1` or `WorkItAutoApplyX/1`
// is not it. A version is numbers and dots, with an optional pre-release or
// build part (`0.9.0-beta.2`, `1.0.0+44`).
const APP_PATTERN = /(?:^|[\s(;])WorkItAutoApply\/(\d+(?:\.\d+){0,3}(?:[-+][0-9A-Za-z.-]+)?)(?=$|[\s);])/;
const EMBEDDED_PATTERN = /(?:^|[\s(;])WorkItFrame\/embedded(?=$|[\s);])/;

/** The mode a user agent asks for, or null outside the app. */
export function appModeOf(userAgent: string | null | undefined): AppMode | null {
  if (!userAgent) return null;
  const app = APP_PATTERN.exec(userAgent);
  if (!app) return null;
  return { version: app[1], frame: EMBEDDED_PATTERN.test(userAgent) ? "embedded" : "full" };
}

/** The dev-only cookie that stands in for the token in a normal browser
 *  (the fake app at /dev/app-host): its value is user agent text, read only
 *  where NODE_ENV is development (./workit-app-server.ts). */
export const DEV_APP_COOKIE = "workit-dev-app";

/** The WebKit message handler the app registers. */
export const APP_HANDLER = "workitApp";

/** The messages' version. A new field or a changed meaning raises it. */
export const APP_MESSAGE_VERSION = 1;

/** The most job ids one `queue/start` carries: Up Next's whole queue fits. */
export const MAX_JOB_IDS = 50;

/**
 * Every message the website sends the app, version 1:
 *
 * - `queue/show`: show the app's Auto Apply Queue. The Queue tab and the
 *   rail's Auto Apply row send it, in place of opening the website's queue.
 * - `queue/start`: these WorkIt job postings are queued; start filling
 *   them. A job's Auto Apply button and Top Matches' Add to Queue send it
 *   right after the API queued them, where the website would ask the
 *   Chrome extension to open them. The app reads the queue again from
 *   WorkIt first, and starts only the ids it finds queued there.
 * - `queue/changed`: the student changed the queue on the website (took a
 *   job out, or put one back with Undo). The app reads the queue again.
 */
export type AppMessage =
  | { v: 1; type: "queue/show" }
  | { v: 1; type: "queue/start"; jobIds: string[] }
  | { v: 1; type: "queue/changed" };

export type AppMessageType = AppMessage["type"];

/** The message types, for a reader that lists them. */
export const APP_MESSAGE_TYPES: readonly AppMessageType[] = [
  "queue/show",
  "queue/start",
  "queue/changed",
];

/** The messages, built the one way. `startJobs` drops repeated ids. */
export const appMessages = {
  showQueue: (): AppMessage => ({ v: 1, type: "queue/show" }),
  startJobs: (jobIds: readonly string[]): AppMessage => ({
    v: 1,
    type: "queue/start",
    jobIds: [...new Set(jobIds)],
  }),
  queueChanged: (): AppMessage => ({ v: 1, type: "queue/changed" }),
};

/** A WorkIt job posting id: a UUID, as the API writes it. */
const JOB_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** The fields each type takes, besides `v` and `type`. */
const FIELDS: Record<AppMessageType, readonly string[]> = {
  "queue/show": [],
  "queue/start": ["jobIds"],
  "queue/changed": [],
};

export type MessageCheck = { ok: true; message: AppMessage } | { ok: false; reason: string };

/**
 * Whether `value` is one of the messages above, exactly: a plain object
 * with `v` 1, a known `type` and that type's fields and no others. The
 * website checks each message before it sends it; the app's handler checks
 * the same rules on its side, and this is the rule it mirrors.
 */
export function checkAppMessage(value: unknown): MessageCheck {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return { ok: false, reason: "not an object" };
  }
  const record = value as Record<string, unknown>;
  if (record.v !== APP_MESSAGE_VERSION) return { ok: false, reason: "unknown version" };
  const type = record.type;
  if (typeof type !== "string" || !Object.hasOwn(FIELDS, type)) {
    return { ok: false, reason: "unknown type" };
  }
  const allowed = new Set(["v", "type", ...FIELDS[type as AppMessageType]]);
  const extra = Object.keys(record).find((key) => !allowed.has(key));
  if (extra !== undefined) return { ok: false, reason: `unexpected field ${extra}` };
  if (type === "queue/start") {
    const ids = record.jobIds;
    if (!Array.isArray(ids) || ids.length === 0) return { ok: false, reason: "no job ids" };
    if (ids.length > MAX_JOB_IDS) return { ok: false, reason: "too many job ids" };
    if (!ids.every((id) => typeof id === "string" && JOB_ID.test(id))) {
      return { ok: false, reason: "a job id is not a WorkIt job id" };
    }
    if (new Set(ids).size !== ids.length) return { ok: false, reason: "a job id repeats" };
    return { ok: true, message: { v: 1, type, jobIds: [...ids] as string[] } };
  }
  return { ok: true, message: { v: 1, type } as AppMessage };
}

export type SendResult =
  | { sent: true }
  | { sent: false; reason: "no_app" | "invalid" | "refused" };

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
