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
 * Whether the hand-over page may run for this GET: a load no page started.
 * The app's own load of its web view sends `Sec-Fetch-Site: none`, as a
 * typed address does; a link or a script on any page, another site's or
 * WorkIt's own, sends `cross-site`, `same-site` or `same-origin`, and a
 * frame another `Sec-Fetch-Dest`. A browser that sends neither header
 * (Safari before 16.4) is let through: the residual docs/auth.md names.
 * This is what keeps another site from signing a visitor's browser in to
 * the account its code names (login CSRF).
 */
export function loadNoPageStarted(headers: Headers): boolean {
  const site = headers.get("sec-fetch-site");
  const dest = headers.get("sec-fetch-dest");
  return (site === null || site === "none") && (dest === null || dest === "document");
}

/**
 * Whether this POST came from the hand-over page itself: the browser names
 * this site as its Origin, and it is a form's post that loads the next page
 * in the window. Another site's form can't name this site, and a script's
 * fetch() on one of this site's own pages is no page load
 * (`Sec-Fetch-Mode: cors`, `Sec-Fetch-Dest: empty`): it signed WorkIt for
 * Mac's web view in to the account its code named, since the app sees only
 * page loads (2026-12-22, the adversarial review). So only the page, which
 * ran under loadNoPageStarted, trades a code. A browser that sends no
 * Sec-Fetch headers (Safari before 16.4) is let through, as above.
 */
export function postedByThePage(headers: Headers, origin: string): boolean {
  const site = headers.get("sec-fetch-site");
  const mode = headers.get("sec-fetch-mode");
  const dest = headers.get("sec-fetch-dest");
  return (
    headers.get("origin") === origin &&
    (site === null || site === "same-origin") &&
    (mode === null || mode === "navigate") &&
    (dest === null || dest === "document")
  );
}

/**
 * The page's one script. The app puts the code in the address's fragment,
 * which no browser sends to a server, so no server, Cloudflare's request
 * log or Referer holds it. The script takes the fragment off the address
 * (and the web view's history) before it does anything else, then posts
 * the code and the page asked for in a body. It writes nothing into the
 * page: the values go only into the form's own fields.
 */
export const PAGE_SCRIPT = `(function () {
  var given = new URLSearchParams(location.hash.slice(1));
  history.replaceState(null, "", location.pathname);
  var form = document.getElementById("hand-over");
  form.elements.code.value = given.get("code") || "";
  form.elements.next.value = given.get("next") || "";
  form.submit();
})();`;

/**
 * The page's referrer policy. Never `no-referrer`: under it a browser sends
 * `Origin: null` on a form's POST (the Fetch standard), so postedByThePage
 * refused the page's own post (found in the browser, 2026-12-02). A Referer
 * never holds a fragment, and the script has taken it off the address
 * before it posts, so `same-origin` gives away nothing.
 */
export const REFERRER_POLICY = "same-origin";

/** The hand-over page: a form the script posts at once, and nothing else. */
export const PAGE = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>WorkIt</title></head>
<body>
<p>Opening WorkIt…</p>
<form id="hand-over" method="post" action="/app-session">
<input type="hidden" name="code"><input type="hidden" name="next">
</form>
<script>${PAGE_SCRIPT}</script>
</body>
</html>
`;

/**
 * The page's Content-Security-Policy: no source of any kind but its one
 * script, by its hash, a form that posts only to this site, and no frame.
 */
export async function pagePolicy(): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(PAGE_SCRIPT));
  const hash = btoa(String.fromCharCode(...new Uint8Array(digest)));
  return [
    "default-src 'none'",
    `script-src 'sha256-${hash}'`,
    "form-action 'self'",
    "frame-ancestors 'none'",
    "base-uri 'none'",
  ].join("; ");
}
