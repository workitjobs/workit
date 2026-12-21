import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { cn } from "@/lib/cn";

import { SEEKER_GUTTER } from "../../gutter";
import { BankScreen } from "../bank-screen";
import { FAKE_BANK } from "./fake-bank";

export const metadata: Metadata = {
  title: "Experiences (Mock)",
  robots: { index: false, follow: false },
};

/**
 * /experiences/mock — the Experiences page on a fake bank (./fake-bank.ts),
 * for reviewing its look with every section filled and no one's real data.
 * A 404 in any build but `next dev`, as /dev/app-host is. It draws the real
 * screen in its `demo` mode: the toolbar, the side menu, the search and the
 * section jumps work, and every editor, the Skills dialog and the section
 * forms open nothing and say why, since a save from here would write fake
 * rows into the signed-in student's real bank. It sits under /experiences,
 * not /dev, so the sidebar lights Experiences as on the page itself, and
 * ../loading.tsx, the page's own skeleton, is the right one for it.
 */
export default function MockExperiencesPage() {
  if (process.env.NODE_ENV !== "development") notFound();
  return (
    <div className={cn("max-w-dashboard mx-auto w-full flex-1 py-6", SEEKER_GUTTER)}>
      <BankScreen initial={FAKE_BANK} demo />
    </div>
  );
}
