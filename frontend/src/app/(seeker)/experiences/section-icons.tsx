import {
  CertificateIcon,
  GraduationCapIcon,
  ListBulletsIcon,
  PathIcon,
  RocketLaunchIcon,
  TrophyIcon,
  UsersThreeIcon,
  WrenchIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType } from "react";

import type { Section } from "@/lib/bank-actions";
import { cn } from "@/lib/cn";

/**
 * Each experience group's mark (KAN-440), read wherever the groups are named:
 * the section nav, the section cards and the resume editor's panel, so a
 * group wears one icon everywhere. Work Experience is a path (KAN-814): not
 * the sidebar's Jobs briefcase (2026-11-12, design-kit/icons), and not the
 * desk that replaced it, which read as a table. Scout's intake
 * (intake-steps.tsx) draws the same set. Skills is the seventh, a list of its own,
 * and every section the student named (KAN-498) wears one mark.
 */
export type SectionMarkId = Section | "skills" | "custom";

export const SECTION_ICONS: Record<
  SectionMarkId,
  ComponentType<{ className?: string; weight?: "regular" | "duotone" }>
> = {
  education: GraduationCapIcon,
  experience: PathIcon,
  projects: RocketLaunchIcon,
  leadership: UsersThreeIcon,
  awards: TrophyIcon,
  certifications: CertificateIcon,
  skills: WrenchIcon,
  custom: ListBulletsIcon,
};

/** A group's icon on a grey tile, beside a dialog's or a panel's title: the
 *  section list, the Skills dialog, the resume editor's Experiences picker
 *  and onboarding's resume preview. Grey, not brand (docs/design.md,
 *  Settled choices: the icon colour rule has no Experiences exception): it
 *  says what the group is, and brand is for what is on or picked. `small`
 *  is the 24px tile beside an entry's organization on the page's timeline
 *  (KAN-1129), the place a company's logo would take. */
export function SectionMark({
  id,
  small = false,
  className,
}: {
  id: SectionMarkId;
  small?: boolean;
  className?: string;
}) {
  const Glyph = SECTION_ICONS[id];
  return (
    <span
      aria-hidden
      className={cn(
        "bg-ink/5 text-ink-meta rounded-control flex shrink-0 items-center justify-center",
        small ? "size-6" : "size-8",
        className,
      )}
    >
      <Glyph className={small ? "size-3.5" : "size-4.5"} />
    </span>
  );
}

/** A group's icon in its card's heading on the Experiences page: the bare
 *  grey glyph, 18px, in the column the rows' chevrons take, so the
 *  heading's words and every row's title start on one edge. */
export function SectionGlyph({ id }: { id: SectionMarkId }) {
  const Glyph = SECTION_ICONS[id];
  return <Glyph aria-hidden className="text-ink-meta size-4.5 shrink-0" />;
}
