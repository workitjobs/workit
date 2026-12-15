import { NextResponse, type NextRequest } from "next/server";

import { finishOAuthSignIn } from "@/lib/oauth-finish";
import { createSupabaseServerClient } from "@/lib/supabase/server";

/**
 * Finishes the account of a session that has none (lib/account-setup.ts):
 * the seeker pages and onboarding send one here. It runs the OAuth
 * callback's own last step with the session's token, so a new account is
 * made as an applicant and goes to onboarding, an account that exists goes
 * home, and a failure signs the session out and says so on /login.
 * Signed out, it goes to /login.
 */
export async function GET(request: NextRequest) {
  const origin = request.nextUrl.origin;
  const supabase = await createSupabaseServerClient();

  // getClaims() verifies the token; getSession() only fetches it to forward
  // (frontend/CLAUDE.md, "The token travels server-side").
  const { data: claims } = await supabase.auth.getClaims();
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (!claims?.claims?.sub || !token) return NextResponse.redirect(`${origin}/login`);

  return finishOAuthSignIn(supabase, origin, token, null);
}
