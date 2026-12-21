"use client";

import { useState } from "react";

import { cn } from "@/lib/cn";

/**
 * An error's text as machine text (KAN-1010): monospace, cut to one line,
 * and the whole of it on a click, which a keyboard reaches too. Errors are
 * long and unbroken (URLs, stack lines), and wrapped in the body face they
 * broke mid-URL ("boards-" over "api.example.com"), which read as a broken
 * page. A `title` would show the rest to a mouse only.
 */
export function ErrorText({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  return (
    <button
      type="button"
      aria-expanded={open}
      onClick={() => setOpen(!open)}
      className={cn(
        "text-note text-ink-muted hover:text-ink focus-visible:ring-brand-ring mt-1 block w-full rounded-xs text-left font-mono focus-visible:ring-2 focus-visible:outline-none",
        open ? "[overflow-wrap:anywhere] whitespace-pre-wrap" : "truncate",
      )}
    >
      {text}
    </button>
  );
}
