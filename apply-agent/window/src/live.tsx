// A form's live view: what its Chrome shows now, over the whole window. Watch is the view alone, while WorkIt fills the
// form. Fix here takes the student's clicks, keys, picks and files too, once the form is held for them (KAN-855): they
// reach the page as their own, its Submit included. A captcha takes no relayed click, so its form is only watched.
import { ArrowSquareOutIcon, PaperclipIcon, XIcon } from "@phosphor-icons/react";
import { type MouseEvent as ReactMouse, useEffect, useRef, useState } from "react";

import type { App, Bridge, Input, Replied } from "./bridge.ts";
import { uploads } from "./cards.tsx";
import { point, typed } from "./live-view.ts";
import { Button, Logo } from "./ui.tsx";
import { type Job, LIVE_SLOW, liveSays, SCREEN_LATE_MS } from "./view.ts";

const BUTTONS = ["left", "middle", "right"] as const;

type Props = { job: Job; control: boolean; bridge: Bridge; frames: NonNullable<App["frames"]>; close: () => void; answer: () => void; fail: (message: string) => void };

export function LiveForm({ job, control, bridge, frames, close, answer, fail }: Props) {
  const tile = job.worker!;
  const shot = useFrames(tile, frames);
  const [late, setLate] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setLate(true), SCREEN_LATE_MS);
    return () => clearTimeout(timer);
  }, [tile]);
  const says = liveSays(job, !!shot, late);
  const image = useRef<HTMLImageElement>(null);
  const area = useRef<HTMLTextAreaElement>(null); // takes the keys, a paste and an accent's two, over the form
  const [menu, setMenu] = useState<{ menu: NonNullable<Replied["menu"]>; x: number; y: number } | null>(null);
  // One event at a time, in order: sent at once, a burst of keys could reach the page shuffled.
  const chain = useRef<Promise<unknown>>(Promise.resolve());
  const send = (event: Input): Promise<Replied | null> => {
    const next = chain.current.then(() => bridge.input(tile, event)).catch((e: Error) => (fail(e.message), null));
    chain.current = next;
    return next;
  };
  const latest = useRef(send);
  latest.current = send;
  const focus = () => area.current?.focus({ preventScroll: true });
  useEffect(() => {
    if (control) focus();
    else setMenu(null);
  }, [control, !!shot]);
  const at = (e: { clientX: number; clientY: number }) => point(e, image.current!.getBoundingClientRect());

  // Escape leaves, wherever the focus is (the box's own keys stop at the box).
  const leave = useRef(close);
  leave.current = close;
  useEffect(() => {
    const down = (e: KeyboardEvent) => e.key === "Escape" && leave.current();
    window.addEventListener("keydown", down);
    return () => window.removeEventListener("keydown", down);
  }, []);

  // Its Worker may show another form's tab, and this one's screen would be an old one.
  useEffect(() => void bridge.input(tile, { type: "front" }).catch(() => {}), [tile, control]);

  // Let go anywhere, even off the form, and the page lets go too.
  const pressed = useRef(false);
  useEffect(() => {
    const up = (e: MouseEvent) => {
      if (!pressed.current || !image.current) return;
      pressed.current = false;
      latest.current({ type: "up", button: BUTTONS[e.button] ?? "left", clicks: e.detail, ...at(e) });
    };
    window.addEventListener("mouseup", up);
    return () => window.removeEventListener("mouseup", up);
  }, []);
  // A trackpad sends dozens of wheel events a second: they go as one every 50 ms. Not React's: its wheel listener is
  // passive, so the page behind would scroll too.
  useEffect(() => {
    const img = image.current;
    if (!img || !control) return;
    let wheel: { dx: number; dy: number; x: number; y: number; w: number; h: number } | null = null;
    const turn = (e: WheelEvent) => {
      e.preventDefault();
      const lines = e.deltaMode === 1 ? 40 : 1;
      if (wheel) return void ((wheel.dx += e.deltaX * lines), (wheel.dy += e.deltaY * lines));
      wheel = { dx: e.deltaX * lines, dy: e.deltaY * lines, ...at(e) };
      setTimeout(() => (latest.current({ type: "wheel", ...wheel! }), (wheel = null)), 50);
    };
    img.addEventListener("wheel", turn, { passive: false });
    return () => img.removeEventListener("wheel", turn);
  }, [control, !!shot]);

  const moved = useRef(0);
  const down = (e: ReactMouse) => {
    e.preventDefault(); // the keys stay with the form
    focus();
    setMenu(null);
    pressed.current = true;
    const here = at(e);
    send({ type: "down", button: BUTTONS[e.button] ?? "left", clicks: e.detail, ...here }).then((reply) => reply?.menu && setMenu({ menu: reply.menu, x: here.x, y: here.y }));
  };
  const move = (e: ReactMouse) => {
    if (Date.now() - moved.current < 50) return;
    moved.current = Date.now();
    send({ type: "move", ...at(e) });
  };
  // By the box and execCommand: the app's window is no secure page, so it has no navigator.clipboard. A cut takes the text
  // out of the form only once it is on the clipboard: none selected, and Backspace would take the letter before.
  const copy = async (cut: boolean) => {
    const reply = await send({ type: "copy" });
    const box = area.current;
    if (!reply?.text || !box) return;
    box.value = reply.text;
    box.select();
    const copied = document.execCommand("copy");
    box.value = "";
    if (!copied) fail("That text couldn't be copied. Open the form in Chrome to copy it.");
    else if (cut) send({ type: "key", key: "Backspace" });
  };
  const key = (e: React.KeyboardEvent) => {
    e.stopPropagation(); // never the to-do card's own shortcuts behind it
    if (e.nativeEvent.isComposing) return;
    const what = typed(e);
    if (what === "text" || what === "paste" || what === "window") return; // text and a paste come as the box's own input
    e.preventDefault();
    if (what === "close") return menu ? setMenu(null) : close();
    if (what === "copy" || what === "cut") return void copy(what === "cut");
    send({ type: "key", ...what });
  };
  const input = (box: HTMLTextAreaElement) => {
    if (box.value) send({ type: "text", text: box.value });
    box.value = "";
  };
  const asks = control ? job.source.file : undefined;
  // A press on the view's own parts never takes the keys from the form (a button still takes its click).
  return (
    <div role="dialog" aria-modal="true" aria-label={`${control ? "Fix" : "Watch"}: ${[job.company, job.role].filter(Boolean).join(", ")}`} className="fixed inset-0 z-30 flex flex-col bg-app" onMouseDown={(e) => control && e.preventDefault()}>
      <header className="flex min-h-(--bar) items-center gap-3 border-b border-border py-1.5 pr-5 pl-(--lights)">
        <Logo company={job.company} src={job.source} size="md" />
        <div className="min-w-0 flex-1">
          <div className="truncate font-semibold">{[job.company, job.role].filter(Boolean).join(" · ")}</div>
          <p className="truncate text-detail text-ink-meta">{says.line}</p>
        </div>
        {(job.held || job.ask === "captcha") && (
          <Button onClick={() => bridge.open(tile).catch((e: Error) => fail(e.message))}>
            Open in Chrome <ArrowSquareOutIcon className="size-4" />
          </Button>
        )}
        {says.answer && (
          <Button tone="primary" onClick={answer}>
            {says.answer}
          </Button>
        )}
        <Button tone={says.answer ? "secondary" : "primary"} onClick={close}>
          <XIcon className="size-4" /> Done
        </Button>
      </header>
      {asks && <FileBar many={asks === "selectMultiple"} give={(files) => (send({ type: "files", files }), focus())} fail={fail} />}
      <div className="relative flex min-h-0 flex-1 items-center justify-center overflow-hidden bg-surface p-3">
        {shot ? (
          <img
            ref={image}
            src={shot}
            alt={control ? "The form. Click and type in it." : "The form as it's being filled"}
            draggable={false}
            className="block max-h-full max-w-full border border-border"
            onMouseDown={control ? down : undefined}
            onMouseMove={control ? move : undefined}
            onContextMenu={(e) => e.preventDefault()}
          />
        ) : (
          <p role="status" className="max-w-prose text-center text-ink-meta">{says.blank}</p>
        )}
        {menu && image.current && (
          <ul role="listbox" aria-label="Choices" style={place(image.current, menu)} className="absolute z-10 max-h-1/2 max-w-4/5 min-w-44 overflow-auto rounded-card border border-border bg-panel p-1.5 shadow-lift">
            {menu.menu.options.map((option, index) => (
              <li
                key={index}
                role="option"
                aria-selected={index === menu.menu.selected}
                aria-disabled={option.disabled || undefined}
                onMouseDown={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  if (option.disabled) return;
                  send({ type: "choose", index });
                  setMenu(null);
                  focus();
                }}
                className={option.disabled ? "px-2.5 py-1.5 text-ink-faint" : `cursor-default truncate rounded-control px-2.5 py-1.5 hover:bg-hover ${index === menu.menu.selected ? "bg-brand-tint text-brand-ink" : ""}`}
              >
                {option.label || " "}
              </li>
            ))}
          </ul>
        )}
        {control && shot && ( // no key goes to a form the student can't see
          <textarea
            ref={area}
            aria-label="Typing here goes to the form"
            autoComplete="off"
            autoCorrect="off"
            autoCapitalize="off"
            spellCheck={false}
            className="pointer-events-none absolute top-0 left-0 size-px resize-none opacity-0"
            onKeyDown={key}
            onInput={(e) => !(e.nativeEvent as InputEvent).isComposing && input(e.currentTarget)}
            onCompositionEnd={(e) => input(e.currentTarget)}
          />
        )}
      </div>
      {job.source.capture && <p className="border-t border-border px-5 py-2 text-ink-meta">{LIVE_SLOW}</p>}
    </div>
  );
}

// Where a list opens: at the press, toward the middle of the view, so none of it is cut off at an edge.
function place(image: HTMLImageElement, menu: { x: number; y: number }) {
  const view = image.parentElement!;
  const [x, y] = [image.offsetLeft + menu.x, image.offsetTop + menu.y];
  return {
    ...(x > view.clientWidth / 2 ? { right: view.clientWidth - x } : { left: x }),
    ...(y > view.clientHeight / 2 ? { bottom: view.clientHeight - y } : { top: y }),
  };
}

// The form asked for a file: its Chrome's own picker can't show here, so it is picked here and given to the form.
function FileBar({ many, give, fail }: { many: boolean; give: (files: { name: string; data: string }[]) => void; fail: (message: string) => void }) {
  return (
    <div role="status" className="flex items-center gap-3 border-b border-border bg-brand-tint px-5 py-2.5">
      <span className="flex-1 font-medium text-brand-ink">The form asks for {many ? "files" : "a file"}.</span>
      <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-control bg-brand px-4 font-semibold text-on-brand">
        <PaperclipIcon className="size-4" /> Choose {many ? "files" : "a file"}
        <input type="file" multiple={many} className="sr-only" onChange={(e) => uploads(e.currentTarget.files).then(give, (error: Error) => fail(error.message))} />
      </label>
      <Button tone="quiet" onClick={() => give([])}>
        Cancel
      </Button>
    </div>
  );
}

// Every open form's screen by its tile, all at once and each about once a second (GRID_EVERY): nine forms' full screens
// at the rate one is watched at would be more than the window can draw. None while `on` is off, or the window is hidden.
const GRID_EVERY = 1000;
export function useScreens(frames: App["frames"], on: boolean): Record<number, string> {
  const [screens, setScreens] = useState<Record<number, string>>({});
  useEffect(() => {
    if (!frames || !on) return;
    let live = true;
    const seen: Record<number, number> = {};
    (async () => {
      while (live) {
        const found = document.hidden ? [] : await frames(seen).catch(() => []);
        if (!live) return;
        for (const f of found) seen[f.tile] = f.number;
        if (found.length) setScreens((was) => ({ ...was, ...Object.fromEntries(found.map((f) => [f.tile, `data:image/jpeg;base64,${f.jpeg}`])) }));
        await new Promise((r) => setTimeout(r, GRID_EVERY));
      }
    })();
    return () => void (live = false);
  }, [frames, on]);
  return screens;
}

// `tile`'s newest screen, as a data URL: each call waits for a newer one than it has.
function useFrames(tile: number, frames: NonNullable<App["frames"]>): string {
  const [shot, setShot] = useState("");
  useEffect(() => {
    let on = true;
    const seen: Record<number, number> = {};
    (async () => {
      while (on) {
        const found = await frames(seen, tile).catch(() => []);
        if (!on) return;
        for (const f of found) {
          seen[f.tile] = f.number;
          setShot(`data:image/jpeg;base64,${f.jpeg}`);
        }
        if (!found.length) await new Promise((r) => setTimeout(r, 500));
      }
    })();
    return () => void (on = false);
  }, [tile, frames]);
  return shot;
}
