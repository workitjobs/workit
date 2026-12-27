// node --test .github/scripts/mac-queue.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";
import { plan, waitingFor } from "./mac-queue.mjs";

const job = (status, labels, runner_name = null) => ({ status, labels: ["self-hosted", ...labels], runner_name });
const run = (id, ...jobs) => ({ id, jobs });
const isShared = (name) => ["mac-ann", "mac-cat"].includes(name);
const ids = (runs, over) => waitingFor(runs, { mac: "mac-ann", shared: true, isShared, ...over }).map((one) => one.id);
const QUEUE = [run(1, job("queued", ["mac-ann"])), run(2, job("queued", ["apply-mac"])),
  run(3, job("queued", ["mac-bob"])), run(4, job("queued", ["mac-cat", "apply-mac"])),
  run(5, job("completed", ["mac-ann"])), run(6, job("queued", ["mac-Ann", "apply-mac"]))];

test("a Mac asks about its own jobs and, when shared, the ones for any shared Mac", () => {
  assert.deepEqual(ids(QUEUE), [1, 2, 6]);
  assert.deepEqual(ids(QUEUE, { shared: false }), [1, 6]);
});

test("while another shared Mac works, the jobs for any shared Mac are left to it", () => {
  assert.deepEqual(ids([...QUEUE, run(7, job("in_progress", ["mac-cat"], "mac-cat"))]), [1, 6]);
  assert.deepEqual(ids([...QUEUE, run(7, job("in_progress", ["mac-bob"], "mac-bob"))]), [1, 2, 6]); // not shared
  assert.deepEqual(ids([...QUEUE, run(7, job("in_progress", ["mac-ann"], "mac-ann"))]), [1, 2, 6]); // this Mac's last stop
});

test("yours run first: a teammate's kept run is started again only behind one of yours", () => {
  const [a, b, c] = [{ id: 1, mine: true, keep: true }, { id: 2, mine: false, keep: true }, { id: 3, mine: false, keep: false }];
  assert.deepEqual(plan([a, b, c]), { cancel: [c], again: [b], order: [a, b] });
  assert.deepEqual(plan([{ ...a, keep: false }, b]).again, []);
});
