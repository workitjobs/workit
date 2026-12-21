// WorkIt Auto Apply Worker. Copyright (c) 2026 its authors. All rights reserved: see LICENSE.
// The live tile's picture through chrome.debugger: Page.startScreencast gives a tab's
// frames as Chrome paints them, where captureVisibleTab gives about 2 a second (Chrome's quota).
//
// What this may send, and nothing else (`send` refuses the rest): the three screencast commands.
// They read the tab's picture. None is input, none runs code in the page, and none turns on a
// domain a page can notice (no Page.enable, no Runtime.enable). The attachment is debug.js's,
// shared with typing.js and cdp.js, kept on the tab while its screencast runs.
//
// One screencast at a time: the tab the tile shows (ops/tile.js). Chrome sends the next frame only
// after the last one's ack, so the ack is the rate limit: at most one frame each GAP ms.

import { keep, onDetach, onEvent } from "./debug.js";
import { named, sleep } from "./shared.js";

const ALLOWED = new Set(["Page.startScreencast", "Page.stopScreencast", "Page.screencastFrameAck"]);
const WHY = "tile";
const GAP = 50; // ms between frames, at least: 20 frames a second, for a tile that is watched (`gap` is a slower one's)
const WAIT = 3000; // ms a debugger call may take: one that never answered would stop every later start and stop
let current = null; // {tab, gap, onFrame, onLost, last: when its newest ack goes}
let turn = Promise.resolve(); // the start or stop running now (inTurn)

function send(tab, method, params = {}) {
  if (!ALLOWED.has(method)) return Promise.reject(named("Refused", `the worker extension sends no debugger command ${method}`));
  return within(chrome.debugger.sendCommand({ tabId: tab }, method, params), method);
}

const within = (work, what) => Promise.race([work, sleep(WAIT).then(() => { throw named("TimeoutError", `${what}: no answer in ${WAIT} ms`); })]);

onEvent(async (source, method, params) => {
  const cast = current;
  // A frame from another site (cdp.js attaches those) has a session of its own, and no screencast.
  if (method !== "Page.screencastFrame" || !cast || source.tabId !== cast.tab || source.sessionId) return;
  // Held: its ack must wait its turn. Only then can Chrome drop a paint, since no frame goes out while acks are owed.
  cast.onFrame(params.data, cast.last + cast.gap > Date.now());
  // Chrome keeps a few frames on their way at once: each ack takes the next free time, GAP after the last one's.
  const at = cast.last = Math.max(Date.now(), cast.last + cast.gap);
  if (at > Date.now()) await sleep(at - Date.now());
  if (cast === current) send(cast.tab, "Page.screencastFrameAck", { sessionId: params.sessionId }).catch(() => {});
});

// The debugger left the tab (a DevTools window on it, a crash): the tile falls back, and tries again later.
onDetach((tab) => {
  const cast = current;
  if (cast?.tab !== tab) return;
  current = null;
  cast.onLost();
});

// Film `tab` as JPEGs within maxWidth x maxHeight, a frame each `gap` ms at most (GAP at least): `onFrame(base64, held)` per frame, `onLost()` if the debugger
// leaves the tab. Throws when the debugger can't attach (a chrome:// page, a DevTools window on the tab).
export const start = (tab, { quality, maxWidth, maxHeight, gap = 0 }, onFrame, onLost) => inTurn(async () => {
  await end(current);
  const mine = current = { tab, gap: Math.max(GAP, gap), onFrame, onLost, last: 0 };
  try {
    await within(keep(tab, WHY), "attach");
    await send(tab, "Page.startScreencast", { format: "jpeg", quality, maxWidth, maxHeight });
  } catch (error) {
    await end(mine);
    throw error;
  }
  return mine;
});

// A frame each `gap` ms at most from now on, for the screencast that runs. No restart: one started again on its own
// tab gave no frames for seconds.
export const pace = (gap) => {
  if (!current) return;
  current.gap = Math.max(GAP, gap);
  current.last = Math.min(current.last, Date.now()); // a time a slower gap kept ahead held the faster rate back a second
};

// Stop `which` (what `start` gave), if it is still the one running; nothing for any other value.
export const stop = (which) => inTurn(() => end(which));

// One start or stop at a time: a start that ran beside another's stop kept the debugger on a tab no one films.
function inTurn(work) {
  const run = turn.then(work);
  turn = run.catch(() => {});
  return run;
}

async function end(which) {
  if (!which || which !== current) return;
  current = null;
  await send(which.tab, "Page.stopScreencast").catch(() => {});
  await keep(which.tab, WHY, false).catch(() => {});
}
