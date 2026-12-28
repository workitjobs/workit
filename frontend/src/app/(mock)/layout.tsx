import { notFound } from "next/navigation";
import { Suspense } from "react";

import { RailSidebarProvider } from "@/components/app-sidebar";
import { SidebarInset, SidebarTrigger } from "@/components/shadcn/sidebar";
import { ShallowRouting } from "@/components/shallow-routing";

import {
  AccountChip,
  BAR_ICON,
  SHELL_COLUMN,
  SHELL_FRAME,
  SHELL_FRAME_STYLE,
  SHELL_PAGE,
  TopBar,
} from "../../shared-ui/shell.tsx";
import { BarTitle } from "../(seeker)/bar-title";
import { ScrollMemory } from "../(seeker)/scroll-memory";
import { SeekerSidebar } from "../(seeker)/seeker-sidebar";

/**
 * The seeker's frame around a design on made-up data, for `next dev` only (a
 * 404 in any other build). It is a route group of its own because
 * (seeker)/layout.tsx sends anyone signed out to /login, and a mock page has
 * no one's data to protect. So it reads no session and calls no API: the
 * rail and the bar are the real ones, and the account is the made-up
 * student. Filters in the address and Back work as in the app
 * (`ShallowRouting`, `ScrollMemory`). Never put a page here that reads or
 * saves real data.
 */
export default function MockLayout({ children }: { children: React.ReactNode }) {
  if (process.env.NODE_ENV !== "development") notFound();
  return (
    <RailSidebarProvider className={SHELL_FRAME} data-shell="seeker" style={SHELL_FRAME_STYLE}>
      <SeekerSidebar />
      <div className={SHELL_COLUMN}>
        <TopBar
          className="[scrollbar-gutter:stable] overflow-hidden"
          start={
            <SidebarTrigger
              aria-label="Open Menu"
              className={`${BAR_ICON} shrink-0 md:hidden [&_svg]:size-4`}
            />
          }
          title={<BarTitle home={null} />}
          end={<AccountChip name="Alex Rivera" email="Mock data" />}
        />
        <div className="flex min-h-0 flex-1 overflow-x-clip">
          <SidebarInset id="content" tabIndex={-1} className={SHELL_PAGE}>
            <div className="@container/main flex w-full flex-1 flex-col">
              <Suspense>
                <ShallowRouting>{children}</ShallowRouting>
              </Suspense>
            </div>
          </SidebarInset>
        </div>
      </div>
      <Suspense>
        <ScrollMemory />
      </Suspense>
    </RailSidebarProvider>
  );
}
