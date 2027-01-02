import {
  BookOpenTextIcon,
  BuildingsIcon,
  CertificateIcon,
  CubeIcon,
  GraduationCapIcon,
  HeartIcon,
  PaletteIcon,
  ParagraphIcon,
  ShapesIcon,
  TranslateIcon,
  TrophyIcon,
  UsersThreeIcon,
  WrenchIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType } from "react";

import type { Section } from "@/lib/bank-actions";
import { cn } from "@/lib/cn";

import type { CustomMark } from "./sections";

/**
 * Each experience group's mark (KAN-440), read wherever the groups are named:
 * the section nav, the section cards and the resume editor's panel, so a
 * group wears one icon everywhere. Work Experience is buildings, the places
 * worked at (KAN-1164): not the sidebar's Jobs briefcase (2026-11-12,
 * design-kit/icons), nor the desk that replaced it, which read as a table,
 * nor the path after that (KAN-814), a squiggle at 18px. Projects is a cube,
 * a thing made (KAN-1164): the rocket before it said launch, which most
 * student projects never did, and a hammer would sit by Skills' wrench as a
 * second tool. Scout's intake
 * (intake-steps.tsx) draws the same set. Skills is the seventh, a list of its own.
 *
 * A section the student named (KAN-498) takes its icon from its name
 * (`customMark`, ./sections.ts): the names Add Section offers have one each,
 * and any other name wears the shapes. All of them wore a bulleted list
 * until KAN-1164, so two of them looked alike in the side menu, and the
 * resume editor's Sections button is that list.
 */
export type SectionMarkId = Section | "skills" | CustomMark;

export const SECTION_ICONS: Record<
  SectionMarkId,
  ComponentType<{ className?: string; weight?: "regular" | "duotone" }>
> = {
  education: GraduationCapIcon,
  experience: BuildingsIcon,
  projects: CubeIcon,
  leadership: UsersThreeIcon,
  awards: TrophyIcon,
  certifications: CertificateIcon,
  skills: WrenchIcon,
  summary: ParagraphIcon,
  volunteering: HeartIcon,
  languages: TranslateIcon,
  interests: PaletteIcon,
  publications: BookOpenTextIcon,
  custom: ShapesIcon,
};

/** A group's icon on a grey tile, beside a dialog's or a panel's title: the
 *  section list, the Skills dialog, the resume editor's Experiences picker
 *  and onboarding's resume preview. Grey, not brand (docs/design.md,
 *  Settled choices: the icon colour rule has no Experiences exception): it
 *  says what the group is, and brand is for what is on or picked. It names
 *  a group once, never each entry in it. */
export function SectionMark({ id, className }: { id: SectionMarkId; className?: string }) {
  const Glyph = SECTION_ICONS[id];
  return (
    <span
      aria-hidden
      className={cn(
        "bg-ink/5 text-ink-meta rounded-control flex size-8 shrink-0 items-center justify-center",
        className,
      )}
    >
      <Glyph className="size-4.5" />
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
