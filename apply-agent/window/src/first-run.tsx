// First run (KAN-934): what the window shows once signed in, before the Apply window, one step at a time
// (apply.first_run: Chrome, Screen Recording, the Chrome extension; the terms are agreed at sign-in). app_window.first_run_page
// sets window.APPLY_SCREEN. The connect screen's frame (frame.tsx), with the step's words and one main button on the
// left, and on the right a glass chip (coin.tsx) whose face is the step's mark, which pops in anew as the step changes: on
// the extension's step, Chrome's puzzle piece, the Developer mode switch while the student turns it on, and the piece
// with a check as the setup checks the extension (Bridge.first_run's `stage`). The setup's own lines show under
// "Show details" only when something went wrong.
//
// The window asks Bridge.first_run every 1.5s: Chrome may be installed, or a setup step saved, while the student is
// elsewhere. Once every step is done (`ready`) the screen says so and what comes next, and its button calls go_on: Apply
// loads the Apply window in its place. It went on by itself till KAN-860, and nobody saw that the setup was done.
import {
  SealCheckIcon,
  CheckIcon,
  CircleNotchIcon,
  CopyIcon,
  FolderOpenIcon,
  HandGrabbingIcon,
  GoogleChromeLogoIcon,
  ToggleRightIcon,
  MonitorIcon,
  PuzzlePieceIcon,
  WarningCircleIcon,
} from "@phosphor-icons/react";
import { useEffect, useState, type ReactNode } from "react";

import { StageCoin } from "./coin.tsx";
import { ArrowButton, Frame, H1, LINK, SUB } from "./frame.tsx";
import { COMPUTER, LINUX, MAC } from "./os.ts";

// app_window.Bridge's first-run state (apply.first_run.FirstRun.state).
export type FirstRunState = {
  step: "chrome" | "screen" | "seed" | "ready";
  stage: "" | "open" | "opening" | "developer" | "extension" | "check";
  lines: string[];
  running: boolean;
  waiting: boolean;
  failed: string;
  password?: boolean; // done, but the general job-site password, which Start needs, is still to set
};

// app_window.Bridge's first-run methods: each answers the state after it.
export type FirstRunApi = Record<
  "first_run" | "get_chrome" | "allow_screen" | "skip_screen" | "start_seed" | "seed_again" | "go_on",
  (...args: boolean[]) => Promise<FirstRunState>
>;

const NAMES = ["first_run", "get_chrome", "allow_screen", "skip_screen", "start_seed", "seed_again", "go_on"] as const;
const POLL_MS = 1500;

// The window's first-run methods, once pywebview has put them in, each wrapped (sign-in.tsx says why).
export function firstRunApi(): Promise<FirstRunApi> {
  return new Promise((done) => {
    const found = () => {
      const api = window.pywebview?.api;
      if (!api) return;
      done(Object.fromEntries(NAMES.map((name) => [name, (...args: boolean[]) => api[name](...args) as Promise<FirstRunState>])) as FirstRunApi);
    };
    if (window.pywebview?.api?.first_run) found(); // `api` is empty at first on GTK (bridge.ts, appMethods)
    else window.addEventListener("pywebviewready", found, { once: true });
  });
}

// The steps in the order the student meets them, for "Step N of 3" under the coin.
const ORDER = ["chrome", "screen", "seed"] as const;
const STEP_NAMES = { chrome: "Google Chrome", screen: "Screen Recording", seed: "Chrome extension" };

/** The mark on the coin: the step's, and on the Worker extension's step, the setup's own step's. */
function markOf(state: FirstRunState): { mark: string; icon: ReactNode } {
  if (state.step === "ready") return { mark: "ready", icon: <SealCheckIcon /> };
  if (state.step === "chrome") return { mark: "chrome", icon: <GoogleChromeLogoIcon /> };
  if (state.step === "screen")
    return {
      mark: "screen",
      icon: (
        <span className="relative grid size-full place-items-center">
          <MonitorIcon />
          {/* The record dot, at the monitor's centre: Phosphor has no screen-recording mark. */}
          <span className="absolute top-[41%] left-1/2 size-[13%] -translate-1/2 rounded-full bg-danger" />
        </span>
      ),
    };
  // The extension's step is Chrome's puzzle piece, but for Developer mode, the switch the student turns on there
  // (2026-11-23: a browser to start with read as no extension at all, and the piece over the switch's own step hid
  // what to look for). The start and the folder share one mark, so the chip doesn't pop between two pieces.
  if (state.stage === "developer") return { mark: "developer", icon: <ToggleRightIcon /> };
  if (state.stage === "check")
    return {
      mark: "check",
      icon: (
        <span className="relative grid size-full place-items-center">
          <PuzzlePieceIcon />
          <span className="absolute right-[22%] bottom-[22%] grid size-[30%] place-items-center rounded-full bg-positive text-white shadow-[0_0_0_4px_white]">
            <CheckIcon weight="bold" className="!size-[60%]" />
          </span>
        </span>
      ),
    };
  return { mark: "extension", icon: <PuzzlePieceIcon /> };
}

/** The setup's folder, from its last "Folder (on your clipboard): …" line; "Folder: …" when it couldn't copy it (a Linux
 *  with no clipboard tool). */
function folderOf(lines: string[]): string {
  for (let i = lines.length - 1; i >= 0; i--) {
    const found = /Folder(?: \(on your clipboard\))?: (.+)$/m.exec(lines[i]);
    if (found) return found[1].trim();
  }
  return "";
}

export function FirstRun({ api }: { api: Promise<FirstRunApi> }) {
  const [state, setState] = useState<FirstRunState | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let stop = false;
    const tick = async () => {
      try {
        const next = await (await api).first_run();
        if (!stop) setState(next);
      } catch {
        /* the next tick asks again */
      }
      if (!stop) window.setTimeout(tick, POLL_MS);
    };
    tick();
    return () => void (stop = true);
  }, [api]);

  const press = async (name: keyof FirstRunApi, ...args: boolean[]) => {
    setBusy(true);
    setError("");
    try {
      setState(await (await api)[name](...args));
    } catch {
      setError("Auto Apply didn't take that. Try again.");
    }
    setBusy(false);
  };

  const shown = state ?? { step: "chrome", stage: "", lines: [], running: false, waiting: false, failed: "" };
  const { mark, icon } = markOf(shown as FirstRunState);
  const at = ORDER.indexOf(shown.step === "ready" ? "seed" : shown.step);
  const coin = state && <StageCoin mark={mark} icon={icon} step={at + 1} of={ORDER.length} name={STEP_NAMES[ORDER[at]]} />;
  const alert = (error || shown.failed) && (
    <p role="alert" className="mt-[20px] flex items-start gap-[8px] rounded-[8px] bg-danger-tint px-[12px] py-[8px] text-[13px] leading-[18px] text-danger">
      <WarningCircleIcon className="mt-px size-[16px] shrink-0" aria-hidden />
      {error || shown.failed}
    </p>
  );
  const note = "mt-[24px] text-[14px] leading-[20px] text-ink-muted";

  return (
    <Frame scene={coin}>
      {!state ? (
        <CircleNotchIcon aria-label="Loading" className="size-[24px] animate-spin text-brand motion-reduce:animate-none" />
      ) : shown.step === "chrome" ? (
        <>
          <h1 className={H1}>Get Google Chrome</h1>
          <p className={SUB}>Auto Apply fills each form in a Chrome window of its own, never in your own Chrome. It goes on by itself once Chrome is installed.</p>
          {alert}
          <div className="mt-[24px]">
            <ArrowButton up disabled={busy} onClick={() => press("get_chrome")}>
              Download Google Chrome
            </ArrowButton>
          </div>
        </>
      ) : shown.step === "screen" ? (
        <>
          <h1 className={H1}>Allow Screen Recording</h1>
          <p className={SUB}>Auto Apply shows each form live in its window, so you can fix it there. With Screen Recording on, that view is smooth.</p>
          {alert}
          <div className="mt-[24px]">
            <ArrowButton disabled={busy} onClick={() => press("allow_screen")}>
              Allow
            </ArrowButton>
          </div>
          <p className={note}>
            macOS asks you once.{" "}
            <button type="button" disabled={busy} onClick={() => press("skip_screen")} className={LINK}>
              Not now
            </button>
          </p>
        </>
      ) : shown.step === "ready" ? (
        <>
          <div role="status">
            <h1 className={H1}>You're all set</h1>
            <p className={SUB}>Auto Apply is set up on this {COMPUTER}. {shown.password ? "One thing is left: a password for the accounts it makes on job sites. Set it now, then" : "Next,"} find a job you like and press Auto Apply on it. You check each form before it is sent.</p>
          </div>
          {alert}
          <div className="mt-[24px]">
            <ArrowButton disabled={busy} onClick={() => press("go_on", ...(shown.password ? [true] : []))}>
              {shown.password ? "Set Password" : "Open Auto Apply"}
            </ArrowButton>
          </div>
          {shown.password && (
            <p className={note}>
              <button type="button" disabled={busy} onClick={() => press("go_on")} className={LINK}>
                Not now
              </button>
            </p>
          )}
        </>
      ) : (
        <Seed state={shown as FirstRunState} busy={busy} alert={alert} press={press} />
      )}
    </Frame>
  );
}

/** The Worker extension's step: the one thing to do now, the setup's own lines folded under it. */
function Seed({ state, busy, alert, press }: { state: FirstRunState; busy: boolean; alert: ReactNode; press: (name: keyof FirstRunApi) => void }) {
  const folder = folderOf(state.lines);
  // A Linux may have no file manager, which the setup knows a moment after it names the folder: the drag is offered
  // once there is a window to drag from, and never taken back (KAN-860).
  const drag = !LINUX || state.lines.some((line) => line.includes(REVEALED));
  const now =
    !state.running || state.failed
      ? {
          // Copy chosen 2026-11-23: "Worker" is Apply's own word, which a student never meets, and the old line listed
          // the clicks (a profile, a switch, a folder) without saying why. It fits the Chrome Web Store install too (W6).
          title: "Install the Chrome extension",
          line: "Auto Apply fills applications through a Chrome extension. It runs only in Auto Apply's own Chrome window, never in yours. Setup takes about a minute.",
        }
      : state.waiting
        ? { title: "Make sure the extension is on", line: "In the Chrome window that opened, turn on Auto Apply's extension on the Extensions page. Then try again." }
        : state.stage === "open" || state.stage === "opening"
          ? { title: "Opening Chrome…", line: "A new Chrome window opens in a few seconds. It is Auto Apply's own. The steps for it show here." }
          : state.stage === "developer"
            ? { title: "Turn on Developer mode", line: DEVELOPER_MODE }
            : state.stage === "extension"
              ? { title: "Add the extension's folder", line: `Add it to the Extensions page in the Chrome that opened.${drag ? " Either way works." : ""}` }
              : { title: "Checking the extension…", line: "Auto Apply closes that window to save your setup, then checks that the extension answers." };
  const clicks = state.stage === "developer" || state.stage === "extension"; // the student's to do, in Chrome
  return (
    <>
      <h1 className={H1}>{now.title}</h1>
      <p className={SUB}>{now.line}</p>
      {state.running && !state.failed && !state.waiting && state.stage === "extension" && <FolderOptions folder={folder} drag={drag} />}
      {alert}
      {!state.running || state.failed ? (
        <div className="mt-[24px]">
          <ArrowButton disabled={busy} onClick={() => press("start_seed")}>
            Set Up
          </ArrowButton>
        </div>
      ) : state.waiting ? (
        <div className="mt-[24px]">
          <ArrowButton disabled={busy} onClick={() => press("seed_again")}>
            Try Again
          </ArrowButton>
        </div>
      ) : (
        <p role="status" className="mt-[24px] flex items-start gap-[8px] text-[14px] leading-[20px] text-ink-muted">
          <CircleNotchIcon aria-hidden className="mt-[2px] size-[16px] shrink-0 animate-spin text-brand motion-reduce:animate-none" />
          {state.stage === "check" ? "This takes a few seconds." : clicks ? "Goes on by itself about 10 seconds after your click, when Chrome saves it." : "Waiting for Chrome…"}
        </p>
      )}
      {/* The setup's own log (paths, timings) only when something went wrong: shown at every step it was a wall
          of text under a one-line instruction (2026-11-23). */}
      {state.lines.length > 0 && (state.failed || state.waiting) && (
        <details className="mt-[24px] text-[13px] leading-[18px] text-ink-meta">
          <summary className="cursor-pointer text-ink-muted">Show details</summary>
          <pre className="mt-[8px] max-h-[160px] overflow-auto font-sans whitespace-pre-wrap select-text">{state.lines.join("\n")}</pre>
        </details>
      )}
    </>
  );
}

// The extension step's two ways to add the folder (2026-11-30, the user's review): two alternatives, not steps, so
// no numbers, an "or" between them. Each is one row in the app's icon-row pattern (a violet tile, a bold verb
// phrase, the rest muted), with no box round it: the column is the frame. The path is shortened to ~ for the home
// folder and breaks only after a slash, never mid-name (cut at its start, it lost where it was), with an icon-only
// Copy at its end. The
// setup puts the path on the clipboard already; Copy is for a student who copied something else since.
//
// On Linux, Home and Ctrl+L come before the path: GTK's folder picker takes a path only after Ctrl+L, and opens it only
// from a real folder, not from Recent (KAN-1094). The picker covers this window in a tiled desktop, so the words say so
// before it opens, and go on to its last button: Select in GTK's own, Open in GNOME's and KDE's (KAN-860).

// On Linux Chrome opens on a new tab: it takes no chrome:// address from its command line (KAN-1094).
const DEVELOPER_MODE = LINUX
  ? "In the Chrome that opened, go to chrome://extensions. Then use the switch at the top right."
  : "Use the switch at the top right of the Extensions page, in the Chrome that opened.";

// The setup's line once the file manager was asked and opened (seed_setup.REVEALED): there is a window to drag from.
const REVEALED = "Your file manager shows the folder";

const UNPACKED = LINUX
  ? "on the Extensions page. The box that opens may cover these steps, so read them first: click Home, press Ctrl+L, paste the path, press Enter, then press Select or Open if the box is still there."
  : "on the Extensions page, then paste the path.";

function FolderOptions({ folder, drag }: { folder: string; drag: boolean }) {
  return (
    <div className="mt-[28px]">
      {drag && (
        <>
          <Way icon={<HandGrabbingIcon />} lead="Drag the folder" rest={`from the ${MAC ? "Finder" : "folder"} window that opened onto the Extensions page, and drop it once the page says “Drop to install”.`} />
          <div aria-hidden className="my-[14px] flex items-center gap-[12px] pl-[44px] text-[12px] leading-[16px] text-ink-meta">
            <span className="h-px flex-1 bg-border" />
            or
            <span className="h-px flex-1 bg-border" />
          </div>
        </>
      )}
      <Way icon={<FolderOpenIcon />} lead="Click Load unpacked" rest={UNPACKED}>
        {folder && <CopyPath path={folder} />}
      </Way>
    </div>
  );
}

function Way({ icon, lead, rest, children }: { icon: ReactNode; lead: string; rest: string; children?: ReactNode }) {
  return (
    <div className="flex gap-[12px]">
      <span aria-hidden className="grid size-[32px] shrink-0 place-items-center rounded-[8px] bg-brand-tint text-brand [&_svg]:size-[18px]">
        {icon}
      </span>
      <div className="min-w-0 flex-1 pt-[6px]">
        <p className="text-[14px] leading-[20px] text-ink-muted">
          <span className="font-semibold text-ink">{lead}</span> {rest}
        </p>
        {children}
      </div>
    </div>
  );
}

// The folder's path on one line and a Copy icon. The window is no secure page, so it has no navigator.clipboard: the
// copy goes through a text box and execCommand, as live.tsx's does. The full path is what is copied.
function CopyPath({ path }: { path: string }) {
  const [said, setSaid] = useState<"" | "copied" | "failed">("");
  const shown = path.replace(/^\/(?:Users|home)\/[^/]+/, "~");
  const copy = () => {
    const box = document.createElement("textarea");
    box.value = path;
    box.setAttribute("readonly", "");
    box.style.position = "fixed";
    box.style.opacity = "0";
    document.body.append(box);
    box.select();
    const done = document.execCommand("copy");
    box.remove();
    setSaid(done ? "copied" : "failed");
    window.setTimeout(() => setSaid(""), 1600);
  };
  const label = said === "copied" ? "Copied" : said === "failed" ? "Couldn't copy: select the path instead" : "Copy path";
  return (
    <div className="mt-[10px] flex items-start gap-[4px] rounded-[8px] border border-border bg-white py-[4px] pr-[4px] pl-[12px]">
      <p title={path} className="min-w-0 flex-1 py-[5px] font-mono text-[12px] leading-[18px] text-ink select-all">
        {shown.split("/").map((part, i) => (
          <span key={i}>
            <span className="whitespace-nowrap">
              {i > 0 && "/"}
              {part}
            </span>
            <wbr />
          </span>
        ))}
      </p>
      <button
        type="button"
        onClick={copy}
        aria-label={label}
        title={label}
        className="grid size-[28px] shrink-0 cursor-pointer place-items-center rounded-[6px] text-ink-meta transition-colors hover:bg-hover hover:text-ink"
      >
        {said === "copied" ? <CheckIcon weight="bold" aria-hidden className="size-[15px] text-positive-ink" /> : <CopyIcon aria-hidden className="size-[15px]" />}
      </button>
      <span role="status" className="sr-only">{said === "copied" ? "Path copied" : ""}</span>
    </div>
  );
}
