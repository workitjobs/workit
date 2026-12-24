import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";

import { AuthAlternatives } from "@/components/auth-alternatives";
import { AuthCard } from "@/components/auth-card";
import { TextLink } from "@/components/ui/text-link";
import { getSessionUser, redirectIfSignedIn } from "@/lib/session";
import { signInNext, withNext } from "@/lib/sign-in-next";

import { SignupForm } from "./signup-form";

export const metadata: Metadata = {
  title: "Create Account",
  description:
    "Create a free account to tailor your resume, find jobs that fit you and track every application.",
};

/** Ties the switcher's hidden input (inside SignupForm) to the form below it. */
const FORM_ID = "create-account";

/**
 * /signup, the login card's counterpart. Same layout, same card, same
 * account-type switcher: a returning and a new user should recognise this as
 * one screen with two doors, not two different products.
 *
 * Create Account calls POST /auth/signup (see ./actions.ts and
 * src/lib/auth.ts) for applicant accounts. The Company tab opens on Create
 * Company, with Join a Company shown but disabled (see ./signup-form.tsx).
 * Create Company sends the company's fields along with the owner's, and the
 * API creates the company and its owner's membership. Join has no form yet.
 *
 * The frame is AuthCard, /login's 360px column (KAN-573; it was 576px here,
 * so the card jumped in width between the two doors). It is centred in the
 * frame's height like every auth screen, so it will move up when the Company
 * fields open (hidden today, KAN-239) until it is taller than the frame; the
 * frame's lines grow with the page from there.
 */
export default async function SignUpPage({ searchParams }: PageProps<"/signup">) {
  // Request time, not build time: the session check needs the Supabase keys,
  // which CI's build has none of (the seeker layout's rule).
  await connection();
  // Where a sign-in goes back to, as on /login (lib/sign-in-next.ts): the
  // desktop app's Create a WorkIt Account sends its sign-in page (KAN-934).
  // Google and LinkedIn take it to the callback, which follows it for an
  // account that already exists; a new account goes to onboarding first, and
  // the student then signs in from the app again. Email sign-up drops it: the
  // confirm email's link is Supabase's template's. Signed in already, the
  // visitor goes straight there.
  const back = signInNext((await searchParams).next);
  if (back && (await getSessionUser().catch(() => null))) redirect(back);
  await redirectIfSignedIn();

  return (
    <AuthCard
      title="Create Your Account"
      subtitle="Tailor your resume, find jobs that fit you and track every application"
      footer={
        <>
          Already have an account? <TextLink href={withNext("/login", back)}>Sign In</TextLink>
        </>
      }
    >
      <AuthAlternatives label="Or sign up with email" next={back ?? undefined} />

      <SignupForm formId={FORM_ID} />
    </AuthCard>
  );
}
