import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { SectionHeading } from "@/components/ui/section-heading";
import { cn } from "@/lib/cn";

import { SEEKER_GUTTER } from "../(seeker)/gutter";
import { HelpTip } from "./help-tip";
import { type AdminSection, SECTION_TARGET } from "./pages";

/**
 * An admin page's titled card (KAN-879): WorkIt's `Card` with its title, a
 * `SectionHeading`, over a rule, then the body. Every section of an admin
 * page is one, 16px from the next.
 *
 * FLAT ON ITS HAIRLINE (KAN-1010): the default card, its `border-surface`
 * edge and 10px corner, with no shadow, on the white ground. It was the
 * `tile` tone (no outline, `--shadow-tile`, the 20px corner) on the
 * near-white ground from 2026-11-19, at the user's ask for a shadow on every
 * box; on 2026-12-01 the user found that ground ugly and picked a white
 * page of flat cards over it, drawn on the real page beside the tiles.
 *
 * It takes its `section` from `./pages.ts`, never a title of its own: the
 * section's label is the card's title and its id is the card's, so the
 * sidebar's link to the section says the same words and always has a
 * target.
 */
export function Panel({
  section,
  action,
  help,
  children,
  className,
  bodyClassName,
}: {
  section: AdminSection;
  /** A note or a control for this card alone, at the title's right. */
  action?: ReactNode;
  /** What the card shows, behind a "?" after its title. */
  help?: string;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  const titleId = `${section.id}-title`;
  return (
    <Card
      as="section"
      padding="none"
      elevated={false}
      id={section.id}
      aria-labelledby={titleId}
      className={cn("flex flex-col", SECTION_TARGET, className)}
    >
      <div className="border-border-subtle border-b px-5 py-4">
        <SectionHeading id={titleId} action={action}>
          {help ? (
            <span className="inline-flex items-center gap-1.5">
              {section.label}
              <HelpTip about={section.label} text={help} />
            </span>
          ) : (
            section.label
          )}
        </SectionHeading>
      </div>
      <div className={cn("flex-1 p-5", bodyClassName)}>{children}</div>
    </Card>
  );
}

/** A table header cell in an admin card. */
export const TH = "text-label text-ink-meta px-5 py-3";
/** A table body cell in an admin card. */
export const TD = "px-5 py-3";

/** The admin pages' frame: WorkIt's page width and the seeker's gutter, 24px
 *  under the top. */
export const ADMIN_FRAME = cn("max-w-dashboard mx-auto w-full py-6", SEEKER_GUTTER);
