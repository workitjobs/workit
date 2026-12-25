"use client";

import { ChevronRightIcon } from "@/components/icons";

import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/shadcn/dialog";
import { Badge } from "@/components/ui/badge";

/** One answer the application went out with: `ai` when WorkIt wrote it. */
export type SentAnswer = { question: string; answer: string | string[]; ai: boolean };

/**
 * The answers an application went out with, as one row that counts them and
 * opens them in a dialog (KAN-1162): written answers run to paragraphs, and
 * in the right column a dozen of them buried the page.
 */
export function SentAnswersRow({ answers, company }: { answers: SentAnswer[]; company: string }) {
  const written = answers.filter((answer) => answer.ai).length;
  return (
    <Dialog>
      <DialogTrigger
        render={
          <button
            type="button"
            className="group hit-area focus-visible:ring-brand-ring rounded-control relative flex w-full cursor-pointer items-center justify-between gap-3 text-left focus-visible:ring-2 focus-visible:outline-none"
          >
            <span className="min-w-0">
              <span className="text-body text-ink group-hover:text-brand block font-medium transition-colors duration-150">
                {answers.length} {answers.length === 1 ? "Answer" : "Answers"}
              </span>
              {written > 0 && (
                <span className="text-note text-ink-meta block">{written} written by AI</span>
              )}
            </span>
            <ChevronRightIcon className="text-ink size-4 shrink-0" />
          </button>
        }
      />
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Your Answers</DialogTitle>
          <DialogDescription>What you sent {company} on its application form.</DialogDescription>
        </DialogHeader>
        <DialogBody>
          <dl className="divide-border-subtle flex flex-col divide-y">
            {answers.map((a, n) => (
              <div key={n} className="py-3 first:pt-0 last:pb-0">
                <dt className="text-body text-ink font-medium">{a.question}</dt>
                <dd className="text-body text-ink-muted mt-0.5 break-words whitespace-pre-line">
                  {Array.isArray(a.answer) ? a.answer.join("; ") : a.answer}
                </dd>
                {a.ai && (
                  <dd className="mt-1">
                    <Badge tone="neutral">Written by AI</Badge>
                  </dd>
                )}
              </div>
            ))}
          </dl>
        </DialogBody>
      </DialogContent>
    </Dialog>
  );
}
