// The profile menu at the top bar's end, as WorkIt's website has it (frontend/src/components/account-menu.tsx): the
// student's photo, or their initials, opens on their name and email, then Open WorkIt, Settings and Sign Out. While a
// run goes, Sign Out is off with the reason under it: Apply refuses it until the run ends (Bridge.sign_out).
import { ArrowSquareOutIcon, BrowserIcon, GearIcon, SignOutIcon, UserIcon } from "@phosphor-icons/react";
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

import type { App, Who } from "./bridge.ts";
import { cx, useDismiss } from "./ui.tsx";

// `running`: the window's state says a run goes. The menu also asks Apply as it opens, which knows of a run that has no
// board yet.
export function AccountMenu({ app, onSettings, settings, running, fail }: { app: App; onSettings: () => void; settings: boolean; running: boolean; fail: (message: string) => void }) {
  const [who, setWho] = useState<Who | null>(null);
  const [photo, setPhoto] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [asked, setAsked] = useState(false); // Apply said a run goes, when the menu last opened
  useEffect(() => {
    if (open) app.status?.().then((s) => setAsked(s.running), () => setAsked(false));
  }, [app, open]);
  const busy = running || asked;
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [root], button);
  useEffect(() => {
    let live = true;
    // Then the photo, which may come late or never. Without an answer the menu still has Settings and Sign Out.
    app.account?.().then((got) => {
      if (!live || !got.name) return;
      setWho(got);
      return app.photo?.().then((url) => live && setPhoto(url));
    }).catch(() => {});
    return () => void (live = false);
  }, [app]);
  if (!app.settings_state && !app.sign_out) return null; // a window with no app methods
  const signOut = () => {
    setLeaving(true);
    app.sign_out!() // the window then shows the sign-in page
      .catch((e: Error) => fail(e.message))
      .finally(() => (setLeaving(false), setOpen(false)));
  };
  // The arrows move through the rows, and Tab leaves the menu, as the website's does.
  const keys = (e: KeyboardEvent) => {
    if (e.key === "Tab") setOpen(false);
    const step = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
    if (!open || !step) return;
    e.preventDefault();
    const rows = [...root.current!.querySelectorAll<HTMLElement>("[role=menuitem]:not(:disabled)")];
    const at = rows.indexOf(document.activeElement as HTMLElement);
    rows[at < 0 ? (step > 0 ? 0 : rows.length - 1) : (at + step + rows.length) % rows.length]?.focus();
  };
  return (
    <div ref={root} className="relative ml-1 shrink-0" onKeyDown={keys}>
      <button
        ref={button}
        aria-label={who?.name ? `${who.name}, account menu` : "Account menu"}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex cursor-pointer rounded-full transition hover:opacity-85 active:scale-98"
      >
        <Avatar who={who} photo={photo} />
      </button>
      {open && (
        <div className="absolute top-full right-0 z-30 mt-4 w-64 rounded-card border border-border bg-panel p-1 shadow-lift">
          {who?.name && (
            <div className="mb-1 flex items-center gap-2.5 border-b border-border px-2 pt-1.5 pb-2.5">
              <Avatar who={who} photo={photo} />
              <div className="min-w-0 select-text">
                <p className="truncate font-semibold" title={who.name}>
                  {who.name}
                </p>
                <p className="truncate text-note text-ink-meta" title={who.email}>
                  {who.email}
                </p>
              </div>
            </div>
          )}
          <div role="menu" aria-label="Account">
            {app.open_workit && (
              // The rest of WorkIt (Experiences, Documents, Profile, Tailor) is the website's, in the student's browser.
              <Item icon={<BrowserIcon className="size-4.5" />} press={() => (setOpen(false), void app.open_workit!("home").catch((e: Error) => fail(e.message)))}>
                Open WorkIt
                <ArrowSquareOutIcon aria-hidden className="ml-auto size-4 text-ink-meta" />
              </Item>
            )}
            {app.settings_state && (
              <Item icon={<GearIcon className="size-4.5" />} on={settings} press={() => (setOpen(false), onSettings())}>
                Settings
              </Item>
            )}
            {app.sign_out && (
              <>
                <Item icon={<SignOutIcon className="size-4.5" />} disabled={leaving || busy} describedBy={busy ? "sign-out-why" : undefined} press={signOut}>
                  {leaving ? "Signing Out…" : "Sign Out"}
                </Item>
                {busy && (
                  <p id="sign-out-why" className="px-2 pb-1.5 pl-9 text-note text-ink-meta">
                    WorkIt is applying. Stop each application in the Apply tab, or wait until it's done, to sign out.
                  </p>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function Item({ icon, on, disabled, describedBy, press, children }: { icon: ReactNode; on?: boolean; disabled?: boolean; describedBy?: string; press: () => void; children: ReactNode }) {
  return (
    <button
      role="menuitem"
      aria-current={on ? "page" : undefined}
      aria-describedby={describedBy}
      disabled={disabled}
      onClick={press}
      className={cx("flex w-full cursor-pointer items-center gap-2.5 rounded-control px-2 py-2 text-left hover:bg-hover disabled:cursor-default disabled:opacity-50", on && "bg-hover")}
    >
      {icon}
      {children}
    </button>
  );
}

// The photo, or initials when there is none, as the website's Avatar draws them; a person until WorkIt says who.
function Avatar({ who, photo }: { who: Who | null; photo: string | null }) {
  const initials = (who?.name ?? "")
    .split(" ")
    .map((word) => word[0] ?? "")
    .join("")
    .slice(0, 2)
    .toUpperCase();
  return (
    <span aria-hidden className="grid size-9 shrink-0 place-items-center overflow-hidden rounded-full bg-brand-tint text-label font-semibold text-brand">
      {photo ? <img src={photo} alt="" className="size-full object-cover" /> : initials || <UserIcon className="size-4.5" />}
    </span>
  );
}
