"use client";

import { SignInIcon } from "@phosphor-icons/react/ssr";
import type { ElementType, ReactNode } from "react";

import { Avatar } from "./avatar.tsx";
import { cn } from "./cn.ts";
import { SignOutIcon, UserIcon } from "./icons.tsx";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "./dropdown-menu.tsx";

/**
 * The account cluster's menu — everything that is about you rather than about
 * the work. Both bars use it. The company bar's trigger is the bare 32px
 * avatar; the seeker bar passes its own (the 40px photo with the name and
 * email beside it) as `children`, so the block people already click on is
 * the one that opens it (see (seeker)/account-status.tsx).
 *
 * Settings used to be a bare gear beside the bell, then a row in here: the
 * trade this component exists to make, a slot of top-bar width for a click
 * of depth. Both shells have since moved it to the foot of their panel, where
 * a dashboard keeps the controls for how the app works, so neither passes it.
 *
 * Profile made the same move and came back out to the nav, which is the
 * useful half of the story: the trade turns on how often you return to a
 * screen, not on whether it is "about you". A seeker reopens their profile
 * throughout a hunt; nobody reopens settings. Same menu, same reasoning,
 * opposite answer.
 *
 * `items` is a prop rather than a constant so each shell's layout owns its
 * rows, and the routes a shell can reach are declared in that shell and
 * nowhere else. Neither shell passes any today, which leaves the header and
 * Sign Out.
 *
 * A client component: a menu needs open state, focus management and a portal.
 * It is a leaf, so the bar around it still renders on the server.
 *
 * `icon` is a rendered element, not a component. Both shells are server
 * components and this one is not, so an item crosses the RSC boundary: a
 * component is a function, and functions cannot be serialised into a client
 * component's props — React throws rather than rendering. An element is data by
 * the time it is handed over, so it makes the trip. Sizing it at the call site
 * is the cost, which is why the shells pass `className="size-4"` themselves.
 *
 * The menu opens on who you are: the photo, the name and the email, since
 * below xl the bar shows the photo alone and nothing else on a phone says
 * which account is signed in. A plain block rather than DropdownMenuLabel,
 * which Base UI only allows inside a Group. The header needs a `name`; Sign
 * Out needs only `onSignOut`, so a seeker whose /auth/me failed can still get
 * out. Without `onSignOut` the one row is Sign In instead.
 *
 * SHARED WITH WORKIT AUTO APPLY'S WINDOW (KAN-944, D36). The links are
 * `linkAs` (next/link's `Link` on the website, components/account-menu.tsx,
 * which also clears the browser's drafts before Sign Out); the window's rows
 * are actions (`onSelect`), and its Sign Out can be off with a reason
 * (`signOutNote`: Apply refuses it while a run goes).
 *
 * The dropdown is the shared menu (./dropdown-menu.tsx), and its rows and
 * corner are every menu's (KAN-1161). It looks like WorkIt because globals.css
 * maps shadcn's role names onto WorkIt's tokens (--popover is --color-panel,
 * and the highlighted row's --accent is --color-hover).
 */
export type AccountMenuItem = {
  label: string;
  icon: ReactNode;
} & ({ href: string; onSelect?: never } | { onSelect: () => void; href?: never });

type AccountMenuProps = {
  /** The account's full name. Omit when nobody is signed in (or the API is
   *  down), and the trigger shows a person glyph rather than a made-up name. */
  name?: string;
  /** The sign-in email, printed under the name in the menu's header. */
  email?: string;
  /** The profile photo's signed URL; initials when absent. */
  src?: string | null;
  items: readonly AccountMenuItem[];
  /**
   * A Server Action, passed down from the shell's layout — see
   * src/app/actions.ts. Pass it whenever someone is signed in, even if the
   * API could not name them; without it the menu offers Sign In instead.
   */
  onSignOut?: () => void | Promise<void>;
  /** The trigger's accessible name when there is no `name` to build it from.
   *  Pass the words the trigger shows ("Signed In, account menu") so a voice
   *  user can say what they see (WCAG 2.5.3); defaults to "Your Account". */
  label?: string;
  /** What the trigger shows, in place of the default 32px avatar. Inline
   *  elements only: the trigger is a <button>, which may not hold a div or a
   *  p. */
  children?: ReactNode;
  /** What an item and Sign In render as a link (see above). */
  linkAs?: ElementType;
  /** Sign Out is off, and this says why under it. */
  signOutNote?: ReactNode;
  /** Sign Out's words, "Signing Out…" while it goes. */
  signOutLabel?: string;
  /** The menu opened or closed (the window asks Apply then whether a run goes). */
  onOpenChange?: (open: boolean) => void;
};

export function AccountMenu({
  name,
  email,
  src,
  items,
  onSignOut,
  label = "Your Account",
  children,
  linkAs: LinkAs = "a",
  signOutNote,
  signOutLabel = "Sign Out",
  onOpenChange,
}: AccountMenuProps) {
  return (
    <DropdownMenu onOpenChange={onOpenChange}>
      <DropdownMenuTrigger
        /* Starts with the visible name, so a voice user who says it reaches
         * the button (WCAG 2.5.3). */
        aria-label={name ? `${name}, account menu` : label}
        /* cursor-pointer is not redundant: Tailwind v4's preflight sets
         * `cursor: default` on buttons, so a <button> trigger shows an arrow
         * where the <Link> this replaced showed a hand. */
        /* A passed-in trigger (the seeker's photo, name and email) is a
         * wide block that opens a menu, so from lg, where the name and email
         * show, it fills as a pill on hover to read as a control rather than
         * a label. Below lg it is the photo alone, like the company bar's
         * avatar. The pill's right padding hangs into the bar's gutter
         * (lg:-mr-4), so at rest the name and email end at the page's right
         * edge, as the title starts at its left (KAN-1069); only the hover
         * fill reaches past it. */
        className={cn(
          "focus-visible:ring-brand-ring flex cursor-pointer items-center rounded-full focus-visible:ring-2 focus-visible:outline-none",
          children &&
            "lg:hover:bg-hover min-w-0 gap-3 text-left transition-colors lg:-mr-4 lg:py-1 lg:pr-4 lg:pl-1",
        )}
      >
        {children ??
          (name ? (
            <Avatar name={name} src={src} className="text-note size-8" />
          ) : (
            <span className="bg-brand-tint text-brand flex size-8 items-center justify-center rounded-full">
              <UserIcon className="size-4" />
            </span>
          ))}
      </DropdownMenuTrigger>

      {/* align="end" because the trigger is the last thing in the bar: a menu
          anchored to its start would hang off the right edge. The width
          override replaces the stock w-(--anchor-width), which would otherwise
          size the menu to the 32px avatar and leave min-w-32 to rescue it;
          224px fits a name and an email beside the header's photo. A
          passed-in trigger is a pill about that wide from lg, so there the
          menu takes its width and the two share both edges. The 12px corner
          is the rows' 6px plus the 6px round them. */}
      <DropdownMenuContent
        align="end"
        sideOffset={8}
        className={cn("w-56", children && "lg:w-(--anchor-width) lg:min-w-56")}
      >
        {/* Who you are, unless the trigger already says so. A passed-in
            trigger (the seeker's) prints the name and email beside the photo
            from lg, so repeating them atop the menu there is noise; below lg
            it is the photo alone, and the header is the one place on a phone
            that names the account. The company bar's bare avatar always
            needs it. */}
        {name && (
          <div className={cn(children && "lg:hidden")}>
            <div className="flex items-center gap-2.5 px-2.5 py-1.5">
              <Avatar name={name} src={src} className="text-note size-8" />
              <div className="min-w-0">
                <p className="text-label text-ink truncate">{name}</p>
                {email && <p className="text-note text-ink-meta truncate">{email}</p>}
              </div>
            </div>
            <DropdownMenuSeparator />
          </div>
        )}

        {items.map(({ href, onSelect, label, icon }) =>
          href ? (
            <DropdownMenuItem key={href} render={<LinkAs href={href} />}>
              <span className="text-ink flex shrink-0">{icon}</span>
              {label}
            </DropdownMenuItem>
          ) : (
            <DropdownMenuItem key={label} onClick={onSelect}>
              <span className="text-ink flex shrink-0">{icon}</span>
              {label}
            </DropdownMenuItem>
          ),
        )}

        {/* No rule above Sign Out (KAN-1161): in a menu of two or three rows
            it cut the menu in half, and the icon and the words already say
            which row ends the session. The one rule left is the header's,
            between who you are and what you can click. */}
        {onSignOut ? (
          <>
            <DropdownMenuItem
              disabled={!!signOutNote}
              onClick={() => {
                void onSignOut();
              }}
            >
              <span className="text-ink flex shrink-0">
                <SignOutIcon className="size-4" />
              </span>
              {signOutLabel}
            </DropdownMenuItem>
            {signOutNote && (
              <p className="text-note text-ink-meta pr-2.5 pb-1.5 pl-8.5">{signOutNote}</p>
            )}
          </>
        ) : (
          <DropdownMenuItem render={<LinkAs href="/login" />}>
            <span className="text-ink flex shrink-0">
              <SignInIcon aria-hidden className="size-4" />
            </span>
            Sign In
          </DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
