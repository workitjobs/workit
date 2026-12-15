"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { SegmentedToggle } from "@/components/ui/segmented-control";
import { cn } from "@/lib/cn";
import {
  APP_TOKEN,
  checkAppMessage,
  DEV_APP_COOKIE,
  FAKE_APP_KEY,
  FULL_FRAME_TOKEN,
  type AppFrame,
  type MessageCheck,
} from "@/lib/workit-app";

/** The version the fake app claims: the real web view's today. */
const VERSION = "1";

/** Where the web view opens. */
const START = "/home";

/** The page that is the app's own queue. */
const QUEUE = "/auto-apply";

/** The app's own rail, when it draws the rail and bar: website pages, and
 *  the Queue, which the app draws over the web view on /auto-apply. */
const APP_RAIL: { label: string; path: string }[] = [
  { label: "Home", path: "/home" },
  { label: "Jobs", path: "/jobs" },
  { label: "Queue", path: QUEUE },
  { label: "Application Info", path: "/auto-apply/info/work-authorization" },
  { label: "Tracker", path: "/applications" },
  { label: "Experiences", path: "/experiences" },
  { label: "Documents", path: "/resumes" },
  { label: "Profile", path: "/profile" },
];

type Entry = { id: number; at: string; body: string; check: MessageCheck };

/**
 * Stands in for the real app's user agent token: the seeker shell reads this
 * cookie's text as if the web view had added it (lib/workit-app-server.ts,
 * development only). Null clears it, so the browser's other tabs leave the
 * mode.
 */
function setDevCookie(frame: AppFrame | null) {
  if (frame === null) {
    document.cookie = `${DEV_APP_COOKIE}=; path=/; max-age=0; samesite=lax`;
    return;
  }
  const token =
    frame === "full" ? `${APP_TOKEN}/${VERSION} ${FULL_FRAME_TOKEN}` : `${APP_TOKEN}/${VERSION}`;
  document.cookie = `${DEV_APP_COOKIE}=${encodeURIComponent(token)}; path=/; samesite=lax`;
}

/**
 * THE FAKE APP (development only, ./page.tsx). It hosts the website the way
 * WorkIt Auto Apply's window does (D36, apply-agent/src/apply/site_view.py):
 * the website's own pages in a frame (an iframe here, a WKWebView there), in
 * the "in the app" mode, and the app's own screens beside them. In a normal
 * browser:
 *
 * - The mode comes from a cookie, not the user agent, which a browser cannot
 *   change: it holds the token text, and the shell reads it only in `next
 *   dev`. It is set while this page is open and cleared when it closes, so
 *   another tab of this site is in the mode meanwhile.
 * - `window.webkit.messageHandlers.workitApp` is a stand-in the seeker shell
 *   writes before the page's own scripts, in development only and while the
 *   cookie is set (`getFakeAppShim`, lib/workit-app-server.ts), as WebKit
 *   adds the real one before any script runs. It posts each message here.
 *   Each is checked with the rule the real handler mirrors
 *   (`checkAppMessage`) and logged on the right, refused ones with why.
 * - It acts as the app does on what it hears: `ready` and `page` move its
 *   rail, and on `/auto-apply` it covers the web view with a stand-in for
 *   the app's Queue; `queue-changed` is counted, where the app reads its
 *   queue again. No message makes it do anything else.
 * - The frame switch reloads the page with or without `WorkItFrame/full`:
 *   this page's stand-in for the app's rail and bar, or the website's own.
 *
 * The real handler also checks that a message comes from WorkIt's origin
 * and the web view's main frame; here the frame is the web view, and the
 * shim goes only on a page of this same origin.
 */
export function FakeAppHost() {
  const router = useRouter();
  const frameRef = useRef<HTMLIFrameElement>(null);
  const nextId = useRef(1);
  const [frame, setFrame] = useState<AppFrame>("embedded");
  const [log, setLog] = useState<Entry[]>([]);
  const [path, setPath] = useState(START);
  const [changes, setChanges] = useState(0);

  function receive(body: unknown) {
    const check = checkAppMessage(body);
    const id = nextId.current++;
    const entry = { id, at: new Date().toLocaleTimeString(), body: JSON.stringify(body), check };
    setLog((now) => [entry, ...now].slice(0, 50));
    if (!check.ok) return;
    const message = check.message;
    if (message.type === "ready" || message.type === "page") setPath(message.path);
    if (message.type === "queue-changed") setChanges((now) => now + 1);
  }

  // The token before the first page: the frame starts blank and opens START
  // once the cookie is set. Cleared on leaving, so other tabs leave the mode.
  // The frame's stand-in handler posts each message here: only the frame's,
  // from this origin, are taken.
  useEffect(() => {
    setDevCookie("embedded");
    frameRef.current?.contentWindow?.location.replace(START);
    const clear = () => setDevCookie(null);
    const hear = (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return;
      if (event.source !== frameRef.current?.contentWindow) return;
      if (typeof event.data !== "object" || event.data === null) return;
      if (!(FAKE_APP_KEY in event.data)) return;
      receive((event.data as Record<string, unknown>)[FAKE_APP_KEY]);
    };
    window.addEventListener("pagehide", clear);
    window.addEventListener("message", hear);
    return () => {
      clear();
      window.removeEventListener("pagehide", clear);
      window.removeEventListener("message", hear);
    };
  }, []);

  /** A page outside the seeker shell (/login) tells nothing; show where it is. */
  function loaded() {
    try {
      const at = frameRef.current?.contentWindow?.location.pathname;
      if (at && at !== "blank") setPath(at);
    } catch {
      // Another origin: no address to read.
    }
  }

  function open(to: string) {
    frameRef.current?.contentWindow?.location.assign(to);
  }

  function changeFrame(value: string) {
    const next: AppFrame = value === "full" ? "full" : "embedded";
    setFrame(next);
    setDevCookie(next);
    frameRef.current?.contentWindow?.location.reload();
  }

  function leave() {
    setDevCookie(null);
    router.push(START);
  }

  const queueShown = path === QUEUE;

  return (
    <div className="bg-app flex h-svh flex-col">
      <header className="bg-panel border-border-surface flex flex-wrap items-center gap-x-6 gap-y-2 border-b px-4 py-3">
        <div className="min-w-0">
          <h1 className="text-subtitle text-ink font-semibold">Fake WorkIt Auto Apply</h1>
          <p className="text-note text-ink-meta">
            Development only. The website runs in its app mode, and its messages show on the right.
          </p>
        </div>
        <SegmentedToggle
          label="Who draws the rail and bar"
          value={frame}
          onValueChange={changeFrame}
          options={[
            { value: "embedded", label: "App's Rail and Bar" },
            { value: "full", label: "Website's Rail and Bar" },
          ]}
        />
        <p className="text-label text-ink-meta min-w-0 flex-1 truncate font-mono">{path}</p>
        <Button variant="secondary" size="sm" onClick={leave}>
          Leave the Fake App
        </Button>
      </header>

      <div className="flex min-h-0 flex-1">
        {frame === "embedded" && (
          <nav
            aria-label="App Sections"
            className="bg-panel border-border-surface flex w-44 shrink-0 flex-col gap-1 border-r p-2"
          >
            {APP_RAIL.map((item) => {
              const current = path === item.path;
              return (
                <button
                  key={item.label}
                  type="button"
                  aria-current={current ? "page" : undefined}
                  onClick={() => open(item.path)}
                  className={cn(
                    "text-label rounded-control px-3 py-2 text-left font-medium",
                    current ? "bg-brand-tint text-brand" : "text-ink hover:bg-well",
                  )}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        )}

        <div className="relative min-w-0 flex-1">
          <iframe
            ref={frameRef}
            title="WorkIt's website, as the app's web view shows it"
            src="about:blank"
            onLoad={loaded}
            className="size-full border-0"
          />
          {queueShown && (
            <section
              aria-labelledby="app-queue"
              className="bg-app absolute inset-0 flex flex-col gap-3 overflow-y-auto p-8"
            >
              <h2 id="app-queue" className="text-title text-ink font-semibold">
                The App&apos;s Queue
              </h2>
              <p className="text-body text-ink-meta max-w-prose">
                WorkIt Auto Apply draws this screen itself, from WorkIt&apos;s queue, over the web
                view: the website said it shows <code>/auto-apply</code>.
              </p>
              <p className="text-body text-ink">
                The website told the app its queue changed {changes}{" "}
                {changes === 1 ? "time" : "times"}. The app reads the queue again each time, and
                starts jobs by its own rule.
              </p>
              <div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => frameRef.current?.contentWindow?.history.back()}
                >
                  Back
                </Button>
              </div>
            </section>
          )}
        </div>

        <aside
          aria-labelledby="app-messages"
          className="bg-panel border-border-surface flex w-80 shrink-0 flex-col border-l"
        >
          <div className="border-border-subtle flex items-center justify-between border-b px-4 py-3">
            <h2 id="app-messages" className="text-body text-ink font-semibold">
              Messages to the App
            </h2>
            <Button variant="ghost" size="sm" onClick={() => setLog([])} disabled={!log.length}>
              Clear
            </Button>
          </div>
          <ol aria-live="polite" className="min-h-0 flex-1 overflow-y-auto">
            {log.length === 0 && (
              <li className="text-note text-ink-meta px-4 py-3">
                None yet. Sign in, then move between pages or press Auto Apply on a job.
              </li>
            )}
            {log.map((entry) => (
              <li key={entry.id} className="border-border-subtle border-b px-4 py-3">
                <p className="text-note text-ink-meta flex justify-between gap-2">
                  <span>{entry.at}</span>
                  <span className={entry.check.ok ? "text-positive-ink" : "text-danger"}>
                    {entry.check.ok ? "Accepted" : `Refused: ${entry.check.reason}`}
                  </span>
                </p>
                <pre className="text-note text-ink mt-1 font-mono break-all whitespace-pre-wrap">
                  {entry.body}
                </pre>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </div>
  );
}
