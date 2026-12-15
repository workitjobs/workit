// The top bar's end, as WorkIt's website has it, drawn from the same parts (KAN-944, D36,
// frontend/src/shared-ui/): the bell (notifications-bell.tsx) and the account (account-menu.tsx), its trigger the
// photo with the name and email beside it (shell.tsx's AccountChip). The app's own rows: Open WorkIt and Settings; while
// a run goes, Sign Out is off with the reason under it, since Apply refuses it until the run ends (Bridge.sign_out).
import { BrowserIcon, GearIcon } from "@phosphor-icons/react";
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ComponentProps } from "react";

import { AccountMenu, type AccountMenuItem } from "../../../frontend/src/shared-ui/account-menu.tsx";
import { notificationItems } from "../../../frontend/src/shared-ui/notification-items.ts";
import { NotificationsBell } from "../../../frontend/src/shared-ui/notifications-bell.tsx";
import { AccountChip, BAR_ICON } from "../../../frontend/src/shared-ui/shell.tsx";
import type { App, Who } from "./bridge.ts";

// Where a shared link goes in the window: the rail's rows, the bell's rows and the account menu render this anchor in
// place of the website's next/link. The window has no address of its own, so it never follows the link: it hands the
// website's path to the window's `go` (app.tsx), which shows its own page for it or opens the page on WorkIt.
export const Go = createContext<(href: string) => void>(() => {});
// Warms the page a link goes to before its press (2026-12-03): the window's `warm` (app.tsx) has the website's page in
// the web view fetch it, so the press often draws at once, as the website's own rail does (app-sidebar.tsx, RailLink).
// The pointer must rest on the link for INTENT_MS first, so a sweep across the rail fetches nothing; focus and touch
// warm at once, since a press follows them.
export const Warm = createContext<(href: string) => void>(() => {});
const INTENT_MS = 80;
export function WindowLink({ href, onClick, onPointerEnter, onPointerLeave, onFocus, onTouchStart, ...props }: ComponentProps<"a"> & { href: string }) {
  const go = useContext(Go);
  const warm = useContext(Warm);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const stop = () => {
    if (timer.current !== null) clearTimeout(timer.current);
    timer.current = null;
  };
  useEffect(() => stop, []);
  return (
    <a
      href={href}
      {...props}
      onPointerEnter={(e) => {
        onPointerEnter?.(e);
        stop();
        timer.current = setTimeout(() => {
          timer.current = null;
          warm(href);
        }, INTENT_MS);
      }}
      onPointerLeave={(e) => {
        onPointerLeave?.(e);
        stop();
      }}
      onFocus={(e) => {
        onFocus?.(e);
        warm(href);
      }}
      onTouchStart={(e) => {
        onTouchStart?.(e);
        warm(href);
      }}
      onClick={(e) => {
        onClick?.(e);
        stop();
        e.preventDefault();
        go(href);
      }}
    />
  );
}

export function Bell({ app }: { app: App }) {
  const load = useCallback(() => (app.notifications ? app.notifications().then(notificationItems, () => notificationItems(null)) : Promise.resolve(notificationItems(null))), [app]);
  const markRead = useCallback((ids?: string[]) => app.read_notifications?.(ids).catch(() => {}), [app]);
  if (!app.notifications) return null;
  return <NotificationsBell load={load} markRead={markRead} className={BAR_ICON} linkAs={WindowLink} />;
}

// `running`: the window's state says a run goes, so Sign Out is off and says why. The menu also asks Apply as it opens,
// which knows of a run that has no board yet.
export function Account({ app, onSettings, running, fail }: { app: App; onSettings: () => void; running: boolean; fail: (message: string) => void }) {
  const [who, setWho] = useState<Who | null>(null);
  const [photo, setPhoto] = useState<string | null>(null);
  const [leaving, setLeaving] = useState(false);
  const [asked, setAsked] = useState(false); // Apply said a run goes, when the menu last opened
  const opened = (open: boolean) => void (open && app.status?.().then((s) => setAsked(s.running), () => setAsked(false)));
  const busy = running || asked;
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
  const items: AccountMenuItem[] = [
    // The rest of WorkIt the window has no page for yet is the website's, in the student's browser.
    ...(app.open_workit ? [{ label: "Open WorkIt", icon: <BrowserIcon aria-hidden className="size-4" />, onSelect: () => void app.open_workit!("home").catch((e: Error) => fail(e.message)) }] : []),
    ...(app.settings_state ? [{ label: "Settings", icon: <GearIcon aria-hidden className="size-4" />, onSelect: onSettings }] : []),
  ];
  const signOut = () => {
    setLeaving(true);
    app.sign_out!() // the window then shows the sign-in page
      .catch((e: Error) => fail(e.message))
      .finally(() => setLeaving(false));
  };
  return (
    <AccountMenu
      name={who?.name || undefined}
      email={who?.email}
      src={photo}
      items={items}
      onSignOut={app.sign_out ? signOut : undefined}
      signOutLabel={leaving ? "Signing Out…" : "Sign Out"}
      signOutNote={busy ? "WorkIt is applying. Stop each application in Auto Apply, or wait until it's done, to sign out." : undefined}
      label="Account menu"
      linkAs={WindowLink}
      onOpenChange={opened}
    >
      <AccountChip name={who?.name || undefined} email={who?.email} src={photo} />
    </AccountMenu>
  );
}
