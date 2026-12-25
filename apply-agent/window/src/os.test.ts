import assert from "node:assert/strict";
import { test } from "node:test";

import { words } from "./os.ts";

test("only Linux loses the Mac's words", () => {
  assert.deepEqual(words(false), { computer: "Mac", keyring: "Keychain" });
  assert.deepEqual(words(true), { computer: "computer", keyring: "keyring" });
});
