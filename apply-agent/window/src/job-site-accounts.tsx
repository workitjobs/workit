// Auto Apply's Job-Site Accounts tab (2026-12-09, the user's call): each job-site account Auto Apply made or the student
// added, as a table of the site, its email and its password, drawn as the Queue's List View is (the website's Card and
// shared Table). A password reaches the page only when the student presses its Show (the eye, or the dots themselves)
// or Copy, one account at a time, from the encrypted file on this Mac (app_window.Bridge.account_password). Edit puts in
// the email or password the student uses on the site now; Add Account lists one they have already, so Auto Apply signs
// in there and never makes a second one. No link opens the site (2026-12-08): a Workday site's front page is blank. It was a section of Settings until
// 2026-12-09.
import { CopyIcon, EyeIcon, EyeSlashIcon, PencilSimpleIcon } from "@phosphor-icons/react";
import { useEffect, useState } from "react";

import { IconButton } from "../../../frontend/src/shared-ui/icon-button.tsx";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../../../frontend/src/shared-ui/table.tsx";
import { TEXT } from "../../../frontend/src/shared-ui/text-roles.ts";
import type { App, JobSiteAccount, JobSiteAccounts as View } from "./bridge.ts";
import { copyText } from "./jobs-ui.tsx";
import { COMPUTER } from "./os.ts";
import { Button, cx } from "./ui.tsx";

const TH = `px-4 ${TEXT.columnHeader}`;
const TD = `px-4 py-3 ${TEXT.tableCell}`;
const FRAME = "overflow-hidden rounded-card border border-border-surface bg-panel shadow-panel";
export const DOTS = "••••••••••••";

export function JobSiteAccounts({ app }: { app: App }) {
  const [view, setView] = useState<View | Error | null>(null);
  const [adding, setAdding] = useState(false);
  const [said, say] = useState("");
  const read = () => app.accounts?.().then(setView, (e: Error) => setView(e));
  useEffect(() => void read(), [app]); // read again after a save, never on a timer
  const accounts = view && !(view instanceof Error) ? (view.accounts ?? []) : null;
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <p className="min-w-0 flex-1 text-ink-meta">The email and password Auto Apply signs in to each job site with. They stay on this {COMPUTER}, encrypted.</p>
        {accounts && !adding && (
          <Button size="sm" onClick={() => (setAdding(true), say(""))}>
            Add Account
          </Button>
        )}
      </div>
      {adding && (
        <div className={cx(FRAME, "mb-4 px-4 pt-1 pb-4")}>
          <FieldsForm
            fields={[
              { label: "Link to a job on the site", type: "url" },
              { label: "Email on the site", type: "email" },
              { label: "Password on the site", type: "password" },
            ]}
            hint="For a job site where you have an account already. Paste the link of a job on its own Workday page, then the email and password you sign in there with."
            verb="Add"
            save={([link, email, password]) => app.add_account!(link, email, password)}
            close={(line) => (setAdding(false), line && (say(line), read()))}
          />
        </div>
      )}
      {said && (
        <p role="status" className="mb-3 text-ink-meta">
          {said}
        </p>
      )}
      {view === null && <p className="animate-pulse text-ink-meta">Reading your accounts…</p>}
      {view instanceof Error && (
        <p role="alert" className="text-ink-meta">
          {view.message}
        </p>
      )}
      {accounts && accounts.length === 0 && (
        <p className={cx(FRAME, "px-4 py-6 text-center text-ink-meta")}>No job-site accounts yet. Auto Apply makes one the first time a job site needs it.</p>
      )}
      {accounts && accounts.length > 0 && (
        <div className={FRAME}>
          <Table className="table-fixed">
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead className={cx(TH, "w-[45%] @min-[34rem]/main:w-[32%]")}>Job Site</TableHead>
                <TableHead className={cx(TH, WIDE, "w-[32%]")}>Email</TableHead>
                <TableHead className={TH}>Password</TableHead>
                <TableHead className={cx(TH, "w-32")}>
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {accounts.map((account) => (
                <AccountRow key={account.site} app={app} account={account} say={say} saved={read} />
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </>
  );
}

// The Email column, which a third of a screen (KAN-860) has no room for: the email goes under the site there.
const WIDE = "hidden @min-[34rem]/main:table-cell";

// One account: its site, its email, and its password as dots until Show. Copy reads the password without showing it,
// and shows it only when the copy is refused, so the student can copy it by hand.
function AccountRow({ app, account, say, saved }: { app: App; account: JobSiteAccount; say: (line: string) => void; saved: () => void }) {
  const [shown, setShown] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const name = account.company || account.site;
  const read = () => app.account_password!(account.site).then((got) => got.password);
  const toggle = () => {
    if (shown !== null) return setShown(null);
    read().then((password) => (setShown(password), say("")), (e: Error) => say(e.message));
  };
  const copy = () =>
    (shown !== null ? Promise.resolve(shown) : read()).then(
      (password) => (copyText(password) ? say(`Copied the password for ${name}.`) : (setShown(password), say("It didn't copy: select the password and copy it yourself."))),
      (e: Error) => say(e.message),
    );
  return (
    <>
      <TableRow className={cx(editing && "border-b-0")}>
        <TableCell className={TD}>
          <div className="truncate font-semibold" title={name}>
            {name}
          </div>
          {account.company && (
            <div className="truncate text-ink-meta" title={account.site}>
              {account.site}
            </div>
          )}
          <div className="truncate text-ink-meta select-text @min-[34rem]/main:hidden" title={account.login}>
            {account.login}
          </div>
        </TableCell>
        <TableCell className={cx(TD, WIDE)}>
          <div aria-label={`Email for ${account.site}`} className="truncate select-text" title={account.login}>
            {account.login}
          </div>
        </TableCell>
        <TableCell className={TD}>
          {/* The password itself: a press shows or hides it, as the eye does. */}
          <button
            type="button"
            onClick={toggle}
            aria-label={shown === null ? `Password for ${account.site}, hidden: show it` : undefined}
            className="max-w-full cursor-pointer truncate rounded-control px-1.5 py-0.5 -mx-1.5 text-left font-mono hover:bg-hover"
          >
            {shown ?? DOTS}
          </button>
        </TableCell>
        <TableCell className={cx(TD, "text-right")}>
          <div className="inline-flex gap-1">
            <IconButton place="row" label={shown === null ? "Show password" : "Hide password"} onClick={toggle}>
              {shown === null ? <EyeIcon /> : <EyeSlashIcon />}
            </IconButton>
            <IconButton place="row" label="Copy password" onClick={copy}>
              <CopyIcon />
            </IconButton>
            <IconButton place="row" label="Edit" onClick={() => (setEditing(!editing), setShown(null), say(""))}>
              <PencilSimpleIcon />
            </IconButton>
          </div>
        </TableCell>
      </TableRow>
      {editing && (
        <TableRow className="hover:bg-transparent">
          <TableCell colSpan={4} className="px-4 pb-4 whitespace-normal">
            <EditAccount app={app} account={account} close={(line) => (setEditing(false), line && say(line))} saved={saved} />
          </TableCell>
        </TableRow>
      )}
    </>
  );
}

// The email and password the student uses on the site now: either or both. An email saved before a password that
// was refused counts as saved, so a second Save sends only the password (the bridge refuses the email Apply has now).
function EditAccount({ app, account, close, saved }: { app: App; account: JobSiteAccount; close: (said?: string) => void; saved: () => void }) {
  const [email, setEmail] = useState(account.login);
  const [password, setPassword] = useState("");
  const [has, setHas] = useState(account.login);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const newEmail = email.trim().toLowerCase() !== has.toLowerCase();
  const box = "h-9 min-w-0 flex-1 rounded-control border border-border-surface bg-panel px-3 text-body outline-none focus:border-brand focus:ring-1 focus:ring-brand";
  const save = async () => {
    setBusy(true);
    setError("");
    const lines: string[] = [];
    try {
      if (newEmail) {
        lines.push((await app.change_email!(account.site, email.trim())).said);
        setHas(email.trim());
        saved();
      }
      if (password) lines.push((await app.change_password!(account.site, password)).said);
      close(lines.join(" "));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  return (
    <form
      className="grid gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <p className="text-detail text-ink-meta">If you changed it on the site, type the email or password you use there now. Auto Apply signs in with them from then on.</p>
      <div className="flex flex-wrap items-center gap-2">
        <input autoFocus type="email" value={email} readOnly={busy} onChange={(e) => setEmail(e.target.value)} autoComplete="email" spellCheck={false} aria-label={`Your email for ${account.site}`} className={box} />
        <input
          type="password"
          value={password}
          readOnly={busy}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="new-password"
          placeholder="New password (blank keeps it)"
          aria-label={`Your password for ${account.site}`}
          className={box}
        />
        <Button type="submit" tone="primary" size="sm" disabled={busy || (!newEmail && !password)}>
          {busy ? "Saving…" : "Save"}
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
      className="h-9 min-w-0 flex-1 basis-40 rounded-control border border-border-surface bg-panel px-3 text-body outline-none focus:border-brand focus:ring-1 focus:ring-brand"
    />
  );
  return (
    <form
      className="mt-3 grid grid-cols-[minmax(0,1fr)] gap-2"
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
      <div className="flex flex-wrap items-center gap-2">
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
