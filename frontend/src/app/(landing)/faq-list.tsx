import { BrowserIcon, DesktopIcon } from "@phosphor-icons/react/ssr";
import type { CSSProperties } from "react";

import { cn } from "@/lib/cn";

/** An answer that differs by where the student runs WorkIt. */
export type SplitAnswer = { desktop: string; browser: string };

export type FaqItem = { question: string; answer: string | SplitAnswer };

/** The comparison table's own names and icons (download/page.tsx). */
const VERSIONS = [
  { key: "desktop", name: "Desktop app", Icon: DesktopIcon },
  { key: "browser", name: "Browser", Icon: BrowserIcon },
] as const;

/**
 * Questions that open one at a time: the Download page's, each feature
 * page's, Pricing's and the Help Center's. A shared `name`, so opening one
 * closes the others.
 *
 * The answer unrolls and its text fades in as the plus turns into a minus,
 * and all of it plays back on closing (`.faq-item` in landing.css, the
 * user's ask, 2026-12-24: an answer used to appear at once). It is CSS on a
 * native `<details>`, so the keyboard, find in page and a page whose script
 * has not loaded all still work, and an older browser opens it at once.
 *
 * Where the desktop app and the browser do different things, the answer is
 * a `SplitAnswer`, a named line for each: said in one run of prose, a
 * reader took one version's answer for both.
 */
export function FaqList({ items, className }: { items: readonly FaqItem[]; className?: string }) {
  return (
    <div
      className={cn("divide-border border-border mx-auto max-w-3xl divide-y border-y", className)}
    >
      {items.map((item, i) => (
        <details
          key={item.question}
          name="faq"
          className="faq-item group"
          // Its place in the list, for the home page's staggered rise.
          style={{ "--i": i } as CSSProperties}
        >
          {/* The row's padding is the summary's, so a tap anywhere on the row
              opens it: on the details it left a 28px strip that did
              (KAN-368). */}
          <summary className="text-ink flex cursor-pointer list-none items-center justify-between gap-6 py-5 text-lg font-medium [&::-webkit-details-marker]:hidden">
            {item.question}
            <span
              className="faq-mark text-ink-meta group-hover:text-ink relative size-4 shrink-0 before:absolute before:inset-x-0 before:top-1/2 before:h-0.5 before:-translate-y-1/2 before:rounded before:bg-current after:absolute after:inset-x-0 after:top-1/2 after:h-0.5 after:-translate-y-1/2 after:rounded after:bg-current"
              aria-hidden="true"
            />
          </summary>
          {/* Body copy, in the body colour: the meta grey read faint. */}
          <div className="faq-answer text-ink-muted">
            {typeof item.answer === "string" ? (
              <p className="pr-10 pb-6">{item.answer}</p>
            ) : (
              <SplitRows answer={item.answer} />
            )}
          </div>
        </details>
      ))}
    </div>
  );
}

function SplitRows({ answer }: { answer: SplitAnswer }) {
  return (
    <dl className="grid gap-4 pr-10 pb-6">
      {VERSIONS.map(({ key, name, Icon }) => (
        <div key={key} className="grid gap-1 sm:grid-cols-[8.5rem_minmax(0,1fr)] sm:gap-4">
          <dt className="text-ink flex items-center gap-2 self-start font-medium">
            <Icon aria-hidden className="size-5 shrink-0" />
            {name}
          </dt>
          <dd>{answer[key]}</dd>
        </div>
      ))}
    </dl>
  );
}
