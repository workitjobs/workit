import { KeyIcon } from "@phosphor-icons/react/ssr";
import { notFound } from "next/navigation";

import { EmptyState } from "@/components/ui/empty-state";
import { getAppMode } from "@/lib/workit-app-server";

/**
 * /auto-apply/accounts — Job-Site Accounts, a page only WorkIt for Mac's
 * window has (D36; the user's call, 2026-12-22). The app keeps each
 * job-site account's password on the Mac, encrypted, so the website never
 * holds one: the app draws the tab itself, as it draws the Queue, once the
 * shell tells it this page shows (`page`, lib/workit-app.ts). So this page
 * reads nothing and says where the accounts are, for the moment before the
 * app covers it. The tab heads with Job-Site Sign-Up, the general job-site
 * password a run needs, which sat in the app's own Application Info until
 * the app showed the website's.
 *
 * OUTSIDE THE APP IT IS NOT FOUND: the website has no accounts to show,
 * and Auto Apply's tabs draw no link to it there (../auto-apply-tabs.tsx).
 * So it has no title of its own: the 404 was named "Job-Site Accounts" in
 * the browser's tab. The app's bar names it in the app.
 */
export default async function JobSiteAccountsPage() {
  if (!(await getAppMode())) notFound();
  return (
    <EmptyState Icon={KeyIcon} title="Your Job-Site Accounts Are in the App">
      The app keeps each job site&apos;s email and password on this Mac, encrypted.
    </EmptyState>
  );
}
