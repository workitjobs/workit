/**
 * The way this browser last signed in to WorkIt (KAN-1114), so /login can
 * mark that button "Last Used" for a returning student who forgot whether
 * it was Google or LinkedIn. The sign-up buttons keep it too, unmarked.
 *
 * It is a per-browser hint, not a draft: it stays through Sign Out, which
 * is when it helps, so its key is outside `lib/local-drafts.ts`'s prefix
 * and `clearLocalDrafts` leaves it. It holds only the method's name, never
 * an email or a token. It is written when the student presses the button or
 * the email form's Sign In, before the provider answers: a sign-in that then
 * fails still counts, which only moves a hint.
 *
 * Storage can be missing or refuse (private windows, blocked site data), so
 * every read and write here swallows its error; the buttons then show no
 * badge. Pure, with the storage passed in, so `node --test` runs it
 * (./last-sign-in.test.ts).
 */

/** A way to sign in: the two OAuth providers (`OAuthProvider` in
 *  ./oauth-actions.ts) or the email form. */
export type SignInMethod = "google" | "linkedin_oidc" | "email";

export const LAST_SIGN_IN_KEY = "workit.last-sign-in";

/** Fired on `window` after this tab writes the key: the `storage` event
 *  reaches only the other tabs, so the badge listens for both. */
export const LAST_SIGN_IN_EVENT = "workit:last-sign-in";

const METHODS: readonly SignInMethod[] = ["google", "linkedin_oidc", "email"];

type KeyValueStore = Pick<Storage, "getItem" | "setItem">;

/** The browser's localStorage, or null where reading it throws. */
function browserStorage(): KeyValueStore | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

/** The method this browser signed in with last, or null if none is known. */
export function readLastSignIn(
  storage: KeyValueStore | null = browserStorage(),
): SignInMethod | null {
  try {
    const value = storage?.getItem(LAST_SIGN_IN_KEY);
    return METHODS.find((method) => method === value) ?? null;
  } catch {
    return null;
  }
}

/** Keeps `method` as the one to mark next time. */
export function rememberSignIn(
  method: SignInMethod,
  storage: KeyValueStore | null = browserStorage(),
): void {
  try {
    storage?.setItem(LAST_SIGN_IN_KEY, method);
    if (typeof window !== "undefined") window.dispatchEvent(new Event(LAST_SIGN_IN_EVENT));
  } catch {
    // Storage refused: the next visit simply shows no badge.
  }
}
