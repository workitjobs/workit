"use server";

import { apiUpload, apiGet, apiDelete } from "@/lib/api";
import { apiFetch, errorMessage, extractErrorMessage } from "@/lib/auth";
import type { EntryFields, ImportResult } from "@/lib/bank-actions";
import { resumesChanged } from "@/lib/resume-revalidate";
import { getApplicantSession } from "@/lib/session";

export type ResumeItem = {
  id: string;
  original_filename: string | null;
  raw_text?: string | null;
  storage_path: string;
  status: string;
  /** The applicant's primary resume — the one the profile shows. */
  is_default: boolean;
  created_at: string | null;
  /** Upload and Import Updated Resume only: what the reading wrote into the
   *  experience bank (ADR 0003). */
  bank?: ImportResult;
};

// A server action is an endpoint any page script can call with any argument.
// Encoding the id keeps a crafted one ("../avatar") from walking the request
// onto another API route, which fetch would otherwise resolve before sending.
function resumePath(applicantId: string, resumeId: string) {
  return `/applicants/${applicantId}/resumes/${encodeURIComponent(resumeId)}`;
}

export async function listResumes(): Promise<{ resumes: ResumeItem[]; error: string | null }> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiGet(`/applicants/${id}/resumes`, token);
    if (!res.ok) {
      const msg = await extractErrorMessage(res);
      return { resumes: [], error: msg };
    }
    const resumes: ResumeItem[] = await res.json();
    return { resumes, error: null };
  } catch {
    return { resumes: [], error: "Could not reach the server." };
  }
}

// `leaving`: the caller leaves the page once it is gone (the upload's own
// page), so nothing clears the router's copies: in an action that also
// renders the current page again, and that page is now a 404.
export async function deleteResume(
  resumeId: string,
  { leaving = false }: { leaving?: boolean } = {},
): Promise<{ error: string | null }> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiDelete(resumePath(id, resumeId), token);
    if (!res.ok) {
      const msg = await extractErrorMessage(res);
      return { error: msg };
    }
    if (!leaving) resumesChanged();
    return { error: null };
  } catch {
    return { error: "Could not reach the server." };
  }
}

// Every write that worked clears the router's copies of the pages this tab
// has visited (`resumesChanged`, lib/resume-revalidate.ts), so a Back to a
// list of resumes reads it again.

// Unused: replaced by getApplicantSession() from @/lib/session.
// async function getApplicantId(): Promise<{ id: string; token: string }> {
//   const supabase = await createSupabaseServerClient();
//   const { data: claimsData } = await supabase.auth.getClaims();
//   if (!claimsData?.claims?.sub) throw new Error("Not signed in");
//
//   const { data: sessionData } = await supabase.auth.getSession();
//   const token = sessionData.session?.access_token;
//   if (!token) throw new Error("Not signed in");
//
//   return { id: claimsData.claims.sub, token };
// }

// Makes this the applicant's primary resume.
export async function setPrimaryResume(resumeId: string): Promise<{ error: string | null }> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiFetch(`${resumePath(id, resumeId)}/default`, { method: "PUT" }, token);
    if (!res.ok) return { error: await extractErrorMessage(res) };
    resumesChanged();
    return { error: null };
  } catch {
    return { error: "Could not reach the server." };
  }
}

// A new name for the upload (KAN-268). The API keeps the file's extension
// on it, so a DOCX still downloads as one.
export async function renameResume(
  resumeId: string,
  name: string,
): Promise<{ resume: ResumeItem | null; error: string | null }> {
  try {
    const { id, token } = await getApplicantSession();
    const res = await apiFetch(
      resumePath(id, resumeId),
      { method: "PATCH", body: JSON.stringify({ name }) },
      token,
    );
    if (!res.ok) return { resume: null, error: await extractErrorMessage(res) };
    const resume: ResumeItem = await res.json();
    resumesChanged();
    return { resume, error: null };
  } catch {
    return { resume: null, error: "Could not reach the server." };
  }
}

// A short-lived link to the uploaded file: a PDF opens in the browser's
// viewer, a DOCX downloads under its name. With `download`, a PDF downloads
// too (the row's Download button, KAN-268).
export async function getResumeFileUrl(
  resumeId: string,
  download = false,
): Promise<{ url: string | null; error: string | null }> {
  try {
    const { id, token } = await getApplicantSession();
    const query = download ? "?download=true" : "";
    const res = await apiGet(`${resumePath(id, resumeId)}/file${query}`, token);
    if (!res.ok) return { url: null, error: await extractErrorMessage(res) };
    const { url } = await res.json();
    return { url, error: null };
  } catch {
    return { url: null, error: "Could not reach the server." };
  }
}

// An uploaded resume's view page reads through readUploadedResume in
// ./resume-queries.ts, a server-only module: a render-only read exported
// from here would be a public endpoint too.

/** One entry of a parse preview: the entry fields, its bullets' text, and
 *  the ids of the other uploads' entries a confirm replaces (ADR 0006). */
/** `section_name`: a heading the bank has no section for (KAN-498), read as
 *  a Lines section of that name. */
export type PreviewEntry = EntryFields & {
  bullets: string[];
  replaces: string[];
  section_name: string | null;
};
export type PreviewSkill = { name: string; group: string | null; replaces: string[] };
/** POST .../resumes/preview (KAN-372): what a reading finds in a file, with
 *  nothing saved. `duplicate_of` names an upload with the same text;
 *  `read_by` says whether AI or the parser read it (KAN-732). */
export type ResumePreview = {
  entries: PreviewEntry[];
  skills: PreviewSkill[];
  duplicate_of: { resume_id: string; name: string } | null;
  read_by: "parser" | "model";
  /** The resume's lines no field of the reading holds, header block and
   *  headings aside (KAN-897): shown under Not Saved, never sent back. */
  not_saved?: string[];
};

// The parse preview (KAN-372, ADR 0006): the API reads the file as an upload
// does and saves nothing but the day's AI reading. Every upload screen reads
// first (KAN-895): the student confirms by uploading the same file with the
// preview as `reading` (onboarding adds `replaceMatching`), or, with
// `replacing`, by sending both to that upload's Import Updated Resume, whose
// own text is then no duplicate. A file already uploaded comes back as
// `duplicate_of` with no reading, and spends no AI reading.
export async function previewResume(
  formData: FormData,
  { replacing }: { replacing?: string } = {},
): Promise<{ preview: ResumePreview | null; error: string | null }> {
  try {
    const { id, token } = await getApplicantSession();
    const query = replacing ? `?replacing=${encodeURIComponent(replacing)}` : "";
    const res = await apiUpload(`/applicants/${id}/resumes/preview${query}`, formData, token);
    if (!res.ok) return { preview: null, error: await extractErrorMessage(res) };
    return { preview: await res.json(), error: null };
  } catch {
    return { preview: null, error: "Could not reach the server. Is the backend running?" };
  }
}

// The API reads the file itself, with AI first and the parser behind it
// (KAN-732), and writes what it read into the experience bank. A file whose
// text the student has already uploaded is refused (KAN-267): `error` is
// "Duplicate Resume found: <name>", `duplicateOf` that resume's id and
// `duplicateName` its name (the Resumes page's modal says it in its words).
// `reading` is the parse preview the student checked, sent back so the API
// saves what the student saw instead of reading the file again: one AI
// reading per resume. Every upload screen sends one (KAN-895). Onboarding's
// adds `replaceMatching`: the other uploads' matching entries and skills are
// replaced, not copied (ADR 0006); every other screen keeps one owner per
// entry (ADR 0005).
export async function uploadResume(
  formData: FormData,
  { replaceMatching = false, reading }: { replaceMatching?: boolean; reading?: ResumePreview } = {},
): Promise<{
  resume: ResumeItem | null;
  error: string | null;
  duplicateOf?: string;
  duplicateName?: string;
}> {
  try {
    const { id, token } = await getApplicantSession();
    sendReading(formData, reading);
    const query = replaceMatching ? "?replace=matching" : "";
    const res = await apiUpload(`/applicants/${id}/resumes${query}`, formData, token);
    if (!res.ok) return await refused(res);
    const resume: ResumeItem = await res.json();
    resumesChanged();
    return { resume, error: null };
  } catch {
    return { resume: null, error: "Could not reach the server. Is the backend running?" };
  }
}

/** The checked reading, as the form field the API saves in place of reading
 *  the file again (`ConfirmedReading`): its entries, skills and reader. */
function sendReading(formData: FormData, reading: ResumePreview | undefined) {
  if (!reading) return;
  const { entries, skills, read_by } = reading;
  formData.append("reading", JSON.stringify({ entries, skills, read_by }));
}

/** A refused upload or Import Updated Resume: the API's message, and for a
 *  duplicate (409, KAN-267) the id of the resume it matched. */
async function refused(
  res: Response,
): Promise<{ resume: null; error: string; duplicateOf?: string; duplicateName?: string }> {
  const body: unknown = await res.json().catch(() => null);
  const detail = (body as { detail?: { resume_id?: unknown; name?: unknown } } | null)?.detail;
  const duplicateOf = detail?.resume_id;
  const duplicateName = detail?.name;
  return {
    resume: null,
    error: errorMessage(body),
    ...(res.status === 409 && typeof duplicateOf === "string" ? { duplicateOf } : {}),
    ...(res.status === 409 && typeof duplicateName === "string" ? { duplicateName } : {}),
  };
}

// Import Updated Resume: a newer version of the file on this row. The row
// keeps its id and primary star, and the API puts the new file's reading in
// place of what the upload held in the experience bank, with the student's
// edits to it (ADR 0005). `reading` is the preview the student checked
// (`previewResume` with `replacing`), saved without a second AI reading
// (KAN-895). The text of another upload is a duplicate, as for an upload;
// this row's own text in a new file is not.
export async function replaceResume(
  resumeId: string,
  formData: FormData,
  { reading }: { reading?: ResumePreview } = {},
): Promise<{
  resume: ResumeItem | null;
  error: string | null;
  duplicateOf?: string;
  duplicateName?: string;
}> {
  try {
    const { id, token } = await getApplicantSession();
    sendReading(formData, reading);
    const res = await apiUpload(resumePath(id, resumeId), formData, token, "PUT");
    if (!res.ok) return await refused(res);
    const resume: ResumeItem = await res.json();
    resumesChanged();
    return { resume, error: null };
  } catch {
    return { resume: null, error: "Could not reach the server. Is the backend running?" };
  }
}
