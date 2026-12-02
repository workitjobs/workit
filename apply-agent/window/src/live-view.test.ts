import assert from "node:assert/strict";
import { test } from "node:test";

import { point, typed } from "./live-view.ts";

const key = (key: string, over: Partial<Record<"metaKey" | "ctrlKey" | "altKey" | "shiftKey", boolean>> = {}) =>
  typed({ key, metaKey: false, ctrlKey: false, altKey: false, shiftKey: false, ...over });

test("a key over the form is text, its own key, the clipboard's, or the window's", () => {
  // Fault: Cmd+Q or Cmd+R lands in the form, a letter is sent twice (as a key and as text), or Escape has no way out.
  for (const letter of ["a", "A", "7", " ", "é"]) assert.equal(key(letter), "text", letter);
  assert.equal(key("å", { altKey: true }), "text"); // Option's own letters
  assert.deepEqual(key("Enter"), { key: "Enter", modifiers: [] });
  assert.deepEqual(key("Tab", { shiftKey: true }), { key: "Tab", modifiers: ["Shift"] });
  assert.deepEqual(key("ArrowLeft", { metaKey: true, shiftKey: true }), { key: "ArrowLeft", modifiers: ["Meta", "Shift"] });
  for (const own of ["a", "z", "y"]) assert.deepEqual(key(own, { metaKey: true }), { key: own, modifiers: ["Meta"] });
  assert.deepEqual([key("c", { metaKey: true }), key("x", { ctrlKey: true }), key("v", { metaKey: true })], ["copy", "cut", "paste"]);
  for (const window of ["q", "r", "w", "n", "t"]) assert.equal(key(window, { metaKey: true }), "window", window);
  for (const held of ["Shift", "Meta", "Dead", "CapsLock"]) assert.equal(key(held), "window", held);
  assert.equal(key("Escape"), "close");
});

test("an input method's own Enter or Escape never reaches the form, nor closes the view", () => {
  // Fault: the Enter that takes a Chinese, Japanese or Korean word presses Enter in the form, which submits it.
  for (const own of ["Enter", "Escape", "a"]) assert.equal(typed({ key: own, keyCode: 229, metaKey: false, ctrlKey: false, altKey: false, shiftKey: false }), "window", own);
});

test("a press lands at its place on the shown frame, whatever the frame's place in the window", () => {
  assert.deepEqual(point({ clientX: 110, clientY: 75 }, { left: 10, top: 25, width: 800, height: 500 }), { x: 100, y: 50, w: 800, h: 500 });
});
