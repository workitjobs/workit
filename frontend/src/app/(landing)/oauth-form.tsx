"use client";

import { useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { useFormStatus } from "react-dom";

import { Badge } from "@/components/ui/badge";
import {
  LAST_SIGN_IN_EVENT,
  readLastSignIn,
  rememberSignIn,
  type SignInMethod,
} from "@/lib/last-sign-in";

/**
 * A social sign-up button's form (KAN-581). Its action ends in a redirect
 * to the provider that never returns, so the form stays pending until the
 * page unloads; Back then restores this page from the back/forward cache
 * with the button still pending. A fresh form on `pageshow` drops that.
 * Sending it keeps `provider` as this browser's last sign-in (KAN-1114).
 */
export function OAuthForm({
  action,
  provider,
  className,
  children,
}: {
  action: () => Promise<void>;
  provider: SignInMethod;
  className?: string;
  children: ReactNode;
}) {
  const [round, setRound] = useState(0);
  useEffect(() => {
    const onShow = (event: PageTransitionEvent) => {
      if (event.persisted) setRound((r) => r + 1);
    };
    window.addEventListener("pageshow", onShow);
    return () => window.removeEventListener("pageshow", onShow);
  }, []);
  return (
    <form
      key={round}
      action={action}
      onSubmit={() => rememberSignIn(provider)}
      className={className}
    >
      {children}
    </form>
  );
}

/** The form's submit button: disabled while the action runs, so a second
 *  click cannot post again, with `pendingLabel` in place of `label`. With
 *  `markLastUsed` it wears a Last Used badge after its label when this
 *  browser last signed in with `provider` (KAN-1114): in the row, not over
 *  an edge, where it covered the button stacked above it on /login. */
export function OAuthSubmit({
  icon,
  label,
  pendingLabel,
  provider,
  markLastUsed = false,
  className,
}: {
  icon: ReactNode;
  label: string;
  pendingLabel: string;
  provider: SignInMethod;
  markLastUsed?: boolean;
  className?: string;
}) {
  const { pending } = useFormStatus();
  const lastUsed = useLastSignIn() === provider && markLastUsed;
  return (
    <button type="submit" disabled={pending} className={className}>
      {icon}
      <span>{pending ? pendingLabel : label}</span>
      {lastUsed && <Badge tone="brand">Last Used</Badge>}
    </button>
  );
}

/** A sign-in in this tab (an email Sign In that failed, say) or another. */
function subscribeStorage(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(LAST_SIGN_IN_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(LAST_SIGN_IN_EVENT, onChange);
  };
}

/** The last sign-in, read after hydration: the server and the first client
 *  render show no badge, so the prerendered pages stay static. */
function useLastSignIn(): SignInMethod | null {
  return useSyncExternalStore(
    subscribeStorage,
    () => readLastSignIn(),
    () => null,
  );
}
