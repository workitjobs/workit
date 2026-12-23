import "server-only";

import { PhoneIcon } from "@phosphor-icons/react/ssr";
import { Suspense, type ComponentType } from "react";

import { Avatar } from "@/components/avatar";
import { MailIcon, PencilIcon, PinIcon } from "@/components/icons";
import { Skeleton } from "@/components/shadcn/skeleton";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { LoadFailed } from "@/components/ui/load-failed";
import { SectionHeading } from "@/components/ui/section-heading";
import type { Result } from "@/lib/applicant-call";
import type { getAvatar } from "@/lib/avatar-actions";
import type { Bank } from "@/lib/bank-actions";
import type { ApplicantProfile, getProfile } from "@/lib/profile-actions";
import { linkText, phoneText, safeHref, siteName } from "@/lib/profile-links";

import { SECTION_CARD } from "../field-styles";
import { GitHubGlyph, LinkedInGlyph, OtherLinkGlyph, WebsiteGlyph } from "../link-glyphs";
import { SchoolLine, SchoolLineSkeleton } from "./school-line";

/**
 * The top of Home's right rail
 * (./frame.tsx, KAN-1107), the student as My Profile showed them, so Home holds both
 * where the search stands and who is searching. My Profile is gone: its
 * address forwards here (../profile/page.tsx), and Settings' Personal
 * Details edits everything this card shows (the photo, the name and the
 * headline, then Contact & Links in the card under them).
 *
 * One card: Profile's identity card as it was (the photo, the name, the
 * headline, Edit Profile to Settings), its facts list holding what is set:
 * the home location, the school, and from Contact & Links the email, the
 * phone and each link. A link not added is not shown: Finish Contact &
 * Links, a card under this one that listed each gap with Add, went at the
 * user's word the same day, with Top Skills: Home is for the search, and
 * neither card moved it.
 */

type ProfileRead = ReturnType<typeof getProfile>;
type AvatarRead = ReturnType<typeof getAvatar>;

/** The links Contact & Links keeps, as it names and draws them
 *  (../settings/personal/contact-links.tsx, LINKS). */
const LINKS = [
  { id: "linkedin_url", label: "LinkedIn", Icon: LinkedInGlyph },
  { id: "github_url", label: "GitHub", Icon: GitHubGlyph },
  { id: "portfolio_url", label: "Portfolio or Website", Icon: WebsiteGlyph },
  { id: "other_url", label: "Other Link", Icon: OtherLinkGlyph },
] as const;

const LINK =
  "text-ink hover:text-brand focus-visible:ring-brand-ring block truncate rounded-xs underline underline-offset-2 transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none";
const ROW = "flex min-w-0 items-start gap-2.5";
const GLYPH = "text-ink-meta mt-0.5 size-4 shrink-0";

/** The profile card. A failed read is the app's failed card in its place. */
export async function ProfileRail({
  profile,
  avatar,
  bank,
}: {
  profile: ProfileRead;
  avatar: AvatarRead;
  bank: Promise<Result<Bank>>;
}) {
  const [{ profile: read }, photo] = await Promise.all([profile, avatar]);
  if (!read) {
    return (
      <Card as="section" padding="none" aria-label="Your Profile" className={SECTION_CARD}>
        <LoadFailed compact title="Your Profile Isn't Loading Right Now">
          We couldn&apos;t reach your profile. Try again in a few minutes.
        </LoadFailed>
      </Card>
    );
  }
  return <ProfileCard profile={read} avatarUrl={photo.error ? null : photo.url} bank={bank} />;
}

function ProfileCard({
  profile,
  avatarUrl,
  bank,
}: {
  profile: ApplicantProfile;
  avatarUrl: string | null;
  bank: Promise<Result<Bank>>;
}) {
  const email = profile.contact_email ?? profile.email;
  const phone = profile.phone_number;
  const links = LINKS.flatMap(({ id, label, Icon }) => {
    const url = profile[id];
    if (!url) return [];
    return [{ id, label: (id === "other_url" && siteName(url)) || label, url, Icon }];
  });

  return (
    <Card
      as="section"
      padding="none"
      aria-labelledby="identity"
      className={`${SECTION_CARD} flex flex-col items-center text-center`}
    >
      {/* My Profile's identity card as it was: the photo leads the name
          as a logo leads a job title. */}
      <Avatar name={profile.full_name} src={avatarUrl} className="text-display size-24" />
      <SectionHeading id="identity" className="mt-4">
        {profile.full_name}
      </SectionHeading>
      {profile.headline && <p className="text-body text-ink-meta mt-0.5">{profile.headline}</p>}
      <ButtonLink
        href="/settings/personal"
        variant="secondary"
        size="sm"
        className="mt-5 w-full"
        aria-label="Edit Profile in Settings"
      >
        <PencilIcon />
        Edit Profile
      </ButtonLink>

      <ul className="border-border-subtle text-body text-ink-muted mt-5 flex w-full flex-col gap-3 border-t pt-5 text-left">
        {profile.location && (
          <li className={ROW}>
            <PinIcon className={GLYPH} />
            {profile.location}
          </li>
        )}
        <Suspense fallback={<SchoolLineSkeleton />}>
          <SchoolLine bank={bank} />
        </Suspense>
        <Fact Icon={MailIcon} label="Email" text={email} href={`mailto:${email}`} />
        {phone && (
          <Fact
            Icon={PhoneIcon}
            label="Phone"
            text={phoneText(phone)}
            href={`tel:${phone.replace(/[^\d+]/g, "")}`}
          />
        )}
        {links.map(({ id, label, url, Icon }) => (
          <Fact
            key={id}
            Icon={Icon}
            label={label}
            text={linkText(url)}
            href={safeHref(url)}
            external
          />
        ))}
      </ul>
    </Card>
  );
}

/** One contact fact: its glyph, then its value as a link where it is one.
 *  The glyph names it; the label is for a screen reader. */
function Fact({
  Icon,
  label,
  text,
  href,
  external = false,
}: {
  Icon: ComponentType<{ className?: string }>;
  label: string;
  text: string;
  href: string | null;
  external?: boolean;
}) {
  return (
    <li className={ROW}>
      <Icon aria-hidden className={GLYPH} />
      <span className="sr-only">{label}: </span>
      {href ? (
        <a
          href={href}
          title={text}
          {...(external && { target: "_blank", rel: "noopener noreferrer" })}
          className={`${LINK} min-w-0`}
        >
          {text}
          {external && <span className="sr-only"> (opens in a new tab)</span>}
        </a>
      ) : (
        <span title={text} className="block min-w-0 truncate">
          {text}
        </span>
      )}
    </li>
  );
}

/** The profile card while it loads, as Profile's own (KAN-561): the photo,
 *  the name and the headline as bars, Edit Profile's place and three facts. */
export function ProfileRailSkeleton() {
  return (
    <Card
      as="section"
      padding="none"
      aria-label="Your Profile"
      aria-busy="true"
      className={`${SECTION_CARD} flex flex-col items-center`}
    >
      <div aria-hidden="true" className="flex w-full flex-col items-center">
        <Skeleton className="size-24 rounded-full" />
        <div className="mt-4 flex h-7 items-center">
          <Skeleton className="h-5 w-36" />
        </div>
        <div className="mt-0.5 flex h-5 items-center">
          <Skeleton className="h-3.5 w-28" />
        </div>
        <Skeleton className="mt-5 h-9 w-full" />
        <div className="border-border-subtle mt-5 flex w-full flex-col gap-3 border-t pt-5">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-4 w-3/4" />
          ))}
        </div>
      </div>
    </Card>
  );
}
