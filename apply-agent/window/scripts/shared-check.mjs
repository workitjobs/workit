// Bundles every file of the UI the window shares with the website (frontend/src/shared-ui, KAN-944) with this
// folder's own packages, as CI's apply-window job has them: it installs only this folder. A shared file that imports
// a package this folder lacks, or one shared-packages.json doesn't name (it would then resolve from
// frontend/node_modules: a second React, and nothing at all in CI), fails here, even before any window page uses
// that file. `npm test` runs it.
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { build } from "vite";

const window = join(dirname(fileURLToPath(import.meta.url)), "..");
const shared = join(window, "..", "..", "frontend", "src", "shared-ui");
const dedupe = JSON.parse(readFileSync(join(window, "shared-packages.json"), "utf-8"));
const files = readdirSync(shared).filter((file) => /\.tsx?$/.test(file) && !/\.test\.tsx?$/.test(file));
const temp = mkdtempSync(join(tmpdir(), "shared-check-"));
const entry = join(temp, "entry.ts");
writeFileSync(
  entry,
  files.map((file, i) => `import * as m${i} from ${JSON.stringify(join(shared, file))};`).join("\n") +
    `\nexport default [${files.map((_, i) => `m${i}`).join(", ")}];\n`,
  "utf-8",
);
// Where each package came from: one under frontend/ is the website's, which CI doesn't have.
const outside = new Set();
try {
  await build({
    configFile: false,
    root: window,
    logLevel: "error",
    plugins: [
      react(),
      {
        name: "where-from",
        generateBundle() {
          for (const id of this.getModuleIds())
            if (id.includes("node_modules/") && !id.startsWith(join(window, "node_modules"))) outside.add(id);
        },
      },
    ],
    resolve: { dedupe },
    build: { write: false, lib: { entry, formats: ["es"], fileName: "shared" } },
  });
} finally {
  rmSync(temp, { recursive: true, force: true });
}
if (outside.size) {
  console.error(`The shared UI pulled these from outside the window's node_modules:\n${[...outside].slice(0, 10).join("\n")}`);
  console.error("Add each package to the window's package.json, shared-packages.json and tsconfig.json's paths.");
  process.exit(1);
}
console.log(`shared-check: all ${files.length} shared files bundle with the window's own packages.`);
