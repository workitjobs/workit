import { existsSync } from "node:fs";
import { join } from "node:path";

import tailwind from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

import LICENSES from "./licenses.json" with { type: "json" };
import SHARED_PACKAGES from "./shared-packages.json" with { type: "json" };

// One self-contained HTML file: pywebview hands it to the window as a string,
// so the window opens no port and reads no file:// URL (design doc D11). It is
// built into the Python package (apply/student_page/index.html), so a Student
// build ships it with no Node; CI checks the committed file matches its source.
//
// Logos load from Brandfetch with WorkIt's public client id, the website's own NEXT_PUBLIC_BRANDFETCH_CLIENT_ID: from
// the environment (CI's apply-window job sets it from the repo's secrets, as deploy.yml does for the website), else
// from frontend/.env.local or frontend/.env, else BRANDFETCH_CLIENT_ID. The committed page is built with it, and a
// checkout's frontend/ seldom has it (.env.example leaves it empty), so the default keeps a plain `npm run build`
// the same as the committed file.
//
// Public by design, not a secret: every logo URL the website and the window load carries it.
const BRANDFETCH_CLIENT_ID = "1idK0hJg-WV4kRi5kRE";

// Every package the page ships has its license text in the app (apply-agent/CLAUDE.md, The app's license and notices):
// licenses.json names each one's file in ../legal/licenses, which scripts/third_party_notices.py puts in the notices
// (its test checks each file has a Hand entry there). The build fails on a package with none, so a part from the
// shared UI that brings a package (Base UI brings eight) can't ship without its license. Fonts and Tailwind are CSS,
// not modules, and are in the notices by hand.
const licensed: Record<string, string> = LICENSES;
function shipsLicensed() {
  return {
    name: "ships-licensed",
    generateBundle(this: { getModuleIds(): IterableIterator<string>; error(message: string): never }) {
      const shipped = new Set<string>();
      for (const id of this.getModuleIds()) {
        const at = id.lastIndexOf("node_modules/");
        if (at < 0) continue;
        const parts = id.slice(at + "node_modules/".length).split("/");
        shipped.add(parts[0].startsWith("@") ? `${parts[0]}/${parts[1]}` : parts[0]);
      }
      const missing = [...shipped].filter((name) => !licensed[name] || !existsSync(join(import.meta.dirname, "..", "legal", "licenses", licensed[name])));
      if (missing.length)
        this.error(`The page ships ${missing.join(", ")} with no license text: copy each one's LICENSE into apply-agent/legal/licenses, name it in window/licenses.json and add its Hand entry to scripts/third_party_notices.py.`);
    },
  };
}

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwind(), viteSingleFile(), shipsLicensed()],
  // The UI the window shares with the website (frontend/src/shared-ui, KAN-944) sits outside this folder, and a package
  // a file there imports would resolve from frontend/node_modules: a second React, and nothing at all in CI's
  // apply-window job, which installs only this folder. These resolve from this folder's node_modules. A package a
  // shared file imports joins shared-packages.json, package.json and tsconfig.json's paths (scripts/shared-check.mjs
  // fails until it does).
  resolve: { dedupe: SHARED_PACKAGES },
  define: {
    __BRANDFETCH_CLIENT_ID__: JSON.stringify(
      loadEnv(mode, join(import.meta.dirname, "..", "..", "frontend"), "NEXT_PUBLIC_").NEXT_PUBLIC_BRANDFETCH_CLIENT_ID || BRANDFETCH_CLIENT_ID,
    ),
  },
  build: { outDir: join(import.meta.dirname, "..", "src", "apply", "student_page"), emptyOutDir: true, assetsInlineLimit: Infinity },
}));
