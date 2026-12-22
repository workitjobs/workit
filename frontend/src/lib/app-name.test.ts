import assert from "node:assert/strict";
import { test } from "node:test";

import { appName } from "./app-name.ts";

test("only a Linux computer's browser reads WorkIt for Linux", () => {
  const linux = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:151.0) Gecko/20100101 Firefox/151.0",
  ];
  const others = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 16; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36",
    "",
    null,
  ];
  for (const agent of linux) assert.equal(appName(agent), "WorkIt for Linux", agent);
  for (const agent of others) assert.equal(appName(agent), "WorkIt for Mac", String(agent));
});
