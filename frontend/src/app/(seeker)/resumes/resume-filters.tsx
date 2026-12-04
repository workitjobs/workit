"use client";

import { TagIcon } from "@phosphor-icons/react/ssr";
import { useState } from "react";

import { AllFiltersBody, AllFiltersDialog, FilterSection } from "@/components/all-filters-dialog";
import { OptionChip as Chip } from "@/components/filter-controls";
import { RESUME_TYPES, type ResumeType } from "@/components/resume-list";
import { RESUME_TYPE_ICON } from "@/components/resume-row";
import { RESUMES_GROUP_KEY } from "@/lib/local-drafts";
import { storedChoice } from "@/lib/stored-choice";

/**
 * Documents' resume filters beyond the row (2026-11-11), the same controls
 * the Tracker and Auto Apply's Up Next have (./built-resumes.tsx draws the
 * row): All Filters' panel, and Table Settings' Group By.
 *
 * GROUP BY Type or None, None by default: the list was grouped by type
 * from KAN-404 until 2026-11-10, when the user found the headings ugly
 * beside the grid, so it starts flat and the student can group it. The
 * headings are the shared quiet band (components/table-group.tsx), not the
 * old ones. The grid has no groups, and Table Settings shows with the list
 * only, as on the Tracker. A preference of this browser
 * (lib/stored-choice.ts).
 */
export const RESUME_GROUP_BY = [
  { value: "type", label: "Type" },
  { value: "none", label: "None" },
] as const;
export type ResumeGroupBy = (typeof RESUME_GROUP_BY)[number]["value"];

export const [useResumeGroupBy, setResumeGroupBy] = storedChoice<ResumeGroupBy>(
  RESUMES_GROUP_KEY,
  RESUME_GROUP_BY.map(({ value }) => value),
  "none",
);

export type ResumePicks = { types: ResumeType[] };

/** All Filters for the resumes, in the shared panel
 *  (components/all-filters-dialog.tsx): Type as option chips. `count` says
 *  how many resumes a draft shows, for "Show 6 Resumes". No Company
 *  (2026-12-03, the user's call): the search matches a tailored resume's
 *  company, word by word. */
export function ResumeAllFilters({
  open,
  onOpenChange,
  picks,
  count,
  onApply,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  picks: ResumePicks;
  count: (picks: ResumePicks) => number;
  onApply: (picks: ResumePicks) => void;
}) {
  return (
    <AllFiltersDialog open={open} onOpenChange={onOpenChange}>
      <PanelBody
        picks={picks}
        count={count}
        onApply={(next) => {
          onApply(next);
          onOpenChange(false);
        }}
      />
    </AllFiltersDialog>
  );
}

function PanelBody({
  picks,
  count,
  onApply,
}: {
  picks: ResumePicks;
  count: (picks: ResumePicks) => number;
  onApply: (picks: ResumePicks) => void;
}) {
  const [draft, setDraft] = useState(picks);
  const shown = count(draft);

  return (
    <AllFiltersBody
      onClear={() => setDraft({ types: [] })}
      onShow={() => onApply(draft)}
      showLabel={`Show ${shown} ${shown === 1 ? "Resume" : "Resumes"}`}
    >
      <FilterSection Icon={TagIcon} label="Type" first>
        {RESUME_TYPES.map(({ value, label }) => (
          <Chip
            key={value}
            Icon={RESUME_TYPE_ICON[value]}
            pressed={draft.types.includes(value)}
            onClick={() =>
              setDraft((d) => ({
                ...d,
                // In the options' order, whatever order they were ticked in.
                types: RESUME_TYPES.map((t) => t.value).filter((v) =>
                  v === value ? !d.types.includes(v) : d.types.includes(v),
                ),
              }))
            }
          >
            {label}
          </Chip>
        ))}
      </FilterSection>
    </AllFiltersBody>
  );
}
