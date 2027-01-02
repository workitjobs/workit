import assert from "node:assert/strict";
import { test } from "node:test";

import { grownHeight, lacksFieldSizing } from "../../src/lib/field-sizing.ts";

test("a border-box height adds the borders that scrollHeight leaves out", () => {
  assert.equal(grownHeight(60, 2, true), 62);
});

test("a content-box height does not, since the borders sit outside it", () => {
  assert.equal(grownHeight(60, 2, false), 60);
});

test("borders that are not a number add nothing", () => {
  assert.equal(grownHeight(60, Number.NaN, true), 60);
});

test("with no CSS object (the server) the property counts as missing", () => {
  assert.equal(lacksFieldSizing(), true);
});
