import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { FakeAppHost } from "./host";

export const metadata: Metadata = {
  title: "Fake WorkIt Auto Apply",
  robots: { index: false, follow: false },
};

/**
 * /dev/app-host — a fake WorkIt Auto Apply window, for development only
 * (D36, W14): the website's own pages in a frame, in the "in the app" mode,
 * with a log of every message they send the app. A 404 in any build but
 * `next dev`. ./host.tsx says how it stands in for the app.
 */
export default function FakeAppHostPage() {
  if (process.env.NODE_ENV !== "development") notFound();
  return <FakeAppHost />;
}
