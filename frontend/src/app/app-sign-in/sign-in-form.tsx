"use client";

import { CheckCircleIcon, WarningCircleIcon } from "@phosphor-icons/react/ssr";
import { useActionState, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";

import { startAppSignIn, type AppSignInState } from "./actions";

const INITIAL_STATE: AppSignInState = { code: null, paste: false, error: null };

/** The app's own link, which macOS opens in WorkIt Auto Apply (D12). */
function appLink(code: string): string {
  return `workit-auto-apply://signed-in?code=${encodeURIComponent(code)}`;
}

/**
 * Connect asks for the code; then the page opens the app's link, with no
 * code on screen and no link to copy, so nobody can talk a student into
 * sending one (docs/auth.md). Open WorkIt Auto Apply opens it again, a click
 * of its own for a browser that wants one. Only for WorkIt's admins (the
 * API's `paste`) the page shows the code too, for a Developer checkout,
 * which macOS can't hand the link.
 */
export function SignInForm({
  challenge,
  wantsCode = false,
}: {
  challenge: string;
  wantsCode?: boolean;
}) {
  const [state, formAction, pending] = useActionState(startAppSignIn, INITIAL_STATE);
  const [said, setSaid] = useState<string | null>(null);
  // The code, only for WorkIt's admins (`paste`) and only when the app asked for one (`wantsCode`).
  const paste = state.paste && wantsCode;

  useEffect(() => {
    if (state.code && !paste) window.location.assign(appLink(state.code));
  }, [state.code, paste]);

  if (state.code) {
    const code = state.code;
    const open = (
      <Button variant="secondary" onClick={() => window.location.assign(appLink(code))}>
        Open WorkIt Auto Apply
      </Button>
    );
    // Connected: the page has opened the app's link. The button is only for a browser that
    // asked first, or an app that didn't come forward.
    // Connected: Connect's own click opened the app's link (a browser opens another app only from a click on
    // the page, so Connect gets the code and opens the app in one press). The link is for a browser that
    // asked first and was refused, or an app that didn't come forward.
    if (!paste)
      return (
        <div className="mt-6 flex flex-col gap-3">
          <p
            role="status"
            className="text-body text-positive-ink flex items-center gap-2 font-medium"
          >
            <CheckCircleIcon weight="fill" className="size-5" aria-hidden />
            Connected. Go back to the app.
          </p>
          <p className="text-note text-ink-meta">
            App didn&apos;t open?{" "}
            <button
              type="button"
              onClick={() => window.location.assign(appLink(code))}
              className="text-brand hover:text-brand-hover cursor-pointer"
            >
              Open it again
            </button>
          </p>
        </div>
      );
    return (
      <div className="mt-6 flex flex-col gap-2.5">
        {open}
        <p className="text-note text-ink-meta mt-2">
          Paste this code into WorkIt Auto Apply on this computer. It works once, for 5 minutes.
        </p>
        <code className="text-label text-ink bg-surface-tint rounded-control px-3 py-2 break-all">
          {code}
        </code>
        <Button
          variant="secondary"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(code);
              setSaid("Copied.");
            } catch {
              setSaid("Couldn't copy. Select the code and copy it.");
            }
          }}
        >
          Copy Code
        </Button>
        {said && <p className="text-note text-ink-muted text-center">{said}</p>}
      </div>
    );
  }

  return (
    <form action={formAction} className="mt-6 flex flex-col gap-2.5">
      <input type="hidden" name="challenge" value={challenge} />
      {state.error && (
        <p
          role="alert"
          className="text-label text-danger bg-danger-tint rounded-control flex items-start gap-2 px-3 py-2"
        >
          <WarningCircleIcon className="mt-px size-4 shrink-0" aria-hidden />
          {state.error}
        </p>
      )}
      <Button type="submit" size="lg" disabled={pending}>
        Connect
      </Button>
      {/* The page hands this account to whatever opened it: a link someone sent must not. */}
      <p className="text-note text-ink-meta mt-1 text-center">
        Didn&apos;t start this in the app? Close this page.
      </p>
    </form>
  );
}
