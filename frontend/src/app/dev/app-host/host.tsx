"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { SegmentedToggle } from "@/components/ui/segmented-control";
import { cn } from "@/lib/cn";
import {
  APP_HANDLER,
  APP_TOKEN,
  checkAppMessage,
  DEV_APP_COOKIE,
  EMBEDDED_TOKEN,
  type AppFrame,
  type MessageCheck,
} from "@/lib/workit-app";

/** The version the fake app claims. */
const VERSION = "0.0.0-dev";

/** Where the web view opens. */
const START = "/home";

/** The app's own rail, in the embedded frame: website pages and the app's Queue. */
const APP_RAIL: { label: string; path: string | null }[] = [
  { label: "Home", path: "/home" },
  { label: "Jobs", path: "/jobs" },
  { label: "Queue", path: null },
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
    frame === "embedded" ? `${APP_TOKEN}/${VERSION} ${EMBEDDED_TOKEN}` : `${APP_TOKEN}/${VERSION}`;
  document.cookie = `${DEV_APP_COOKIE}=${encodeURIComponent(token)}; path=/; samesite=lax`;
}

/**
 * THE FAKE APP (development only, ./page.tsx). It hosts the website the way
 * WorkIt Auto Apply's window will (D36): the website's own pages in a frame
 * (an iframe here, a WKWebView there), in the "in the app" mode, and the
 * app's own screens beside them. In a normal browser:
 *
 * - The mode comes from a cookie, not the user agent, which a browser cannot
 *   change: it holds the token text, and the shell reads it only in `next
 *   dev`. It is set while this page is open and cleared when it closes, so
 *   another tab of this site is in the mode meanwhile.
 * - `window.webkit.messageHandlers.workitApp` is put on the frame's window
 *   on each load, as WebKit puts it on every page of the web view. Each
 *   message is checked with the rule the real handler mirrors
 *   (`checkAppMessage`) and logged on the right, refused ones with why.
 * - The frame switch reloads the page with or without `WorkItFrame/embedded`:
 *   the website's rail and bar, or this page's stand-in for the app's own.
 *   `queue/show` covers the web view with a stand-in for the app's Queue.
 *
 * The real handler also checks that a message comes from WorkIt's origin
 * and the web view's main frame; here the frame is the web view, and the
 * shim goes only on a page of this same origin.
 */
export function FakeAppHost() {
  const router = useRouter();
  const frameRef = useRef<HTMLIFrameElement>(null);
  const nextId = useRef(1);
  const [frame, setFrame] = useState<AppFrame>("full");
  const [log, setLog] = useState<Entry[]>([]);
  const [queueShown, setQueueShown] = useState(false);
  const [started, setStarted] = useState<string[]>([]);
  const [path, setPath] = useState(START);

  // The token before the first page: the frame starts blank and opens START
  // once the cookie is set. Cleared on leaving, so other tabs leave the mode.
  useEffect(() => {
    setDevCookie("full");
    frameRef.current?.contentWindow?.location.replace(START);
    const clear = () => setDevCookie(null);
    window.addEventListener("pagehide", clear);
    // The page's address, which a client-side move inside the frame changes
    // with no load event.
    const watch = setInterval(() => {
      try {
        const now = frameRef.current?.contentWindow?.location.pathname;
        if (now && now !== "blank") setPath(now);
      } catch {
        // Another origin: no address to show.
      }
    }, 500);
    return () => {
      clear();
      window.removeEventListener("pagehide", clear);
      clearInterval(watch);
    };
  }, []);

  function receive(body: unknown) {
    const check = checkAppMessage(body);
    const id = nextId.current++;
    const entry = { id, at: new Date().toLocaleTimeString(), body: JSON.stringify(body), check };
    setLog((now) => [entry, ...now].slice(0, 50));
    if (!check.ok) return;
    const message = check.message;
    if (message.type === "queue/show") setQueueShown(true);
    if (message.type === "queue/start") {
      setStarted((now) => [...new Set([...now, ...message.jobIds])]);
    }
    // queue/changed: the real app reads its queue from WorkIt again.
  }

  /** WebKit's handler, as the app registers it, on the page just loaded. */
  function install() {
    const win = frameRef.current?.contentWindow;
    if (!win) return;
    try {
      if (win.location.origin !== window.location.origin) return;
      Object.assign(win, {
        webkit: {
          messageHandlers: { [APP_HANDLER]: { postMessage: (body: unknown) => receive(body) } },
        },
      });
      setPath(win.location.pathname);
    } catch {
      // Another origin: no handler, as the real app gives none.
    }
  }

  function open(to: string) {
    setQueueShown(false);
    frameRef.current?.contentWindow?.location.assign(to);
  }

  function changeFrame(value: string) {
    const next: AppFrame = value === "embedded" ? "embedded" : "full";
    setFrame(next);
    setDevCookie(next);
    frameRef.current?.contentWindow?.location.reload();
  }

  function leave() {
    setDevCookie(null);
    router.push(START);
  }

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
            { value: "full", label: "Website's Rail and Bar" },
            { value: "embedded", label: "App's Rail and Bar" },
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
              const current = item.path === null ? queueShown : !queueShown && path === item.path;
              return (
                <button
                  key={item.label}
                  type="button"
                  aria-current={current ? "page" : undefined}
                  onClick={() => (item.path === null ? setQueueShown(true) : open(item.path))}
                  className={cn(
                    "text-label rounded-control px-3 py-2 text-left font-medium",
                    current ? "bg-brand-tint text-brand" : "text-ink hover:bg-well",
                  )}
                >
                  {item.label}
                  {item.path === null && started.length > 0 && ` (${started.length} started)`}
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
            onLoad={install}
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
                WorkIt Auto Apply draws this screen itself, from WorkIt&apos;s queue. The website
                asked for it with <code>queue/show</code>.
              </p>
              <p className="text-body text-ink">
                {started.length === 0
                  ? "No job started from the website yet."
                  : `Started from the website: ${started.join(", ")}`}
              </p>
              <div>
                <Button variant="secondary" size="sm" onClick={() => setQueueShown(false)}>
                  Back to the Website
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
                None yet. Press Auto Apply on a job, or the Queue tab.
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
