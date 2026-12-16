"use client";

import { Menu as MenuPrimitive } from "@base-ui/react/menu";
import { useState, type ComponentType, type Ref } from "react";

import { ChevronDownIcon } from "./icons.tsx";
import { DropdownMenu, DropdownMenuContent, DropdownMenuTrigger } from "./dropdown-menu.tsx";
import { buttonClasses } from "./button.tsx";
import { CheckRowBox, checkRowClasses } from "./check-row.tsx";
import { cn } from "./cn.ts";

/**
 * A filter dropdown: a small secondary button with the field's glyph, its
 * label and a chevron, taking the brand tint while it holds a pick and is
 * closed, over checkbox rows (ui/check-row.tsx). A pick leaves it open for
 * the next. Used by the Jobs page's row (Workplace and Job Type, KAN-823),
 * the Applications filter row (KAN-282) and Live Activity's Status filter
 * on Auto Apply (KAN-285); `facetClasses` and `FacetLabel` also draw the
 * dropdowns that hold a search field (`SearchFacet`: the Tracker's Company,
 * the Jobs page's Role) and the Jobs page's Location popover.
 */

export type Glyph = ComponentType<{ className?: string }>;

/** One option in a dropdown: a glyph only where it differs by option. */
export type FacetOption = {
  value: string;
  label: string;
  Icon?: Glyph;
  iconClassName?: string;
};

/** The Jobs page facet's look: a small secondary button, as wide as what it
 *  says. Its label is regular (400), not a button's medium, as Jobright's
 *  filters are (2026-11-10): a row of medium filters read heavier than the
 *  cards under it. A facet that holds a pick says it in its words
 *  (`FacetLabel`), as Glassdoor's do, never by colour: until the draft of
 *  2026-12-15 it took the brand tint and kept its field's name, so a row of
 *  three tinted "Role", "Workplace", "Job Type" said that something was
 *  picked but not what. `active` stays for a caller that marks it. */
export function facetClasses(active: boolean, className?: string) {
  return cn(
    buttonClasses({ variant: "secondary", size: "sm" }),
    // At most 192px, which holds "Software Engineer": a longer pick
    // ("Machine Learning Engineer") is cut short, its whole name in the
    // tooltip, so a row's widths stay known.
    "max-w-48 justify-between font-normal",
    className,
  );
}

/** What a facet's button says: its field's name with nothing picked, the
 *  pick's own name with one ("Internship", "California"), and how many with
 *  more ("2 Roles"), as Glassdoor's say "2 Job Titles". `plural` is the
 *  field's name for more than one where `pluralOf` gets it wrong. */
export function facetText(label: string, picked: readonly string[], plural = pluralOf(label)) {
  if (picked.length === 0) return label;
  if (picked.length === 1) return picked[0];
  return `${picked.length} ${plural}`;
}

/** A field's name for several: Statuses, Matches, Companies, Roles. */
function pluralOf(label: string): string {
  if (/(s|x|z|ch|sh)$/.test(label)) return `${label}es`;
  if (/[^aeiou]y$/.test(label)) return `${label.slice(0, -1)}ies`;
  return `${label}s`;
}

/** A dropdown button's glyph and words (`facetText`): its field's name, or
 *  what is picked in medium ink, so a set facet reads as a filled field and
 *  an empty one as its label. A screen reader hears the field's name first
 *  and then the pick, or how many. `picked` are the picks' names, in the
 *  options' order. */
export function FacetLabel({
  Icon,
  label,
  picked = [],
  plural,
}: {
  Icon: Glyph;
  label: string;
  /** Kept for callers that pass it; a facet's state shows in its words. */
  active?: boolean;
  /** Kept for callers that pass it; `picked` says how many. */
  count?: number;
  picked?: readonly string[];
  plural?: string;
}) {
  const text = facetText(label, picked, plural);
  const set = picked.length > 0;
  return (
    <>
      <span className="flex min-w-0 items-center gap-1.5">
        <Icon aria-hidden className="text-ink size-4 shrink-0" />
        {set && <span className="sr-only">{label}: </span>}
        <span
          className={cn("truncate", set && "text-ink font-medium")}
          title={set ? picked.join(", ") : undefined}
        >
          {text}
        </span>
      </span>
    </>
  );
}

/** An option's row content: its glyph, if it has one, and its label. */
export function OptionLabel({ option }: { option: FacetOption }) {
  return (
    <span className="flex min-w-0 items-center gap-2">
      {option.Icon && (
        <option.Icon
          aria-hidden
          className={cn("size-4 shrink-0", option.iconClassName ?? "text-ink")}
        />
      )}
      <span className="truncate">{option.label}</span>
    </span>
  );
}

/** One dropdown: its options as checkbox rows, in the options' order. */
export function FieldFacet({
  ref,
  label,
  Icon,
  options,
  values,
  onChange,
  plural,
  className,
}: {
  /** The trigger button, for a Clear Filters that hands focus to it. */
  ref?: Ref<HTMLButtonElement>;
  label: string;
  /** The field's name for several picks, where adding an s is wrong. */
  plural?: string;
  Icon: Glyph;
  options: FacetOption[];
  values: string[];
  onChange: (values: string[]) => void;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  // In the options' order, whatever order they were ticked in.
  const ordered = (next: string[]) => options.map((o) => o.value).filter((v) => next.includes(v));

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger
        ref={ref}
        disabled={options.length === 0}
        className={facetClasses(false, className)}
      >
        <FacetLabel
          Icon={Icon}
          label={label}
          plural={plural}
          picked={options.filter((o) => values.includes(o.value)).map((o) => o.label)}
        />
        <ChevronDownIcon className="text-ink-meta size-4" />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        className="w-max max-w-[calc(100vw-2rem)] min-w-(--anchor-width)"
      >
        {options.map((option) => (
          <MenuPrimitive.CheckboxItem
            key={option.value}
            checked={values.includes(option.value)}
            onCheckedChange={(on) =>
              onChange(
                ordered(on ? [...values, option.value] : values.filter((v) => v !== option.value)),
              )
            }
            closeOnClick={false}
            className={checkRowClasses}
          >
            <OptionLabel option={option} />
            <CheckRowBox />
          </MenuPrimitive.CheckboxItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
