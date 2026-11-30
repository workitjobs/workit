// The Answers page's parts, drawn as the website's Application Info is (frontend/src/app/(seeker)/auto-apply/info): its
// white card under one head (card-head.tsx), a question with its answer and glyph buttons, and the box that edits one.
// Text has the website's sizes in pixels, not its class names: a rem here is 14px, not 16px (theme.css), so its 14px
// body is this window's own size (no class), its 12px note is text-body, and its 16px title text-lg.
import type { Icon } from "@phosphor-icons/react";
import { useId, type ButtonHTMLAttributes, type FormEvent, type ReactNode } from "react";

import { Button } from "./ui.tsx";

// A card: its glyph on a grey tile, its title over a line on it, its own buttons at the end. What follows the head
// starts under the title, so the card has one left edge of text.
export function Card({ Icon, title, about, under, actions, children }: { Icon: Icon; title: string; about: ReactNode; under?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="rounded-card border border-border-surface bg-panel p-6 shadow-panel *:not-first:ml-13">
      <div className="flex items-start gap-3">
        <span aria-hidden className="grid size-10 shrink-0 place-items-center rounded-control bg-ink/5">
          <Icon className="size-5 text-ink-meta" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 id={id} className="text-lg/6 font-semibold">
            {title}
          </h2>
          <p className="mt-0.5 text-ink-meta">{about}</p>
          {under && <p className="mt-1.5 text-body text-ink-meta tabular-nums">{under}</p>}
        </div>
        {actions && <div className="flex h-10 shrink-0 items-center gap-2">{actions}</div>}
      </div>
      {children}
    </section>
  );
}

// A card's or a row's own button: a glyph, its whole name for a screen reader and its word on hover.
export function Action({ label, tip, children, ...props }: { label: string; tip: string; children: ReactNode } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      aria-label={label}
      title={tip}
      className="grid size-8 shrink-0 cursor-pointer place-items-center rounded-full text-ink transition hover:bg-hover hover:text-brand active:scale-90 [&_svg]:size-5"
      {...props}
    >
      {children}
    </button>
  );
}

export function Answers({ children }: { children: ReactNode }) {
  return <ul className="mt-5 divide-y divide-border border-t border-border">{children}</ul>;
}

// A question over its answer. Open, its box (`box`) takes the answer's place, under the question.
export function Answer({ question, answer, badge, actions, box }: { question: string; answer: string; badge?: string; actions?: ReactNode; box?: ReactNode }) {
  return (
    <li className="py-4 last:pb-0">
      <div className="flex items-start gap-4">
        <div className="min-w-0 flex-1 select-text">
          <p className="font-medium text-ink">{question}</p>
          {!box && <p className="mt-0.5 break-words whitespace-pre-line text-ink-muted">{answer}</p>}
          {badge && <span className="mt-2 inline-flex rounded-full bg-warning-tint px-2.5 py-0.5 text-body text-warning">{badge}</span>}
        </div>
        {actions && <div className="-mt-1.5 flex gap-1">{actions}</div>}
      </div>
      {box}
    </li>
  );
}

const FIELD =
  "w-full rounded-control border border-border-control bg-panel px-3.5 py-2.5 font-normal text-ink outline-none! hover:not-focus:border-ink-meta focus:border-brand focus:ring-1 focus:ring-brand";
const LABEL = "grid gap-1 font-medium text-ink-muted";

type BoxProps = {
  text: string;
  onText: (text: string) => void;
  question?: { value: string; onChange: (question: string) => void }; // Add's, which asks for the question too
  hint?: string;
  error: string;
  saving: boolean;
  onSave: (e: FormEvent) => void;
  onCancel: () => void;
};

export function AnswerBox({ text, onText, question, hint, error, saving, onSave, onCancel }: BoxProps) {
  return (
    <form onSubmit={onSave} className="mt-4 grid gap-4">
      {question && (
        <label className={LABEL}>
          Question
          <input autoFocus value={question.value} maxLength={2000} onChange={(e) => question.onChange(e.target.value)} className={FIELD} />
        </label>
      )}
      <label className={LABEL}>
        Answer
        <textarea
          autoFocus={!question}
          rows={3}
          maxLength={20000}
          value={text}
          onChange={(e) => onText(e.target.value)}
          onKeyDown={(e) => e.key === "Escape" && !saving && onCancel()}
          className={`${FIELD} resize-y`}
        />
        {hint && <span className="text-body font-normal text-ink-meta">{hint}</span>}
      </label>
      {error && (
        <p role="alert" className="text-body text-danger">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-3">
        <Button type="button" disabled={saving} onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" tone="primary" disabled={saving}>
          {saving ? "Saving…" : "Save"}
        </Button>
      </div>
    </form>
  );
}
