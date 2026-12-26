/**
 * The checks and the page of /app-session (D36, `route.ts`), kept free of
 * Next and Supabase so `hand-over.test.ts` runs them under node's own test
 * runner. docs/auth.md, "WorkIt Auto Apply's web view", has the flow.
 */

/** A web view code as the API makes it: `secrets.token_urlsafe(32)`. */
export const CODE = /^[A-Za-z0-9_-]{43}$/;

/** Where a hand-over goes when the app names no page, or one refused. */
export const HOME = "/home";

/** Pages a hand-over never goes to: they sign in or out, and Google refuses
 * its sign-in inside a web view, so the web view must never show them. */
const NEVER = ["/app-session", "/app-sign-in", "/login", "/signup", "/auth"];

/** Any base: a path is read against it only to find where it really goes. */
const BASE = "https://workit.invalid";

/**
 * The page the hand-over goes to: a path on this site, as the URL parser
 * reads it (so `/a/../login` is `/login`), and never one of NEVER. Anything
 * else, a full URL, `//host`, a backslash or a control character included,
 * is HOME, so the parameter can't send the web view off the site.
 */
export function inAppNext(next: unknown): string {
  if (typeof next !== "string" || !next.startsWith("/") || next.length > 2048) return HOME;
  // A backslash reads as a slash ("/\host" is "//host"), and a tab or newline is dropped by the parser.
  if (next.startsWith("//") || /[\\\u0000-\u001f\u007f]/.test(next)) return HOME;
  let url: URL;
  try {
    url = new URL(next, BASE);
  } catch {
    return HOME;
  }
  if (url.origin !== BASE) return HOME;
  // Dot segments fold away as the URL is read: "/.//evil.com" and "/%2e//evil.com" became the path "//evil.com", which
  // the route's redirect read as another host (2026-12-03, the review). So the path is checked once it is read too.
  if (url.pathname.startsWith("//")) return HOME;
  const path = url.pathname.toLowerCase();
  if (NEVER.some((page) => path === page || path.startsWith(`${page}/`))) return HOME;
  return `${url.pathname}${url.search}${url.hash}`;
}

/**
 * The header WorkIt for Mac's own post carries (apply-agent's
 * `site_view.APP_HEADER`; a test there checks the two match). No form or
 * move of a page can send a header, and another site's fetch() that adds
 * one is asked first (CORS), which this route never answers.
 */
export const APP_HEADER = { name: "X-WorkIt-App", value: "web-view" } as const;

/**
 * Whether this POST is WorkIt for Mac's own load of its web view (D36): the
 * app posts the code in the body of a load no page started, which WebKit
 * sends as `Sec-Fetch-Site: none` (as a typed address), with
 * `Sec-Fetch-Mode: navigate`, `Sec-Fetch-Dest: document` and `Origin: null`
 * (tests/test_site_view_webkit.py in apply-agent), and with APP_HEADER. A
 * form on any page, another site's or WorkIt's own, sends `cross-site`,
 * `same-site` or `same-origin`, and a script's fetch() another mode and
 * destination: each signed the web view in to the account its code named
 * (login CSRF, 2026-12-03 and 2026-12-22, the adversarial review). A
 * browser that sends no Sec-Fetch headers (Safari before 16.4, the app's
 * WebKit on macOS 13.0 to 13.2) leaves only the Origin and APP_HEADER: a
 * page makes `Origin: null` at will (a form under no-referrer, or in a
 * sandboxed frame), so APP_HEADER is asked of every post (2026-12-24, the
 * review's fourth round).
 *
 * The code was in the address's fragment before 2026-12-24, moved into a
 * post by a page this route served; the page the hand-over replaced read
 * it from the new address as it unloaded, and an error answer kept it in
 * the web view's history (the adversarial review's third round). No
 * address holds it now, and this route serves no page.
 */
export function postedByTheApp(headers: Headers): boolean {
  if (headers.get(APP_HEADER.name) !== APP_HEADER.value) return false;
  const site = headers.get("sec-fetch-site");
  const mode = headers.get("sec-fetch-mode");
  const dest = headers.get("sec-fetch-dest");
  if (site === null) {
    const origin = headers.get("origin");
    return mode === null && dest === null && (origin === null || origin === "null");
  }
  return site === "none" && mode === "navigate" && dest === "document";
}
