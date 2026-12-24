import { Card } from "@/components/ui/card";
import { SectionHeading } from "@/components/ui/section-heading";
import { getProfile } from "@/lib/profile-actions";

import { ProfileSwitch } from "../profile-switch";

/**
 * Auto Apply (KAN-1075): how WorkIt Auto Apply, the Mac app, fills a
 * student's forms. Its one setting is Optional Cover Letters
 * (`optional_cover_letters`), which the app reads at each Start as the Fill
 * engine's `cover_letter` policy (`GET /apply-app/profile`). Off, a form
 * that only offers a cover letter gets none; a form that requires one
 * always gets one. Off by default, since one optional letter used most of a
 * day's AI (KAN-774). A failed profile read shows it off, as a fresh
 * account has it, and as Notifications does.
 */
export async function AutoApplySection() {
  const { profile } = await getProfile();

  return (
    <Card as="section" aria-labelledby="auto-apply" className="flex flex-col gap-4">
      <SectionHeading as="h3" id="auto-apply">
        Auto Apply
      </SectionHeading>
      {/* It names the desktop app (Mac and Windows, KAN-1154): on the website "Auto Apply" is also the queue the Chrome
          extension fills, and the extension never reads this switch. */}
      <p className="text-body text-ink-meta">Choose what the WorkIt desktop app writes for you.</p>
      <ul className="divide-border-subtle flex flex-col divide-y">
        <li className="flex items-center gap-4 py-3 first:pt-0 last:pb-0">
          <div className="min-w-0 flex-1">
            <p id="optional-cover-letters-label" className="text-label text-ink font-semibold">
              Optional Cover Letters
            </p>
            <p id="optional-cover-letters-line" className="text-note text-ink-meta">
              Write a cover letter when a form asks for one but doesn&apos;t require it. Each letter
              uses a large part of today&apos;s AI. A form that requires one always gets one.
            </p>
          </div>
          <ProfileSwitch
            field="optional_cover_letters"
            initialEnabled={profile?.optional_cover_letters ?? false}
            labelledBy="optional-cover-letters-label"
            describedBy="optional-cover-letters-line"
          />
        </li>
      </ul>
    </Card>
  );
}
