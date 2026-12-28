import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

import { isWritten, type SentAnswer } from "./written";

/**
 * Every question the form asked, each with its answer right under it (the
 * user's call, 2026-12-25), in `questionsOf`'s order (./written.ts). The
 * short ones were behind See All in a dialog, so a student read the form in
 * two places.
 *
 * What the student wrote takes the whole row. A name or a Yes shares one
 * with the next where there is room: alone, each left most of its row empty
 * and pushed the form to three screens.
 */
export function SentAnswers({ answers }: { answers: SentAnswer[] }) {
  return (
    // Each cell draws the rule above it; the box cuts the first row's.
    <div className="@container -mb-3.5 overflow-hidden">
      <dl className="-mt-px grid gap-x-8 @xl:grid-cols-2">
        {answers.map((a, n) => (
          <div
            key={n}
            className={cn(
              "border-border-subtle min-w-0 border-t py-3.5",
              isWritten(a) && "col-span-full",
            )}
          >
            <dt className="text-body text-ink font-medium break-words">{a.question}</dt>
            <dd className="text-body text-ink-muted mt-1 max-w-[46rem] break-words whitespace-pre-line">
              {Array.isArray(a.answer) ? a.answer.join("; ") : a.answer}
            </dd>
            {a.ai && (
              <dd className="mt-1.5">
                <Badge tone="neutral">Written by AI</Badge>
              </dd>
            )}
          </div>
        ))}
      </dl>
    </div>
  );
}
