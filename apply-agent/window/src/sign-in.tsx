// The connect screen (KAN-934): the window shows it signed out, in place of the Apply window (app_window.sign_in_page
// sets window.APPLY_SCREEN). The student already has WorkIt, so the screen says what they are doing: connecting this
// app to their WorkIt account (decided 2026-11-22). Its words match the browser's page (/app-sign-in, "Connect WorkIt
// Auto Apply"), so the two sides read as one move. It wears the website's auth screens' look (Frame, below): the
// drafting grid on white, the heading in Plus Jakarta Sans, left aligned, and the marketing site's call to action
// (PrimaryButton, frontend/src/app/(landing)/buttons.tsx; the auth screens' AuthSubmit: violet, an arrow tile whose
// arrow slides on hover), here an up-right arrow, since the button opens the browser. Only this screen has that
// button; the app's other screens keep ui.tsx's Button.
//
// Three states, each saying one thing:
// - first: what the app needs and why ("Connect your WorkIt account"), Connect in Browser, and a small Create one.
// - waiting for the browser: "Waiting for WorkIt…", a spinner and one way out, "Page didn't open? Open it again". No
//   button to press, no Create one and no Cancel: the next step is in the browser (whose /login also offers Create
//   Account), and the window goes on by itself once the link comes back.
// - after Create one: "Finish setting up on WorkIt", then Connect in Browser again, since a new account goes to
//   onboarding first and can't come back by itself.
//
// Connecting agrees to the terms (decided 2026-11-29, KAN-957: no first-run screen asks for them): the line under
// Connect in Browser opens Terms and Privacy in place, Settings' own section (Bridge.legal, open_legal), and Back finds
// the screen as it was left, a sign-in under way going on behind it.
//
// It has no email, password, Google or LinkedIn: the student signs in on WorkIt in the browser (D12), where Google's
// sign-in works (Google refuses an app's own web view) and the app never sees a password. Both actions open WorkIt in
// the browser (app_window.Bridge.sign_in, sign_up); the screen then asks take_link each second, and once the
// browser's link has come back and been traded, Apply loads the next screen in its place. Where that link can't reach
// the window (Bridge.takes_link false: not a Mac, a data folder in a temp folder), the screen asks for the pasted code
// (Bridge.trade) in its place, since nothing else will come; where it can, the screen never shows the code box, since
// only WorkIt's admins are ever shown a code.
import { useEffect, useRef, useState } from "react";

import { CircleNotchIcon, WarningCircleIcon } from "@phosphor-icons/react";

import type { Legal } from "./bridge.ts";
import { ArrowButton, Frame, H1, LINK, SUB } from "./frame.tsx";
import { LINUX } from "./os.ts";
import { PipelineQuad } from "./pipeline.tsx";
import { TermsAndPrivacy } from "./settings.tsx";
import { Button } from "./ui.tsx";

type Got = { email?: string; error?: string };

// app_window.Bridge's sign-in methods.
export type SignInApi = {
  sign_in(): Promise<unknown>;
  sign_up(): Promise<unknown>;
  take_link(): Promise<Got>;
  trade(code: string): Promise<Got>;
  takes_link(): Promise<boolean>; // whether the browser's link can reach this window
  legal(): Promise<Legal>;
  open_legal(page: "terms" | "privacy" | "notices"): Promise<boolean>;
};

// What the screen is waiting for: nothing yet, the browser's approval, or a new account's setup on WorkIt.
type Waiting = "none" | "sign-in" | "sign-up";

const POLL_MS = 1000;
// Linux's keyring may ask for a password after Connect in Browser (app_window.KEYRING), in a box of the computer's own
// that names no app and covers the window: said here, before it comes (KAN-860). The page can't know if it will.
const KEYRING_FIRST =
  "Your computer may ask for a keyring password first. WorkIt keeps your sign-in in the keyring, where your computer stores passwords. If you have no keyring yet, choose a new password.";
const BROKE = "Something went wrong. Press Connect in Browser again.";

// The window's sign-in methods, once pywebview has put them in (pywebviewready). Each is wrapped, never the api
// object itself: a promise resolved with an object that has a `then` waits on it, and an api that answers every
// name (the page test's stand-in) has one.
export function signInApi(): Promise<SignInApi> {
  return new Promise((done) => {
    const found = () => {
      const api = window.pywebview?.api;
      if (!api) return;
      done({
        sign_in: () => api.sign_in(),
        sign_up: () => api.sign_up(),
        take_link: () => api.take_link() as Promise<Got>,
        trade: (code) => api.trade(code) as Promise<Got>,
        takes_link: () => api.takes_link() as Promise<boolean>,
        legal: () => api.legal() as Promise<Legal>,
        open_legal: (page) => api.open_legal(page) as Promise<boolean>,
      });
    };
    if (window.pywebview?.api?.sign_in) found(); // `api` is empty at first on GTK (bridge.ts, appMethods)
    else window.addEventListener("pywebviewready", found, { once: true });
  });
}


export function SignIn({ api }: { api: Promise<SignInApi> }) {
  const [waiting, setWaiting] = useState<Waiting>(window.APPLY_WAITING ?? "none");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [pasting, setPasting] = useState(false); // the link can't reach this window: the code is the way in
  const [code, setCode] = useState("");
  const [terms, setTerms] = useState<SignInApi | null>(null); // Terms and Privacy is open, over the screen
  const poll = useRef<number | undefined>(undefined);

  const stopWaiting = () => window.clearInterval(poll.current);
  // On Linux, Connect in Browser waits for the keyring first, whose page takes this one's place. Once it opens, the app
  // opens the browser and loads this screen at its wait (app_window._go_on_opened): no second press (KAN-860).
  useEffect(() => {
    if (window.APPLY_WAITING) void wait(window.APPLY_WAITING);
    return stopWaiting;
  }, []);

  // Each press opens WorkIt for a new sign-in: the earlier one's link no longer signs this window in.
  const begin = async (kind: Exclude<Waiting, "none">) => {
    stopWaiting();
    setError("");
    const bridge = await api;
    try {
      await (kind === "sign-in" ? bridge.sign_in() : bridge.sign_up());
    } catch {
      setError(BROKE);
      return;
    }
    await wait(kind);
  };

  // WorkIt's page is open in the browser: wait for what it sends back.
  const wait = async (kind: Exclude<Waiting, "none">) => {
    const bridge = await api;
    setWaiting(kind);
    // A new account goes to onboarding first, so nothing comes back from it: only Connect in Browser's link is waited on.
    if (kind === "sign-up") return;
    setPasting(!(await bridge.takes_link().catch(() => true)));
    poll.current = window.setInterval(async () => {
      const got = await bridge.take_link().catch(() => ({ error: BROKE }));
      if (got.error) {
        stopWaiting();
        setWaiting("none");
        setPasting(false);
        setError(got.error);
      }
    }, POLL_MS);
  };

  const back = () => {
    stopWaiting();
    setWaiting("none");
    setPasting(false);
  };

  const trade = async () => {
    setBusy(true);
    setError("");
    const got = await (await api).trade(code.trim()).catch(() => ({ error: BROKE }));
    setBusy(false);
    if (got.error) setError(got.error);
  };

  const alert = error && (
    <p role="alert" className="mt-[20px] flex items-start gap-[8px] rounded-[8px] bg-danger-tint px-[12px] py-[8px] text-left text-[13px] leading-[18px] text-danger">
      <WarningCircleIcon className="mt-px size-[16px] shrink-0" aria-hidden />
      {error}
    </p>
  );

  const agree = (
    <p className="mt-[16px] text-[13px] leading-[18px] text-ink-meta">
      By connecting, you agree to the{" "}
      <button type="button" onClick={async () => setTerms(await api)} className={`${LINK} text-left`}>
        Terms of Service, License and Privacy Policy
      </button>
      .
    </p>
  );

  // Kept mounted under it, so Back finds the screen, and its wait for the browser, as it was left.
  const screen = (
    <Frame scene={<PipelineQuad />} quad>
      {waiting === "sign-in" && pasting ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            trade();
          }}
        >
          <h1 className={H1}>Paste your code</h1>
          <p className={SUB}>Sign in on the page that opened in your browser, then paste the code it shows.</p>
          {alert}
          <input
            aria-label="Code from WorkIt"
            autoFocus
            autoComplete="off"
            spellCheck={false}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className="mt-[24px] h-[44px] w-full rounded-[8px] border border-border-control bg-panel px-[14px] text-[14px] outline-none focus:border-brand focus:ring-1 focus:ring-brand"
          />
          <Button tone="primary" size="lg" className="mt-[10px] h-[48px] w-full text-[16px]" disabled={busy || !code.trim()}>
            {busy ? "Connecting…" : "Connect"}
          </Button>
          <p className="mt-[24px] text-[14px] leading-[20px] text-ink-muted">
            Page didn't open?{" "}
            <button type="button" onClick={() => begin("sign-in")} className={LINK}>
              Open it again
            </button>
          </p>
        </form>
      ) : waiting === "sign-in" ? (
        <div role="status">
          <h1 className={H1}>Waiting for WorkIt…</h1>
          <p className={SUB}>Approve the connection in your browser. This window continues by itself.</p>
          <CircleNotchIcon aria-hidden className="mt-[24px] size-[24px] animate-spin text-brand motion-reduce:animate-none" />
          <p className="mt-[24px] text-[14px] leading-[20px] text-ink-muted">
            Page didn't open?{" "}
            <button type="button" onClick={() => begin("sign-in")} className={LINK}>
              Open it again
            </button>
          </p>
        </div>
      ) : waiting === "sign-up" ? (
        <>
          <h1 className={H1}>Finish setting up on WorkIt</h1>
          <p className={SUB}>Create your account and profile in your browser, then come back and connect.</p>
          {alert}
          <div className="mt-[24px]">
            <ArrowButton up disabled={busy} onClick={() => begin("sign-in")}>
              Connect in Browser
            </ArrowButton>
          </div>
          {agree}
          <p className="mt-[24px] text-[14px] leading-[20px]">
            <button type="button" onClick={back} className={LINK}>
              Back
            </button>
          </p>
        </>
      ) : (
        <>
          <h1 className={H1}>Connect your WorkIt account</h1>
          <p className={SUB}>Auto Apply uses your profile, resumes and job queue from WorkIt.</p>
          {LINUX && <p className="mt-[12px] text-[14px] leading-[20px] text-pretty text-ink-muted">{KEYRING_FIRST}</p>}
          {alert}
          <div className="mt-[24px]">
            <ArrowButton up disabled={busy} onClick={() => begin("sign-in")}>
              Connect in Browser
            </ArrowButton>
          </div>
          {agree}
          <p className="mt-[24px] text-[14px] leading-[20px] text-ink-muted">
            No WorkIt account yet?{" "}
            <button type="button" disabled={busy} onClick={() => begin("sign-up")} className={LINK}>
              Create one
            </button>
          </p>
        </>
      )}
    </Frame>
  );

  return (
    <>
      <div hidden={!!terms}>{screen}</div>
      {terms && (
        <div className="min-h-dvh bg-app">
          <header className="sticky top-0 z-10 flex h-(--bar) items-center gap-3 bg-app/90 pr-5 pl-(--lights) inset-shadow-[0_-1px_0_var(--color-border)] backdrop-blur">
            <Button size="sm" autoFocus onClick={() => setTerms(null)}>
              Back
            </Button>
          </header>
          <main className="mx-auto max-w-3xl px-6 pb-10">
            <TermsAndPrivacy app={terms} fail={setError} />
          </main>
        </div>
      )}
    </>
  );
}
