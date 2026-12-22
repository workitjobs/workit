"use client";

import { CheckCircleIcon, WarningCircleIcon } from "@phosphor-icons/react/ssr";
import { useActionState, useEffect, useState, type ReactNode } from "react";

import { BUTTON_SHAPE, BUTTON_SIZES } from "@/app/(landing)/buttons";
import { AuthSubmit } from "@/components/auth-submit";
import { Notice } from "@/components/ui/notice";
import { cn } from "@/lib/cn";

import { startAppSignIn, type AppSignInState } from "./actions";

const INITIAL_STATE: AppSignInState = { code: null, paste: false, error: null };

/** The app's own link, which the OS opens in WorkIt Auto Apply (D12). */
function appLink(code: string): string {
  return `workit-auto-apply://signed-in?code=${encodeURIComponent(code)}`;
}

/** The frame's second button (the consent page's Deny): a soft grey fill. */
const SECONDARY = cn(
  BUTTON_SHAPE,
  BUTTON_SIZES.lg,
  "text-ink w-full bg-slate-900/[0.06] transition-colors hover:bg-slate-900/[0.1]",
);

/**
 * Connect asks for the code; then the page opens the app's link, with no
 * code on screen and no link to copy, so nobody can talk a student into
 * sending one (docs/auth.md). The Open button opens it again, a click
 * of its own for a browser that wants one. Only for WorkIt's admins (the
 * API's `paste`) and only when the app asked for one (`wantsCode`: the
 * page's `code=1`, which the app sends where no link can reach it), the
 * page shows the code too: an admin in the real app connects as a student
 * does.
 */
export function SignInForm({
  app,
  challenge,
  wantsCode = false,
  notYou,
}: {
  /** The app's name on this computer (lib/app-name.ts). */
  app: string;
  challenge: string;
  wantsCode?: boolean;
  /** "Not you? Use another account" (page.tsx), shown only before Connect: once the app holds this
   *  account's session, signing the browser out changes nothing, and under the status it read as clutter. */
  notYou?: ReactNode;
}) {
  const [state, formAction, pending] = useActionState(startAppSignIn, INITIAL_STATE);
  const [said, setSaid] = useState<string | null>(null);
  const paste = state.paste && wantsCode;

  useEffect(() => {
    if (state.code && !paste) window.location.assign(appLink(state.code));
  }, [state.code, paste]);

  if (state.code) {
    const code = state.code;
    const open = (
      <button
        type="button"
        className={SECONDARY}
        onClick={() => window.location.assign(appLink(code))}
      >
        Open {app}
      </button>
    );
    // Connected: Connect's own click opened the app's link (a browser opens another app only from a click on
    // the page, so Connect gets the code and opens the app in one press). The status is the app's `Notice` in
    // its `done` tone, holding the status alone, and the way to open the app again is the page's second button
    // under it, where Connect stood: as a text link inside the band it read as part of the status
    // (2026-11-23). The button is for a browser that asked first and was refused, or an app that didn't come
    // forward.
    if (!paste)
      return (
        <div className="mt-6 flex flex-col gap-3">
          <Notice Icon={CheckCircleIcon} tone="done">
            Connected. Go back to {app}.
          </Notice>
          {open}
        </div>
      );
    return (
      <div className="mt-6 flex flex-col gap-2.5">
        {open}
        <p className="text-note text-ink-meta mt-2">
          Paste this code into {app} on this computer. It works once, for 5 minutes.
        </p>
        <code className="text-label text-ink bg-surface-tint rounded-control px-3 py-2 break-all">
          {code}
        </code>
        <button
          type="button"
          className={SECONDARY}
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
        </button>
        {said && <p className="text-note text-ink-muted text-center">{said}</p>}
      </div>
    );
  }

  return (
    <form action={formAction} className="mt-6 flex flex-col gap-2.5">
      <input type="hidden" name="challenge" value={challenge} />
      {wantsCode && <input type="hidden" name="code" value="1" />}
      {state.error && (
        <p
          role="alert"
          className="text-label text-danger bg-danger-tint rounded-control flex items-start gap-2 px-3 py-2"
        >
          <WarningCircleIcon className="mt-px size-4 shrink-0" aria-hidden />
          {state.error}
        </p>
      )}
      <AuthSubmit pending={pending}>{pending ? "Connecting…" : "Connect"}</AuthSubmit>
      {/* The page hands this account to whatever opened it: a link someone sent must not. */}
      <p className="text-note text-ink-meta mt-1">
        Didn&apos;t start this in the app? Close this page.
      </p>
      {notYou}
    </form>
  );
}
