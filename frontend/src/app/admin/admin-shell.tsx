"use client";

import { ArrowLeftIcon, SidebarSimpleIcon } from "@phosphor-icons/react/ssr";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { CSSProperties, ReactNode } from "react";

import { Logo } from "@/components/logo";
import { Tip } from "@/components/ui/tip";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
  useSidebar,
} from "@/components/shadcn/sidebar";
import { cn } from "@/lib/cn";
import { useIsMac } from "@/lib/use-mac";

import { ADMIN_PAGES } from "./pages";

/**
 * The admin shell (KAN-879, redrawn in KAN-1010): shadcn's sidebar, white
 * with a hairline edge as the seeker rail is, beside the page on the
 * near-white ground. It collapses to its icons (the button at its foot,
 * Cmd or Ctrl+B, or a click on its edge), each icon then naming itself in
 * a tooltip, and below md it is a sheet that the top bar opens.
 *
 * THE COLLAPSE IS AN ICON IN THE HEAD, at the lockup's right end. Collapsed,
 * the panel's head has room for the mark alone, so the mark turns into the
 * expand icon under the pointer or keyboard focus, in its place, and a
 * click there expands: the mark never moves and no second icon crowds it.
 * It was a full row at the foot, "Collapse" with its shortcut, which the
 * user found too heavy for a control used now and then (2026-12-01).
 *
 * THE COLLAPSE GLIDES. The sidebar's width and the page beside it move
 * together over 300ms on `--ease-glide`, and the words fade as the panel
 * narrows, so the icons never move. The first shell (KAN-879) had no
 * transition: the panel snapped from 240px to 64px and the page jumped
 * 176px in one frame, and the user found it lavender, "AI-ish" and
 * unfinished (2026-12-01). White, dark and inset shells were drawn on the
 * real page, and the user picked white.
 *
 * THE LOGO IS THE LOCKUP: the mark and the wordmark, a hairline, then
 * "Admin" in the quiet grey, 8px apart so the collapse icon fits beside it
 * in the 240px panel (at 10px, "Admin" was cut to "Admi"), so the area's name reads as a label on the
 * brand, never as the brand. The mark alone stays on the collapsed panel.
 *
 * NO SECTION LINKS. Each page's sections were listed under it behind a
 * chevron (2026-11-19 to 2026-12-01): four pages with an arrow each and a
 * second menu that repeated the cards' own titles. The cards keep their
 * ids (`./pages.ts`), so an address with a fragment still lands on one.
 *
 * The current row is the brand tint with the brand ink, restated for hover
 * and press: shadcn's button paints `hover:` and `active:` fills that beat
 * a `data-active:` class, so the current row turned grey under the pointer
 * (`components/app-sidebar.tsx`, CURRENT_ITEM, says why).
 */

const ROW = "h-9 gap-3 px-2.5 text-label transition-colors";
const QUIET = "text-ink-muted hover:bg-ink/5 hover:text-ink active:bg-ink/5 active:text-ink";
const CURRENT =
  "data-active:bg-brand-tint data-active:text-brand-ink data-active:font-medium hover:bg-brand-tint hover:text-brand-ink active:bg-brand-tint active:text-brand-ink";
/** A row's words, which fade as the panel collapses and its width closes over them. */
const WORDS = "transition-opacity duration-200 group-data-[collapsible=icon]:opacity-0";
const ICON = "size-[18px]!";

/** Every part that moves with the collapse takes the app's glide, a touch longer than shadcn's 200ms linear. */
const MOTION =
  "[&_[data-slot=sidebar-gap]]:duration-300 [&_[data-slot=sidebar-gap]]:ease-(--ease-glide) [&_[data-slot=sidebar-container]]:duration-300 [&_[data-slot=sidebar-container]]:ease-(--ease-glide)";

export function AdminShell({
  defaultOpen,
  children,
}: {
  defaultOpen: boolean;
  children: ReactNode;
}) {
  const pathname = usePathname();

  return (
    <SidebarProvider
      defaultOpen={defaultOpen}
      style={{ "--sidebar-width": "15rem", "--sidebar-width-icon": "3.5rem" } as CSSProperties}
      // White, as the cards are: the cards stand on their hairlines (`./panel.tsx`). The
      // near-white app ground read as a dirty grey beside the white sidebar (KAN-1010).
      className={cn("bg-panel", MOTION)}
    >
      <Sidebar collapsible="icon" className="border-border-surface">
        {/* The panel's own white, under shadcn's lavender, on the desktop column and
            the phone's sheet alike: the sheet takes no class from here. */}
        <div className="bg-panel flex size-full flex-col">
          <SidebarHeader className="group/head relative h-16 flex-row items-center gap-2 pr-2.5 pl-3.5">
            <Link
              href="/admin/scrape-health"
              aria-label="WorkIt Admin"
              className={cn(
                "rounded-control focus-visible:ring-brand-ring flex min-w-0 items-center gap-2 overflow-hidden transition-opacity focus-visible:ring-2 focus-visible:outline-none",
                // Collapsed, the expand icon takes the mark's place under the pointer.
                "group-data-[collapsible=icon]:group-hover/head:opacity-0 group-data-[collapsible=icon]:group-has-[button:focus-visible]/head:opacity-0",
              )}
            >
              <Logo size="mark" decorative className="h-6" />
              <span className={cn("flex items-center gap-2", WORDS)}>
                <Logo size="wordmark" decorative className="h-6" />
                <span className="bg-border-surface h-4 w-px" aria-hidden />
                <span className="text-label text-ink-meta font-medium">Admin</span>
              </span>
            </Link>
            <SidebarToggle />
          </SidebarHeader>

          <SidebarContent>
            <SidebarGroup>
              <SidebarMenu className="gap-1">
                {ADMIN_PAGES.map(({ href, label, icon: Icon }) => {
                  const current = pathname === href || pathname.startsWith(`${href}/`);
                  return (
                    <SidebarMenuItem key={href}>
                      <SidebarMenuButton
                        isActive={current}
                        tooltip={label}
                        render={<Link href={href} aria-current={current ? "page" : undefined} />}
                        className={cn(ROW, current ? CURRENT : QUIET)}
                      >
                        <Icon weight={current ? "fill" : "regular"} aria-hidden className={ICON} />
                        <span className={WORDS}>{label}</span>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  );
                })}
              </SidebarMenu>
            </SidebarGroup>
          </SidebarContent>

          <SidebarFooter className="px-2 pb-3">
            <SidebarMenu className="gap-1">
              <SidebarMenuItem>
                <SidebarMenuButton
                  tooltip="Back to WorkIt"
                  render={<Link href="/go-home" />}
                  className={cn(ROW, QUIET)}
                >
                  <ArrowLeftIcon aria-hidden className={ICON} />
                  <span className={WORDS}>Back to WorkIt</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </SidebarMenu>
          </SidebarFooter>
        </div>
        <SidebarRail />
      </Sidebar>

      <div className="relative flex min-w-0 flex-1 flex-col">
        <div className="border-border-surface bg-panel flex h-14 items-center gap-3 border-b px-4 md:hidden">
          <SidebarTrigger aria-label="Open Menu" className={QUIET} />
          <Logo size="mark" decorative className="h-6" />
          <span className="text-label text-ink-meta font-medium">Admin</span>
        </div>
        {children}
      </div>
    </SidebarProvider>
  );
}

/**
 * Collapse and expand, an icon at the head's right end. Collapsed, it sits
 * over the mark, unseen until the head is under the pointer or it has the
 * keyboard's focus. A phone's sheet has nothing to collapse, so it draws
 * none. Its tooltip names the shortcut, Cmd+B on a Mac and Ctrl+B elsewhere.
 */
function SidebarToggle() {
  const { open, isMobile, toggleSidebar } = useSidebar();
  const mac = useIsMac();
  if (isMobile) return null;
  const label = open ? "Collapse Sidebar" : "Expand Sidebar";
  return (
    <Tip label={`${label} (${mac ? "⌘B" : "Ctrl+B"})`} side="right">
      <button
        type="button"
        onClick={toggleSidebar}
        aria-expanded={open}
        aria-label={label}
        className={cn(
          "rounded-control text-ink-meta hover:text-ink focus-visible:ring-brand-ring hover:bg-ink/5 ml-auto flex size-8 shrink-0 items-center justify-center transition-[opacity,background-color,color] focus-visible:ring-2 focus-visible:outline-none",
          // Collapsed: centred over the mark (31px wide, 14px in, so 14px for a 32px button).
          "group-data-[collapsible=icon]:absolute group-data-[collapsible=icon]:top-1/2 group-data-[collapsible=icon]:left-3.5 group-data-[collapsible=icon]:-translate-y-1/2",
          "group-data-[collapsible=icon]:opacity-0 group-data-[collapsible=icon]:group-hover/head:opacity-100 group-data-[collapsible=icon]:focus-visible:opacity-100",
        )}
      >
        <SidebarSimpleIcon aria-hidden className={ICON} />
      </button>
    </Tip>
  );
}
