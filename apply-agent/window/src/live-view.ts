// Fix here's pure parts (live.tsx): what a key typed over the form is, and where a press lands.

// What a key is for: text goes to the form as it is typed; a key of its own (Enter, an arrow, Cmd+A) with its
// modifiers; copy and cut read the form's selection; paste is the browser's, which then comes as text; close leaves
// the live view; the rest (Cmd+Q, Cmd+R) stays the window's, never the form's.
export type Typed = "text" | "copy" | "cut" | "paste" | "close" | "window" | { key: string; modifiers: string[] };

const SHORTCUTS = "azy"; // with Cmd or Ctrl, these reach the form
const MODIFIER_KEYS = ["Alt", "Control", "Meta", "Shift", "CapsLock", "Fn", "Dead", "Process"];

export function typed(e: { key: string; keyCode?: number; metaKey: boolean; ctrlKey: boolean; altKey: boolean; shiftKey: boolean }): Typed {
  // 229: an input method's own key, such as the Enter that takes a Chinese word. The Mac's WebKit sends it after the word
  // is in, as any other Enter, which would send the form.
  if (e.keyCode === 229) return "window";
  if (MODIFIER_KEYS.includes(e.key)) return "window";
  if (e.key === "Escape") return "close";
  const command = e.metaKey || e.ctrlKey;
  const letter = e.key.length === 1 ? e.key.toLowerCase() : "";
  if (command && letter === "c") return "copy";
  if (command && letter === "x") return "cut";
  if (command && letter === "v") return "paste";
  if (command && letter && !SHORTCUTS.includes(letter)) return "window";
  if (letter && !command) return "text";
  const modifiers = [e.altKey && "Alt", e.ctrlKey && "Control", e.metaKey && "Meta", e.shiftKey && "Shift"].filter((m): m is string => !!m);
  return { key: e.key, modifiers };
}

// A press's point on the shown frame, with the frame's own size on the screen: Apply makes it the page's point
// (dashboard.to_page), and drops one that misses the page.
export function point(e: { clientX: number; clientY: number }, shown: { left: number; top: number; width: number; height: number }) {
  return { x: e.clientX - shown.left, y: e.clientY - shown.top, w: shown.width, h: shown.height };
}
