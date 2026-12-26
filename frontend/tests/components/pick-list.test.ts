import assert from "node:assert/strict";
import { test } from "node:test";

import { splitList, TOOL_COMMA } from "../../src/app/(seeker)/experiences/sections.ts";

import {
  addLabel,
  hasName,
  namesToAdd,
  pendingNames,
  ranked,
  sameName,
  toggledName,
  withPicked,
} from "../../src/components/pick-list.ts";

const named = (...names: string[]) => names.map((name) => ({ value: name, label: name }));
const CATALOG = named("Python", "Go", "Django", "Google Cloud", "React", "TypeScript");
const tools = (text: string) => splitList(text, TOOL_COMMA);

test("two names are one when only case and surrounding spaces differ", () => {
  assert.ok(sameName(" react ", "React"));
  assert.ok(!sameName("React", "React Native"));
  assert.ok(hasName(["TypeScript"], "typescript"));
});

test("a search lists the name typed whole first, then names that start with it", () => {
  assert.deepEqual(
    ranked(CATALOG, "go").map((o) => o.label),
    ["Go", "Google Cloud", "Django"],
  );
  assert.deepEqual(
    ranked(CATALOG, "  ").map((o) => o.label),
    CATALOG.map((o) => o.label),
  );
  assert.deepEqual(ranked(CATALOG, "rust"), []);
});

test("a name no option has is offered as typed, in the student's spelling", () => {
  assert.deepEqual(namesToAdd("  Svelte Kit ", [], CATALOG), ["Svelte Kit"]);
  // A spelling the catalog lacks is the student's, never rewritten
  assert.deepEqual(namesToAdd("ReactJS", [], CATALOG), ["ReactJS"]);
  assert.equal(addLabel(["Svelte Kit"]), "Add “Svelte Kit”");
});

test("a name an option already is, or one already picked, adds nothing", () => {
  // The list offers the catalog's Python instead of a second spelling
  assert.deepEqual(namesToAdd("python", [], CATALOG), []);
  assert.deepEqual(namesToAdd("Docker", ["docker"], CATALOG), []);
  assert.deepEqual(namesToAdd("   ", [], CATALOG), []);
});

test("a pasted list adds one name per item, split as the comma box split it", () => {
  const pasted = "Supabase (PostgreSQL, pgvector), FastAPI ,, Docker";
  assert.deepEqual(namesToAdd(pasted, [], CATALOG, tools), tools(pasted));
  assert.deepEqual(tools(pasted), ["Supabase (PostgreSQL, pgvector)", "FastAPI", "Docker"]);
  // Items already picked or repeated are left out
  assert.deepEqual(namesToAdd("Docker, FastAPI, docker", ["FastAPI"], CATALOG, tools), ["Docker"]);
  assert.equal(addLabel(["Docker", "Redis"]), "Add “Docker”, “Redis”");
});

test("a pasted course list saves the list the comma box saved", () => {
  const typed = "Data Structures, Operating Systems,  Linear Algebra";
  assert.deepEqual(
    namesToAdd(typed, [], [], (t) => splitList(t)),
    splitList(typed),
  );
});

test("picks build the saved list in the order picked, and a press takes one off", () => {
  let picked: string[] = [];
  picked = toggledName(picked, "TypeScript");
  picked = [...picked, ...namesToAdd("Supabase (PostgreSQL, pgvector)", picked, CATALOG)];
  picked = toggledName(picked, "Python");
  assert.deepEqual(picked, ["TypeScript", "Supabase (PostgreSQL, pgvector)", "Python"]);
  // Off again, every spelling of it
  assert.deepEqual(toggledName([...picked, "python"], "Python"), [
    "TypeScript",
    "Supabase (PostgreSQL, pgvector)",
  ]);
});

test("the list shows every pick, a typed one after the options, once", () => {
  const listed = withPicked(named("Data Structures"), [
    "data structures",
    "Compilers",
    "compilers",
  ]);
  assert.deepEqual(
    listed.map((o) => o.label),
    ["Data Structures", "Compilers"],
  );
});

test("a name typed and never added is saved with the rest, as the comma box saved it", () => {
  // The option it names, in the list's spelling, as Enter would pick it
  assert.deepEqual(pendingNames(" python ", [], CATALOG), ["Python"]);
  assert.deepEqual(pendingNames("python", ["Python"], CATALOG), []);
  // Else the names it adds, split as the box split them
  assert.deepEqual(pendingNames("Docker, Redis", ["Redis"], CATALOG, tools), ["Docker"]);
  assert.deepEqual(pendingNames("Signal Processing Lab", [], []), ["Signal Processing Lab"]);
  assert.deepEqual(pendingNames("   ", [], CATALOG), []);
});
