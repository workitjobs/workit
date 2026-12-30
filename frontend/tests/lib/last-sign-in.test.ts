import assert from "node:assert/strict";
import { test } from "node:test";

import { LAST_SIGN_IN_KEY, readLastSignIn, rememberSignIn } from "../../src/lib/last-sign-in.ts";

function memoryStore() {
  const values = new Map<string, string>();
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => void values.set(key, value),
  };
}

const refusing = {
  getItem: () => {
    throw new Error("SecurityError");
  },
  setItem: () => {
    throw new Error("QuotaExceededError");
  },
};

test("a remembered method reads back", () => {
  const store = memoryStore();
  rememberSignIn("linkedin_oidc", store);
  assert.equal(readLastSignIn(store), "linkedin_oidc");
  rememberSignIn("email", store);
  assert.equal(readLastSignIn(store), "email");
});

test("nothing stored reads as null", () => {
  assert.equal(readLastSignIn(memoryStore()), null);
  assert.equal(readLastSignIn(null), null);
});

test("an unknown value reads as null", () => {
  const store = memoryStore();
  store.setItem(LAST_SIGN_IN_KEY, "github");
  assert.equal(readLastSignIn(store), null);
});

test("storage that throws never breaks sign-in", () => {
  assert.doesNotThrow(() => rememberSignIn("google", refusing));
  assert.equal(readLastSignIn(refusing), null);
});
