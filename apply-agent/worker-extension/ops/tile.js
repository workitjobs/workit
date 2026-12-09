// WorkIt Auto Apply Worker. Copyright (c) 2026 its authors. All rights reserved: see LICENSE.
// S3 ops (KAN-609): the live tile and Fix from the window.
//
// tile.start streams the Worker's shown tab to Apply. With `native` (KAN-635), Apply films the
// window itself (ScreenCaptureKit, apply.plain.window_capture): the extension only says which
// window and tab the tile shows, as `tile.shown` events (the window's bounds and the tab's
// viewport), whenever that changes. Without it (off the Mac, or no Screen Recording permission),
// `tile.frame` events, JPEGs at the tab's CSS size, sent only when the picture changed: the
// debugger's screencast of the shown tab (ops/screencast.js: up to 20 a second with `fast`, for the
// form the student watches, else one per `interval`), or, for a tab
// the debugger can't film or with `screencast` false, a captureVisibleTab about twice a second
// (Chrome's quota per browser, shared with screenshots through shared.capture). tile.input replays one of Lisul's tile events on the page (page/tile.js), and
// the chooser ops stand in for the file picker an untrusted click can't open.

import { capture, inPage, named, sleep, vendor } from "./shared.js";
import { domCall } from "./dom.js";
import { touch } from "./guard.js";
import { available, finish } from "./typing.js";
import * as screencast from "./screencast.js";

const SHOWN = { interval: 500, quality: 88, maxWidth: 1280, maxHeight: 900, native: false, screencast: true, fast: false };
const AIM_EVERY = 200; // ms between looks at the shown window and tab, with `native` or a screencast
const FIRST_FRAME = 2000; // ms a screencast may take to give its first frame before captureVisibleTab takes the tab
const QUIET = 250; // ms past a screencast's gap with no frame before one captureVisibleTab takes the page's last picture
const RETRY = 10000; // ms a tab stays on captureVisibleTab before its screencast is tried again
let stream = null; // {settings, generation}
let generation = 0;
let shownWindow = null; // the window whose active tab the tile shows: the one last switched to
let lastSent = "";
const menus = new Map(); // tab -> the frame whose <select> the tile shows the options of

let poke = () => {}; // wakes the tile's loop (aimLoop or streamLoop) at once: a tab switch is told before the window shows the new tab for long
chrome.tabs.onActivated.addListener(({ windowId }) => { shownWindow = windowId; poke(); });
chrome.tabs.onCreated.addListener((tab) => { if (tab.active) shownWindow = tab.windowId; });
chrome.windows.onRemoved.addListener((id) => { if (id === shownWindow) shownWindow = null; });

async function shownTab() {
  if (shownWindow !== null) {
    const [tab] = await chrome.tabs.query({ active: true, windowId: shownWindow }).catch(() => []);
    if (tab) return tab;
  }
  const window = await chrome.windows.getLastFocused({ populate: true, windowTypes: ["normal", "popup"] }).catch(() => null);
  return window?.tabs?.find((t) => t.active) ?? (await chrome.tabs.query({ active: true }))[0] ?? null;
}

function base64(bytes) {
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

// The ms between a screencast's frames: its least for the form the student watches, else `interval`.
const gapOf = (settings) => (settings.fast ? 0 : settings.interval);

// A picture's size: `css` (a tab's CSS size), within the most.
function fitted(css, { maxWidth, maxHeight }) {
  const fit = Math.min(1, maxWidth / css.width, maxHeight / css.height);
  return { width: Math.round(css.width * fit), height: Math.round(css.height * fit) };
}

// One frame of `tab`: the capture made the tab's CSS size (a Retina capture is twice it), within the most.
async function frameOf(tab, settings) {
  const { quality } = settings;
  const url = await capture(tab.windowId, { format: "jpeg", quality });
  const bitmap = await createImageBitmap(await (await fetch(url)).blob());
  const { width, height } = fitted({ width: tab.width || bitmap.width, height: tab.height || bitmap.height }, settings);
  if (bitmap.width === width && bitmap.height === height) {
    bitmap.close();
    return { data: url.slice(url.indexOf(",") + 1), width, height };
  }
  const canvas = new OffscreenCanvas(width, height);
  canvas.getContext("2d").drawImage(bitmap, 0, 0, width, height);
  bitmap.close();
  const blob = await canvas.convertToBlob({ type: "image/jpeg", quality: quality / 100 });
  return { data: base64(new Uint8Array(await blob.arrayBuffer())), width, height };
}

// With `native`: the shown window's bounds and its tab's viewport, sent when they change.
async function aimLoop(ctx, mine) {
  while (stream && stream.generation === mine) {
    try {
      const tab = await shownTab();
      if (tab) {
        const { left, top, width, height, state } = await chrome.windows.get(tab.windowId);
        // The title lets Apply film this window only if macOS lists it with the tab's title (KAN-717).
        const shown = { tab: tab.id, url: tab.url || "", title: tab.title || "", window: { left, top, width, height, state },
                        viewport: { width: tab.width, height: tab.height } };
        const text = JSON.stringify(shown);
        if (text !== lastSent && stream?.generation === mine) {
          lastSent = text;
          ctx.send("tile.shown", shown);
        }
      }
    } catch (error) {
      // A window closing under it: the next turn looks again.
    }
    await Promise.race([sleep(AIM_EVERY), new Promise((woken) => { poke = woken; })]);
  }
}

// A screencast gave up its tab: RETRY counts from now, not from its start (one the debugger left after a long run
// was started again at once).
const failed = (cast) => { cast.failed = true; cast.since = Date.now(); };

// The screencast of `tab` at its CSS size, started unless `cast` is it already: {tab, width, height, url, since
// (when its start ended, or when it failed), got, at (when its newest frame came), settled, failed, handle}. A tab or a size that changed starts a new one (Chrome scales to the
// size it was started with), and so does a failed one RETRY ms later.
async function filmed(ctx, mine, cast, tab) {
  const size = fitted({ width: tab.width, height: tab.height }, stream.settings);
  const same = cast && cast.tab === tab.id && cast.width === size.width && cast.height === size.height;
  if (same && !(cast.failed && Date.now() - cast.since > RETRY)) {
    cast.url = tab.url || "";
    return cast;
  }
  const next = { tab: tab.id, ...size, url: tab.url || "", since: 0, got: false, at: 0, settled: false, failed: false, handle: null };
  try {
    next.handle = await screencast.start(tab.id, { quality: stream.settings.quality, maxWidth: size.width, maxHeight: size.height, gap: gapOf(stream.settings) }, (data, held) => {
      next.got = true;
      next.at = Date.now();
      next.settled = !held; // a frame whose ack went at once is the page's newest picture: nothing to take after it
      if (data === lastSent || stream?.generation !== mine) return;
      lastSent = data;
      ctx.send("tile.frame", { tab: next.tab, url: next.url, data }); // its size is the JPEG's own
    }, () => failed(next));
  } catch (error) {
    next.failed = true; // no debugger on this tab (a DevTools window on it): captureVisibleTab
  }
  // A `fast` that changed during the start found no screencast to pace (screencast.js has none while the last one
  // stops): the new one would keep the old rate.
  if (stream) screencast.pace(gapOf(stream.settings));
  next.since = Date.now(); // after the start: a slow attach is no missing first frame
  return next;
}

// One captureVisibleTab of `tab`, sent as its tile's frame if the picture changed.
async function shot(ctx, mine, tab) {
  const frame = await frameOf(tab, stream.settings);
  // captureVisibleTab takes the window's active tab: a switch during it means the frame shows another tab.
  const [still] = await chrome.tabs.query({ active: true, windowId: tab.windowId }).catch(() => []);
  if (still?.id === tab.id && frame.data !== lastSent && stream?.generation === mine) {
    lastSent = frame.data;
    ctx.send("tile.frame", { tab: tab.id, url: tab.url || "", ...frame });
  }
}

async function streamLoop(ctx, mine) {
  let cast = null; // the shown tab's screencast, or the try that gave none
  while (stream && stream.generation === mine) {
    const started = Date.now();
    let wait = stream.settings.interval;
    try {
      const tab = await shownTab();
      // A loop a new tile.start replaced does nothing more: its start would end the new loop's screencast.
      if (stream?.generation !== mine) break;
      const shows = tab && /^(https?|file|data|about):/.test(tab.url || tab.pendingUrl || "about:");
      const films = shows && stream.settings.screencast && available() && tab.width && tab.height;
      if (films) cast = await filmed(ctx, mine, cast, tab);
      // A screencast with no first frame (a window Chrome doesn't paint) gives the tab to captureVisibleTab.
      if (cast && !cast.failed && !cast.got && Date.now() - cast.since > FIRST_FRAME) failed(cast);
      // No screencast stays on a tab that failed, nor on the tab before a shown tab that can't be filmed.
      if (cast && (cast.failed || !films)) await screencast.stop(cast.handle);
      if (!films) cast = null;
      if (shows) {
        if (cast && !cast.failed) {
          wait = AIM_EVERY; // its frames come by themselves: only look for another tab or size
          // Chrome sends no frame for a paint made while earlier frames waited for their acks, so a page that went
          // still can show a picture from before it did: once the screencast is quiet after such a frame, one
          // captureVisibleTab. Never after a frame whose ack went at once: a clock's page took one a paint.
          if (cast.got && !cast.settled && Date.now() - cast.at > gapOf(stream.settings) + QUIET) {
            cast.settled = true;
            await shot(ctx, mine, tab);
          }
        } else if (stream?.generation === mine) {
          await shot(ctx, mine, tab);
        }
      }
    } catch (error) {
      // A tab between pages, a chrome:// page or a closed window: the next turn tries again.
    }
    await Promise.race([sleep(Math.max(50, wait - (Date.now() - started))), new Promise((woken) => { poke = woken; })]);
  }
  await screencast.stop(cast?.handle);
}

// --- file choosers

// Installed in the page's MAIN world (a fixed function: no eval, no user scripts). A page's
// input.click() or showPicker() on a file input opens a picker only with user activation, which
// synthetic events never give. Without it, the hook marks the input (data-apply-chooser on
// <html>, the input kept for chooser.set) instead of letting Chrome drop the call. With it
// (Lisul's own mouse in the Worker's window), the real picker opens as ever.
function hookChoosers() {
  const hooked = Symbol.for("apply.chooser.hooked");
  if (window[hooked]) return true;
  window[hooked] = true;
  const kept = Symbol.for("apply.chooser");
  const proto = HTMLInputElement.prototype;
  const click = proto.click;
  const showPicker = proto.showPicker;
  const asked = (input) => {
    if (input.type !== "file" || navigator.userActivation?.isActive) return false;
    window[kept] = input;
    for (const marked of document.querySelectorAll("[data-apply-chooser-input]")) marked.removeAttribute("data-apply-chooser-input");
    document.documentElement.setAttribute("data-apply-chooser", input.multiple ? "selectMultiple" : "selectSingle");
    return true;
  };
  proto.click = function () {
    if (asked(this)) return undefined;
    return click.call(this);
  };
  if (showPicker) {
    proto.showPicker = function () {
      if (asked(this)) return undefined;
      return showPicker.call(this);
    };
  }
  return true;
}

// MAIN world: give the asked-for input `files` ([{name, mimeType, base64}]), or none (cancel).
function giveFiles(files) {
  const kept = Symbol.for("apply.chooser");
  const input = document.querySelector("[data-apply-chooser-input]") || window[kept];
  document.documentElement.removeAttribute("data-apply-chooser");
  input?.removeAttribute?.("data-apply-chooser-input");
  window[kept] = null;
  if (!input) return false;
  if (!files.length) {
    input.dispatchEvent(new Event("cancel", { bubbles: true }));
    return true;
  }
  const transfer = new DataTransfer();
  for (const file of input.multiple ? files : files.slice(0, 1)) {
    const bytes = Uint8Array.from(atob(file.base64), (c) => c.charCodeAt(0));
    transfer.items.add(new File([bytes], file.name, { type: file.mimeType, lastModified: Date.now() }));
  }
  input.files = transfer.files;
  input.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  input.dispatchEvent(new Event("change", { bubbles: true }));
  return true;
}

// Isolated world: a synthetic click that reaches a file input itself (a click on it or on its
// label) opens no picker either. Mark that input the same way.
function watchClicks() {
  if (globalThis.__applyChooserClicks) return true;
  globalThis.__applyChooserClicks = true;
  document.addEventListener("click", (event) => {
    const input = event.composedPath()[0];
    if (event.isTrusted || !input?.matches?.("input[type=file]") || input.disabled) return;
    for (const marked of document.querySelectorAll("[data-apply-chooser-input]")) marked.removeAttribute("data-apply-chooser-input");
    input.setAttribute("data-apply-chooser-input", "");
    document.documentElement.setAttribute("data-apply-chooser", input.multiple ? "selectMultiple" : "selectSingle");
  }, true);
  return true;
}

async function hook(tab, frame, allFrames = false) {
  const target = allFrames ? { tabId: tab, allFrames: true } : { tabId: tab, frameIds: [frame] };
  await chrome.scripting.executeScript({ target, world: "MAIN", func: hookChoosers, injectImmediately: true }).catch(() => {});
  await chrome.scripting.executeScript({ target, world: "ISOLATED", func: watchClicks, injectImmediately: true }).catch(() => {});
}

// Where a file may go (KAN-795): apply.upload_origin's RULE_JS, word for word (a test holds the copies the same).
const mayUpload = (own, ancestors, hosts) => {
  if (!ancestors.length) return true;  // the top frame: the form's own site, whatever its URL
  const top = ancestors[ancestors.length - 1];
  if (!own || own === 'null' || !top || top === 'null') return false;
  // Every frame between this one and the top is the top's own site: a job system's form inside another site's
  // frame is that site's to embed, and a frame under one is that site's to read (PR 556's review).
  for (let i = 0; i < ancestors.length - 1; i++) if (ancestors[i] !== top) return false;
  if (own === top) return true;
  const host = own.replace(/^[a-z][a-z0-9+.-]*:\/\//i, '').replace(/:\d+$/, '').replace(/^\[|\]$/g, '').toLowerCase();
  for (let i = 0; i < hosts.length; i++) {
    const h = String(hosts[i]).toLowerCase();
    if (host === h || (host.length > h.length && host.slice(-h.length - 1) === '.' + h)) return true;
  }
  return false;
};
const originOf = (url) => { try { return new URL(url).origin; } catch (error) { return "null"; } };

// --- input

async function replay(tab, frame, event) {
  const go = () => inPage({ tab, frame }, "ISOLATED", (e) => (globalThis.__applyTile ? globalThis.__applyTile.run(e) : { missing: true }), [event]);
  let answer = await go();
  if (answer?.missing) {
    await chrome.scripting.executeScript({ target: { tabId: tab, frameIds: [frame] }, world: "ISOLATED",
                                           files: [vendor("vendor/injected.js"), "page/dom.js", "page/tile.js"], injectImmediately: true });
    answer = await go();
  }
  if (answer?.err) throw named(answer.err.name, answer.err.message);
  return answer?.ok ?? null;
}

const bare = (url) => String(url || "").split("#")[0];

// The webNavigation frame id of `parent`'s child frame at `url` (the index-th there), or null.
async function childFrame(tab, parent, { url, index }) {
  const children = ((await chrome.webNavigation.getAllFrames({ tabId: tab })) ?? []).filter((f) => f.parentFrameId === parent);
  const blank = (u) => !u || /^about:(blank|srcdoc)/.test(u);
  const same = children.filter((f) => bare(f.url) === bare(url) || (blank(f.url) && blank(url)));
  return (same[index] ?? same[0] ?? (children.length === 1 ? children[0] : null))?.frameId ?? null;
}

// One tile event on `tab` (default: the tab the tile shows). Points are in the pixels of a
// frame `width` x `height` (the one Lisul saw), or CSS pixels of the page without them.
// A press (`by`: "lisul" from the tile, "apply" from PortPage.mouse) first touches the frame it
// lands in, so a held page's guard counts it as a real press (ops/guard.js); `guard.touched`
// goes up once per press.
const PRESSES = new Set(["down", "key", "text", "choose"]);

async function input({ tab, event, width, height, by = "lisul" }) {
  tab = tab ?? (await shownTab())?.id;
  if (tab === undefined) throw named("NoTab", "no tab to replay a tile event on");
  let frame = event.type === "choose" ? menus.get(tab) ?? 0 : 0;
  let shown = { ...event, width, height, trusted: available() };
  for (let depth = 0; depth < 8; depth++) {
    if (shown.type === "down" || shown.type === "up") await hook(tab, frame);
    if (PRESSES.has(shown.type)) await touch({ tab, frame, by }, depth === 0 ? undefined : null);
    const answer = await replay(tab, frame, shown);
    if (answer?.descend) {
      const inner = await childFrame(tab, frame, answer.descend.child);
      if (inner === null) return null; // an iframe not loaded yet
      frame = inner;
      shown = answer.descend.x === undefined ? shown : { ...shown, x: answer.descend.x, y: answer.descend.y, width: null, height: null };
      continue;
    }
    if (answer?.menu) menus.set(tab, frame);
    if (answer?.chooser) return { ...answer, tab, frame };
    // A key or text the tile typed into a field: trusted, as his own keyboard's are (KAN-716).
    if (shown.type === "text" || shown.type === "key") {
      const typed = await finish({ tab, frame }, { ok: answer }, (method, args) => domCall({ tab, frame }, method, args, shown.trusted));
      if (typed?.err) throw named(typed.err.name, typed.err.message);
      return typed?.ok ?? null;
    }
    return answer;
  }
  return null;
}

// The file input a page asked for since chooser.watch, in any frame: {mode, frame} or null.
async function asked({ tab }) {
  const results = await chrome.scripting.executeScript({ target: { tabId: tab, allFrames: true }, world: "ISOLATED", injectImmediately: true,
                                                         func: () => document.documentElement.getAttribute("data-apply-chooser") });
  const found = (results ?? []).find((r) => r.result);
  return found ? { mode: found.result, frame: found.frameId } : null;
}

export const ops = {
  "tile.start": async (params, ctx) => {
    const settings = { ...SHOWN, ...params };
    // Only `fast` changed (the student opened or left the live view): the same loop and screencast, at the new rate.
    // The same settings again start it again, as ever: a new reader on this connection gets a first frame.
    if (stream && stream.settings.fast !== settings.fast
        && JSON.stringify({ ...stream.settings, fast: 0 }) === JSON.stringify({ ...settings, fast: 0 })) {
      stream.settings = settings;
      screencast.pace(gapOf(settings));
      return null;
    }
    stream = { settings, generation: ++generation };
    lastSent = "";
    (stream.settings.native ? aimLoop : streamLoop)(ctx, stream.generation);
    return null;
  },
  "tile.stop": async () => {
    stream = null;
    poke(); // the loop ends now, and its screencast with it
    return null;
  },
  "tile.input": input,
  "chooser.watch": async ({ tab }) => {
    await chrome.scripting.executeScript({ target: { tabId: tab, allFrames: true }, world: "ISOLATED", injectImmediately: true,
                                           func: () => document.documentElement.removeAttribute("data-apply-chooser") }).catch(() => {});
    await hook(tab, 0, true);
    return null;
  },
  "chooser.get": asked,
  // `hosts` (KAN-795): Apply's own set, which goes only where apply.upload_origin lets a file go: checked here, out
  // of the page's reach, on the frame's document as webNavigation knows it, and set on that one document
  // (documentIds), so a frame that navigated meanwhile takes nothing. None: Lisul's own pick from the tile.
  "chooser.set": async ({ tab, frame = 0, files = [], hosts = null }) => {
    let target = { tabId: tab, frameIds: [frame] };
    if (hosts !== null && files.length) {
      const frames = (await chrome.webNavigation.getAllFrames({ tabId: tab })) ?? [];
      const byId = new Map(frames.map((f) => [f.frameId, f]));
      const own = byId.get(frame);
      if (!own?.documentId) throw named("NotFound", "FileChooser.set_files: the frame is gone");
      const ancestors = [];
      for (let at = byId.get(own.parentFrameId); at; at = byId.get(at.parentFrameId)) ancestors.push(originOf(at.url));
      const origin = own.url.startsWith("about:") ? (ancestors[0] || "null") : originOf(own.url);
      if (!mayUpload(origin, ancestors, hosts)) throw named("UploadElsewhere", origin === "null" ? "another site" : origin);
      target = { tabId: tab, documentIds: [own.documentId] };
    }
    const [result] = await chrome.scripting.executeScript({ target, world: "MAIN", func: giveFiles, args: [files], injectImmediately: true });
    return Boolean(result?.result);
  },
};
