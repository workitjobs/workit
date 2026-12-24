"use client";

import { Combobox as ComboboxPrimitive } from "@base-ui/react/combobox";
import { useState } from "react";

import { facetClasses, FacetLabel } from "@/components/field-facet";
import { CheckIcon, FileIcon, SearchIcon } from "@/components/icons";
import { PrimaryBadge } from "@/components/resume-row";
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxTrigger,
} from "@/components/shadcn/combobox";
import type { BankResume } from "@/lib/bank-actions";

import { ALL, filterChoices, type Pick } from "./holdings";

/**
 * UNMOUNTED SINCE KAN-1129 (2026-12-21, the user's call): the page shows
 * All Experiences only (the repo's `docs/bank_by_resume.md`). To bring the
 * filter back, git history has the pick in ./bank-screen.tsx (its state,
 * the `?resume=` sync, Open Resume, Clear All and the old-upload prompt).
 *
 * The Experiences page's resume filter (the design review of 2026-12-03): a
 * dropdown in the filter row, drawn as every page's filters are
 * (`facetClasses`, the Tracker's Company dropdown with its search, KAN-823),
 * that shows the whole bank or one resume's entries and skills. It names
 * what is shown, as Sort names the order in force, and takes the brand tint
 * while a resume is picked, as a filter holding a pick does; Clear, at the
 * row's end, goes back to All Experiences.
 *
 * One pick: All Experiences first, then each resume (`filterChoices` in
 * ./holdings.ts: the uploads first, its kind or posting under its name, the
 * shared Primary badge beside it). A search narrows the list by name or
 * posting, since tailored resumes have no cap, and a long name wraps. A
 * pick applies at once and closes the list, as a single-pick list does.
 *
 * It replaced the Showing card (KAN-361): a full-width card over the page
 * that named the pick and opened Choose a Resume to Show, a dialog of radio
 * cards with Show Resume at its foot. A filter that looked like content, and
 * three presses to pick one resume. KAN-361 had ruled out a dropdown, for
 * the one it replaced: no search, long names cut short and one more row for
 * every tailored resume; this one searches and wraps.
 */
export function ResumeFilter({
  resumes,
  value,
  onChange,
}: {
  resumes: BankResume[];
  value: Pick;
  onChange: (pick: Pick) => void;
}) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const choices = new Map(filterChoices(resumes).map((choice) => [choice.id, choice]));
  const items = [...choices.keys()];
  const current = choices.has(value) ? value : ALL;
  const picked = current !== ALL;
  const labelOf = (id: string) => choices.get(id)?.label ?? "";
  // The search matches the line under a name too ("Tailored for Stripe")
  const searchOf = (id: string) => `${labelOf(id)} ${choices.get(id)?.meta ?? ""}`;

  return (
    <Combobox
      items={items}
      itemToStringLabel={searchOf}
      value={current}
      onValueChange={(next: string | null) => {
        if (next) onChange(next);
      }}
      inputValue={search}
      onInputValueChange={(next) => setSearch(next)}
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (next) setSearch("");
      }}
    >
      <ComboboxTrigger
        aria-label={`Resume: ${labelOf(current)}`}
        className={facetClasses(picked && !open, "max-w-80 min-w-44")}
      >
        <FacetLabel Icon={FileIcon} label={labelOf(current)} active={picked && !open} count={0} />
      </ComboboxTrigger>
      <ComboboxContent sideOffset={4} className="w-96 max-w-[calc(100vw-2rem)]">
        <div className="border-border focus-within:ring-brand-ring m-1 flex h-9 items-center gap-2 rounded-md border px-2.5 focus-within:ring-2">
          <SearchIcon className="text-ink-meta size-4 shrink-0" />
          <ComboboxPrimitive.Input
            aria-label="Search your resumes"
            placeholder="Search your resumes"
            className="text-body text-ink placeholder:text-ink-meta min-w-0 flex-1 bg-transparent outline-none"
          />
        </div>
        <ComboboxEmpty className="text-ink-meta text-body px-2 py-3">
          No resumes match that search.
        </ComboboxEmpty>
        <ComboboxPrimitive.List className="max-h-[min(24rem,calc(var(--available-height)-3.25rem))] scroll-py-1 overflow-y-auto overscroll-none p-1 empty:p-0">
          {(id: string) => (
            <ComboboxPrimitive.Item
              key={id}
              value={id}
              className="data-highlighted:bg-accent text-body flex w-full cursor-default items-center gap-2 rounded-md px-2 py-1.5 outline-hidden select-none pointer-coarse:min-h-11"
            >
              <span className="min-w-0 flex-1">
                {/* The whole name, wrapped: the dropdown KAN-361 replaced cut
                    long names short */}
                <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                  <span className="text-ink min-w-0 break-words">{labelOf(id)}</span>
                  {choices.get(id)?.primary && <PrimaryBadge wordClassName="" />}
                </span>
                <span className="text-note text-ink-meta block truncate">
                  {choices.get(id)?.meta}
                </span>
              </span>
              <ComboboxPrimitive.ItemIndicator className="text-brand shrink-0">
                <CheckIcon className="size-4" />
              </ComboboxPrimitive.ItemIndicator>
            </ComboboxPrimitive.Item>
          )}
        </ComboboxPrimitive.List>
      </ComboboxContent>
    </Combobox>
  );
}
