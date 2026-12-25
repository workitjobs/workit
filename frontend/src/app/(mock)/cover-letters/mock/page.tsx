import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LettersScreen } from "../../../(seeker)/cover-letters/mock/letters-screen";

export const metadata: Metadata = {
  title: "Cover Letters (Mock)",
  robots: { index: false, follow: false },
};

/**
 * /cover-letters/mock: the design of the Cover Letters tab once a student
 * can upload letters and each application names the one it sent (KAN-766,
 * steps 2 and 3 of docs/cover_letters.md), on made-up letters
 * ((seeker)/cover-letters/mock/). A 404 in any build but `next dev`, and it
 * needs no sign-in (../../layout.tsx). Everything works in the page's own
 * memory (./layout.tsx) and nothing is saved. `?empty` shows the tab with no
 * letters.
 */
export default function MockCoverLettersPage() {
  if (process.env.NODE_ENV !== "development") notFound();
  return <LettersScreen />;
}
