import type { ReactNode } from "react";

/**
 * One document an application went out with, in What You Sent's Documents
 * card: a small picture of its page, what it is, and its buttons. The
 * picture opens it, as View does; View is the one a keyboard or a screen
 * reader meets.
 */
export function SentDocument({
  title,
  detail,
  page,
  onOpen,
  children,
}: {
  /** What it is: "Resume", "Cover Letter". */
  title: string;
  detail: ReactNode;
  /** Its first page, at the box's width; the box cuts the rest. */
  page: ReactNode;
  onOpen: () => void;
  /** Its buttons, View first. */
  children: ReactNode;
}) {
  return (
    <li className="flex min-w-0 items-start gap-4">
      <button
        type="button"
        tabIndex={-1}
        aria-hidden="true"
        onClick={onOpen}
        className="border-border bg-panel relative flex aspect-[8.5/11] w-28 shrink-0 cursor-pointer flex-col overflow-hidden rounded-xs border shadow-sm transition-shadow duration-150 hover:shadow-md"
      >
        {page}
      </button>
      <div className="min-w-0 flex-1">
        <h3 className="text-body text-ink font-medium">{title}</h3>
        <div className="text-note text-ink-meta mt-0.5 break-words">{detail}</div>
        <div className="mt-3 flex flex-wrap items-center gap-2">{children}</div>
      </div>
    </li>
  );
}
