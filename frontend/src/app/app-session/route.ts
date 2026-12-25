import { NextResponse, type NextRequest } from "next/server";

import { apiFetch } from "@/lib/auth";
import { SESSION_COOKIE } from "@/lib/supabase/cookies";
import { createSupabaseServerClient } from "@/lib/supabase/server";

import { CODE, inAppNext, postedByTheApp } from "./hand-over";

/**
 * /app-session: WorkIt Auto Apply's web view gets a website session of its
 * own (D36 of docs/desktop_application_auto_apply.md; docs/auth.md, "WorkIt
 * Auto Apply's web view"). The web view never shows /login, since Google
 * refuses its sign-in in a web view, and can't share the app's session,
 * since Supabase rotates refresh tokens and two holders sign each other out.
 *
 * 1. The app, signed in, asks the API for a one-time code
 *    (POST /apply-app/web-view-code), and its web view's own load posts it
 *    here, with the page asked for, in a form body (`code`, `next`): no
 *    address, request log or web view history holds the code, and no page
 *    of the website sees it (postedByTheApp).
 * 2. POST trades the code on the server (POST /apply-app/web-view-session)
 *    for a new Supabase session, kept by the API as the web view's, which
 *    can't download the Fill engine (D28). It signs out any session this
 *    browser held, writes the new one into the sb-* cookies, and sends the
 *    web view to the page asked for.
 *
 * A hand-over that fails goes to /login?error=app_session, which the app
 * catches as it catches any move to /login; an answer that is no redirect
 * (a refusal, an error) the app never shows. Nothing here logs the code.
 * GET serves nothing: no page loads this address.
 */
export const dynamic = "force-dynamic";

const NO_STORE = { "Cache-Control": "no-store" };

export function GET() {
  return new NextResponse("Open WorkIt from WorkIt for Mac.", {
    status: 405,
    headers: { ...NO_STORE, Allow: "POST", "Content-Type": "text/plain; charset=utf-8" },
  });
}

export async function POST(request: NextRequest) {
  const origin = request.nextUrl.origin;
  if (!postedByTheApp(request.headers)) {
    return new NextResponse(null, { status: 403, headers: NO_STORE });
  }
  const form = await request.formData().catch(() => null);
  const code = String(form?.get("code") ?? "");
  const next = inAppNext(form?.get("next"));
  if (!CODE.test(code)) return failed(origin, "no code");

  let session: { access_token: string; refresh_token: string };
  try {
    const res = await apiFetch("/apply-app/web-view-session", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
    if (!res.ok) return failed(origin, `the API answered ${res.status}`);
    session = (await res.json()) as typeof session;
  } catch {
    return failed(origin, "the API did not answer");
  }

  const supabase = await createSupabaseServerClient();
  // One live session per web view: a session this browser held before (an
  // earlier hand-over's, or another account's) ends here, at Supabase too,
  // rather than live on with no one holding its refresh token.
  const held = request.cookies
    .getAll()
    .some((cookie) => SESSION_COOKIE.test(cookie.name) && cookie.value !== "");
  if (held) await supabase.auth.signOut({ scope: "local" });
  const { error } = await supabase.auth.setSession(session);
  if (error) return failed(origin, `Supabase refused the session (${error.status ?? "no status"})`);

  return NextResponse.redirect(new URL(next, origin), { status: 303, headers: NO_STORE });
}

/** The web view back to /login, which the app catches; the reason goes to the server's log, never the code. */
function failed(origin: string, reason: string) {
  console.warn("app-session: no hand-over:", reason);
  return NextResponse.redirect(new URL("/login?error=app_session", origin), {
    status: 303,
    headers: NO_STORE,
  });
}
