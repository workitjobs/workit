// Runs in Greenhouse's pages, a careers page's embed frame (KAN-369) and a
// form in a tab of its own (KAN-1168), before their own scripts, in their
// JavaScript world. Greenhouse's page starts React (hydrates the form) only
// in `requestIdleCallback`, and a page in a tab no one looks at may never get
// an idle period on a busy computer: its form then stays dead, and the fill
// gives up on it after 30 s (the engine's waitForHydration). A deadline makes
// the callback run anyway, as `{ timeout }` is meant to.
(() => {
  const idle = window.requestIdleCallback;
  if (typeof idle !== "function") return;
  window.requestIdleCallback = (callback, options) => idle.call(window, callback, { timeout: 500, ...options });
})();
