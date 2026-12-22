import "./theme.css";

import { createRoot } from "react-dom/client";

import { App } from "./app.tsx";
import { connect } from "./bridge.ts";
import { FirstRun, firstRunApi } from "./first-run.tsx";
import { LINUX } from "./os.ts";
import { SignIn, signInApi } from "./sign-in.tsx";

// base.css stops the page's bounce with `overscroll-behavior-y: none` on html. WebKitGTK then never scrolls the page
// with the mouse wheel (2.52 and 2.54, 2026-12-22), and it draws no bounce. The rule on body does no harm.
if (LINUX) document.documentElement.style.overscrollBehaviorY = "auto";

const root = createRoot(document.getElementById("root")!);
// Signed out, app_window.sign_in_page asks for the connect screen, and while a first-run step is left first_run_page
// asks for first run (KAN-934); else the Apply window.
if (window.APPLY_SCREEN === "sign-in") root.render(<SignIn api={signInApi()} />);
else if (window.APPLY_SCREEN === "first-run") root.render(<FirstRun api={firstRunApi()} />);
else
  connect().then(
    (bridge) => root.render(<App bridge={bridge} />),
    (error: Error) => { document.getElementById("root")!.textContent = error.message; },
  );
