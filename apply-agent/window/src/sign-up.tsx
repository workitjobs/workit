// Application Info's Job-Site Sign-Up (2026-12-09, the user's calls): what Auto Apply makes each new job-site account
// with. The email for new accounts is the profile's until the student picks another (AccountsTab.choose_email). The
// general job-site password (accounts.Accounts.new_password) starts unset and is mandatory: Auto Apply never makes up a
// password, so Start runs nothing until it is set (accounts_tab.AccountsTab.unready). Each account keeps its own copy
// of both, which the Job-Site Accounts tab changes. Both live in the encrypted file on this Mac, as every job-site
// password does, never on WorkIt: the website's Workday Sign-Up keeps its own in the extension.
import { InfoIcon, KeyIcon } from "@phosphor-icons/react";
import { useState } from "react";

import { Tooltip, TooltipContent, TooltipTrigger } from "../../../frontend/src/shared-ui/tooltip.tsx";
import { Card } from "./answer-card.tsx";
import type { App, JobSiteAccounts } from "./bridge.ts";
import { FieldsForm } from "./job-site-accounts.tsx";
import { Button, GLYPH, cx } from "./ui.tsx";

// Every new account gets the same password, where a random one went to each before (round 13 of KAN-1005's review):
// the form says to keep it for job sites only, so a site that leaks it never opens the student's email.
export const NOT_REUSED = "Use one you use nowhere else, not your email's: each new job-site account gets a copy.";

export const ABOUT_GENERAL =
  "The default password Auto Apply uses to create each new account on a job site. Change one account's own password in Auto Apply, under Job-Site Accounts.";

export function SignUp({ app, view, saved }: { app: App; view: JobSiteAccounts; saved: () => void }) {
  const [open, setOpen] = useState(false);
  const [line, setLine] = useState("");
  const set = view.chosen;
  return (
    <Card Icon={KeyIcon} title="Job-Site Sign-Up" about="Auto Apply makes an account on each job site that needs one, with this email and password.">
      <NewAccountEmail app={app} email={view.email ?? null} saved={saved} />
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
        <p className="text-ink-meta">{set ? "Set. Each new account starts with it. Accounts made before keep their own." : "Not set yet. Auto Apply starts no run until you set it."}</p>
        {open || !set ? (
          <FieldsForm
            fields={[{ label: "General job-site password", type: "password" }]}
            hint={`${NOT_REUSED} It needs ${view.rule}.`}
            cancel={set}
            save={([password]) => app.choose_password!(password)}
            close={(said) => (setOpen(false), said && (setLine(said), saved()))}
          />
        ) : (
          <div className="mt-3 flex items-center gap-3">
            <Button size="sm" onClick={() => (setOpen(true), setLine(""))}>
              Change
            </Button>
            {line && (
              <p role="status" className="text-ink-meta">
                {line}
              </p>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}

// The email for new accounts: the profile's, until the student picks another. Accounts made before keep their own.
function NewAccountEmail({ app, email, saved }: { app: App; email: string | null; saved: () => void }) {
  const [open, setOpen] = useState(false);
  const [line, setLine] = useState("");
  const said = (words: string) => (setLine(words), saved());
  return (
    <div className="mt-5 border-t border-border pt-4">
      <h3 className="font-semibold">Email for new accounts</h3>
      <p className="text-ink-meta">{email ? `${email}. Accounts made before keep their own email.` : "Your profile's email. Choose another, and Auto Apply makes each new account with it."}</p>
      {open ? (
        <FieldsForm
          fields={[{ label: "Your email for new accounts", type: "email" }]}
          hint="Auto Apply makes each new account with this email. Accounts made before keep their own."
          save={([address]) => app.choose_email!(address)}
          close={(words) => (setOpen(false), words && said(words))}
        />
      ) : (
        <div className="mt-3 flex items-center gap-3">
          <Button size="sm" onClick={() => (setOpen(true), setLine(""))}>
            Use another email
          </Button>
          {email && (
            <Button size="sm" onClick={() => app.choose_email!("").then((got) => said(got.said), (e: Error) => setLine(e.message))}>
              Use profile email
            </Button>
          )}
          {line && (
            <p role="status" className="text-ink-meta">
              {line}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
