import { Card } from "@/components/ui/card";
import { LoadFailed } from "@/components/ui/load-failed";
import { SectionHeading } from "@/components/ui/section-heading";
import { getAvatar } from "@/lib/avatar-actions";
import { getProfile } from "@/lib/profile-actions";

import { ContactLinks } from "./contact-links";
import { PersonalDetails } from "./personal-details";

/**
 * Two cards, as Sign-In & Security has: Personal Details (the photo, name
 * and headline, ./personal-details) and Contact & Links (./contact-links),
 * each with its own Save. Contact & Links joined when My Profile went into
 * Home (2026-12-19). Delete Account moved to Sign-In & Security's foot
 * (KAN-364). A failed profile read shows one notice, never empty forms whose
 * Save would look like it clears the name.
 */
export async function PersonalSection() {
  const [{ profile }, avatar] = await Promise.all([getProfile(), getAvatar()]);

  if (!profile) {
    return (
      <Card as="section" aria-labelledby="personal" className="flex flex-col gap-4">
        <SectionHeading as="h3" id="personal">
          Personal Details
        </SectionHeading>
        <LoadFailed compact title="Your Details Aren't Loading Right Now">
          We couldn&apos;t reach your profile. Try again in a few minutes.
        </LoadFailed>
      </Card>
    );
  }
  return (
    <>
      <Card as="section" aria-labelledby="personal" className="flex flex-col gap-4">
        <SectionHeading as="h3" id="personal">
          Personal Details
        </SectionHeading>
        <PersonalDetails profile={profile} avatarUrl={avatar.url} />
      </Card>
      <Card as="section" aria-labelledby="contact" className="flex flex-col gap-4">
        <SectionHeading as="h3" id="contact">
          Contact &amp; Links
        </SectionHeading>
        <ContactLinks profile={profile} />
      </Card>
    </>
  );
}
