"use client";

import { useSearchParams } from "next/navigation";
import { createContext, use, useState, type Dispatch, type SetStateAction } from "react";

import type { ResumeGroupBy } from "../../resumes/resume-filters";
import { FAKE_LETTERS, type Letter } from "./fake-letters";

type Store = {
  letters: Letter[];
  setLetters: Dispatch<SetStateAction<Letter[]>>;
  /** Table Settings' Group By, so Back finds the list as it was grouped. The
   *  Resumes tab keeps its own in the browser; a mock saves nothing. */
  groupBy: ResumeGroupBy;
  setGroupBy: (groupBy: ResumeGroupBy) => void;
};

const LettersContext = createContext<Store | null>(null);

/** The mock letters, held above the list and a letter's own page, so a name
 *  changed or a letter deleted on one shows on the other. A reload puts the
 *  made-up ones back; `?empty` starts with none. */
export function LettersProvider({ children }: { children: React.ReactNode }) {
  const empty = useSearchParams().has("empty");
  const [letters, setLetters] = useState<Letter[]>(empty ? [] : FAKE_LETTERS);
  const [groupBy, setGroupBy] = useState<ResumeGroupBy>("none");
  return (
    <LettersContext value={{ letters, setLetters, groupBy, setGroupBy }}>{children}</LettersContext>
  );
}

export function useLetters() {
  const store = use(LettersContext);
  if (!store) throw new Error("useLetters needs a LettersProvider");
  return store;
}
