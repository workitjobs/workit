import { WarningCircleIcon } from "@phosphor-icons/react/ssr";
import type { Metadata } from "next";
import { connection } from "next/server";

import { SecondaryButton } from "@/app/(landing)/buttons";
import { AppleMark, WindowsMark } from "@/app/(landing)/download/brand-marks";
import { AccountTypeSwitcher } from "@/components/account-type-switcher";
import { AuthAlternatives } from "@/components/auth-alternatives";
import { AuthCard } from "@/components/auth-card";
import { TextLink } from "@/components/ui/text-link";
import { DESKTOP_DOWNLOAD_URL, DESKTOP_PAGE } from "@/lib/auto-apply-desktop";
import { redirectIfSignedIn } from "@/lib/session";
import { signInNext, withNext } from "@/lib/sign-in-next";

import { LoginForm } from "./login-form";

export const metadata: Metadata = {
  title: "Sign In",
  description: "Sign in to see your job matches, resumes and applications.",
};

/** Ties the switcher's hidden input to the form it sits above. */
const FORM_ID = "sign-in";

/**
 * Sign In, in the auth screens' frame (layout.tsx, components/auth-frame.tsx):
 * Google first, then the email form with its password (the
 * user's pick over an emailed code, 2026-12-24).
 */
export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  // Request time, not build time: the session check needs the Supabase keys,
  // which CI's build has none of (the seeker layout's rule).
  await connection();
  await redirectIfSignedIn();
  // The page to go back to after signing in: the connector's consent page
  // (actions.ts allows only that one). `error` is set by /auth/confirm when an
  // email link was bad, expired or used, and to `oauth` when a Google or
  // LinkedIn sign-in failed (lib/oauth-actions.ts, auth/callback): the
  // marketing pages' sign-up buttons land a visitor here then (KAN-581).
  const { next, error } = await searchParams;
  const badLink = error === "confirm_failed" || error === "invalid_link";
  const oauthFailed = error === "oauth";
  // Not to a student on the way somewhere: the Mac app's own connect page
  // sends them here, and offered the app they were signing in to.
  const offerDownload = DESKTOP_DOWNLOAD_URL !== null && signInNext(next) === null;

  return (
    <AuthCard
      title="Welcome Back"
      subtitle={
        // From the desktop app's connect page: say what this sign-in is for (KAN-934).
        typeof next === "string" && next.startsWith("/app-sign-in?")
          ? "Sign in to connect the WorkIt app"
          : "Sign in to find your next career move"
      }
      footer={
        <>
          Don&apos;t have an account?{" "}
          <TextLink href={withNext("/signup", next)}>Create Account</TextLink>
          {/* Set apart under the form and only as wide as its words, as
              Claude's sign-in has it (the user's pick, 2026-12-24): full
              width, it read as one more way to sign in. The desktop app
              only, never the Chrome extension, whose mark here read as a
              second download. Both systems' marks, since the page offers both. A phone
              can't run it, so it starts at sm. */}
          {offerDownload && (
            <span className="mt-8 hidden sm:block">
              <SecondaryButton href={DESKTOP_PAGE} className="font-medium">
                <AppleMark className="size-4.5" />
                <WindowsMark className="size-4" />
                Download desktop app<span className="sr-only"> for Mac or Windows</span>
              </SecondaryButton>
            </span>
          )}
        </>
      }
    >
      {badLink && (
        <p
          role="alert"
          className="text-label text-danger bg-danger-tint rounded-control mt-4 flex items-start gap-2 px-3 py-2"
        >
          <WarningCircleIcon className="mt-px size-4 shrink-0" aria-hidden />
          That email link has expired or was already used. Sign in, or get a new link from Forgot
          Password or Create Account.
        </p>
      )}

      {oauthFailed && (
        <p
          role="alert"
          className="text-label text-danger bg-danger-tint rounded-control mt-4 flex items-start gap-2 px-3 py-2"
        >
          <WarningCircleIcon className="mt-px size-4 shrink-0" aria-hidden />
          We couldn&apos;t sign you in with Google. Try again, or sign in with your email.
        </p>
      )}

      <AuthAlternatives
        next={typeof next === "string" ? next : undefined}
        label="Or sign in with email"
        markLastUsed
      />

      {/* It sits above the form rather than inside it, so its value
          reaches the submission through its hidden input's `form`. */}
      <AccountTypeSwitcher form={FORM_ID} />

      <LoginForm formId={FORM_ID} next={typeof next === "string" ? next : undefined} />
    </AuthCard>
  );
}
