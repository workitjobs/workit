import { Suspense } from "react";

import { AdminShell } from "./admin-shell";

/**
 * The admin shell (KAN-879): a sidebar that links every admin page, beside
 * the page. It reads no session: each page's API read decides who is an
 * admin, and a page's notFound() draws the root 404 in place of this shell,
 * so a student never sees it. DRAFT (KAN-1010): `AdminShell` switches
 * between the shell on main and the directions under review (`?shell=`).
 */
export default function AdminLayout({ children }: LayoutProps<"/admin">) {
  return (
    <Suspense>
      <AdminShell>{children}</AdminShell>
    </Suspense>
  );
}
