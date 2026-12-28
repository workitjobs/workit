// Job-Site Sign-Up (2026-12-09, the user's calls): what Auto Apply makes each new job-site account with. It heads the
// Job-Site Accounts tab (job-site-accounts.tsx) since 2026-12-22, the user's call: it was a part of the window's own
// Application Info, and the Mac app's web view now shows the website's Application Info, which has no such part. The email for new accounts is the profile's until the student picks another (AccountsTab.choose_email). The
// general job-site password (accounts.Accounts.new_password) starts unset and is mandatory: Auto Apply never makes up a
// password, so Start runs nothing until it is set (accounts_tab.AccountsTab.unready); Clear unsets it again (KAN-1172).
// Each shows in a box with a Change beside it; the password's box shows dots until the student presses them or the eye (app_window.Bridge.general_password),
// as the Job-Site Accounts tab does. Each account keeps its own copy of both, which that tab changes. Both live in the
// encrypted file on this Mac, as every job-site password does, never on WorkIt: the website's Workday Sign-Up keeps its
// own in the extension.
import { EyeIcon, EyeSlashIcon, InfoIcon, KeyIcon } from "@phosphor-icons/react";
import { useState, type ReactNode } from "react";

import { IconButton } from "../../../frontend/src/shared-ui/icon-button.tsx";
import { Tooltip, TooltipContent, TooltipTrigger } from "../../../frontend/src/shared-ui/tooltip.tsx";
import { Card } from "./answer-card.tsx";
import type { BankView } from "./bank.ts";
import type { App, JobSiteAccounts } from "./bridge.ts";
import { DOTS, FieldsForm } from "./fields-form.tsx";
import { Button, GLYPH, cx } from "./ui.tsx";

// Every new account gets the same password, where a random one went to each before (round 13 of KAN-1005's review):
// the form says to keep it for job sites only, so a site that leaks it never opens the student's email.
export const NOT_REUSED = "Use one you use nowhere else, not your email's: each new job-site account gets a copy.";

export const ABOUT_GENERAL =
  "The default password Auto Apply uses to create each new account on a job site. Change one account's own password in its row below.";

// The box a value in use shows in: a field's size and border, read only.
const BOX = "flex h-9 w-full max-w-sm min-w-0 items-center rounded-control border border-border-surface bg-panel pl-3";

// The profile's email, from WorkIt's answers (GET /answers): undefined while they can't be read.
export const profileEmail = (got: BankView | null) => got?.profile?.find((s) => s.section === "identity")?.facts.find(([key]) => key === "email")?.[1] || undefined;

// `profileEmail`: the profile's email, from WorkIt's answers (undefined while they can't be read).
export function SignUp({ app, view, profileEmail, saved }: { app: App; view: JobSiteAccounts; profileEmail?: string; saved: () => void }) {
  return (
    <Card Icon={KeyIcon} title="Job-Site Sign-Up" about="Auto Apply makes an account on each job site that needs one, with this email and password.">
      <NewAccountEmail app={app} email={view.email ?? null} profileEmail={profileEmail} saved={saved} />
      <GeneralPassword app={app} set={view.chosen} rule={view.rule} saved={saved} />
    </Card>
  );
}

// A value in its box, Change beside it, and the line the last save said.
function InUse({ box, change, more, line }: { box: ReactNode; change: () => void; more?: ReactNode; line: string }) {
  return (
    <div className="mt-3 flex flex-wrap items-center gap-3">
      {box}
      <Button size="sm" onClick={change}>
        Change
      </Button>
      {more}
      {line && (
        <p role="status" className="text-ink-meta">
          {line}
        </p>
      )}
    </div>
  );
}

// The email for new accounts: the profile's, until the student picks another. Accounts made before keep their own.
function NewAccountEmail({ app, email, profileEmail, saved }: { app: App; email: string | null; profileEmail?: string; saved: () => void }) {
  const [open, setOpen] = useState(false);
  const [line, setLine] = useState("");
  const said = (words: string) => (setLine(words), saved());
  const used = email ?? profileEmail;
  return (
    <div className="mt-5 border-t border-border pt-4">
      <h3 className="font-semibold">Email for new accounts</h3>
      <p className="text-ink-meta">{email ? "Each new account is made with it. Accounts made before keep their own email." : "Your profile's email. Change it, and Auto Apply makes each new account with the new one."}</p>
      {open ? (
        <FieldsForm
          fields={[{ label: "Your email for new accounts", type: "email" }]}
          hint="Auto Apply makes each new account with this email. Accounts made before keep their own."
          save={([address]) => app.choose_email!(address)}
          close={(words) => (setOpen(false), words && said(words))}
        />
      ) : (
        <InUse
          box={
            <div aria-label="Email for new accounts" className={cx(BOX, "pr-3")}>
              <span className={cx("truncate select-text", !used && "text-ink-meta")} title={used}>
                {used ?? "Your profile's email"}
              </span>
            </div>
          }
          change={() => (setOpen(true), setLine(""))}
          more={
            email && (
              <Button size="sm" onClick={() => app.choose_email!("").then((got) => said(got.said), (e: Error) => setLine(e.message))}>
                Use profile email
              </Button>
            )
          }
          line={line}
        />
      )}
    </div>
  );
}

// The general job-site password: a form while unset (Start waits for it), else its box with dots until pressed.
function GeneralPassword({ app, set, rule, saved }: { app: App; set: boolean; rule: string; saved: () => void }) {
  const [open, setOpen] = useState(false);
  const [line, setLine] = useState("");
  const [shown, setShown] = useState<string | null>(null);
  const toggle = () => {
    if (shown !== null) return setShown(null);
    app.general_password!().then((got) => (setShown(got.password), setLine("")), (e: Error) => setLine(e.message));
  };
  return (
    <div className="mt-5 border-t border-border pt-4">
      <div className="flex items-center gap-1">
        <h3 className="font-semibold">General job-site password</h3>
        <Tooltip>
          <TooltipTrigger delay={150} aria-label="About the general job-site password" className={cx(GLYPH, "size-7")}>
            <InfoIcon className="size-4" />
          </TooltipTrigger>
          <TooltipContent side="top" sideOffset={6} className="max-w-64 text-left text-label leading-snug">
            {ABOUT_GENERAL}
          </TooltipContent>
        </Tooltip>
        {!set && <span className="ml-1 rounded-full bg-danger/10 px-2 py-0.5 text-note font-semibold text-danger">Required</span>}
      </div>
      <p className="text-ink-meta">{set ? "Each new account starts with it. Accounts made before keep their own." : "Not set yet. Auto Apply starts no run until you set it."}</p>
      {open || !set ? (
        <FieldsForm
          fields={[{ label: "General job-site password", type: "password" }]}
          hint={`${NOT_REUSED} It needs ${rule}.`}
          cancel={set}
          save={([password]) => app.choose_password!(password)}
          close={(said) => (setOpen(false), said && (setLine(said), saved()))}
        />
      ) : (
        <InUse
          box={
            <div className={cx(BOX, "pr-0.5")}>
              {/* The password itself: a press shows or hides it, as the eye does. */}
              <button
                type="button"
                onClick={toggle}
                aria-label={shown === null ? "General job-site password, hidden: show it" : undefined}
                className="min-w-0 flex-1 cursor-pointer truncate text-left font-mono"
              >
                {shown ?? DOTS}
              </button>
              <IconButton place="row" label={shown === null ? "Show password" : "Hide password"} onClick={toggle}>
                {shown === null ? <EyeIcon /> : <EyeSlashIcon />}
              </IconButton>
            </div>
          }
          change={() => (setOpen(true), setLine(""), setShown(null))}
          more={
            // Clear (KAN-1172): back to unset, so Start runs nothing until a new one is set. Accounts keep their own.
            <Button size="sm" onClick={() => app.choose_password!("").then(() => (setShown(null), saved()), (e: Error) => setLine(e.message))}>
              Clear
            </Button>
          }
          line={line}
        />
      )}
    </div>
  );
}
