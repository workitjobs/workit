"use client";

import { WarningCircleIcon } from "@phosphor-icons/react/ssr";
import { useActionState, useEffect } from "react";

import { AuthSubmit } from "@/components/auth-submit";
import { Turnstile } from "@/components/turnstile";
import { TextField } from "@/components/ui/text-field";
import { TextLink } from "@/components/ui/text-link";
import { rememberSignIn } from "@/lib/last-sign-in";
import { clearLocalDrafts } from "@/lib/local-drafts";

import { signIn, type LoginState } from "./actions";

const INITIAL_STATE: LoginState = { error: null, email: "" };

/**
 * The interactive half of /login — split out from page.tsx, same reasoning
 * as signup/signup-form.tsx: useActionState requires a Client Component,
 * and AccountTypeSwitcher targets this form by id from outside it.
 */
export function LoginForm({ formId, next }: { formId: string; next?: string }) {
  const [state, formAction, pending] = useActionState(signIn, INITIAL_STATE);
  // Sign-out and an expired session both land here: no draft outlives them.
  useEffect(clearLocalDrafts, []);

  // The error never says which field was wrong (see actions.ts), so it marks
  // both and both point at it.
  const invalid = state.error ? true : undefined;
  const describedBy = state.error ? "login-error" : undefined;

  return (
    // Signing in with email clears Google's or LinkedIn's Last Used badge
    // (lib/last-sign-in.ts, KAN-1114).
    <form
      id={formId}
      action={formAction}
      onSubmit={() => rememberSignIn("email")}
      className="mt-5 flex flex-col"
    >
      {next && <input type="hidden" name="next" value={next} />}
      <div className="auth-rows flex flex-col gap-2.5">
        <TextField
          id="email"
          name="email"
          type="email"
          label="Email Address"
          autoComplete="email"
          required
          requiredMark={false}
          defaultValue={state.email}
          aria-invalid={invalid}
          aria-describedby={describedBy}
        />

        <div className="flex flex-col gap-1">
          <TextField
            id="password"
            name="password"
            type="password"
            label="Password"
            autoComplete="current-password"
            required
            requiredMark={false}
            aria-invalid={invalid}
            aria-describedby={describedBy}
          />
          {/* A link in its own row, so 13px and a 24px target, not 11px
              meta text: it is a locked-out student's only way back. */}
          <p className="text-label flex justify-end">
            <TextLink href="/login/reset-password" className="inline-flex min-h-6 items-center">
              Forgot Password?
            </TextLink>
          </p>
        </div>
      </div>

      <Turnstile form={formId} resetKey={state} />

      {state.error && (
        <p
          id="login-error"
          role="alert"
          className="text-label text-danger bg-danger-tint rounded-control mt-2.5 flex items-start gap-2 px-3 py-2"
        >
          <WarningCircleIcon className="mt-px size-4 shrink-0" aria-hidden />
          {state.error}
        </p>
      )}

      <AuthSubmit pending={pending} className="mt-4">
        {pending ? "Signing In…" : "Sign In"}
      </AuthSubmit>
    </form>
  );
}
