"use client";

import { ArrowLeftIcon, SidebarSimpleIcon } from "@phosphor-icons/react/ssr";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import type { CSSProperties, ReactNode } from "react";

import { Logo } from "@/components/logo";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
  useSidebar,
} from "@/components/shadcn/sidebar";
import { cn } from "@/lib/cn";

import { AdminSidebar } from "./admin-nav";
import { ADMIN_PAGES } from "./pages";

/**
 * DRAFT FOR THE DESIGN PICK (KAN-1010), NOT TO MERGE AS IS: three directions
 * for the admin shell on shadcn's sidebar, switched with `?shell=` on any
 * admin page (`white`, `dark`, `inset`; `current` is the shell on main).
 * The pick keeps one and deletes the switch.
 */
type Look = "white" | "dark" | "inset";
const LOOKS: readonly Look[] = ["white", "dark", "inset"];

/** One easing for every part that moves with the collapse: the app's glide, a touch longer than shadcn's 200ms linear. */
const MOTION =
  "[&_[data-slot=sidebar-gap]]:duration-300 [&_[data-slot=sidebar-gap]]:ease-(--ease-glide) [&_[data-slot=sidebar-container]]:duration-300 [&_[data-slot=sidebar-container]]:ease-(--ease-glide)";

const SKIN: Record<
  Look,
  { wrapper: string; sidebar: string; row: string; active: string; muted: string; page: string }
> = {
  white: {
    wrapper: "bg-app",
    sidebar: "border-border-surface [&>[data-slot=sidebar-inner]]:bg-panel",
    row: "text-ink-muted hover:bg-ink/5 hover:text-ink",
    active: "data-active:bg-brand-tint data-active:text-brand-ink",
    muted: "text-ink-meta",
    page: "",
  },
  dark: {
    wrapper: "bg-app",
    sidebar:
      "border-transparent [&>[data-slot=sidebar-inner]]:bg-inverse [&_path.text-ink]:text-on-inverse",
    row: "text-on-inverse/65 hover:bg-on-inverse/8 hover:text-on-inverse",
    active: "data-active:bg-on-inverse/12 data-active:text-on-inverse",
    muted: "text-on-inverse/50",
    page: "",
  },
  inset: {
    wrapper: "bg-app",
    sidebar: "[&>[data-slot=sidebar-inner]]:bg-transparent",
    row: "text-ink-muted hover:bg-ink/5 hover:text-ink",
    active: "data-active:bg-panel data-active:text-ink data-active:shadow-xs",
    muted: "text-ink-meta",
    page: "md:my-2 md:mr-2 md:rounded-shell md:bg-panel md:shadow-tile",
  },
};

export function AdminShell({ children }: { children: ReactNode }) {
  const asked = useSearchParams().get("shell");
  if (!LOOKS.includes(asked as Look)) {
    return (
      <div className="bg-app flex min-h-svh flex-col lg:h-svh lg:flex-row">
        <AdminSidebar />
        <div className="min-w-0 flex-1 lg:overflow-y-auto motion-safe:lg:scroll-smooth">
          {children}
        </div>
      </div>
    );
  }
  return <Shell look={asked as Look}>{children}</Shell>;
}

function Shell({ look, children }: { look: Look; children: ReactNode }) {
  const pathname = usePathname();
  const query = useSearchParams().toString();
  const skin = SKIN[look];
  const keep = (href: string) => `${href}?shell=${look}`;

  return (
    <SidebarProvider
      style={{ "--sidebar-width": "15rem", "--sidebar-width-icon": "3.5rem" } as CSSProperties}
      className={cn(skin.wrapper, MOTION)}
    >
      <Sidebar collapsible="icon" variant={look === "inset" ? "inset" : "sidebar"} className={skin.sidebar}>
        <SidebarHeader className="h-16 flex-row items-center px-3.5">
          <Link
            href={keep("/admin/scrape-health")}
            className="flex min-w-0 items-center gap-2.5 overflow-hidden rounded-control focus-visible:ring-brand-ring focus-visible:ring-2 focus-visible:outline-none"
            aria-label="WorkIt Admin"
          >
            <Logo size="mark" decorative className="h-6 group-data-[collapsible=icon]:mx-auto" />
            <span className="flex items-center gap-2.5 transition-opacity duration-200 group-data-[collapsible=icon]:opacity-0">
              <Logo size="wordmark" decorative className="h-6" />
              <span className={cn("h-4 w-px", look === "dark" ? "bg-on-inverse/20" : "bg-border-surface")} />
              <span className={cn("text-label font-medium tracking-wide", skin.muted)}>Admin</span>
            </span>
          </Link>
        </SidebarHeader>

        <SidebarContent>
          <SidebarGroup>
            <SidebarMenu className="gap-1">
              {ADMIN_PAGES.map(({ href, label, icon: Icon, sections }) => {
                const current = pathname === href || pathname.startsWith(`${href}/`);
                return (
                  <SidebarMenuItem key={href}>
                    <SidebarMenuButton
                      isActive={current}
                      tooltip={label}
                      render={<Link href={keep(href)} aria-current={current ? "page" : undefined} />}
                      className={cn("h-9 gap-3 px-2.5 text-label transition-colors", skin.row, skin.active)}
                    >
                      <Icon weight={current ? "fill" : "regular"} aria-hidden className="size-[18px]!" />
                      <span className="transition-opacity duration-200 group-data-[collapsible=icon]:opacity-0">
                        {label}
                      </span>
                    </SidebarMenuButton>
                    {look === "inset" && current && sections.length > 0 ? (
                      <SidebarMenuSub className="border-border-surface">
                        {sections.map((section) => (
                          <SidebarMenuSubItem key={section.id}>
                            <SidebarMenuSubButton
                              render={<Link href={`${pathname}?${query}#${section.id}`} />}
                              className="text-note text-ink-meta hover:text-ink hover:bg-ink/5"
                            >
                              {section.label}
                            </SidebarMenuSubButton>
                          </SidebarMenuSubItem>
                        ))}
                      </SidebarMenuSub>
                    ) : null}
                  </SidebarMenuItem>
                );
              })}
            </SidebarMenu>
          </SidebarGroup>
        </SidebarContent>

        <SidebarFooter className="px-2 pb-3">
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton
                tooltip="Back to WorkIt"
                render={<Link href="/go-home" />}
                className={cn("h-9 gap-3 px-2.5 text-label", skin.row)}
              >
                <ArrowLeftIcon aria-hidden className="size-[18px]!" />
                <span className="transition-opacity duration-200 group-data-[collapsible=icon]:opacity-0">
                  Back to WorkIt
                </span>
              </SidebarMenuButton>
            </SidebarMenuItem>
            <SidebarMenuItem>
              <CollapseButton className={skin.row} />
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>

      <div className={cn("relative flex min-w-0 flex-1 flex-col", skin.page)}>
        <div className="border-border-surface bg-panel flex h-14 items-center gap-3 border-b px-4 md:hidden">
          <SidebarTrigger aria-label="Open Menu" />
          <Logo size="mark" className="h-6" />
          <span className="text-label text-ink-meta">Admin</span>
        </div>
        {children}
      </div>
    </SidebarProvider>
  );
}

/** Collapse and expand, the footer's last row; also Cmd or Ctrl+B and a click on the sidebar's edge. */
function CollapseButton({ className }: { className: string }) {
  const { open, toggleSidebar } = useSidebar();
  const label = open ? "Collapse Sidebar" : "Expand Sidebar";
  return (
    <SidebarMenuButton
      tooltip={label}
      onClick={toggleSidebar}
      aria-expanded={open}
      className={cn("h-9 gap-3 px-2.5 text-label", className)}
    >
      <SidebarSimpleIcon aria-hidden className="size-[18px]!" />
      <span className="flex flex-1 items-center justify-between transition-opacity duration-200 group-data-[collapsible=icon]:opacity-0">
        Collapse
        <kbd className="text-note opacity-60">⌘B</kbd>
      </span>
    </SidebarMenuButton>
  );
}
