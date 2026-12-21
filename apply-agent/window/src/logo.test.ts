import assert from "node:assert/strict";
import { test } from "node:test";

import { logoSources } from "./logo.ts";

const acme = {
  company_domain: "acme.com",
  logo_url: "https://recruiting.cdn.greenhouse.io/logos/acme.png",
};
const favicon = "https://www.google.com/s2/favicons?domain=acme.com&sz=128";

test("a job's logo comes from Brandfetch by its domain first, then the scraper's logo, then the site's icon", () => {
  assert.deepEqual(logoSources(acme, "client-id"), [
    "https://cdn.brandfetch.io/acme.com/fallback/404/icon?c=client-id",
    acme.logo_url,
    favicon,
  ]);
});

// Fault (KAN-871): a company Brandfetch has no logo of, with no logo from the scraper (atalanta.tech, reliable.co),
// showed its initials though its website has an icon.
test("a domain Brandfetch has no logo of still shows its website's icon, listed once", () => {
  assert.deepEqual(
    logoSources({ company_domain: "acme.com" }, "client-id").slice(1),
    [favicon],
  );
  assert.deepEqual(
    logoSources(
      { company_domain: "acme.com", logo_url: favicon },
      "client-id",
    ).slice(1),
    [favicon],
  );
});

test("no domain, or no client id in the build, skips Brandfetch: a domain is never guessed from the name", () => {
  assert.deepEqual(logoSources({ logo_url: acme.logo_url }, "client-id"), [
    acme.logo_url,
  ]);
  assert.deepEqual(logoSources(acme, ""), [acme.logo_url, favicon]);
});

test("a job with neither source has none, so it shows its initials", () => {
  assert.deepEqual(
    logoSources({ company_domain: null, logo_url: null }, "client-id"),
    [],
  );
  assert.deepEqual(logoSources({}, "client-id"), []);
});
