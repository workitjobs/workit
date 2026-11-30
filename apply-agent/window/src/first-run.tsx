// First run (KAN-934): what the window shows once signed in, before the Apply window, one step at a time
// (apply.first_run: Chrome, Screen Recording, the Chrome extension; the terms are agreed at sign-in). app_window.first_run_page
// sets window.APPLY_SCREEN. The connect screen's frame (frame.tsx), with the step's words and one main button on the
// left, and on the right a glass chip (coin.tsx) whose face is the step's mark, which pops in anew as the step changes: on
// the extension's step, Chrome's puzzle piece, the Developer mode switch while the student turns it on, and the piece
// with a check as the setup checks the extension (Bridge.first_run's `stage`). The setup's own lines show under
// "Show details" only when something went wrong.
//
// The window asks Bridge.first_run every 1.5s: Chrome may be installed, or a setup step saved, while the student is
// elsewhere. Once every step is done (`ready`) it calls go_on, and Apply loads the Apply window in its place.
import {
  SealCheckIcon,
  CheckIcon,
  CircleNotchIcon,
  CopyIcon,
  GoogleChromeLogoIcon,
  ToggleRightIcon,
  MonitorIcon,
  PuzzlePieceIcon,
  WarningCircleIcon,
} from "@phosphor-icons/react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { StageCoin } from "./coin.tsx";
import { ArrowButton, Frame, H1, LINK, SUB } from "./frame.tsx";

// app_window.Bridge's first-run state (apply.first_run.FirstRun.state).
export type FirstRunState = {
  step: "chrome" | "screen" | "seed" | "ready";
  stage: "" | "open" | "developer" | "extension" | "check";
  lines: string[];
  running: boolean;
  waiting: boolean;
  failed: string;
};

// app_window.Bridge's first-run methods: each answers the state after it.
export type FirstRunApi = Record<
  "first_run" | "get_chrome" | "allow_screen" | "skip_screen" | "start_seed" | "seed_again" | "go_on",
  () => Promise<FirstRunState>
>;

const NAMES = ["first_run", "get_chrome", "allow_screen", "skip_screen", "start_seed", "seed_again", "go_on"] as const;
const POLL_MS = 1500;

// The window's first-run methods, once pywebview has put them in, each wrapped (sign-in.tsx says why).
export function firstRunApi(): Promise<FirstRunApi> {
  return new Promise((done) => {
    const found = () => {
      const api = window.pywebview?.api;
      if (!api) return;
      done(Object.fromEntries(NAMES.map((name) => [name, () => api[name]() as Promise<FirstRunState>])) as FirstRunApi);
    };
    if (window.pywebview?.api) found();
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

/** The folder the setup put on the clipboard, from its last "Folder (on your clipboard): …" line. */
function folderOf(lines: string[]): string {
  for (let i = lines.length - 1; i >= 0; i--) {
    const found = /Folder \(on your clipboard\): (.+)$/m.exec(lines[i]);
    if (found) return found[1].trim();
  }
  return "";
}

export function FirstRun({ api }: { api: Promise<FirstRunApi> }) {
  const [state, setState] = useState<FirstRunState | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const gone = useRef(false); // go_on called: Apply is loading the Apply window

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

  useEffect(() => {
    if (state?.step !== "ready" || gone.current) return;
    gone.current = true;
    api.then((bridge) => bridge.go_on());
  }, [state, api]);

  const press = async (name: keyof FirstRunApi) => {
    setBusy(true);
    setError("");
    try {
      setState(await (await api)[name]());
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
        // Done: go_on is loading the Apply window in this one's place. Without this, the Worker step's first words
        // showed again for the moment before it did.
        <div role="status">
          <h1 className={H1}>You're all set</h1>
          <p className={SUB}>Opening Auto Apply…</p>
        </div>
      ) : (
        <Seed state={shown as FirstRunState} busy={busy} alert={alert} press={press} />
      )}
    </Frame>
  );
}

/** The Worker extension's step: the one thing to do now, the setup's own lines folded under it. */
function Seed({ state, busy, alert, press }: { state: FirstRunState; busy: boolean; alert: ReactNode; press: (name: keyof FirstRunApi) => void }) {
  const folder = folderOf(state.lines);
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
        : state.stage === "developer"
          ? { title: "Turn on Developer mode", line: "Use the switch at the top right of the Extensions page, in the Chrome that opened." }
          : state.stage === "extension"
            ? { title: "Add the extension's folder", line: "Add it to the Extensions page in Chrome, one of two ways." }
            : { title: "Checking the extension…", line: "Auto Apply closes that window to save your setup, then checks that the extension answers." };
  return (
    <>
      <h1 className={H1}>{now.title}</h1>
      <p className={SUB}>{now.line}</p>
      {state.running && !state.failed && !state.waiting && state.stage === "extension" && <FolderOptions folder={folder} />}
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
        <p role="status" className="mt-[24px] flex items-center gap-[8px] text-[14px] leading-[20px] text-ink-muted">
          <CircleNotchIcon aria-hidden className="size-[16px] animate-spin text-brand motion-reduce:animate-none" />
          Waiting for Chrome to save your click…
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

// The extension step's two ways to add the folder, each its own option (2026-11-30, the user's ask: as one sentence
// with an "Or" they read as one long instruction): drag it from Finder, or Load unpacked and paste its path, with
// a Copy button on the path. The setup puts the path on the clipboard already; Copy is for a student who copied
// something else since.
function FolderOptions({ folder }: { folder: string }) {
  const OPTION = "rounded-[8px] border border-border px-[14px] py-[12px]";
  const TAG = "text-[12px] leading-[16px] font-semibold tracking-[0.04em] text-ink-meta uppercase";
  return (
    <div className="mt-[20px] flex flex-col gap-[10px]">
      <div className={OPTION}>
        <p className={TAG}>Option 1</p>
        <p className="mt-[4px] text-[14px] leading-[20px] font-medium text-ink">Drag the folder</p>
        <p className="mt-[2px] text-[14px] leading-[20px] text-ink-muted">Drag it from the Finder window that opened onto the Extensions page.</p>
      </div>
      <div className={OPTION}>
        <p className={TAG}>Option 2</p>
        <p className="mt-[4px] text-[14px] leading-[20px] font-medium text-ink">Load unpacked</p>
        <p className="mt-[2px] text-[14px] leading-[20px] text-ink-muted">Click Load unpacked on the Extensions page, then paste this path.</p>
        {folder && <CopyPath path={folder} />}
      </div>
    </div>
  );
}

// The folder's path and a Copy button. The window is no secure page, so it has no navigator.clipboard: the copy
// goes through a text box and execCommand, as live.tsx's does.
function CopyPath({ path }: { path: string }) {
  const [said, setSaid] = useState<"" | "copied" | "failed">("");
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
    window.setTimeout(() => setSaid(""), 2000);
  };
  return (
    <div className="mt-[10px] flex items-start gap-[8px] rounded-[8px] bg-surface py-[6px] pr-[6px] pl-[12px]">
      <p className="min-w-0 flex-1 py-[2px] font-mono text-[12px] leading-[18px] break-all text-ink-muted select-text">{path}</p>
      <button
        type="button"
        onClick={copy}
        className="inline-flex h-[28px] shrink-0 cursor-pointer items-center gap-[6px] rounded-[6px] border border-border-surface bg-panel px-[10px] text-[13px] font-medium text-ink transition hover:bg-hover"
      >
        {said === "copied" ? <CheckIcon aria-hidden className="size-[14px] text-positive-ink" /> : <CopyIcon aria-hidden className="size-[14px]" />}
        {said === "copied" ? "Copied" : said === "failed" ? "Select it instead" : "Copy"}
      </button>
      <span role="status" className="sr-only">{said === "copied" ? "Path copied" : ""}</span>
    </div>
  );
}
