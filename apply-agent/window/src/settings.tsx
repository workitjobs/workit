// Settings: a page of the window like its others, drawn from app_window.Bridge.settings_state. Each change saves as it
// is made, and the next Start uses it. Terms and Privacy open in place too; the website's own pages open in the
// student's browser (Bridge.open_legal).
import { ArrowSquareOutIcon, HandPointingIcon, InfoIcon } from "@phosphor-icons/react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { RailFootTile } from "../../../frontend/src/shared-ui/app-sidebar.tsx";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "../../../frontend/src/shared-ui/dropdown-menu.tsx";
import { Tooltip, TooltipContent, TooltipTrigger } from "../../../frontend/src/shared-ui/tooltip.tsx";
import type { App, JobSiteAccount, JobSiteAccounts, Legal, SettingsState } from "./bridge.ts";
import { copyText } from "./jobs-ui.tsx";
import { canReport, ReportForm } from "./report.tsx";
import { Button, GLYPH, Select, cx, useDismiss } from "./ui.tsx";

const LINK = "-mr-3 inline-flex h-8 shrink-0 cursor-pointer items-center gap-1 rounded-control px-3 text-label font-semibold text-brand-ink hover:bg-brand-tint";

// The settings, kept by the window itself: the rail's Mode and the Settings page show and change the same ones.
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

// Mode, the Safety level, at the rail's foot (2026-12-02, the user's pick, after Claude Code's model menu): a tile
// with a hand pointing up (how much is left to you; a shield, then sliders, were turned down) and the level in use, which opens the levels beside the rail, the current one ticked; each option, pointed at,
// says in one line what it does (safety.SUMMARIES), in a card beside the menu. The whole table of what each level does
// stays in Settings. Nothing until the settings are read.
export function Mode({ app, settings: { state, change } }: { app: App; settings: Kept }) {
  if (!state || state instanceof Error || !state.levels) return null; // it is on every page: never what breaks the window
  const name = state.levels[state.safety] ?? "Mode";
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <RailFootTile aria-label={`Mode: ${name}`}>
            <HandPointingIcon aria-hidden />
            <span>{name}</span>
          </RailFootTile>
        }
      />
      <DropdownMenuContent side="right" align="end" sideOffset={8} className="w-60">
        <DropdownMenuGroup>
          <DropdownMenuLabel>{HOW_CAREFUL}</DropdownMenuLabel>
          <DropdownMenuRadioGroup value={state.safety} onValueChange={(level) => change({ safety: String(level) }, () => app.set_safety_level?.(String(level)))}>
            {Object.entries(state.levels).map(([level, label]) => (
              <Tooltip key={level}>
                <TooltipTrigger delay={150} render={<DropdownMenuRadioItem value={level}>{label}</DropdownMenuRadioItem>} />
                {state.summaries?.[level] && (
                  <TooltipContent side="right" sideOffset={14} className="max-w-60 text-left text-label leading-snug">
                    {state.summaries[level]}
                  </TooltipContent>
                )}
              </Tooltip>
            ))}
          </DropdownMenuRadioGroup>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <p className="px-2 py-1.5 text-note text-ink-meta">You always press Submit.</p>
      </DropdownMenuContent>
    </DropdownMenu>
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
          <JobSiteAccountsSection app={app} />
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
      <h2 className="mb-2.5 text-subtitle">{title}</h2>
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
          {note && <p className="text-detail text-ink-meta">{note}</p>}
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
        className={cx(GLYPH, "-my-1.5", open && "text-ink!")}
      >
        <InfoIcon className="size-4.5" />
      </button>
      {open && (
        <div
          ref={panel}
          role="group"
          aria-label="What each level does"
          className="absolute top-full left-1/2 z-5 mt-2 max-h-96 w-184 -translate-x-1/2 overflow-y-auto overscroll-none rounded-card border border-border bg-panel px-4 pb-4 text-detail shadow-lift select-text"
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

// Job-site accounts (KAN-1005): each account Auto Apply made or the student added, its email and password, and the
// email and password for new accounts. The passwords are in an encrypted file on this Mac (its key in Keychain), so
// this is the student's one way to see one (Show password, then Copy), or to put in one they changed on the site
// (Change password). Each account signs in with its own email (Change email); Add lists one the student has already,
// perhaps with another email, so Auto Apply never makes a second account there. No Open sign-in page (2026-12-08, the
// user's call): the window knows no posting of the account, and a Workday site's front page is blank. Nothing when
// the window keeps no accounts; a reply with no list shows none, never a broken page.
function JobSiteAccountsSection({ app }: { app: App }) {
  const [view, setView] = useState<JobSiteAccounts | Error | null>(null);
  const read = () => app.accounts?.().then(setView, (e: Error) => setView(e));
  useEffect(() => void read(), [app]); // read again after a save (`saved`), never on a timer
  if (!app.accounts) return null;
  return (
    <Section title="Job-site accounts">
      {view === null && <p className="animate-pulse px-4 py-3 text-ink-meta">Reading your accounts…</p>}
      {view instanceof Error && (
        <p role="alert" className="px-4 py-3 text-ink-meta">
          {view.message}
        </p>
      )}
      {view && !(view instanceof Error) && (
        <>
          <EmailForNewAccounts app={app} email={view.email ?? null} saved={read} />
          <ForNewAccounts app={app} chosen={view.chosen} rule={view.rule} saved={read} />
          <AddAccount app={app} saved={read} />
          {!view.accounts?.length && <p className="px-4 py-3 text-detail text-ink-meta">Auto Apply has no job-site accounts yet.</p>}
          {view.accounts?.map((account) => (
            <JobSiteAccountRow key={account.site} app={app} account={account} saved={read} />
          ))}
        </>
      )}
    </Section>
  );
}

// A row that opens one form, and says what its save said once the form closes.
function FormRow({ label, note, form, buttons }: { label: string; note: string; form: (close: (said?: string) => void) => ReactNode; buttons: (open: () => void, said: (line: string) => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  const [line, setLine] = useState("");
  return (
    <Row
      label={label}
      note={note}
      under={
        <>
          {open && form((said) => (setOpen(false), said && setLine(said)))}
          {!open && line && (
            <p role="status" className="mt-2 text-ink-meta">
              {line}
            </p>
          )}
        </>
      }
    >
      {!open && <div className="flex shrink-0 gap-1.5">{buttons(() => (setOpen(true), setLine("")), setLine)}</div>}
    </Row>
  );
}

// The email Auto Apply makes each new account with: the profile's, until the student chooses another.
function EmailForNewAccounts({ app, email, saved }: { app: App; email: string | null; saved: () => void }) {
  const done = (close: (said?: string) => void) => (said?: string) => (close(said), said && saved());
  return (
    <FormRow
      label="Your email for new accounts"
      note={email ? `${email}. Accounts made before keep their own email.` : "Your profile's email. Choose another, and Auto Apply makes each new account with it."}
      form={(close) => (
        <FieldsForm
          fields={[{ label: "Your email for new accounts", type: "email" }]}
          hint="Auto Apply makes each new account with this email. Accounts made before keep their own."
          save={([line]) => app.choose_email!(line)}
          close={done(close)}
        />
      )}
      buttons={(open, said) => (
        <>
          {email && (
            <Button size="sm" onClick={() => app.choose_email!("").then((got) => (said(got.said), saved()), (e: Error) => said(e.message))}>
              Use profile email
            </Button>
          )}
          <Button size="sm" onClick={open}>
            Use another email
          </Button>
        </>
      )}
    />
  );
}

// The password Auto Apply makes each new account with. Accounts made before keep their own.
function ForNewAccounts({ app, chosen, rule, saved }: { app: App; chosen: boolean; rule: string; saved: () => void }) {
  return (
    <FormRow
      label="Your password for new accounts"
      note={chosen ? "Auto Apply makes each new account with it. Accounts made before keep their own." : "None chosen: Auto Apply makes a random password for each new account."}
      form={(close) => (
        <FieldsForm
          fields={[{ label: "Your password for new accounts", type: "password" }]}
          hint={`It needs ${rule}.`}
          save={([line]) => app.choose_password!(line)}
          close={(said) => (close(said), said && saved())}
        />
      )}
      buttons={(open) => (
        <Button size="sm" onClick={open}>
          {chosen ? "Change" : "Choose"}
        </Button>
      )}
    />
  );
}

// An account the student has already on a job site, perhaps with another email: Auto Apply signs in there with it, and
// never makes a second one (a site makes one for an email it doesn't know).
function AddAccount({ app, saved }: { app: App; saved: () => void }) {
  return (
    <FormRow
      label="Add an account you have"
      note="For a job site where you have an account already. Auto Apply signs in there with it."
      form={(close) => (
        <FieldsForm
          fields={[
            { label: "Link to a job on the site", type: "url" },
            { label: "Email on the site", type: "email" },
            { label: "Password on the site", type: "password" },
          ]}
          hint="Paste the link of a job on the site, from the job's own Workday page. Then type the email and password you sign in there with."
          verb="Add"
          save={([link, email, password]) => app.add_account!(link, email, password)}
          close={(said) => (close(said), said && saved())}
        />
      )}
      buttons={(open) => (
        <Button size="sm" onClick={open}>
          Add
        </Button>
      )}
    />
  );
}

// One account: Show password (with its email, each with Copy, or Hide), Change password and Change email.
function JobSiteAccountRow({ app, account, saved }: { app: App; account: JobSiteAccount; saved: () => void }) {
  const [shown, setShown] = useState<string | null>(null);
  const [changing, setChanging] = useState<"password" | "email" | null>(null);
  const [line, setLine] = useState("");
  const made = new Date(`${account.created}T00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  const show = () =>
    app.account_password?.(account.site).then(
      (got) => (setShown(got.password), setLine("")),
      (e: Error) => setLine(e.message),
    );
  const close = (said?: string) => (setChanging(null), said && (setLine(said), changing === "email" && saved()));
  return (
    <Row
      label={account.company || account.site}
      note={`${account.login} · ${account.site} · since ${made}`}
      under={
        <>
          {shown !== null && (
            // The password shows with the email it signs in with: the two go together on the site's sign-in page.
            <div className="mt-3 grid gap-2">
              {[
                ["email", account.login],
                ["password", shown],
              ].map(([what, value]) => (
                <div key={what} className="flex items-center gap-2">
                  <span className="w-16 shrink-0 text-detail text-ink-meta capitalize">{what}</span>
                  <code aria-label={`${what} for ${account.site}`} className="min-w-0 flex-1 truncate rounded-control bg-surface px-3 py-1.5 font-mono text-label select-text">
                    {value}
                  </code>
                  <Button size="sm" onClick={() => setLine(copyText(value) ? `Copied the ${what}.` : `It didn't copy: select the ${what} and copy it yourself.`)}>
                    Copy {what}
                  </Button>
                </div>
              ))}
            </div>
          )}
          {changing === "password" && (
            <FieldsForm
              fields={[{ label: `Your password for ${account.site}`, type: "password" }]}
              hint="The password you use on this site now, if you changed it there. Auto Apply signs in with it from now on."
              save={([password]) => app.change_password!(account.site, password)}
              close={close}
            />
          )}
          {changing === "email" && (
            <FieldsForm
              fields={[{ label: `Your email for ${account.site}`, type: "email" }]}
              hint="The email you sign in to this site with. Auto Apply signs in with it from now on."
              save={([email]) => app.change_email!(account.site, email)}
              close={close}
            />
          )}
          {!changing && line && (
            <p role="status" className="mt-2 text-ink-meta">
              {line}
            </p>
          )}
        </>
      }
    >
      {!changing && (
        <div className="flex shrink-0 gap-1.5">
          <Button size="sm" onClick={() => (shown === null ? show() : (setShown(null), setLine("")))}>
            {shown === null ? "Show password" : "Hide"}
          </Button>
          <Button size="sm" onClick={() => (setChanging("password"), setShown(null), setLine(""))}>
            Change password
          </Button>
          <Button size="sm" onClick={() => (setChanging("email"), setShown(null), setLine(""))}>
            Change email
          </Button>
        </div>
      )}
    </Row>
  );
}

// Lines to type and save: a password (hidden as typed, and never one the browser offers), an email, a link. The last
// sits beside the buttons. `close(said)` once it saved, or with nothing on Cancel; a refusal stays in the form.
type Field = { label: string; type: "password" | "email" | "url" };
const FILLS = { password: "new-password", email: "email", url: "url" } as const;
function FieldsForm({ fields, hint, verb = "Save", save, close }: { fields: Field[]; hint: string; verb?: string; save: (lines: string[]) => Promise<{ said: string }>; close: (said?: string) => void }) {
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
        <Button type="button" size="sm" disabled={busy} onClick={() => close()}>
          Cancel
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-detail text-danger">
          {error}
        </p>
      )}
    </form>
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
          <Opens label="Privacy Notice" note="What WorkIt Auto Apply keeps on your Mac, and what it sends.">
            {/* app_window.PRIVACY_NOTICE, the app's own words, as sign-in shows them. */}
            <div
              dangerouslySetInnerHTML={{ __html: legal.privacy }}
              className="mt-3 text-ink-muted select-text [&_.careful]:mt-2 [&_.careful]:rounded-control [&_.careful]:bg-warning-tint [&_.careful]:px-3 [&_.careful]:py-2 [&_.careful]:text-warning-deep [&_dl>div]:grid [&_dl>div]:grid-cols-[8rem_1fr] [&_dl>div]:gap-4 [&_dl>div]:border-t [&_dl>div]:border-border [&_dl>div]:py-3 [&_dt]:font-semibold [&_dt]:text-ink [&_summary]:mt-1 [&_summary]:cursor-pointer [&_summary]:text-brand-ink [&_ul]:mt-1 [&_ul]:grid [&_ul]:list-disc [&_ul]:gap-1 [&_ul]:pl-5"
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
        <Button size="sm" disabled={busy} onClick={() => act(() => app.sign_out?.())}>
          Sign Out
        </Button>
      </Row>
      <Row
        label="Remove All My Data"
        note="Deletes what WorkIt Auto Apply keeps on this Mac. Your WorkIt account, and what it holds, stays."
        under={
          asking && (
            <div role="alertdialog" aria-labelledby="remove-title" className="mt-3 rounded-card bg-danger-tint p-4">
              <p id="remove-title" className="font-semibold">
                Remove all of WorkIt Auto Apply's data from this Mac? This deletes:
              </p>
              <ul className="mt-1.5 grid list-disc gap-0.5 pl-5 text-ink-muted">
                <li>The Chrome windows it fills forms in, with every job site you signed in to there</li>
                <li>The job-site accounts' passwords it made for you, and their key in your Keychain</li>
                <li>Its WorkIt sign-in: you sign in again the next time you open it</li>
                <li>Any form still open, with what was filled in it</li>
              </ul>
              <p className="mt-1.5">You can't undo this. WorkIt Auto Apply closes when it's done.</p>
              <div className="mt-3 flex gap-2">
                <Button tone="danger" size="sm" disabled={busy} onClick={() => act(() => app.remove_data?.())}>
                  {busy ? "Removing…" : "Remove Everything"}
                </Button>
                <Button autoFocus size="sm" disabled={busy} onClick={() => setAsking(false)}>
                  Cancel
                </Button>
              </div>
            </div>
          )
        }
      >
        {!asking && (
          <Button tone="danger" size="sm" disabled={busy} onClick={() => (setAsking(true), setLine(""))}>
            Remove
          </Button>
        )}
      </Row>
      {line && (
        <p role="status" className="px-4 py-3 text-ink-meta select-text">
          {line}
        </p>
      )}
    </Section>
  );
}
