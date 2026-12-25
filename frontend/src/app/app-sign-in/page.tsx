import type { Metadata } from "next";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { connection } from "next/server";

import { AuthCard } from "@/components/auth-card";
import { appName } from "@/lib/app-name";
import { getSessionUser } from "@/lib/session";
import { appSignInPath } from "@/lib/sign-in-next";

import { switchAccount } from "./actions";
import { SignInForm } from "./sign-in-form";

const thisApp = async () => appName((await headers()).get("user-agent"));

export async function generateMetadata(): Promise<Metadata> {
  const app = await thisApp();
  return {
    title: `Connect ${app}`,
    description: `Connect ${app}, the desktop app, to your WorkIt account.`,
  };
}

/** RFC 7636's S256 challenge: base64url with no padding, 43 characters. */
const CHALLENGE = /^[A-Za-z0-9_-]{43}$/;

/**
 * WorkIt Auto Apply's sign-in, worded as connecting the app to the account
 * the student already has, in as few words as the step needs: the title, the
 * account it connects, one button and one safety line (KAN-934; the app's own
 * screen says the same). In the auth screens' frame (layout.tsx). The desktop
 * app opens this page in the default browser with its PKCE challenge
 * (KAN-723, W5 of docs/desktop_application_auto_apply.md, D12). Signed out,
 * the student signs in first and comes back (/login's `next`). Connect asks
 * the API for a one-time code bound to the challenge
 * (backend app/services/app_sign_in.py) and gives it to the app: its
 * workit-auto-apply:// link, or the student copies it into the app. Only the
 * app that made the challenge can trade the code.
 */
export default async function AppSignInPage({ searchParams }: PageProps<"/app-sign-in">) {
  // Request time: it reads the session.
  await connection();
  const { challenge: raw, code } = await searchParams;
  const challenge = typeof raw === "string" && CHALLENGE.test(raw) ? raw : null;

  const wantsCode = code === "1";
  const app = await thisApp();

  const user = await getSessionUser();
  if (!user && challenge)
    redirect(`/login?next=${encodeURIComponent(appSignInPath(challenge, wantsCode))}`);

  if (!challenge || !user)
    return (
      <AuthCard
        title={`Connect ${app}`}
        subtitle={<span role="alert">This link is broken. Start again from {app}.</span>}
      />
    );

  return (
    <AuthCard
      title={`Connect ${app}`}
      subtitle={
        user.email ? (
          <>
            as <span className="text-ink font-semibold">{user.email}</span>
          </>
        ) : (
          "to your WorkIt account"
        )
      }
    >
      {/* `code=1`: the app asked for the code to paste, since no link can reach it (not a Mac, `apply login`).
          `notYou`: a browser signed in to another WorkIt account than the student meant signs this browser out
          and comes back here (actions.ts); the form shows it before Connect only. */}
      <SignInForm
        app={app}
        challenge={challenge}
        wantsCode={wantsCode}
        notYou={
          <span className="text-note text-ink-meta">
            Not you?{" "}
            <button
              type="submit"
              formAction={switchAccount}
              className="text-brand hover:text-brand-hover cursor-pointer"
            >
              Use another account
            </button>
          </span>
        }
      />
    </AuthCard>
  );
}
