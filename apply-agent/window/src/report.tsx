// Report a problem (D26, design doc W5): with one Application, on its to-do card, its "Didn't go through" row and its
// Applied row (Report); with no Application, in Settings (settings.tsx, the same ReportForm). The student says what
// went wrong; Review Report lists what goes to WorkIt (app_window.Bridge.review_report with the Application's id) and
// Send Report sends that same report (send_report with the same id, which refuses one another form reviewed since).
// Nothing goes without both presses.
import { useState } from "react";

import type { App } from "./bridge.ts";
import { Button, Select, cx } from "./ui.tsx";
import type { Job } from "./view.ts";

const NOTE_MAX = 2000; // apply.report.NOTE_MAX

// What a report's file holds, in plain words (apply.report's TEXT_FILES and SCREENSHOTS). Review Report names each part
// by its file ("answers.json (4 KB)"); the student reads what it holds. A file not named here shows as it came.
const FILE_WORDS: Record<string, string> = {
  "answers.json": "The answers we filled in",
  "essays.md": "The essays we wrote",
  "verification.json": "The check against your WorkIt profile",
  "asks.json": "What we asked WorkIt AI about the form",
  "page.html": "The form page's code",
  "form.png": "A picture of the form",
  "after-submit.png": "A picture of the page after you submitted",
};
const inWords = (part: string) =>
  part.replace(/^(\S+\.(?:json|md|html|png)) \((.+)\)$/, (whole, file: string, size: string) => (FILE_WORDS[file] ? `${FILE_WORDS[file]} (${size})` : whole));

// The app's window has the methods and the categories; a Developer checkout's served one has neither.
export const canReport = (app: App) => !!window.REPORT_CATEGORIES && !!app.review_report && !!app.send_report;

export function Report({ job, app, at = "mt-1" }: { job: Job; app: App; at?: string }) {
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState("");
  const id = job.source.application_id;
  if (!id || !canReport(app)) return null; // only an Application this computer has (its id)
  return (
    <>
      {!open && (
        <div className={at}>
          <Button tone="quiet" size="sm" className="-ml-3" onClick={() => (setOpen(true), setSent(""))}>
            Report a problem
          </Button>
          {sent && (
            <p role="status" className="mt-1 text-ink-meta">
              {sent}
            </p>
          )}
        </div>
      )}
      <ReportForm id={id} label={`Report a problem with ${job.company}`} app={app} open={open} at={at} close={(said = "") => (setOpen(false), setSent(said))} />
    </>
  );
}

// The form itself, `id` "" for no Application. It keeps what is typed while it is closed; `close` hears what WorkIt
// said of a report sent.
export function ReportForm({ id, label, app, open, close, at }: { id: string; label: string; app: App; open: boolean; close: (said?: string) => void; at: string }) {
  const [category, setCategory] = useState(id ? "form" : "app");
  const [note, setNote] = useState("");
  const [contact, setContact] = useState(false);
  const [include, setInclude] = useState(true);
  const [parts, setParts] = useState<string[] | null>(null); // what Review Report showed: Send Report sends it
  const [line, setLine] = useState("");
  const [busy, setBusy] = useState(false);
  if (!open) return null;
  const edit = (change: () => void) => (change(), setParts(null)); // a changed answer: Review Report again
  const act = async (call: () => Promise<void>) => {
    setBusy(true);
    setLine("");
    await call().catch((e: Error) => setLine(e.message));
    setBusy(false);
  };
  const review = () => act(async () => setParts((await app.review_report!(category, note, contact, id, include)).parts));
  const send = () =>
    act(async () => {
      const { said } = await app.send_report!(id);
      setNote(""), setParts(null), close(said);
    });
  return (
    // Held still while a press is answered, so the report kept is never one of answers changed since.
    <fieldset disabled={busy} aria-label={label} className={cx(at, "grid gap-2.5 rounded-card border border-border bg-surface p-4")}>
      <label className="grid gap-1">
        What is it about
        <Select value={category} onChange={(e) => edit(() => setCategory(e.target.value))}>
          {Object.entries(window.REPORT_CATEGORIES ?? {}).map(([key, words]) => (
            <option key={key} value={key}>
              {words}
            </option>
          ))}
        </Select>
      </label>
      <label className="grid gap-1">
        What happened
        <textarea
          autoFocus
          rows={3}
          maxLength={NOTE_MAX}
          value={note}
          onChange={(e) => edit(() => setNote(e.target.value))}
          className="resize-y rounded-control border border-border-surface bg-panel p-2.5 text-body outline-none focus:border-brand"
        />
      </label>
      {id && (
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={include} onChange={() => edit(() => setInclude(!include))} className="size-4 accent-brand" />
          Include what we filled in and the log, so the team can see what went wrong
        </label>
      )}
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={contact} onChange={() => edit(() => setContact(!contact))} className="size-4 accent-brand" />
        WorkIt may email me about this
      </label>
      {parts && (
        <div>
          <p className="font-semibold">What goes to WorkIt, and nothing else:</p>
          <ul className="mt-1 list-disc pl-5 text-ink-muted">
            {parts.map((part) => (
              <li key={part}>{inWords(part)}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="flex gap-2">
        {parts ? (
          <Button tone="primary" onClick={send}>
            Send Report
          </Button>
        ) : (
          <Button tone="primary" disabled={!note.trim()} onClick={review}>
            Review Report
          </Button>
        )}
        <Button tone="quiet" onClick={() => (setParts(null), setLine(""), close())}>
          Cancel
        </Button>
      </div>
      {line && <p role="alert">{line}</p>}
    </fieldset>
  );
}
