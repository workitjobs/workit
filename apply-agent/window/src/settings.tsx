// Settings: a page of the window like its others, drawn from app_window.Bridge.settings_state. Each change saves as it
// is made, and the next Start uses it. Terms and Privacy open in place too; the website's own pages open in the
// student's browser (Bridge.open_legal).
import { ArrowSquareOutIcon, InfoIcon } from "@phosphor-icons/react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import type { App, Legal, SettingsState } from "./bridge.ts";
import { canReport, ReportForm } from "./report.tsx";
import { Button, Select, cx, useDismiss } from "./ui.tsx";

const LINK = "inline-flex shrink-0 cursor-pointer items-center gap-1 text-note font-semibold text-brand-ink hover:underline";

// The settings, kept by the window itself: the top bar's Mode and the Settings page show and change the same ones.
// Read once the app is there, and again as Settings opens or closes (`opened`).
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

const HOW_CAREFUL = "How careful should Auto Apply be?";

// The Safety level to pick, in Settings and in the top bar.
function Level({ id, app, state, change, className }: { id: string; app: App; state: SettingsState; change: Kept["change"]; className?: string }) {
  return (
    <Select id={id} title={HOW_CAREFUL} className={className} value={state.safety} onChange={(e) => change({ safety: e.target.value }, () => app.set_safety_level?.(e.target.value))}>
      {Object.entries(state.levels).map(([level, name]) => (
        <option key={level} value={level}>
          {name}
        </option>
      ))}
    </Select>
  );
}

// The top bar's Safety level: the one in use, to change at once, and what each does behind the same info icon as
// Settings'. Nothing until the settings are read. The panel hangs from the header, its closest positioned parent.
export function Mode({ app, settings: { state, change } }: { app: App; settings: Kept }) {
  if (!state || state instanceof Error || !state.levels) return null; // it is on every page: never what breaks the window
  return (
    <div className="flex items-center gap-1">
      <span aria-hidden className="mr-2 h-[20px] w-px bg-border-surface" />
      <label htmlFor="mode" className="mr-1 text-[13px] text-ink-meta max-lg:sr-only">
        Mode
      </label>
      <Level id="mode" app={app} state={state} change={change} className="h-[34px] font-medium" />
      <Levels state={state} />
    </div>
  );
}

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
            <Row label="Workers at once" id="workers" note="Each one is a full Chrome, about 0.5 to 1 GB of memory. Automatic fits this Mac's memory.">
              <Select id="workers" value={state.workers} onChange={(e) => change({ workers: Number(e.target.value) }, () => app.set_workers?.(Number(e.target.value)))}>
                <option value={0}>Automatic ({state.automatic} for this Mac)</option>
                {[1, 2, 3, 4].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </Select>
            </Row>
            <Row label={HOW_CAREFUL} id="safety" beside={<Levels state={state} />} note="What Auto Apply ticks, answers and signs for you.">
              <Level id="safety" app={app} state={state} change={change} />
            </Row>
          </Section>
          {state.claude && (
            <Section title="Claude (Developer)">
              <Row label="Write essays, cover letters and the final check with Opus 5.5" id="best" note="Off, they run on Sonnet: slower to use up your plan, a little weaker.">
                <input
                  id="best"
                  type="checkbox"
                  checked={state.claude.best}
                  onChange={(e) => change({ claude: { ...state.claude!, best: e.target.checked } }, () => app.set_best_model?.(e.target.checked))}
                  className="size-4.5 accent-brand"
                />
              </Row>
              <div className="grid gap-1 px-4 py-3 text-note text-ink-meta select-text">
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
          <Account app={app} />
        </>
      )}
    </>
  );
}

// A card of rows under its name. Not clipped: a level's info opens past its edge.
function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-8">
      <h2 className="mb-2 text-note font-semibold text-ink-meta">{title}</h2>
      <div className="divide-y divide-border rounded-card border border-border bg-panel">{children}</div>
    </section>
  );
}

// A setting: its name and a line on it, its control (`id`, the control its name labels) at the end, and what it opens
// under it.
function Row({ label, id, beside, note, children, under }: { label: string; id?: string; beside?: ReactNode; note?: string; children: ReactNode; under?: ReactNode }) {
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
            {beside}
          </div>
          {note && <p className="text-note text-ink-meta">{note}</p>}
        </div>
        {children}
      </div>
      {under}
    </div>
  );
}

// What each Safety level does (safety.DIFFERENCES, ALWAYS), behind an info icon: a press outside or Escape closes it.
function Levels({ state }: { state: SettingsState }) {
  const [open, setOpen] = useState(false);
  const panel = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [panel, button], button);
  const cell = "border-b border-border py-2 pr-3 text-left align-top";
  return (
    <>
      <button
        ref={button}
        aria-label="What each level does"
        title="What each level does"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={cx("grid size-6 cursor-pointer place-items-center rounded-full hover:bg-hover hover:text-ink", open ? "text-ink" : "text-ink-meta")}
      >
        <InfoIcon className="size-[18px]" />
      </button>
      {open && (
        <div
          ref={panel}
          role="group"
          aria-label="What each level does"
          className="absolute top-full left-1/2 z-5 mt-2 max-h-96 w-184 -translate-x-1/2 overflow-y-auto overscroll-none rounded-card border border-border bg-panel px-4 pb-4 text-note shadow-lift select-text"
        >
          <table className="w-full table-fixed">
            <thead>
              <tr>
                {["On a form", ...Object.values(state.levels)].map((name, i) => (
                  <th key={name} scope="col" className={cx(cell, "sticky top-0 bg-panel pt-4 font-semibold", !i && "w-2/5")}>
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {state.differences.map(([asks, examples, ...cells]) => (
                <tr key={asks}>
                  <th scope="row" className={cx(cell, "font-medium")}>
                    {asks}
                    {examples && <span className="block font-normal text-ink-meta">{examples}</span>}
                  </th>
                  {cells.map((words, i) => (
                    <td key={i} className={cx(cell, words === "You" && "text-ink-meta")}>
                      {words}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 font-semibold">At every level</p>
          <ul className="mt-1 list-disc pl-5 text-ink-muted">
            {state.always.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <p className="mt-3 text-ink-meta">The next Start uses the level you pick.</p>
        </div>
      )}
    </>
  );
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
              <p role="status" className="mt-2 text-note text-ink-meta">
                {sent}
              </p>
            )}
          </>
        }
      >
        {!open && (
          <Button className="h-8 px-3 text-note" onClick={() => (setOpen(true), setSent(""))}>
            Report
          </Button>
        )}
      </Row>
    </Section>
  );
}

function TermsAndPrivacy({ app, fail }: { app: App; fail: (message: string) => void }) {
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
          <Opens label="Privacy Notice" note="What WorkIt Auto Apply keeps on your Mac, and what it sends.">
            {/* app_window.PRIVACY_NOTICE, the app's own words, as sign-in shows them. */}
            <div
              dangerouslySetInnerHTML={{ __html: legal.privacy }}
              className="mt-3 text-note text-ink-muted select-text [&_.careful]:mt-2 [&_.careful]:rounded-control [&_.careful]:bg-warning-tint [&_.careful]:px-3 [&_.careful]:py-2 [&_.careful]:text-warning-deep [&_dl>div]:grid [&_dl>div]:grid-cols-[8rem_1fr] [&_dl>div]:gap-4 [&_dl>div]:border-t [&_dl>div]:border-border [&_dl>div]:py-3 [&_dt]:font-semibold [&_dt]:text-ink [&_summary]:mt-1 [&_summary]:cursor-pointer [&_summary]:text-brand-ink [&_ul]:mt-1 [&_ul]:grid [&_ul]:list-disc [&_ul]:gap-1 [&_ul]:pl-5"
            />
          </Opens>
          <Opens label="License" note="The agreement for using WorkIt Auto Apply.">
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

// Sign Out, and Remove All My Data (D25): one press only asks, saying what goes. Its line stays, since it can name
// submits that never reached WorkIt (first_run.UNSENT).
function Account({ app }: { app: App }) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [line, setLine] = useState("");
  const act = async (call: () => Promise<{ said?: string }> | undefined) => {
    setBusy(true);
    setLine("");
    await call()?.then(
      (got) => setLine(got.said ?? ""),
      (e: Error) => setLine(e.message),
    );
    setBusy(false);
    setAsking(false);
  };
  return (
    <Section title="Account and data">
      <Row label="Sign Out" note="Signs WorkIt Auto Apply out of your WorkIt account on this Mac.">
        <Button className="h-8 px-3 text-note" disabled={busy} onClick={() => act(() => app.sign_out?.())}>
          Sign Out
        </Button>
      </Row>
      <Row
        label="Remove All My Data"
        note="Deletes what WorkIt Auto Apply keeps on this Mac. Your WorkIt account, and what it holds, stays."
        under={
          asking && (
            <div role="alertdialog" aria-labelledby="remove-title" className="mt-3 rounded-card bg-danger-tint p-4 text-note">
              <p id="remove-title" className="font-semibold">
                Remove all of WorkIt Auto Apply's data from this Mac? This deletes:
              </p>
              <ul className="mt-1.5 grid list-disc gap-0.5 pl-5 text-ink-muted">
                <li>The Chrome windows it fills forms in, with every job site you signed in to there</li>
                <li>The job-site accounts' passwords it made for you, from your Keychain</li>
                <li>Its WorkIt sign-in: you sign in again the next time you open it</li>
                <li>Any form still open, with what was filled in it</li>
              </ul>
              <p className="mt-1.5">You can't undo this. WorkIt Auto Apply closes when it's done.</p>
              <div className="mt-3 flex gap-2">
                <Button tone="danger" className="h-8 px-3 text-note" disabled={busy} onClick={() => act(() => app.remove_data?.())}>
                  {busy ? "Removing…" : "Remove Everything"}
                </Button>
                <Button autoFocus className="h-8 px-3 text-note" disabled={busy} onClick={() => setAsking(false)}>
                  Cancel
                </Button>
              </div>
            </div>
          )
        }
      >
        {!asking && (
          <Button tone="danger" className="h-8 px-3 text-note" disabled={busy} onClick={() => (setAsking(true), setLine(""))}>
            Remove
          </Button>
        )}
      </Row>
      {line && (
        <p role="status" className="px-4 py-3 text-note text-ink-meta select-text">
          {line}
        </p>
      )}
    </Section>
  );
}
