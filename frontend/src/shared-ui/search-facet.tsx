"use client";

import { Combobox as ComboboxPrimitive } from "@base-ui/react/combobox";
import { useRef, useState } from "react";

import { CheckRowBox, checkRowClasses } from "./check-row.tsx";
import { Combobox, ComboboxContent, ComboboxEmpty, ComboboxTrigger } from "./combobox.tsx";
import { facetClasses, FacetLabel, type Glyph } from "./field-facet.tsx";
import { SearchIcon } from "./icons.tsx";

/**
 * Company's dropdown, and the Jobs page's Role (KAN-823): the same button
 * and checkbox rows, with a search field at the top of the list: a Base UI
 * Combobox, whose arrow keys and Enter work from its field (a menu's
 * cannot hold one). A pick while searching keeps the search, so "acme"
 * stays narrowed while two of its names are ticked; each opening starts
 * with an empty field.
 */
export function SearchFacet({
  label,
  Icon,
  searchLabel,
  empty,
  options,
  labelOf,
  values,
  onChange,
  plural,
  className,
}: {
  label: string;
  /** The field's name for several picks, where adding an s is wrong
   *  ("Companies"). */
  plural?: string;
  Icon: Glyph;
  /** The field's placeholder and accessible name: "Search companies". */
  searchLabel: string;
  /** What the list says when the search matches nothing. */
  empty: string;
  options: string[];
  /** An option's name, where it is not its value (a role's slug); the
   *  search matches the name. */
  labelOf?: (value: string) => string;
  values: string[];
  onChange: (values: string[]) => void;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  // Set by a pick and cleared once the press is handled (below).
  const picked = useRef(false);
  const active = values.length > 0 && !open;

  return (
    <Combobox
      items={options}
      itemToStringLabel={labelOf}
      multiple
      value={values}
      onValueChange={(next: string[]) => {
        picked.current = true;
        queueMicrotask(() => (picked.current = false));
        onChange(options.filter((v) => next.includes(v)));
      }}
      // Base UI empties the field on a pick; every other clear stands.
      inputValue={search}
      onInputValueChange={(next, details) => {
        if (details.reason === "input-clear" && picked.current) return;
        setSearch(next);
      }}
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (next) setSearch("");
      }}
    >
      <ComboboxTrigger disabled={options.length === 0} className={facetClasses(active, className)}>
        <FacetLabel
          Icon={Icon}
          label={label}
          plural={plural}
          picked={values.map((value) => labelOf?.(value) ?? value)}
        />
      </ComboboxTrigger>
      <ComboboxContent
        sideOffset={4}
        className="w-max max-w-[calc(100vw-2rem)] min-w-(--anchor-width)"
      >
        <div className="border-border focus-within:ring-brand-ring m-1.5 flex h-9 items-center gap-2 rounded-md border px-2.5 focus-within:ring-2">
          <SearchIcon className="text-ink-meta size-4 shrink-0" />
          <ComboboxPrimitive.Input
            aria-label={searchLabel}
            placeholder={searchLabel}
            className="text-body text-ink placeholder:text-ink-meta min-w-0 flex-1 bg-transparent outline-none"
          />
        </div>
        <ComboboxEmpty className="text-ink-meta text-body py-3">{empty}</ComboboxEmpty>
        {/* overscroll-none: the list's own scroll stops at its ends
            instead of moving the page behind it. */}
        <ComboboxPrimitive.List className="max-h-[min(24rem,calc(var(--available-height)-3.25rem))] scroll-py-1.5 overflow-y-auto overscroll-none p-1.5 empty:p-0">
          {(value: string) => (
            <ComboboxPrimitive.Item key={value} value={value} className={checkRowClasses}>
              <span className="truncate">{labelOf ? labelOf(value) : value}</span>
              <CheckRowBox />
            </ComboboxPrimitive.Item>
          )}
        </ComboboxPrimitive.List>
      </ComboboxContent>
    </Combobox>
  );
}
