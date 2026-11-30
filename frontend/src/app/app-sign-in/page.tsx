import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";

import { Logo } from "@/components/logo";
import { SkylineBackdrop } from "@/components/skyline";
import { getSessionUser } from "@/lib/session";

import { switchAccount } from "./actions";
import { SignInForm } from "./sign-in-form";

export const metadata: Metadata = {
  title: "Connect WorkIt Auto Apply",
  description: "Connect the WorkIt Auto Apply desktop app to your WorkIt account.",
};

/** RFC 7636's S256 challenge: base64url with no padding, 43 characters. */
const CHALLENGE = /^[A-Za-z0-9_-]{43}$/;

/**
 * WorkIt Auto Apply's sign-in, worded as connecting the app to the account
 * the student already has, in as few words as the step needs: the title, the
 * account it connects, one button and one safety line (KAN-934; the app's
 * own screen says the same) (KAN-723, W5 of
 * docs/desktop_application_auto_apply.md, D12). The desktop app opens this
 * page in the default browser with its PKCE challenge. Signed out, the
 * student signs in first and comes back (/login's `next`). The button asks
 * the API for a one-time code bound to the challenge
 * (backend app/services/app_sign_in.py) and gives it to the app: its
 * workit-auto-apply:// link, or the student copies it into the app. Only the
 * app that made the challenge can trade the code. The auth screens' card,
 * outside both shells.
 */
export default async function AppSignInPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  // Request time: it reads the session.
  await connection();
  const { challenge: raw, code } = await searchParams;
  const challenge = typeof raw === "string" && CHALLENGE.test(raw) ? raw : null;

  const user = await getSessionUser();
  if (!user && challenge)
    redirect(`/login?next=${encodeURIComponent(`/app-sign-in?challenge=${challenge}`)}`);

  return (
    <main className="flex flex-1 items-start justify-center p-6 lg:pt-[12vh]">
      <SkylineBackdrop />

      <div className="max-w-auth rounded-card border-border-surface bg-surface shadow-card w-full border p-6">
        <Logo size="card" className="mx-auto" />

        <h1 className="text-title text-ink mt-2.5 text-center">Connect WorkIt Auto Apply</h1>
        {challenge && user ? (
          <>
            {user.email && (
              <p className="text-body text-ink-muted mt-1 text-center">
                as <span className="text-ink font-semibold">{user.email}</span>
              </p>
            )}
            {/* `code=1`: the app asked for the code to paste, since no link can reach it (not a Mac, `apply login`). */}
            <SignInForm challenge={challenge} wantsCode={code === "1"} />
            {/* A browser signed in to another WorkIt account than the student meant: sign this browser out and
          come back here (actions.ts). */}
            <form action={switchAccount} className="text-note text-ink-meta mt-3">
              <input type="hidden" name="challenge" value={challenge} />
              Not you?{" "}
              <button type="submit" className="text-brand hover:text-brand-hover cursor-pointer">
                Use another account
              </button>
            </form>
          </>
        ) : (
          <p role="alert" className="text-body text-ink-muted mt-1 text-center">
            This link is broken. Start again from WorkIt Auto Apply.
          </p>
        )}
      </div>
    </main>
  );
}
