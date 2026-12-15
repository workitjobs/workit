import { LightningRoundedIcon } from "@/components/custom-icons";
import { EmptyState } from "@/components/ui/empty-state";

/**
 * The Queue tab's page in WorkIt Auto Apply's window (D36): the app draws
 * the live queue itself, over this page, once the shell tells it this page
 * shows (`ready` or `page` with `/auto-apply`, lib/workit-app.ts). No
 * message asks the app to show it: the website only tells. So this page
 * reads nothing and says where the queue is, for the moment before the app
 * covers it. The website's queue and its Chrome extension notices make no
 * sense in the app.
 */
export function AppQueue() {
  return (
    <EmptyState Icon={LightningRoundedIcon} title="Your Queue Is in WorkIt Auto Apply">
      The app fills your queued applications and shows each one as it goes.
    </EmptyState>
  );
}
