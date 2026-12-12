"use client";

import { useState } from "react";

import { Tip } from "@/components/ui/tip";

/**
 * A student's account id, the first eight characters of it: the whole id is
 * its tooltip, and a press copies it, so an admin can find the student who
 * reported a problem. The whole id in the cell made Resume Reading's table
 * 200px wider than its card. AI Usage's Accounts table draws it too.
 */
export function AccountId({ id }: { id: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Tip label={`Copy ${id}`}>
      <button
        type="button"
        aria-label={`Copy account ID ${id}`}
        onClick={async () => {
          await navigator.clipboard.writeText(id);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
        className="text-ink-muted hover:text-ink focus-visible:ring-brand-ring rounded-xs tabular-nums focus-visible:ring-2 focus-visible:outline-none"
      >
        {/* The same width in both states, so the row holds still. */}
        <span aria-live="polite">{copied ? "Copied  " : id.slice(0, 8)}</span>
      </button>
    </Tip>
  );
}
