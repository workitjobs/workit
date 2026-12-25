"use server";

import { apiGet } from "@/lib/api";
import { applicantCall, encodeId, type Result } from "@/lib/applicant-call";
import { extractErrorMessage } from "@/lib/auth";
import { getApplicantSession } from "@/lib/session";

/** Where an application stands (`job_applications.stage`). */
export type ApplicationStage =
  "saved" | "queued" | "needs_you" | "skipped" | "applied" | "interviewing" | "offer" | "rejected";

/**
 * A cover letter on an application (KAN-766, `GET
 * /applicants/{id}/cover-letters`), with its job posting and its
 * application's stage: a saved written answer whose Question type is
 * `cover-letter`, or the letter WorkIt for Mac sent. `job_id` and `name`
 * tell it apart; `answered_at` is when it was saved, or sent; `closed` when
 * the Jobs page no longer lists the posting.
 */
export type CoverLetter = {
  job_id: string;
  name: string;
  label: string;
  text: string;
  own: boolean;
  answered_at: string | null;
  company: string | null;
  title: string | null;
  logo_url: string | null;
  company_domain: string | null;
  closed: boolean;
  stage: ApplicationStage;
};

export async function listCoverLetters(): Promise<{
  letters: CoverLetter[] | null;
  error: string | null;
}> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiGet(`/applicants/${id}/cover-letters`, token);
    if (!res.ok) return { letters: null, error: await extractErrorMessage(res) };
    return { letters: (await res.json()) as CoverLetter[], error: null };
  } catch {
    return { letters: null, error: "Could not reach the server." };
  }
}

/** One letter as a PDF in base64, made for this download and kept nowhere,
 *  with the characters its font could not draw. */
export type CoverLetterFile = { pdf: string; file_name: string; missing_characters: string[] };

/** Download on a letter's page. `name` is the letter's own, beside its job. */
export async function downloadCoverLetter(
  jobId: string,
  name: string,
): Promise<Result<CoverLetterFile>> {
  return applicantCall<CoverLetterFile>(
    `/cover-letters/${encodeId(jobId)}/pdf?${new URLSearchParams({ name })}`,
  );
}
