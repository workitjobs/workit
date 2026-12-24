"use server";

import { applicantCall, encodeId } from "@/lib/applicant-call";

import type { FilterValues, SavedFilter } from "./filter-query";

/**
 * The Saved Filters menu's writes (./saved-filters.tsx, KAN-1104), each to
 * `/applicants/{id}/saved-filters` for the signed-in student. Each answers
 * the whole list as it stands after the write, so the menu draws the
 * server's truth: deleting the default makes another the default there.
 * The API checks the token, the caps (five filters, a 60-character name)
 * and that a filter is the student's; these only forward.
 */

export type SavedFiltersResult = { list: SavedFilter[] | null; error: string | null };

/** The list after a write that went through, or the write's own error. */
async function after(write: Promise<{ error: string | null }>): Promise<SavedFiltersResult> {
  const { error } = await write;
  if (error) return { list: null, error };
  const read = await applicantCall<SavedFilter[]>("/saved-filters");
  return { list: read.data, error: read.error };
}

/** Save as New: these picks under this name. */
export async function createSavedFilter(
  name: string,
  filters: FilterValues,
): Promise<SavedFiltersResult & { id: string | null }> {
  const made = await applicantCall<SavedFilter>("/saved-filters", {
    method: "POST",
    body: JSON.stringify({ name, filters }),
  });
  const result = await after(Promise.resolve(made));
  return { ...result, id: made.data?.id ?? null };
}

/** Rename, Update (new picks) or Make Default. */
export async function changeSavedFilter(
  id: string,
  change: { name?: string; filters?: FilterValues; is_default?: true },
): Promise<SavedFiltersResult> {
  return after(
    applicantCall<SavedFilter>(`/saved-filters/${encodeId(id)}`, {
      method: "PATCH",
      body: JSON.stringify(change),
    }),
  );
}

export async function deleteSavedFilter(id: string): Promise<SavedFiltersResult> {
  return after(applicantCall<null>(`/saved-filters/${encodeId(id)}`, { method: "DELETE" }));
}
