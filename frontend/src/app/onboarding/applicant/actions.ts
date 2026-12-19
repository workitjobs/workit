"use server";
import { revalidatePath } from "next/cache";
import { filterValues, type FeedFilters } from "@/app/(seeker)/jobs/filter-query";
import { apiFetch, extractErrorMessage } from "@/lib/auth";
import { getApplicantSession } from "@/lib/session";

/**
 * Saves onboarding's answers as the student's default saved filter (PUT
 * /applicants/{id}/preferences, KAN-1104): the API makes it, named after its
 * first role (or "My Filters"), when the student has none, and replaces its
 * picks when they do. The same call marks onboarding complete (KAN-231).
 * Like every server action this is a public endpoint, so the identity comes
 * from the session, never an argument, and the API validates the body as
 * strictly as it validates GET /jobs' query.
 */
export async function saveOnboardingFilters(
  filters: FeedFilters,
): Promise<{ error: string | null }> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiFetch(
      `/applicants/${id}/preferences`,
      { method: "PUT", body: JSON.stringify(filterValues(filters)) },
      token,
    );
    if (res.ok) {
      revalidatePath("/jobs");
    }
    return { error: res.ok ? null : await extractErrorMessage(res) };
  } catch {
    return { error: "Could not reach the server. Is the backend running?" };
  }
}
