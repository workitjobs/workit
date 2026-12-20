// deploy.yml's "Set runtime secrets" step names each API_* secret it sends,
// so it never reads toJSON(secrets) (KAN-1106). This fails when that list and
// the API Worker's FORWARDED list (backend/cloudflare/src/index.ts), less the
// names wrangler.jsonc sets as vars, differ: a name added to FORWARDED alone
// would never reach the Worker. Run from anywhere: node .github/scripts/check-deploy-secrets.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));
const read = (path) => readFileSync(root + path, "utf8");

const forwarded = read("backend/cloudflare/src/index.ts").match(/const FORWARDED = \[([\s\S]*?)\] as const/);
const vars = read("backend/cloudflare/wrangler.jsonc").match(/"vars": \{([^}]*)\}/);
if (!forwarded || !vars) {
  console.error("Could not find FORWARDED in src/index.ts or vars in wrangler.jsonc; update this script.");
  process.exit(1);
}
const names = (text, pattern) => new Set([...text.matchAll(pattern)].map((m) => m[1]));
const varNames = names(vars[1], /"([A-Z0-9_]+)":/g);
const expected = [...names(forwarded[1], /"([A-Z0-9_]+)"/g)].filter((n) => !varNames.has(n));

const deploy = read(".github/workflows/deploy.yml");
const lines = [...deploy.matchAll(/^\s+API_([A-Z0-9_]+): \$\{\{ secrets\.API_([A-Z0-9_]+) \}\}$/gm)];
const mismatched = lines.filter((m) => m[1] !== m[2]).map((m) => m[0].trim());
const sent = new Set(lines.map((m) => m[1]));

const missing = expected.filter((n) => !sent.has(n));
const extra = [...sent].filter((n) => !expected.includes(n));
for (const n of missing) console.error(`deploy.yml does not send API_${n}: add "API_${n}: \${{ secrets.API_${n} }}" to the API job's Set runtime secrets step.`);
for (const n of extra) console.error(`deploy.yml sends API_${n}, which is not in FORWARDED (or is a wrangler.jsonc var): remove it.`);
for (const l of mismatched) console.error(`deploy.yml maps a secret to another name: ${l}`);
if (missing.length || extra.length || mismatched.length) process.exit(1);
console.log(`deploy.yml sends all ${expected.length} FORWARDED names.`);
