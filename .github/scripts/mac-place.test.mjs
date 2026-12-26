// node --test .github/scripts/mac-place.test.mjs (mac-tests.yml runs it before it decides)
import assert from "node:assert/strict";
import { test } from "node:test";
import { decide } from "./mac-place.mjs";

const LIST = { "mac-ann": "Shared", "mac-bob": "Not shared, only for bob's own pushes", "mac-odd": "" };
const place = (over) =>
  decide({ added: null, onPr: [], pusher: "sam", describe: async (label) => LIST[label.toLowerCase()] ?? null, ...over });
const ANY = ["self-hosted", "apply-mac"];

test("no label: the pusher's own Mac, else any shared Mac", async () => {
  assert.deepEqual(await place({ pusher: "ann" }), { runsOn: ["self-hosted", "mac-ann"], shown: "mac-ann", remove: [] });
  assert.deepEqual(await place({ pusher: "bob" }), { runsOn: ["self-hosted", "mac-bob"], shown: "mac-bob", remove: [] });
  assert.deepEqual(await place({ onPr: ["bug"] }), { runsOn: ANY, shown: "any shared Mac", remove: [] });
});

test("a Mac's label stays and wins over the default", async () => {
  const there = { runsOn: ["self-hosted", "mac-ann", "apply-mac"], shown: "mac-ann", remove: [] };
  assert.deepEqual(await place({ onPr: ["bug", "mac-ann"] }), there);
  assert.deepEqual(await place({ onPr: ["mac-ann"], pusher: "bob" }), there);
  assert.deepEqual((await place({ onPr: ["run-on-any-mac"], pusher: "ann" })).runsOn, ANY);
});

test("a new label takes the older one off", async () => {
  const moved = await place({ added: "run-on-any-mac", onPr: ["mac-ann", "run-on-any-mac", "bug"] });
  assert.deepEqual(moved, { runsOn: ANY, shown: "any shared Mac", remove: ["mac-ann"] });
});

test("GitHub's paid Mac is used once, and only when asked", async () => {
  const paid = { runsOn: "macos-latest", shown: "GitHub Mac" };
  assert.deepEqual(await place({ added: "run-on-github-mac", onPr: ["run-on-github-mac", "mac-ann"] }), {
    ...paid,
    remove: ["run-on-github-mac", "mac-ann"],
  });
  assert.deepEqual(await place({ added: "run-on-github-mac" }), { ...paid, remove: [] }); // a re-run
  assert.notEqual((await place({})).runsOn, "macos-latest");
});

test("a Mac that is not shared takes only its owner's pushes", async () => {
  await assert.rejects(place({ onPr: ["mac-bob"] }), /not a shared Mac/);
  await assert.rejects(place({ onPr: ["mac-odd"] }), /not a shared Mac/);
  await assert.rejects(place({ onPr: ["mac-gone"] }), /not a shared Mac/);
  assert.deepEqual((await place({ onPr: ["mac-bob"], pusher: "Bob" })).runsOn, ["self-hosted", "mac-bob"]);
});

test("two labels and no newest one: it asks, never guesses", async () => {
  await assert.rejects(place({ onPr: ["mac-ann", "run-on-any-mac"] }), /Keep one/);
});

test("GitHub not answering stops the run", async () => {
  const describe = async () => {
    throw new Error("GitHub answered 502");
  };
  await assert.rejects(place({ describe }), /502/);
});
