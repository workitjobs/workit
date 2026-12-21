/**
 * Where a page sends a session whose account WorkIt never finished: one
 * Supabase made (Google or LinkedIn said who the student is) but the API
 * never gave an account type and a profile row.
 *
 * WHY. On 2026-12-04 a new student's Google sign-in got its session, then
 * the API's account step failed. The callback sent them to /login with an
 * error but left the session in place, and the seeker pages checked only
 * that a session existed. So the student was let in with no account and no
 * onboarding, and every API call answered 401: every page loaded and none
 * worked, with no way to repair it.
 *
 * The route at this path tries the account step again with the session it
 * has (app/auth/finish/route.ts), so a page never shows such a session.
 */
export const FINISH_SETUP_PATH = "/auth/finish";

/** True when a signed-in session has no account type: the API never
 *  finished its account. The claim is the one the API authorizes on, so a
 *  page asks this with no request (lib/session.ts' getSessionUser). */
export function needsAccountSetup(user: { accountType: string | null } | null): boolean {
  return user !== null && user.accountType === null;
}
