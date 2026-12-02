import { join } from "node:path";

import tailwind from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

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

const SHARED_PACKAGES = ["react", "react-dom", "@phosphor-icons/react", "clsx", "tailwind-merge"];

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwind(), viteSingleFile()],
  // The UI the window shares with the website (frontend/src/shared-ui, KAN-944) sits outside this folder, and a package
  // a file there imports would resolve from frontend/node_modules: a second React, and nothing at all in CI's
  // apply-window job, which installs only this folder. These resolve from this folder's node_modules. A package a
  // shared file imports joins this list, package.json and tsconfig.json's paths.
  resolve: { dedupe: SHARED_PACKAGES },
  define: {
    __BRANDFETCH_CLIENT_ID__: JSON.stringify(
      loadEnv(mode, join(import.meta.dirname, "..", "..", "frontend"), "NEXT_PUBLIC_").NEXT_PUBLIC_BRANDFETCH_CLIENT_ID || BRANDFETCH_CLIENT_ID,
    ),
  },
  build: { outDir: join(import.meta.dirname, "..", "src", "apply", "student_page"), emptyOutDir: true, assetsInlineLimit: Infinity },
}));
