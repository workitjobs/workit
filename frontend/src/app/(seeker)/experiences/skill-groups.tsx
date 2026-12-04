"use client";

import { XIcon } from "@phosphor-icons/react/ssr";

import { Badge } from "@/components/ui/badge";
import { IconButton } from "@/components/ui/icon-button";

/** A skill as the list needs it: saved on Experiences, or read and not yet
 *  saved in onboarding's resume preview. */
type ListedSkill = { name: string; group: string | null };

/** A skill's chip in the Skills dialogs (KAN-816), the ones a student drags
 *  and removes: the look of the read-only skill pill (`Badge` `tag`, as
 *  Profile's Top Skills and the Experiences card draw it), a lavender pill
 *  with muted ink words, a step taller for the × it holds. Its words were
 *  brand purple until the design review of 2026-12-03: purple says "acts" or
 *  "is on", and a page of 123 purple chips read as 123 links. */
export const SKILL_CHIP =
  "rounded-full bg-brand-tint text-note text-ink-muted inline-flex items-center gap-1.5 border border-transparent px-2.5 py-1";

/**
 * Skills as every surface draws them (KAN-732): one row per group, each
 * skill a purple chip. Shared by the Experiences page's Skills card and
 * onboarding's resume preview, so they cannot drift apart: the preview's own
 * chips were grey and in one ungrouped list.
 *
 * The group names make one column where there is room, so every group's
 * skills start at the same edge; on a phone each name sits over its skills.
 * A skill with no group is under "Other". On Experiences it only reads: the
 * Skills dialog edits (KAN-816), since a pencil and × on every chip made the
 * card hard to read. Onboarding's preview has an edit mode (`editable`), in
 * which each chip shows its × (`onRemove`).
 */
export function SkillGroups<T extends ListedSkill>({
  skills,
  keyOf,
  editable = false,
  onRemove,
}: {
  skills: readonly T[];
  /** A key unique in the list: a saved skill's id, a read one's name. */
  keyOf: (skill: T) => string;
  editable?: boolean;
  onRemove?: (skill: T) => void;
}) {
  const groups = new Map<string, T[]>();
  for (const skill of skills) {
    const key = skill.group ?? "";
    groups.set(key, [...(groups.get(key) ?? []), skill]);
  }

  return (
    <dl className="mt-2 grid gap-x-4 gap-y-2 @md/main:grid-cols-[max-content_minmax(0,1fr)]">
      {[...groups].map(([groupName, members]) => (
        <div key={groupName} className="contents">
          <dt className="text-label text-ink-muted @md/main:pt-0.5">{groupName || "Other"}</dt>
          <dd className="flex flex-wrap gap-2">
            {members.map((skill) =>
              editable && onRemove ? (
                <span key={keyOf(skill)} className={SKILL_CHIP}>
                  {skill.name}
                  <IconButton
                    label={`Remove ${skill.name}`}
                    tooltip={false}
                    onClick={() => onRemove(skill)}
                  >
                    <XIcon aria-hidden className="size-3" />
                  </IconButton>
                </span>
              ) : (
                // Read only: Profile's Top Skills pill, so a skill looks
                // the same on both pages
                <Badge key={keyOf(skill)} variant="tag" pill>
                  {skill.name}
                </Badge>
              ),
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
