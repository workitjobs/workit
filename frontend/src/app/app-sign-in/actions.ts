"use server";

import { redirect } from "next/navigation";

import { apiFetch, extractErrorMessage } from "@/lib/auth";
import { getAccessToken } from "@/lib/session";
import { appSignInPath, signInNext } from "@/lib/sign-in-next";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export type AppSignInState = { code: string | null; paste: boolean; error: string | null };

/**
 * The app sign-in page's button (KAN-723, W5): a one-time code for the app
 * whose PKCE challenge this is, and whether the page may show it to copy
 * (`paste`, only for WorkIt's admins: the API decides). The API checks the
 * challenge's form and the account; any browser script can call this with
 * any challenge, and only the app that holds the challenge's verifier can
 * trade the code.
 */
export async function startAppSignIn(
  _prev: AppSignInState,
  formData: FormData,
): Promise<AppSignInState> {
  const token = await getAccessToken();
  if (!token) return { code: null, paste: false, error: "Sign in to WorkIt first." };
  try {
    const res = await apiFetch(
      "/apply-app/sign-in",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ challenge: String(formData.get("challenge") ?? "") }),
      },
      token,
    );
    if (!res.ok) {
      // Which refusal it was, for the server's log: a body with no message shows the student only "Something
      // went wrong" (KAN-934 saw one and could not tell why).
      console.warn("app sign-in: the API refused a code", res.status);
      return { code: null, paste: false, error: await extractErrorMessage(res) };
    }
    const { code, paste } = (await res.json()) as { code: string; paste: boolean };
    return { code, paste, error: null };
  } catch {
    return { code: null, paste: false, error: "Could not reach the server." };
  }
}

/**
 * The Connect page's "Not you? Use another account" (KAN-934): a browser
 * signed in to one WorkIt account, when the student meant another, would
 * connect the app to the wrong one. It signs this browser out (local scope:
 * the student's other devices and apps stay signed in) and goes to /login,
 * which comes back to this connect page with the same challenge and `code=1`.
 */
export async function switchAccount(formData: FormData): Promise<void> {
  const challenge = String(formData.get("challenge") ?? "");
  const supabase = await createSupabaseServerClient();
  await supabase.auth.signOut({ scope: "local" });
  const back = /^[A-Za-z0-9_-]{43}$/.test(challenge)
    ? signInNext(appSignInPath(challenge, formData.get("code") === "1"))
    : null;
  redirect(back ? `/login?next=${encodeURIComponent(back)}` : "/login");
}
