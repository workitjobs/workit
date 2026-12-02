import assert from "node:assert/strict";
import { test } from "node:test";

import {
  appMessages,
  appModeOf,
  checkAppMessage,
  MAX_JOB_IDS,
  sendToAppVia,
  type AppMessage,
} from "./workit-app.ts";

const SAFARI =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)";
const JOB = "3f2a9c1e-8b4d-4e2f-9a6b-1c2d3e4f5a6b";
const JOB2 = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d";

test("a browser is not in the app", () => {
  assert.equal(appModeOf(SAFARI), null);
  assert.equal(appModeOf(""), null);
  assert.equal(appModeOf(null), null);
  assert.equal(appModeOf(undefined), null);
});

test("the app's token gives its version and the full frame", () => {
  assert.deepEqual(appModeOf(`${SAFARI} WorkItAutoApply/1.4.0`), {
    version: "1.4.0",
    frame: "full",
  });
  assert.deepEqual(appModeOf("WorkItAutoApply/0.9.0-beta.2"), {
    version: "0.9.0-beta.2",
    frame: "full",
  });
});

test("the embedded token asks for no rail and no bar, beside the app's token only", () => {
  assert.deepEqual(appModeOf(`${SAFARI} WorkItAutoApply/1.4.0 WorkItFrame/embedded`), {
    version: "1.4.0",
    frame: "embedded",
  });
  // Either order.
  assert.equal(appModeOf(`${SAFARI} WorkItFrame/embedded WorkItAutoApply/2`)?.frame, "embedded");
  // Alone it means nothing.
  assert.equal(appModeOf(`${SAFARI} WorkItFrame/embedded`), null);
});

test("only the token itself counts", () => {
  assert.equal(appModeOf(`${SAFARI} NotWorkItAutoApply/1.0`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApplyX/1.0`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/abc`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/1.0x`), null);
  assert.equal(appModeOf(`${SAFARI} WorkItAutoApply/1.0 WorkItFrame/embeddedX`)?.frame, "full");
});

test("the builders make messages the check accepts", () => {
  for (const message of [
    appMessages.showQueue(),
    appMessages.startJobs([JOB, JOB2]),
    appMessages.queueChanged(),
  ]) {
    assert.deepEqual(checkAppMessage(message), { ok: true, message });
  }
  assert.deepEqual(appMessages.startJobs([JOB, JOB, JOB2]), {
    v: 1,
    type: "queue/start",
    jobIds: [JOB, JOB2],
  });
});

test("the check refuses anything but the listed shapes", () => {
  const refused = (value: unknown, reason: string) =>
    assert.deepEqual(checkAppMessage(value), { ok: false, reason });
  refused(null, "not an object");
  refused("queue/show", "not an object");
  refused([], "not an object");
  refused({ type: "queue/show" }, "unknown version");
  refused({ v: 2, type: "queue/show" }, "unknown version");
  refused({ v: "1", type: "queue/show" }, "unknown version");
  refused({ v: 1, type: "run/open" }, "unknown type");
  refused({ v: 1, type: "toString" }, "unknown type");
  refused({ v: 1, type: "queue/show", jobIds: [JOB] }, "unexpected field jobIds");
  refused({ v: 1, type: "queue/changed", url: "https://example.com" }, "unexpected field url");
  refused({ v: 1, type: "queue/start" }, "no job ids");
  refused({ v: 1, type: "queue/start", jobIds: [] }, "no job ids");
  refused({ v: 1, type: "queue/start", jobIds: JOB }, "no job ids");
  refused({ v: 1, type: "queue/start", jobIds: ["42"] }, "a job id is not a WorkIt job id");
  refused({ v: 1, type: "queue/start", jobIds: [7] }, "a job id is not a WorkIt job id");
  refused({ v: 1, type: "queue/start", jobIds: [JOB, JOB] }, "a job id repeats");
  refused(
    { v: 1, type: "queue/start", jobIds: Array.from({ length: MAX_JOB_IDS + 1 }, () => JOB) },
    "too many job ids",
  );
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

test("a message goes to the workitApp handler as a plain copy", () => {
  const { scope, sent } = appWindow();
  const message = appMessages.startJobs([JOB]);
  assert.deepEqual(sendToAppVia(scope, message), { sent: true });
  assert.deepEqual(sent, [message]);
  assert.notEqual(sent[0], message);
});

test("no handler is no app, and nothing throws", () => {
  assert.deepEqual(sendToAppVia({}, appMessages.showQueue()), { sent: false, reason: "no_app" });
  assert.deepEqual(sendToAppVia(undefined, appMessages.showQueue()), {
    sent: false,
    reason: "no_app",
  });
  assert.deepEqual(
    sendToAppVia({ webkit: { messageHandlers: { other: { postMessage() {} } } } }, appMessages.showQueue()),
    { sent: false, reason: "no_app" },
  );
});

test("a malformed message never reaches the handler", () => {
  const { scope, sent } = appWindow();
  const bad = { v: 1, type: "queue/start", jobIds: ["not-a-job"] } as AppMessage;
  assert.deepEqual(sendToAppVia(scope, bad), { sent: false, reason: "invalid" });
  assert.deepEqual(sent, []);
});

test("a handler that throws or rejects is refused, never thrown", async () => {
  const throwing = appWindow(() => {
    throw new Error("nope");
  });
  assert.deepEqual(sendToAppVia(throwing.scope, appMessages.showQueue()), {
    sent: false,
    reason: "refused",
  });
  // A reply handler's rejection is caught, so no unhandled rejection.
  const rejecting = appWindow(() => Promise.reject(new Error("refused by the app")));
  assert.deepEqual(sendToAppVia(rejecting.scope, appMessages.showQueue()), { sent: true });
  await new Promise((resolve) => setTimeout(resolve, 0));
});
