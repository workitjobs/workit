import { Suspense } from "react";

import { cn } from "@/lib/cn";

import { LettersProvider } from "../../../(seeker)/cover-letters/mock/letters-store";
import { SEEKER_GUTTER } from "../../../(seeker)/gutter";

/** The list and a letter's own page, over one set of mock letters. */
export default function MockCoverLettersLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={cn("max-w-dashboard mx-auto w-full flex-1 py-6", SEEKER_GUTTER)}>
      <Suspense>
        <LettersProvider>{children}</LettersProvider>
      </Suspense>
    </div>
  );
}
