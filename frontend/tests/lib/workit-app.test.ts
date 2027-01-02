import assert from "node:assert/strict";
import { test } from "node:test";

import {
  appMessages,
  appModeOf,
  checkAppMessage,
  isAppPath,
  MAX_MESSAGE,
  MAX_PATH,
  sendToAppVia,
  type AppMessage,
} from "../../src/lib/workit-app.ts";

const SAFARI =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)";

test("a browser is not in the app", () => {
  assert.equal(appModeOf(SAFARI), null);
  assert.equal(appModeOf(""), null);
  assert.equal(appModeOf(null), null);
  assert.equal(appModeOf(undefined), null);
});

test("the app's token gives its version, and the app's rail and bar", () => {
  // What the app's web view sends today (applicationNameForUserAgent).
  assert.deepEqual(appModeOf(`${SAFARI} WorkItAutoApply/1`), {
    version: "1",
    frame: "embedded",
  });
  assert.deepEqual(appModeOf("WorkItAutoApply/0.9.0-beta.2"), {
    version: "0.9.0-beta.2",
    frame: "embedded",
  });
});

test("the full-frame token asks for the website's rail and bar, beside the app's token only", () => {
  assert.deepEqual(appModeOf(`${SAFARI} WorkItAutoApply/1.4.0 WorkItFrame/full`), {
    version: "1.4.0",
    frame: "full",
  });
  // Either order.
  assert.equal(appModeOf(`${SAFARI} WorkItFrame/full WorkItAutoApply/2`)?.frame, "full");
  // Alone it means nothing.
  assert.equal(appModeOf(`${SAFARI} WorkItFrame/full`), null);
});

test("only the token itself counts", () => {
  assert.equal(appModeOf(`${SAFARI} NotWorkItAutoApply/1.0`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApplyX/1.0`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/abc`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/1.0x`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/1 WorkItFrame/fullX`)?.frame, "embedded");
});

test("the builders make messages the check accepts", () => {
  for (const message of [
    appMessages.ready("/home"),
    appMessages.page("/auto-apply"),
    appMessages.signedOut(),
    appMessages.queueChanged(),
  ]) {
    assert.deepEqual(checkAppMessage(message), { ok: true, message });
  }
});

test("a path is the site's own, as the app takes it", () => {
  assert.ok(isAppPath("/"));
  assert.ok(isAppPath("/jobs/3f2a9c1e-8b4d-4e2f-9a6b-1c2d3e4f5a6b"));
  assert.ok(isAppPath(`/${"a".repeat(MAX_PATH - 1)}`));
  assert.equal(isAppPath(`/${"a".repeat(MAX_PATH)}`), false);
  assert.equal(isAppPath(""), false);
  assert.equal(isAppPath("jobs"), false);
  assert.equal(isAppPath("//evil.example/jobs"), false);
  assert.equal(isAppPath("https://workitjobs.ai/jobs"), false);
  assert.equal(isAppPath("/jobs\\x"), false);
  assert.equal(isAppPath("/jobs\nx"), false);
  assert.equal(isAppPath("/jobs\u007f"), false);
  assert.equal(isAppPath(7), false);
});

test("the check refuses anything but the listed shapes, in the app's words", () => {
  const refused = (value: unknown, reason: string) =>
    assert.deepEqual(checkAppMessage(value), { ok: false, reason });
  refused(null, "not an object");
  refused("ready", "not an object");
  refused([], "not an object");
  refused({ type: "signed-out" }, "not version 1");
  refused({ v: 2, type: "signed-out" }, "not version 1");
  refused({ v: "1", type: "signed-out" }, "not version 1");
  // The asks the app refuses: the extension's, and this site's first draft's.
  refused({ v: 1, type: "run/open" }, "no such type");
  refused({ v: 1, type: "queue/show" }, "no such type");
  refused({ v: 1, type: "queue/start", jobIds: [] }, "no such type");
  refused({ v: 1, type: "toString" }, "no such type");
  refused({ v: 1, type: "ready" }, "not that type's fields");
  refused({ v: 1, type: "signed-out", path: "/home" }, "not that type's fields");
  refused(
    { v: 1, type: "page", path: "/home", url: "https://example.com" },
    "not that type's fields",
  );
  refused({ v: 1, type: "page", path: "//example.com" }, "path is not a path");
  refused({ v: 1, type: "page", path: 42 }, "path is not a path");
  refused({ v: 1, type: "page", path: `/${"a".repeat(MAX_MESSAGE)}` }, "too long");
});

/** A window with the app's handler, recording what it was sent. */
function appWindow(postMessage?: (body: unknown) => unknown) {
  const sent: unknown[] = [];
  const scope = {
    webkit: {
      messageHandlers: {
        workitApp: {
          postMessage: (body: unknown) => {
            sent.push(body);
            return postMessage?.(body);
          },
        },
      },
    },
  };
  return { scope, sent };
}

test("a message goes to the workitApp handler as a plain object copy", () => {
  const { scope, sent } = appWindow();
  const message = appMessages.page("/jobs");
  assert.deepEqual(sendToAppVia(scope, message), { sent: true });
  assert.deepEqual(sent, [message]);
  assert.notEqual(sent[0], message);
  assert.equal(typeof sent[0], "object");
});

test("no handler is no app, and nothing throws", () => {
  assert.deepEqual(sendToAppVia({}, appMessages.queueChanged()), {
    sent: false,
    reason: "no_app",
  });
  assert.deepEqual(sendToAppVia(undefined, appMessages.queueChanged()), {
    sent: false,
    reason: "no_app",
  });
  assert.deepEqual(
    sendToAppVia(
      { webkit: { messageHandlers: { other: { postMessage() {} } } } },
      appMessages.queueChanged(),
    ),
    { sent: false, reason: "no_app" },
  );
});

test("a malformed message never reaches the handler", () => {
  const { scope, sent } = appWindow();
  const bad = { v: 1, type: "page", path: "//elsewhere" } as AppMessage;
  assert.deepEqual(sendToAppVia(scope, bad), { sent: false, reason: "invalid" });
  assert.deepEqual(sent, []);
});

test("a handler that throws or rejects is refused, never thrown", async () => {
  const throwing = appWindow(() => {
    throw new Error("nope");
  });
  assert.deepEqual(sendToAppVia(throwing.scope, appMessages.queueChanged()), {
    sent: false,
    reason: "refused",
  });
  // A reply handler's rejection is caught, so no unhandled rejection.
  const rejecting = appWindow(() => Promise.reject(new Error("refused by the app")));
  assert.deepEqual(sendToAppVia(rejecting.scope, appMessages.queueChanged()), { sent: true });
  await new Promise((resolve) => setTimeout(resolve, 0));
});
