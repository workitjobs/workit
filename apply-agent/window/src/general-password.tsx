// Application Info's Job-Site Sign-Up (2026-12-09, the user's call): the student's general job-site password, which
// Auto Apply makes each new job-site account with (accounts.Accounts.new_password), and the email for new accounts
// beside it (Settings: the profile's, until the student picks another). It starts unset and is mandatory: Auto Apply
// never makes up a password, so Start runs nothing until it is set (accounts_tab.AccountsTab.unready). Each account
// keeps its own copy, which Settings changes, under Job-site accounts. It lives in the encrypted file on this Mac, as
// every job-site password does, never on WorkIt: the website's Workday Sign-Up keeps its own in the extension.
import { InfoIcon, KeyIcon } from "@phosphor-icons/react";
import { useState } from "react";

import { Tooltip, TooltipContent, TooltipTrigger } from "../../../frontend/src/shared-ui/tooltip.tsx";
import { Card } from "./answer-card.tsx";
import type { App, JobSiteAccounts } from "./bridge.ts";
import { FieldsForm } from "./settings.tsx";
import { Button, GLYPH, cx } from "./ui.tsx";

// Every new account gets the same password, where a random one went to each before (round 13 of KAN-1005's review):
// the form says to keep it for job sites only, so a site that leaks it never opens the student's email.
export const NOT_REUSED = "Use one you use nowhere else, not your email's: each new job-site account gets a copy.";

export const ABOUT_GENERAL =
  "The default password Auto Apply uses to create each new account on a job site. Change one account's own password in Settings, under Job-site accounts.";

export function GeneralPassword({ app, view, saved }: { app: App; view: JobSiteAccounts; saved: () => void }) {
  const [open, setOpen] = useState(false);
  const [line, setLine] = useState("");
  const set = view.chosen;
  return (
    <Card Icon={KeyIcon} title="Job-Site Sign-Up" about={`Auto Apply makes an account on each job site that needs one, with ${view.email ?? "your profile's email"} and this password.`}>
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
