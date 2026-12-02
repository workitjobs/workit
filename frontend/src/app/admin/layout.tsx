import { cookies } from "next/headers";

import { AdminShell } from "./admin-shell";

/**
 * The admin shell (KAN-879, KAN-1010): the sidebar beside the page
 * (`admin-shell.tsx`). It reads no session: each page's API read decides
 * who is an admin, and a page's notFound() draws the root 404 in place of
 * this shell, so a student never sees it. It reads one cookie, shadcn's
 * `sidebar_state`, so a collapsed sidebar stays collapsed on the next page
 * and visit, drawn so on the server with nothing jumping as it loads.
 */
export default async function AdminLayout({ children }: LayoutProps<"/admin">) {
  const open = (await cookies()).get("sidebar_state")?.value !== "false";
  return <AdminShell defaultOpen={open}>{children}</AdminShell>;
}
