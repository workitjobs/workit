import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LetterPage } from "../../../../(seeker)/cover-letters/mock/letter-page";

export const metadata: Metadata = {
  title: "Cover Letter (Mock)",
  robots: { index: false, follow: false },
};

/** /cover-letters/mock/[letterId], a letter's own page (../page.tsx). */
export default async function MockCoverLetterPage({
  params,
}: PageProps<"/cover-letters/mock/[letterId]">) {
  if (process.env.NODE_ENV !== "development") notFound();
  const { letterId } = await params;
  return <LetterPage id={letterId} />;
}
