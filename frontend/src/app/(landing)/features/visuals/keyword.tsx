import type { CSSProperties } from "react";

/** A keyword the student has and the posting asks for, in every picture (the
 *  user, 2026-12-24: keywords "can look a little more special in terms of
 *  design to stand out"): one solid tag in words among grey pills, the same
 *  wherever it goes. `wide` fixes its width in its own em, for a picture that
 *  flies it to a place; `at` is when a light runs over it, as it lands. */
export function Keyword({ children, wide, at }: { children: string; wide?: number; at?: number }) {
  return (
    <span
      className="tool-key relative inline-flex h-[1.35em] shrink-0 items-center justify-center overflow-hidden rounded-[0.42em] px-[0.5em] font-sans font-semibold whitespace-nowrap text-white"
      style={{ width: wide && `${wide}em` }}
    >
      {children}
      {at !== undefined && (
        <span className="act-shine" style={{ "--at": `${at}s` } as CSSProperties} />
      )}
    </span>
  );
}
