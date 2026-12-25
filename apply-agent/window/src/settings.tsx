// Settings: a page of the window like its others, drawn from app_window.Bridge.settings_state. Each change saves as it
// is made, and the next Start uses it. Terms and Privacy open in place too; the website's own pages open in the
// student's browser (Bridge.open_legal).
import { ArrowSquareOutIcon, InfoIcon, WarningIcon } from "@phosphor-icons/react";
import { useEffect, useState, type ReactNode } from "react";

import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../../../frontend/src/shared-ui/dialog.tsx";
import { Switch as Toggle } from "../../../frontend/src/shared-ui/switch.tsx";
import { Tooltip, TooltipContent, TooltipTrigger } from "../../../frontend/src/shared-ui/tooltip.tsx";
import type { App, Legal, SettingsState } from "./bridge.ts";
import { canReport, ReportForm } from "./report.tsx";
import { Button, GLYPH, Select, cx } from "./ui.tsx";

const LINK = "-mr-3 inline-flex h-8 shrink-0 cursor-pointer items-center gap-1 rounded-control px-3 text-label font-semibold text-brand-ink hover:bg-brand-tint";

// The settings, kept by the window itself. Read once the app is there, and again as Settings opens or closes (`opened`).
export function useSettings(app: App, fail: (message: string) => void, opened: boolean) {
  const [state, setState] = useState<SettingsState | Error | null>(null);
  useEffect(() => {
    let live = true;
    app.settings_state?.().then(
      (got) => live && setState(got),
      (e: Error) => live && setState(e),
    );
    return () => void (live = false);
  }, [app, opened]);
  // Shown at once; one that wasn't saved goes back, it alone, and says so.
  const change = (next: Partial<SettingsState>, save: () => Promise<unknown> | undefined) => {
    const was = state as SettingsState;
    setState({ ...was, ...next });
    const back = Object.fromEntries(Object.keys(next).map((key) => [key, was[key as keyof SettingsState]]));
    save()?.catch((e: Error) => (setState((now) => (now instanceof Error || !now ? now : { ...now, ...back })), fail(e.message)));
  };
  return { state, change };
}
type Kept = ReturnType<typeof useSettings>;

export function Settings({ app, settings: { state, change }, fail }: { app: App; settings: Kept; fail: (message: string) => void }) {
  return (
    <>
      <h1 className="text-heading">Settings</h1>
      <p className="mt-1 text-body text-ink-meta">What you change here is used from the next Start.</p>
      {state === null && <p className="mt-8 animate-pulse text-ink-meta">Reading your settings…</p>}
      {state instanceof Error && (
        <p role="alert" className="mt-8 text-ink-meta">
          {state.message}
        </p>
      )}
      {state && !(state instanceof Error) && (
        <>
          <Section title="Applying">
            <Row label="Workers at once" id="workers" note="Each one is a full Chrome, about 0.5 to 1 GB of memory. Automatic fits this computer's memory.">
              <Select id="workers" value={state.workers} onChange={(e) => change({ workers: Number(e.target.value) }, () => app.set_workers?.(Number(e.target.value)))}>
                <option value={0}>Automatic ({state.automatic} for this computer)</option>
                {[1, 2, 3, 4].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </Select>
            </Row>
            <AutoSubmit app={app} state={state} change={change} />
            <CoverLetters app={app} fail={fail} />
          </Section>
          <Ticks app={app} state={state} change={change} />
          {state.claude && (
            <Section title="Claude (Developer)">
              <Row label="Write essays, cover letters and the final check with Opus 5.5" id="best" note="Off, they run on Sonnet: slower to use up your plan, a little weaker.">
                <Switch id="best" on={state.claude.best} set={(on) => change({ claude: { ...state.claude!, best: on } }, () => app.set_best_model?.(on))} />
              </Row>
              <div className="grid gap-1 px-4 py-3 text-detail text-ink-meta select-text">
                {state.claude.dropped && (
                  <p role="status" className="text-warning-deep">
                    {state.claude.dropped}
                  </p>
                )}
                <p>Claude signs in with {state.claude.login}.</p>
                <p>
                  To use another subscription, run <code>claude setup-token</code>, then <code>uv run apply claude-token</code> and paste the token. <code>uv run apply claude-token --forget</code> goes back
                  to your claude login.
                </p>
              </div>
            </Section>
          )}
          {canReport(app) && <Problem app={app} />}
          <TermsAndPrivacy app={app} fail={fail} />
          <Account app={app} uninstall={!!state.uninstall} />
        </>
      )}
    </>
  );
}

// Write optional cover letters (KAN-1075), the website's Settings' Optional Cover Letters: kept on WorkIt, not in
// app.json, so the two show one choice, and the next Start sends it to the Fill engine. Read as Settings opens, in a
// call of its own, so a slow WorkIt never holds back the rows above; each change saves as it is made and goes back,
// with WorkIt's reason, when it isn't saved. Off by default: one optional letter used most of a day's AI (KAN-774).
// The box is off while a save runs, and the row shows what WorkIt kept: pywebview runs each call on a thread of its
// own, so two quick clicks sent two saves at once, and WorkIt could keep the first while the row showed the second.
function CoverLetters({ app, fail }: { app: App; fail: (message: string) => void }) {
  const [on, setOn] = useState<boolean | Error | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    let live = true;
    app.cover_letters?.().then(
      (got) => live && setOn(got.on),
      (e: Error) => live && setOn(e),
    );
    return () => void (live = false);
  }, [app]);
  const save = app.set_cover_letters;
  if (!app.cover_letters || !save) return null;
  const toggle = (next: boolean) => {
    setOn(next);
    setSaving(true);
    save(next)
      .then(
        (got) => setOn(got.on),
        (e: Error) => (setOn(!next), fail(e.message)),
      )
      .finally(() => setSaving(false));
  };
  return (
    <Row
      label="Write optional cover letters"
      id="cover-letters"
      note={on instanceof Error ? on.message : "When a form asks for one but doesn't require it. Each uses a large part of today's AI. A required one is always written."}
    >
      <Switch id="cover-letters" on={on === true} disabled={saving || typeof on !== "boolean"} set={toggle} />
    </Row>
  );
}

// What Auto-submit does, in the words its info icon and its question both say (the user's, 2026-12-22).
export const autoSubmitWarning = (minutes: number) =>
  `This will submit applications for you automatically once a form is completed, after ${minutes} minutes. Make sure to review everything.`;

// Auto-submit (ADR 0006, apply.auto_submit): the website's switch, an info icon with its warning, and the wait it
// counts down (apply.tick_settings.WAITS). Turning it on asks first, with the same warning, and saves only on Turn On;
// turning it off saves at once.
function AutoSubmit({ app, state, change }: { app: App; state: SettingsState; change: Kept["change"] }) {
  const [asking, setAsking] = useState(false);
  const warning = autoSubmitWarning(state.auto_submit_wait);
  const set = (on: boolean) => change({ auto_submit: on }, () => app.set_auto_submit?.(on));
  const wait = (minutes: number) => change({ auto_submit_wait: minutes }, () => app.set_auto_submit_wait?.(minutes));
  return (
    <>
      <Row
        label="Auto-submit"
        id="auto-submit"
        info={<Info label="About Auto-submit">{warning}</Info>}
        note="Only a form with nothing left for you to check or tick. Turning it off, or Cancel on a form's card, stops its countdown at once."
      >
        <Switch id="auto-submit" on={state.auto_submit} set={(on) => (on ? setAsking(true) : set(false))} />
      </Row>
      <Row label="Wait before submitting" id="auto-submit-wait" note="How long a completed form waits for your review, or your Cancel.">
        <Select id="auto-submit-wait" value={state.auto_submit_wait} onChange={(e) => wait(Number(e.target.value))}>
          {state.waits.map((n) => (
            <option key={n} value={n}>
              {n} minutes
            </option>
          ))}
        </Select>
      </Row>
      <Dialog open={asking} onOpenChange={(open) => !open && setAsking(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <WarningIcon weight="fill" aria-hidden className="size-5 shrink-0 text-warning-deep" />
              Turn On Auto-submit?
            </DialogTitle>
            <DialogDescription>{warning}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button size="sm" onClick={() => setAsking(false)}>
              Cancel
            </Button>
            <Button tone="primary" size="sm" onClick={() => (setAsking(false), set(true))}>
              Turn On
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

// An info icon beside a setting's name, with its words on hover or focus (sign-up.tsx's).
function Info({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger delay={150} aria-label={label} className={cx(GLYPH, "size-7")}>
        <InfoIcon className="size-4" />
      </TooltipTrigger>
      <TooltipContent side="top" sideOffset={6} className="max-w-64 text-left text-label leading-snug">
        {children}
      </TooltipContent>
    </Tooltip>
  );
}

// A card of rows under its name.
function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-8">
      <h2 className="mb-2.5 text-subtitle">{title}</h2>
      <div className="divide-y divide-border rounded-card border border-border bg-panel">{children}</div>
    </section>
  );
}

// A setting: its name (and an `info` icon beside it) and a line on it, its control (`id`, the control its name labels)
// at the end, and what it opens under it.
function Row({ label, id, info, note, children, under }: { label: string; id?: string; info?: ReactNode; note?: string; children: ReactNode; under?: ReactNode }) {
  return (
    <div className="px-4 py-3">
      <div className="relative flex items-center gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1">
            {id ? (
              <label htmlFor={id} className="font-semibold">
                {label}
              </label>
            ) : (
              <h3 className="font-semibold">{label}</h3>
            )}
            {info}
          </div>
          {note && <p className="text-detail text-ink-meta">{note}</p>}
        </div>
        {children}
      </div>
      {under}
    </div>
  );
}

// What Auto Apply ticks for you (app_window.Bridge.settings_state, apply.tick_settings): a switch for each kind of box,
// with examples from real forms, then what no switch changes, in plain words.
function Ticks({ app, state, change }: { app: App; state: SettingsState; change: ReturnType<typeof useSettings>["change"] }) {
  return (
    <Section title="What Auto Apply ticks for you">
      <p className="px-4 py-3 text-detail text-ink-meta">
        A box is ticked only when you allow everything it asks. {state.off}
      </p>
      {state.categories.map(({ name, label, example }) => (
        <Row key={name} label={label} id={`tick-${name}`} note={example}>
          <Switch id={`tick-${name}`} on={state.tick[name] === true} set={(on) => change({ tick: { ...state.tick, [name]: on } }, () => app.set_tick?.(name, on))} />
        </Row>
      ))}
      <div className="grid gap-1 px-4 py-3 text-detail text-ink-meta select-text">
        <p>{state.facts}</p>
        <p>{state.never}</p>
      </div>
    </Section>
  );
}

// A setting that is on or off: the website's switch (shared-ui/switch.tsx), as its own Settings draws one, never a
// checkbox (the user's call, 2026-12-23). `id` goes to its hidden input, so the row's label names it.
function Switch({ id, on, set, disabled }: { id: string; on: boolean; set: (on: boolean) => void; disabled?: boolean }) {
  return <Toggle id={id} checked={on} disabled={disabled} onCheckedChange={set} />;
}

// Report a problem with no Application: the same form each Application's card has (report.tsx).
function Problem({ app }: { app: App }) {
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState("");
  return (
    <Section title="Help">
      <Row
        label="Report a problem"
        note="Tell the WorkIt team what went wrong."
        under={
          <>
            <ReportForm id="" label="Report a problem" app={app} open={open} at="mt-3" close={(said = "") => (setOpen(false), setSent(said))} />
            {!open && sent && (
              <p role="status" className="mt-2 text-ink-meta">
                {sent}
              </p>
            )}
          </>
        }
      >
        {!open && (
          <Button size="sm" onClick={() => (setOpen(true), setSent(""))}>
            Report
          </Button>
        )}
      </Row>
    </Section>
  );
}

// Also the connect screen's (sign-in.tsx), before sign-in: what connecting agrees to.
export function TermsAndPrivacy({ app, fail }: { app: App; fail: (message: string) => void }) {
  const [legal, setLegal] = useState<Legal | null>(null);
  useEffect(() => {
    let live = true;
    app.legal?.().then(
      (got) => live && setLegal(got),
      () => {}, // the website's pages below still open
    );
    return () => void (live = false);
  }, [app]);
  const website = (label: string, note: string, page: "privacy" | "terms" | "notices") => (
    <Row label={label} note={note}>
      <button aria-label={`View ${label}`} className={LINK} onClick={() => app.open_legal?.(page).catch((e: Error) => fail(e.message))}>
        View <ArrowSquareOutIcon className="size-3.5" />
      </button>
    </Row>
  );
  return (
    <Section title="Terms and Privacy">
      {legal && (
        <>
          <Opens label="Privacy Notice" note="What the app keeps on your computer, and what it sends.">
            {/* app_window.PRIVACY_NOTICE, the app's own words, as sign-in shows them. */}
            <div
              dangerouslySetInnerHTML={{ __html: legal.privacy }}
              className="mt-3 text-ink-muted select-text [&_.careful]:mt-2 [&_.careful]:rounded-control [&_.careful]:bg-warning-tint [&_.careful]:px-3 [&_.careful]:py-2 [&_.careful]:text-warning-deep [&_dl>div]:grid [&_dl>div]:grid-cols-[8rem_1fr] [&_dl>div]:gap-4 [&_dl>div]:border-t [&_dl>div]:border-border [&_dl>div]:py-3 [&_dt]:font-semibold [&_dt]:text-ink [&_summary]:mt-1 [&_summary]:cursor-pointer [&_summary]:text-brand-ink [&_ul]:mt-1 [&_ul]:grid [&_ul]:list-disc [&_ul]:gap-1 [&_ul]:pl-5"
            />
          </Opens>
          <Opens label="License" note="The agreement for using the app.">
            <pre tabIndex={0} aria-label="License" className="mt-3 max-h-96 overflow-y-auto rounded-card border border-border bg-surface p-4 font-sans text-note whitespace-pre-wrap text-ink-muted select-text">
              {legal.license}
            </pre>
          </Opens>
        </>
      )}
      {website("Privacy Policy", "WorkIt's whole policy, on its website.", "privacy")}
      {website("Terms of Service", "WorkIt's terms cover your account, and this app too.", "terms")}
      {legal?.notices && website("Third-Party Notices", "The licenses of other people's software in this app.", "notices")}
    </Section>
  );
}

// A row whose text opens under it.
function Opens({ label, note, children }: { label: string; note: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <Row label={label} note={note} under={open && children}>
      <button aria-label={`${open ? "Hide" : "Show"} ${label}`} aria-expanded={open} className={LINK} onClick={() => setOpen(!open)}>
        {open ? "Hide" : "Show"}
      </button>
    </Row>
  );
}

// A red action's confirmation, under its row: what goes, anything more it asks (`children`), the action, and Cancel,
// which has the focus, so Enter never confirms by accident. Both of Account's removals close the app when done.
function Confirm({ id, title, items, label, busyLabel, busy, onConfirm, onCancel, children }: {
  id: string;
  title: string;
  items: string[];
  label: string;
  busyLabel: string;
  busy: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  children?: ReactNode;
}) {
  return (
    <div role="alertdialog" aria-labelledby={id} className="mt-3 rounded-card bg-danger-tint p-4">
      <p id={id} className="font-semibold">
        {title}
      </p>
      <ul className="mt-1.5 grid list-disc gap-0.5 pl-5 text-ink-muted">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      {children}
      <p className="mt-1.5">You can't undo this. The app closes when it's done.</p>
      <div className="mt-3 flex gap-2">
        <Button tone="danger" size="sm" disabled={busy} onClick={onConfirm}>
          {busy ? busyLabel : label}
        </Button>
        <Button autoFocus size="sm" disabled={busy} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

// saying what goes. Its line stays, since it can name submits that never reached WorkIt (first_run.UNSENT).
// Sign Out, Remove All My Data (D25), and in the Windows app Uninstall (windows_desktop.md P10): one press only asks,

function Account({ app, uninstall }: { app: App; uninstall: boolean }) {
  const [asking, setAsking] = useState<"remove" | "uninstall" | null>(null);
  const [passwords, setPasswords] = useState(false);
  const [busy, setBusy] = useState(false);
  const [line, setLine] = useState("");
  const act = async (call: () => Promise<{ said?: string; error?: string }> | undefined) => {
    setBusy(true);
    setLine("");
    await call()?.then(
      (got) => setLine(got.said ?? got.error ?? ""),
      (e: Error) => setLine(e.message),
    );
    setBusy(false);
    setAsking(null);
  };
  return (
    <Section title="Account and data">
      <Row label="Sign Out" note="Signs the app out of your WorkIt account on this computer.">
        <Button size="sm" disabled={busy} onClick={() => act(() => app.sign_out?.())}>
          Sign Out
        </Button>
      </Row>
      <Row
        label="Remove All My Data"
        note="Deletes what the app keeps on this computer. Your WorkIt account, and what it holds, stays."
        under={
          asking === "remove" && (
            <Confirm
              id="remove-title"
              title="Remove all of the app's data from this computer? This deletes:"
              items={[
                "The Chrome windows it fills forms in, with every job site you signed in to there",
                "The job-site accounts' passwords it made for you, and their key in your Keychain",
                "Its WorkIt sign-in: you sign in again the next time you open it",
                "Any form still open, with what was filled in it",
              ]}
              label="Remove Everything"
              busyLabel="Removing…"
              busy={busy}
              onConfirm={() => act(() => app.remove_data?.())}
              onCancel={() => setAsking(null)}
            />
          )
        }
      >
        {asking !== "remove" && (
          <Button tone="danger" size="sm" disabled={busy} onClick={() => (setAsking("remove"), setLine(""))}>
            Remove
          </Button>
        )}
      </Row>
      {uninstall && (
        <Row
          label="Uninstall the App"
          note="Removes the app from this computer. Your WorkIt account, and what it holds, stays."
          under={
            asking === "uninstall" && (
              <Confirm
                id="uninstall-title"
                title="Uninstall the app from this computer? This deletes:"
                items={[
                  "The Chrome windows it fills forms in, with every job site you signed in to there",
                  "Any form still open, with what was filled in it",
                  ...(passwords ? ["The job-site accounts' passwords it made for you, and its WorkIt sign-in"] : []),
                ]}
                label="Uninstall"
                busyLabel="Uninstalling…"
                busy={busy}
                onConfirm={() => act(() => app.uninstall?.(passwords))}
                onCancel={() => setAsking(null)}
              >
                <label className="mt-3 flex items-start gap-2">
                  <input type="checkbox" checked={passwords} disabled={busy} onChange={(e) => setPasswords(e.target.checked)} className="mt-0.5 size-4.5 accent-brand" />
                  <span>
                    Also delete my saved job-site passwords
                    <span className="block text-ink-meta">
                      Unticked, they stay on this computer, locked, so if you install the app again it still signs in to the accounts it made. WorkIt never holds them.
                    </span>
                  </span>
                </label>
              </Confirm>
            )
          }
        >
          {asking !== "uninstall" && (
            <Button tone="danger" size="sm" disabled={busy} onClick={() => (setAsking("uninstall"), setPasswords(false), setLine(""))}>
              Uninstall
            </Button>
          )}
        </Row>
      )}
      {line && (
        <p role="status" className="px-4 py-3 text-ink-meta select-text">
          {line}
        </p>
      )}
    </Section>
  );
}
