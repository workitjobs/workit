// The small forms of Job-Site Accounts (job-site-accounts.tsx) and Job-Site Sign-Up (sign-up.tsx), in a file of their
// own so the two never import each other.
import { useState } from "react";

import { Button } from "./ui.tsx";

// A password shown as dots: as long as any, so the dots tell nothing of its length.
export const DOTS = "••••••••••••";

// Lines to type and save: a password (hidden as typed, and never one the browser offers), an email, a link. The last
// sits beside the buttons. `close(said)` once it saved, or with nothing on Cancel; a refusal stays in the form. No Cancel
// (`cancel` false) for a form that stays open until it saves: the general job-site password's, while none is set.
type Field = { label: string; type: "password" | "email" | "url" };
const FILLS = { password: "new-password", email: "email", url: "url" } as const;
export function FieldsForm({ fields, hint, verb = "Save", cancel = true, save, close }: { fields: Field[]; hint: string; verb?: string; cancel?: boolean; save: (lines: string[]) => Promise<{ said: string }>; close: (said?: string) => void }) {
  const [lines, setLines] = useState(() => fields.map(() => ""));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const box = (field: Field, i: number) => (
    <input
      key={field.label}
      autoFocus={i === 0}
      type={field.type}
      value={lines[i]}
      readOnly={busy}
      onChange={(e) => setLines(lines.map((line, j) => (j === i ? e.target.value : line)))}
      autoComplete={FILLS[field.type]}
      spellCheck={false}
      aria-label={field.label}
      className="h-9 min-w-0 flex-1 rounded-control border border-border-surface bg-panel px-3 text-body outline-none focus:border-brand focus:ring-1 focus:ring-brand"
    />
  );
  return (
    <form
      className="mt-3 grid gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        setBusy(true);
        setError("");
        save(lines).then(
          (got) => close(got.said),
          (err: Error) => (setError(err.message), setBusy(false)),
        );
      }}
    >
      <p className="text-detail text-ink-meta">{hint}</p>
      {fields.slice(0, -1).map(box)}
      <div className="flex items-center gap-2">
        {box(fields[fields.length - 1], fields.length - 1)}
        <Button type="submit" tone="primary" size="sm" disabled={busy || lines.some((line) => !line)}>
          {busy ? "Saving…" : verb}
        </Button>
        {cancel && (
          <Button type="button" size="sm" disabled={busy} onClick={() => close()}>
            Cancel
          </Button>
        )}
      </div>
      {error && (
        <p role="alert" className="text-detail text-danger">
          {error}
        </p>
      )}
    </form>
  );
}
