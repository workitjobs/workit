import type { Metadata } from "next";

import HomePage, { metadata as home } from "../home-page";

/**
 * The redesigned home page at /new (KAN-933), beside the current one at /.
 * Search engines skip it and its canonical stays /, so it never competes
 * with the home page the team keeps live.
 */
export const metadata: Metadata = { ...home, robots: { index: false, follow: false } };

export default HomePage;
