import type { Metadata } from "next";

import { AuthCard } from "@/components/auth-card";
import { TextLink } from "@/components/ui/text-link";

export const metadata: Metadata = {
  title: "Check Your Email",
  description: "Verify your email to finish creating your account.",
};

/**
 * Shown after signup. The user must click the confirm link in their email
 * before they can sign in. No resend button for now — Supabase sends the
 * email on signup automatically, and a resend needs the email address
 * carried from the previous step, which this static page does not have.
 *
 * The text never promises an email (KAN-1175). Signup for an address that
 * already has an account answers as a new one does and sends nothing
 * (docs/auth.md), so this page shows for both: "We sent a confirmation
 * link" left a student who had signed up with Google waiting for an email
 * that never came. It names Google and LinkedIn because that student has
 * no password to sign in with.
 */
export default function CheckEmailPage() {
  return (
    <AuthCard
      title="Check Your Inbox"
      subtitle="If this email is new to WorkIt, we sent a confirmation link. Click the link to verify your account, then sign in. No email? You may already have an account, with a password, Google or LinkedIn."
      footer={
        <>
          Already have an account? <TextLink href="/login">Sign In</TextLink>
        </>
      }
    />
  );
}
