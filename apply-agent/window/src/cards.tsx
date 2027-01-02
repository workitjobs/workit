// The one card the student acts on: the to-do at the top of the pile.
import { ArrowSquareOutIcon, CaretDownIcon, CheckIcon, CursorClickIcon, InfoIcon, UploadSimpleIcon, WarningIcon } from "@phosphor-icons/react";
import { createContext, type ReactNode, type RefObject, use, useEffect, useRef, useState } from "react";

import type { Filled } from "./apply.ts";
import type { App, Bridge, Upload } from "./bridge.ts";
import { Report } from "./report.tsx";
import { said } from "./words.ts";
import { Button, Logo, Select, cx, pressed } from "./ui.tsx";
import { type Asked, autoLeft, FIX_IN_FORM, HANDOFF, isHeld, MAYBE_SENT, SENT_ANYWAY, WAITING_IN_CHROME, type Group, type Job, type Sent, AI_OFF, answerOf, asking, checks, clip, fileIn, filledIn, openLabel, reuse, SAVED, sourceOf, UNTAKEN, sends, submitNotes, toCheck, wantedFields } from "./view.ts";

// `look` opens a form's live view (live.tsx), in a window that has one: Fix here, over a form held for the student.
type Props = { job: Job; bridge: Bridge; app: App; at: number; of: number; skip?: () => void; look?: (job: Job) => void; fail: (message: string) => void };

export function TodoCard(props: Props) {
  const { job, at, of, skip } = props;
  return (
    <div key={job.key} className="rise overflow-clip rounded-shell border border-border bg-panel shadow-lift">
      <div className="flex items-center gap-3 px-6 pt-5">
        <Logo company={job.company} src={job.source} />
        <div className="min-w-0">
          <div className="font-semibold">{job.company}</div>
          <div className="truncate text-detail text-ink-meta">{job.role}</div>
        </div>
        {of > 1 && (
          <div className="ml-auto flex items-center gap-1 text-detail text-ink-meta">
            {at + 1} of {of}
            <Button tone="quiet" size="sm" onClick={skip}>
              Skip for now
            </Button>
          </div>
        )}
      </div>
      <div className="px-6 pt-5 pb-6">
        <Body {...props} />
        {job.held && job.worker !== undefined && !job.source.submitting && !job.source.sending && <LetGo key={job.key} {...props} />}
        <Report key={job.key} job={job} app={props.app} at="mt-5" />
      </div>
    </div>
  );
}

function Body(props: Props) {
  const { job } = props;
  const site = job.source.system;
  switch (job.ask) {
    case "question":
      return <Question key={job.key} {...props} />;
    case "approve":
      return <Approve {...props} />;
    case "submit":
      return <Submit {...props} />;
    case "sign-in":
      return (
        <Open title={`Sign in to ${site ?? job.company}`} button="Open sign-in page" note={`You only do this once. We'll remember it for every ${site ?? "job on this site"}${site ? " job" : ""}.`} chrome="first" {...props}>
          {job.company} needs an account before you can apply. {HANDOFF["sign-in"]}
        </Open>
      );
    case "code":
      return (
        <>
          <Open title="Type the code they emailed you" button="Open the form" {...props}>
            {HANDOFF.code}
          </Open>
          {job.held && job.worker !== undefined && <EnterCode {...props} />}
        </>
      );
    case "captcha":
      return (
        <Open title="Show you're not a robot" button="Open the form" note="We carry on by ourselves once it's done." chrome="only" {...props}>
          The form has a captcha. Only you can do it. {HANDOFF.captcha}
        </Open>
      );
    case "check":
      return <Check {...props} />;
    default: {
      const wanted = wantedFields(job.source.why);
      return (
        <Open title="Finish this one yourself" button="Open the form" {...props}>
          {wanted.length ? `${site ?? "The site"} won't go on until you fill in:` : HANDOFF.finish}
          {wanted.length > 0 && (
            <>
              <ul className="mt-2 list-disc pl-5">
                {wanted.map((field) => (
                  <li key={field}>{field}</li>
                ))}
              </ul>
              <span className="mt-2 block">{HANDOFF.fields}</span>
            </>
          )}
        </Open>
      );
    }
  }
}

// True while the focus is in the to-do card (app.tsx's Home keeps it). A title that mounts while it is true, with the
// focus fallen to the page because the button that had it went with the step, takes the focus: a keyboard user goes on
// from the next step (the next question, the next to-do), not from the top of the page.
export const FocusFollows = createContext<RefObject<boolean> | null>(null);

function Title({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLHeadingElement>(null);
  const follows = use(FocusFollows);
  useEffect(() => {
    if (follows?.current && (!document.activeElement || document.activeElement === document.body)) ref.current?.focus();
  }, [follows]);
  return (
    <h2 ref={ref} tabIndex={-1} className="text-title outline-none">
      {children}
    </h2>
  );
}

// A card's press: which one is running (its button says so, "Saving…"), and why the last one was refused. The refusal
// shows under the buttons that made it (`Refused`), where the eye already is; one that comes back once its card has
// gone goes to the window's toast, so none is lost. `keep`: the press waits on Apply's next state (an answer saved, a
// form submitting), so it stays running once it is answered, until that state takes the card or its step away.
function usePress(fail: (message: string) => void) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const here = useRef(true);
  useEffect(() => {
    here.current = true;
    return () => void (here.current = false);
  }, []);
  const press = async (what: string, act: () => Promise<unknown>, keep = true) => {
    setBusy(what);
    setError("");
    try {
      await act();
      if (!keep && here.current) setBusy("");
      return true;
    } catch (e) {
      const message = (e as Error).message;
      if (here.current) (setError(message), setBusy(""));
      else fail(message);
      return false;
    }
  };
  return { busy, error, setError, press };
}

const Refused = ({ error }: { error: string }) =>
  error ? (
    <p role="alert" className="mt-2 text-detail text-danger">
      {error}
    </p>
  ) : null;

const Note = ({ children }: { children: ReactNode }) => <p className="mt-3 text-detail text-ink-meta">{children}</p>;

const IN_CHROME = "Open in Chrome";
const canLook = ({ job, look }: Props) => !!look && !!job.held && job.worker !== undefined;
// A form checked with nothing left to fix is the student's to look over before it goes, not to fix.
export const REVIEW = "Review form";
const FixHere = ({ job, look, tone, label = "Fix here" }: Props & { tone: "primary" | "secondary"; label?: string }) => (
  <Button tone={tone} size="lg" onClick={() => look!(job)}>
    <CursorClickIcon className="size-4" /> {label}
  </Button>
);

// The student's way into a form held for them: Fix here, in this window (KAN-855), or its Chrome window. A sign-in wants
// Chrome first (its saved passwords, Google's own page), and a captcha takes no relayed click, so it is Chrome's only.
// Once Chrome is opened, the card says it waits for the student there: the window can't see Chrome's focus, so this is
// what it knows (the student opened it, and the job is still theirs).
type Chrome = { chrome?: "first" | "only" };
function OpenForm({ label, chrome, ...props }: Props & Chrome & { label: string }) {
  const [opened, setOpened] = useState(false);
  const { busy, error, press } = usePress(props.fail);
  const here = chrome !== "only" && canLook(props);
  const { job, bridge } = props;
  const open = () => {
    setOpened(true);
    if (job.worker !== undefined) press("open", () => bridge.open(job.worker!), false).then((ok) => ok || setOpened(false));
  };
  const inChrome = (
    <Button tone={here && !chrome ? "secondary" : "primary"} size="lg" disabled={!!busy} onClick={open}>
      {here && !chrome ? IN_CHROME : label}
      <ArrowSquareOutIcon className="size-4" />
    </Button>
  );
  return (
    <>
      <div className="mt-5 flex flex-wrap gap-2.5">
        {chrome && inChrome}
        {here && <FixHere tone={chrome ? "secondary" : "primary"} {...props} />}
        {!chrome && inChrome}
      </div>
      <Refused error={error} />
      {opened && (
        <p role="status" className="mt-3 animate-pulse text-ink-meta">
          {WAITING_IN_CHROME}
        </p>
      )}
    </>
  );
}

function Open({ title, button, note, children, ...props }: Props & Chrome & { title: string; button: string; note?: string; children: ReactNode }) {
  return (
    <>
      <Title>{title}</Title>
      <div className="mt-1 text-ink-meta">{children}</div>
      <OpenForm label={button} {...props} />
      {note && <Note>{note}</Note>}
    </>
  );
}

export const CODE_LABEL = "Paste the code from your email";
export const ENTERING_CODE = "Entering the code and submitting. We'll mark it applied once the job site confirms it.";

// The emailed code (Greenhouse's eight case-sensitive characters), typed for the student: Apply puts one character
// in each box, reads them back and presses Submit, once.
function EnterCode({ job, bridge, fail }: Props) {
  const s = job.source;
  const [code, setCode] = useState("");
  const { busy, error, press } = usePress(fail);
  if (s.coding || (busy && !s.code_said))
    return (
      <p role="status" className="mt-5 animate-pulse font-medium text-ink-muted">
        {ENTERING_CODE}
      </p>
    );
  const given = code.replace(/\s+/g, "");
  const send = () => press("send", () => bridge.code(`tile-${job.worker}`, given));
  return (
    <form className="mt-5" onSubmit={(e) => (e.preventDefault(), given && send())}>
      <label htmlFor={`code-${job.key}`} className="font-medium">
        {CODE_LABEL}
      </label>
      {s.code_said && (
        <p role="alert" className="mt-2 flex items-start gap-2.5 rounded-card bg-warning-tint px-3.5 py-2.5 text-ink-muted">
          <WarningIcon weight="fill" className="mt-0.5 size-4 shrink-0 text-warning-deep" />
          {said(s.code_said)}
        </p>
      )}
      <div className="mt-2 flex flex-wrap gap-2.5">
        <input id={`code-${job.key}`} value={code} onChange={(e) => setCode(e.target.value)} autoComplete="one-time-code" spellCheck={false} autoCapitalize="off" className="h-11 min-w-0 flex-1 rounded-card border border-border bg-panel px-3 font-mono tracking-widest" />
        <Button tone="primary" size="lg" type="submit" disabled={!given}>
          Submit with this code
        </Button>
      </div>
      <Refused error={error} />
    </form>
  );
}

// A job's questions, one at a time: once one is answered the next shows at once, before Apply's next state drops it.
function Question(props: Props) {
  const [done, setDone] = useState<string[]>([]);
  const asked = asking(props.job.source, done);
  if (!asked) return <Title>{SAVED}</Title>;
  return <Ask key={asked.question} asked={asked} answered={() => setDone([...done, asked.question])} {...props} />;
}

// A file from this Mac, as /answer's file field takes it: its name and its bytes in base64.
const upload = (file: File) =>
  new Promise<Upload>((done, fail) => {
    const reader = new FileReader();
    reader.onload = () => done({ name: file.name, data: String(reader.result).split(",")[1] ?? "" });
    reader.onerror = () => fail(new Error(`Couldn't read ${file.name}.`));
    reader.readAsDataURL(file);
  });

export const uploads = (files: FileList | null) => Promise.all([...(files ?? [])].map(upload));

// The answer box grows a row for each line the student starts (Shift+Enter), up to this many, then scrolls. Where
// the web view knows `field-sizing`, the box takes its text's height instead, wrapped lines too, up to its `max-h`.
const ANSWER_ROWS = 8;

const pickClass = "hover:border-brand hover:bg-brand-tint hover:text-brand-ink";
const picked = "border-brand bg-brand-tint text-brand-ink";

// A choice is picked, then saved: a click (or 1 to 9) picks, Save (or Enter) sends; in the answer box Shift+Enter starts
// a new line (`sends`). Nothing goes on one click, since an answer goes into every application that asks, and a slip
// of the mouse would send the wrong one.
function Ask(props: Props & { asked: Asked; answered: () => void }) {
  const { job, bridge, fail, asked, answered } = props;
  const { question, form, options } = asked;
  const [text, setText] = useState(asked.planned);
  const [picks, setPicks] = useState<string[]>([]);
  const { busy, error, setError, press } = usePress(fail);
  const file = useRef<HTMLInputElement>(null);
  const send = (answer: string | Upload, how: "save" | "skip" | "attach" = "save") =>
    press(how, () => bridge.answer(job.id!, question, answer)).then((ok) => ok && answered());
  const save = () => {
    if (busy) return;
    if (form === "text") return text.trim() && send(text.trim());
    if (form === "file") return file.current?.click();
    const answer = answerOf(asked, picks);
    if (answer) send(answer);
  };
  const pick = (option: string) => {
    if (busy) return;
    setError("");
    setPicks(form === "checks" ? (picks.includes(option) ? picks.filter((p) => p !== option) : [...picks, option]) : [option]);
  };
  const keys = useRef({ pick, save });
  keys.current = { pick, save };
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      const key = pressed(e, form === "dropdown" ? 0 : options.length); // a dropdown shows no numbers to press
      if (key === "save") (e.preventDefault(), keys.current.save());
      else if (key && key !== "skip") keys.current.pick(options[key.pick]);
    };
    window.addEventListener("keydown", down);
    return () => window.removeEventListener("keydown", down);
  }, [options, form]);
  const skip = asked.optional && (
    <Button tone="quiet" size="lg" disabled={!!busy} onClick={() => send("", "skip")}>
      {busy === "skip" ? "Skipping…" : "Skip"}
    </Button>
  );
  const saveButton = (
    <Button tone="primary" size="lg" type={form === "text" ? "submit" : "button"} disabled={!!busy || (form === "text" ? !text.trim() : !picks.length)} onClick={form === "text" ? undefined : save}>
      {busy === "save" ? "Saving…" : "Save"}
    </Button>
  );
  // The option's key (1 to 9), on each choice, so the shortcut is seen where it works. Hidden from a screen reader,
  // which names the choice by its words.
  const key = (i: number) =>
    i < 9 && (
      <kbd aria-hidden className="w-4 font-sans text-detail text-ink-meta">
        {i + 1}
      </kbd>
    );
  return (
    <>
      <Title>{question}</Title>
      {asked.untaken && (
        <p role="status" className="mt-2 flex items-start gap-2.5 rounded-card bg-warning-tint px-3.5 py-2.5 text-ink-muted">
          <WarningIcon weight="fill" className="mt-0.5 size-4 shrink-0 text-warning-deep" />
          {UNTAKEN}
        </p>
      )}
      {asked.optional && <p className="mt-1 text-ink-meta">Optional. Skip it and the form leaves it blank.</p>}
      {form === "buttons" && (
        <div className="mt-5 grid gap-2.5" style={{ gridTemplateColumns: `repeat(${options.length}, 1fr)` }}>
          {options.map((option, i) => (
            <Button key={option} size="lg" aria-pressed={picks.includes(option)} disabled={!!busy} onClick={() => pick(option)} className={cx("h-12", picks.includes(option) ? picked : pickClass)}>
              {key(i)}
              {option}
            </Button>
          ))}
        </div>
      )}
      {form === "dropdown" && (
        <div className="mt-5 grid">
          <Select aria-label={question} value={picks[0] ?? ""} disabled={!!busy} onChange={(e) => pick(e.target.value)} className="h-11 w-full text-body">
            <option value="" disabled>
              Select an answer
            </option>
            {options.map((option) => (
              // Its own value: with none, the browser gives the text with its spaces collapsed, which matches no option.
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </Select>
        </div>
      )}
      {form === "checks" && (
        <div className="mt-5 grid gap-1.5">
          {options.map((option, i) => (
            <label key={option} className="flex cursor-pointer items-center gap-3 rounded-control border border-border-surface px-3.5 py-2.5 hover:bg-hover">
              <input type="checkbox" checked={picks.includes(option)} disabled={!!busy} onChange={() => pick(option)} className="size-4.5 accent-brand" />
              <span className="flex-1">{option}</span>
              {key(i)}
            </label>
          ))}
        </div>
      )}
      {(form === "buttons" || form === "dropdown" || form === "checks") && (
        <div className="mt-4 flex gap-2">
          {saveButton}
          {skip}
        </div>
      )}
      {form === "file" && (
        <>
          <div className="mt-5 flex gap-2">
            <Button tone="primary" size="lg" disabled={!!busy} onClick={() => file.current?.click()}>
              <UploadSimpleIcon className="size-4" /> {busy === "attach" ? "Attaching…" : "Choose a file"}
            </Button>
            {skip}
          </div>
          <input
            ref={file}
            type="file"
            hidden
            accept=".pdf,.doc,.docx,.txt,.rtf"
            onChange={(e) => {
              const chosen = e.target.files?.[0];
              e.target.value = "";
              if (chosen) upload(chosen).then((u) => send(u, "attach"), (err: Error) => setError(err.message));
            }}
          />
        </>
      )}
      {form === "text" && (
        <form
          className="mt-5 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            save();
          }}
        >
          <textarea
            autoFocus
            value={text}
            readOnly={!!busy}
            rows={Math.min(text.split("\n").length, ANSWER_ROWS)}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => sends({ key: e.key, shiftKey: e.shiftKey, isComposing: e.nativeEvent.isComposing, keyCode: e.keyCode }) && (e.preventDefault(), save())}
            placeholder="Type your answer"
            aria-label={question}
            className="field-sizing-content max-h-52 min-h-11 flex-1 resize-none rounded-control border border-border-surface bg-panel px-3.5 py-2.5 text-body outline-none focus:border-brand focus:ring-1 focus:ring-brand"
          />
          {saveButton}
          {skip}
        </form>
      )}
      <Refused error={error} />
      <Note>{form === "file" ? "PDF, Word, text or RTF. We attach it to this application only." : reuse(question, job.source.only_here)}</Note>
    </>
  );
}

function Approve(props: Props) {
  const { job, bridge, fail } = props;
  const essays = job.source.essays ?? [];
  const [texts, setTexts] = useState(essays.map((e) => e.text));
  const [editing, setEditing] = useState(false);
  const { busy, error, press } = usePress(fail);
  const approve = () => press("save", () => bridge.approve(job.id!, editing ? texts : undefined));
  return (
    <>
      <Title>Does this sound like you?</Title>
      <p className="mt-1 text-ink-meta">We wrote this answer from your profile. Change anything you like.</p>
      {essays.map((essay, i) => (
        <div key={essay.question} className="mt-4">
          <div className="mb-1.5 font-semibold">{essay.question}</div>
          {editing ? (
            <textarea
              autoFocus={i === 0}
              readOnly={!!busy}
              value={texts[i]}
              onChange={(e) => setTexts(texts.map((t, j) => (j === i ? e.target.value : t)))}
              rows={5}
              className="w-full resize-y rounded-card border border-border-surface p-3 text-body leading-6 outline-none focus:border-brand"
            />
          ) : (
            <p className="rounded-card bg-surface p-3.5 text-body leading-6 text-ink-muted">{texts[i]}</p>
          )}
        </div>
      ))}
      <div className="mt-5 flex gap-2.5">
        <Button tone="primary" size="lg" disabled={!!busy} onClick={approve}>
          {busy ? "Saving…" : editing ? "Save and use it" : "Yes, use it"}
        </Button>
        {!editing && (
          <Button size="lg" disabled={!!busy} onClick={() => setEditing(true)}>
            Edit
          </Button>
        )}
      </div>
      <Refused error={error} />
    </>
  );
}

// The Review card (ADR 0006): what was checked, the answers worth a look first, then the decision.
function Submit(props: Props) {
  const s = props.job.source;
  return (
    <>
      <Title>Ready to submit</Title>
      <ul className="mt-3 grid gap-2">
        {checks(s).map((line) => (
          <li key={line} className="flex items-center gap-2.5 text-ink-muted">
            <span className="grid size-4.5 place-items-center rounded-full bg-positive-tint text-positive-ink">
              <CheckIcon weight="bold" className="size-3" />
            </span>
            {line}
          </li>
        ))}
      </ul>
      {submitNotes(s).map((line) => (
        <InfoLine key={line}>{line}</InfoLine>
      ))}
      <WhatWeFilled {...props} />
      <Decide {...props} />
    </>
  );
}

// A line the student should read before Submit, with an info mark: the Submit card's notes, and the Check card's word
// that WorkIt AI was off (KAN-977), since that card has Submit too.
function InfoLine({ children }: { children: ReactNode }) {
  return (
    <p className="mt-2 flex items-start gap-2.5 text-ink-muted">
      <span className="mt-0.5 grid size-4.5 shrink-0 place-items-center rounded-full bg-brand-tint text-brand-ink">
        <InfoIcon weight="bold" className="size-3" />
      </span>
      {children}
    </p>
  );
}

export const SUBMITTING = "Submitting. We'll mark it applied once the job site confirms it.";
export const SEND_ANYWAY_ASK = "Send it with the flagged answers as they are? It can't be undone.";
export const WE_SUBMIT = "We press Submit for you, once. Or open the form and submit it yourself.";

// Approve and submit, and Fix here. On a form with something to check, fixing comes first and submitting it
// as it is comes second. A form not held open (an earlier run's) can only be opened.
function Decide({ fix, ...props }: Props & { fix?: boolean }) {
  const { job, bridge, fail } = props;
  const s = job.source;
  const [anyway, setAnyway] = useState(false);
  const { busy, error, press } = usePress(fail);
  if (!job.held || job.worker === undefined) return <OpenForm label={fix ? "Open the form" : "Open form to submit"} {...props} />;
  if (s.submitting || (busy === "submit" && !s.submit_said))
    return (
      <p role="status" className="mt-5 animate-pulse font-medium text-ink-muted">
        {SUBMITTING}
      </p>
    );
  const submit = (override?: string) => {
    setAnyway(false);
    press("submit", () => bridge.submit(`tile-${job.worker}`, override));
  };
  const open = () => press("open", () => bridge.open(job.worker!), false);
  if (s.auto_at) return <Countdown {...props} when={s.auto_at} submit={() => submit()} refused={error} />;
  // The decision stays in sight: it sticks to the window's foot while the answers above it scroll by.
  return (
    <div className="sticky bottom-0 z-[1] -mx-6 mt-1 border-t border-border bg-panel/95 px-6 pb-3 backdrop-blur">
      {s.submit_said && (
        <p role="alert" className="mt-4 flex items-start gap-2.5 rounded-card bg-warning-tint px-3.5 py-2.5 text-ink-muted">
          <WarningIcon weight="fill" className="mt-0.5 size-4 shrink-0 text-warning-deep" />
          {said(s.submit_said)}
        </p>
      )}
      {isHeld(s.submit_said) && (
        <div className="mt-3 flex flex-wrap items-center gap-2.5">
          {anyway ? (
            <>
              <span className="text-ink-muted">{SEND_ANYWAY_ASK}</span>
              <Button tone="primary" onClick={() => submit(SENT_ANYWAY)}>
                Yes, send it
              </Button>
              <Button tone="quiet" onClick={() => setAnyway(false)}>
                Keep it held
              </Button>
            </>
          ) : (
            <Button tone="secondary" onClick={() => setAnyway(true)}>
              Send anyway
            </Button>
          )}
        </div>
      )}
      <div className="mt-4 flex flex-wrap gap-2.5">
        <Button tone={fix ? "secondary" : "primary"} size="lg" onClick={() => submit()}>
          {fix ? "Submit as it is" : "Approve and submit"}
        </Button>
        {canLook(props) && <FixHere {...props} tone={fix ? "primary" : "secondary"} label={fix ? undefined : REVIEW} />}
        <Button tone={canLook(props) || !fix ? "secondary" : "primary"} size="lg" disabled={!!busy} onClick={open}>
          {canLook(props) ? IN_CHROME : "Fix in the form"}
          <ArrowSquareOutIcon className="size-4" />
        </Button>
      </div>
      <Refused error={error} />
      <Note>{s.auto_said ? `${said(s.auto_said)} ${WE_SUBMIT}` : WE_SUBMIT}</Note>
    </div>
  );
}

// Auto-submit (ADR 0006, a Developer checkout's policy): Apply presses Submit by itself when the wait is over, unless
// the student cancels first, or submits it now.
// `refused`: why Submit now was refused (Decide's press).
function Countdown({ when, submit, refused, ...props }: Props & { when: number; submit: () => void; refused: string }) {
  const { job, bridge, fail } = props;
  const [now, setNow] = useState(Date.now);
  const { busy, error, press } = usePress(fail);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const cancel = () => press("cancel", () => bridge.cancelAuto(`tile-${job.worker}`));
  return (
    <div role="group" aria-label="Auto-submit" className="sticky bottom-0 z-[1] -mx-6 mt-1 border-t border-border bg-panel/95 px-6 pb-3 backdrop-blur">
      <p role="timer" className="mt-4 font-medium">
        We'll submit this in <span className="tabular-nums">{autoLeft(when, now)}</span> unless you cancel.
      </p>
      <div className="mt-3 flex flex-wrap gap-2.5">
        <Button tone="primary" size="lg" disabled={!!busy} onClick={cancel}>
          {busy ? "Cancelling…" : "Cancel"}
        </Button>
        <Button tone="secondary" size="lg" disabled={!!busy} onClick={submit}>
          Submit now
        </Button>
      </div>
      <Refused error={error || refused} />
      <Note>{AUTO_NOTE}</Note>
    </div>
  );
}

export const AUTO_NOTE = "It passed every check, with no Essay and nothing flagged. Cancel to review it yourself first.";

// Not applying to this one: asked once more, then its held form closes unsubmitted and its card goes (`let_go`).
function LetGo({ job, bridge, fail }: Props) {
  const [asking, setAsking] = useState(false);
  const { busy, error, press } = usePress(fail);
  const close = () => press("close", () => bridge.letGo(`tile-${job.worker}`));
  if (!asking)
    return (
      <Button tone="quiet" size="sm" className="mt-4 -ml-3" onClick={() => setAsking(true)}>
        Not applying to this one
      </Button>
    );
  return (
    <div role="group" aria-label="Not applying to this one" className="mt-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-ink-meta">{busy ? "Closing…" : job.source.maybe_sent ? MAYBE_SENT : "Close this form without applying? Nothing gets submitted."}</span>
        {!busy && (
          <>
            <Button size="sm" onClick={close}>
              Close it
            </Button>
            <Button tone="quiet" size="sm" onClick={() => setAsking(false)}>
              Keep it
            </Button>
          </>
        )}
      </div>
      <Refused error={error} />
    </div>
  );
}
// Opens a file the form was given (the cover letter WorkIt wrote, say) in the computer's own viewer: app_window.SHIM
// hands the link to Bridge.open, which opens only a file the tile or item lists.
function OpenFile({ file }: { file: Sent }) {
  return (
    <a href={file.link} target="_blank" rel="noreferrer" className="inline-flex shrink-0 items-center gap-1 text-label text-brand-ink hover:underline">
      {openLabel(file)}
      <ArrowSquareOutIcon className="size-3.5" />
    </a>
  );
}

// A form verifying found answers in that need the student: each one first, in plain words, and what to do.
function Check(props: Props) {
  const lines = toCheck(props.job.source);
  const n = lines.length;
  return (
    <>
      <Title>{n === 1 ? "Check one answer before you submit" : `Check ${n} answers before you submit`}</Title>
      <ul className="mt-3 grid gap-2">
        {lines.map((line) => {
          const file = fileIn(props.job.files, line);
          return (
            <li key={line} className="flex items-start gap-2.5 rounded-card bg-warning-tint px-3.5 py-2.5 text-ink-muted">
              <WarningIcon weight="fill" className="mt-0.5 size-4 shrink-0 text-warning-deep" />
              <span className="min-w-0 flex-1">{line}</span>
              {file && <OpenFile file={file} />}
            </li>
          );
        })}
      </ul>
      {props.job.source.no_ai && <InfoLine>{AI_OFF}</InfoLine>}
      <p className="mt-3 font-medium">{FIX_IN_FORM}</p>
      <WhatWeFilled {...props} />
      <Decide fix {...props} />
    </>
  );
}

// "What we filled": every answer on the form, the ones worth a glance first, in groups under what they are. Only the
// answers: where each came from is not the student's to sort through (the user's call, 2026-12-16), but for one that can
// end the application (view.ts' sourceOf). Open at first, so
// the student sees it before they submit; the rest of the answers are one press away, as a group of their own.
function WhatWeFilled({ job }: Props) {
  const { look, rest } = filledIn(job.source);
  const [open, setOpen] = useState(true);
  const [all, setAll] = useState(false);
  const count = look.reduce((n, g) => n + g.rows.length, 0) + rest.length;
  if (!count) return null;
  const groups: Group[] = all && rest.length ? [...look, { name: look.length ? "Other answers" : "", rows: rest }] : look;
  return (
    <section className="@container/filled mt-5 border-t border-border pt-4">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="flex w-full cursor-pointer items-center gap-2 rounded-control py-1.5 text-left">
        <span className="text-subtitle">What we filled</span>
        <span className="text-detail text-ink-meta">{count} answers</span>
        <CaretDownIcon className={cx("ml-auto size-4 text-ink-meta transition", !open && "-rotate-90")} />
      </button>
      {open && (
        <>
          {look.length > 0 && <p className="mt-1 text-ink-meta">Worth a look before you submit:</p>}
          {groups.map((group, i) => (
            <Answers key={`${i}-${group.name}`} group={group} files={job.files} />
          ))}
          {rest.length > 0 && (
            <Button tone="quiet" size="sm" className="mt-2 -ml-3" onClick={() => setAll(!all)}>
              {all ? "Show fewer" : `Show the other ${rest.length} answers`}
            </Button>
          )}
        </>
      )}
    </section>
  );
}

// One group of answers under its name, a hairline between each two, so the eye runs down the answers alone.
function Answers({ group, files }: { group: Group; files?: Sent[] }) {
  return (
    <div className="mt-4">
      {group.name && <h3 className="text-note font-semibold text-ink-meta">{group.name}</h3>}
      <dl className="mt-1 divide-y divide-border-subtle">
        {group.rows.map((row, i) => (
          <Answer key={i} row={row} files={files} />
        ))}
      </dl>
    </div>
  );
}

// One answer: the question in meta grey, the answer beside it in ink at 600, the column the student checks. A long one
// (an essay; one cut at a word gets Show more) runs under its question, at the body's weight, as prose reads best. An
// answer that is a file (kind or topic "file") gets the button that opens the very file the form was given.
function Answer({ row, files }: { row: Filled; files?: Sent[] }) {
  const [more, setMore] = useState(false);
  const short = clip(row.answer);
  const long = short.cut || row.answer.length > 80;
  const source = sourceOf(row);
  const file = row.kind === "file" || row.topic === "file" ? fileIn(files, `${row.question} ${row.answer}`) : undefined;
  return (
    <div className={cx("grid gap-x-6 gap-y-1 py-2.5", !long && "@xl/filled:grid-cols-5")}>
      <dt className="col-span-3 text-ink-meta">{row.question}</dt>
      <dd className="col-span-2 min-w-0">
        <p className={cx("text-ink", long ? "whitespace-pre-line" : "font-semibold break-words")}>{more ? row.answer : short.text}</p>
        {source && <p className={cx("text-detail", row.from === "guessed" ? "text-warning-deep" : "text-ink-meta")}>{source}</p>}
        {short.cut && (
          <Button type="button" tone="link" size="sm" className="-ml-3" onClick={() => setMore(!more)}>
            {more ? "Show less" : "Show more"}
          </Button>
        )}
        {file && (
          <div className="mt-0.5">
            <OpenFile file={file} />
          </div>
        )}
      </dd>
    </div>
  );
}
