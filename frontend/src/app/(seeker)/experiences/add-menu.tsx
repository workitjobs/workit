"use client";

import { PlusIcon } from "@phosphor-icons/react/ssr";

import { ChevronDownIcon } from "@/components/icons";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/shadcn/dropdown-menu";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";

import { SECTION_ICONS, type SectionMarkId } from "./section-icons";

/**
 * The Experiences page's main action (the design review of 2026-12-03): Add
 * Experience, at the right of the search, where Documents has Generate
 * Resume and Auto Apply has Add Jobs (docs/design.md, "Every page table has
 * one toolbar"). It opens a menu of the sections, each with its glyph, and
 * Add a Section for one of the student's own; a pick opens the same form a
 * card's + opens. Each card keeps its own +: this is the one way in that
 * needs no card in view, so a student with a long bank adds a job without
 * scrolling to Work Experience first.
 *
 * On a phone it moves down into the filter row and says only "Add": the
 * search fills the first row there, and on a line of its own the button
 * made the toolbar four rows tall with the section links.
 */
export function AddMenu({
  id,
  short = false,
  className,
  sections,
  onAddSection,
}: {
  id: string;
  /** "Add" alone, for the phone's filter row; its name stays whole. */
  short?: boolean;
  className?: string;
  sections: { id: string; label: string; mark: SectionMarkId; onSelect: () => void }[];
  onAddSection: () => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button size="sm" id={id} className={cn("shrink-0", className)}>
            <PlusIcon aria-hidden />
            {short ? (
              <span>
                Add<span className="sr-only"> Experience</span>
              </span>
            ) : (
              "Add Experience"
            )}
            <ChevronDownIcon className="size-4" />
          </Button>
        }
      />
      <DropdownMenuContent align="end" className="w-60">
        {sections.map(({ id, label, mark, onSelect }) => {
          const Glyph = SECTION_ICONS[mark];
          return (
            <DropdownMenuItem key={id} onClick={onSelect}>
              <Glyph aria-hidden className="text-ink-meta size-4" />
              {label}
            </DropdownMenuItem>
          );
        })}
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={onAddSection}>
          <PlusIcon aria-hidden className="text-ink-meta size-4" />
          Add a Section
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
