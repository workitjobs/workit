import "server-only";

import { getResumeFileUrl, listResumes, type ResumeItem } from "@/lib/resume-actions";
import { openSentResume } from "@/lib/sent-resume-actions";

/**
 * Reads of the applicant's uploads, for Server Components. Not in
 * ./resume-actions.ts on purpose: every export of a "use server" file becomes
 * a public POST endpoint, and these are only ever called during a render, so
 * they stay server-only and that file keeps the actions (./job-queries.ts is
 * the same split).
 */

// An uploaded resume's view page (KAN-366) in one read: the resume as the
// list has it and, for a PDF, the file's bytes, base64, which the page draws
// with the editor's pdf.js preview. The bytes are read here on the server
// from the short-lived link, so the browser never opens the Storage URL
// itself.
//
// The list and the link start together. The link never needed the list's
// answer, and waiting for the list first put one API call (about 110 to
// 150 ms) on every open's critical path. The Storage file is fetched only
// once the list has the resume and names a PDF, so a DOCX or a wrong id
// costs one wasted link call and never a download. `resume` is null when
// the list has no such id, which is the page's 404; the link's error is then
// ignored, since for an id the student does not own it is the API's refusal
// and not an outage. The list decides whether there is a resume at all, so
// the page shows `listError` ahead of `fileError`.
export async function readUploadedResume(resumeId: string): Promise<{
  resume: ResumeItem | null;
  pdf: string | null;
  listError: string | null;
  fileError: string | null;
}> {
  const [{ resumes, error: listError }, link] = await Promise.all([
    listResumes(),
    getResumeFileUrl(resumeId),
  ]);
  const resume = resumes.find((r) => r.id === resumeId) ?? null;
  if (!resume?.storage_path.endsWith(".pdf")) {
    return { resume, pdf: null, listError, fileError: null };
  }
  if (!link.url) {
    return { resume, pdf: null, listError, fileError: link.error ?? "Could not open the resume." };
  }
  const { data, error } = await readPdf(link.url);
  return { resume, pdf: data, listError, fileError: error };
}

// An upload's PDF alone, base64, for Tailor's preview of the picked resume
// (/api/resume-preview). The link's path names the stored file, so a DOCX
// is known before any download and comes back as `pdf: null` with no
// error: pdf.js cannot draw one. An id the student does not own gets the
// API's refusal from the link call, so nothing is downloaded for it.
export async function readUploadedPdf(
  resumeId: string,
): Promise<{ pdf: string | null; error: string | null }> {
  const link = await getResumeFileUrl(resumeId);
  if (!link.url) return { pdf: null, error: link.error ?? "Could not open the resume." };
  if (!new URL(link.url).pathname.toLowerCase().endsWith(".pdf")) return { pdf: null, error: null };
  const { data, error } = await readPdf(link.url);
  return { pdf: data, error };
}

// A sent resume's PDF, base64: the copy that went out, not the resume as it
// is today, for its picture on the application's page (/api/resume-preview).
// The API answers a snapshot as the PDF itself and a stored file as a link.
// A Word file comes back as `pdf: null` with no error, as an upload's does.
export async function readSentPdf(
  sentId: string,
): Promise<{ pdf: string | null; error: string | null }> {
  const { data: file, error } = await openSentResume(sentId);
  if (!file) return { pdf: null, error: error ?? "Could not open the resume." };
  if (file.data) return { pdf: file.data, error: null };
  if (!file.url) return { pdf: null, error: "Could not open the resume." };
  if (!new URL(file.url).pathname.toLowerCase().endsWith(".pdf")) return { pdf: null, error: null };
  const read = await readPdf(file.url);
  return { pdf: read.data, error: read.error };
}

// The file behind a link the API just answered, base64. Not
// exported: a helper that fetched any URL it was handed must never become an
// endpoint a page script can call.
async function readPdf(url: string): Promise<{ data: string | null; error: string | null }> {
  try {
    const res = await fetch(url);
    if (!res.ok) return { data: null, error: "Could not read the resume's file." };
    return { data: Buffer.from(await res.arrayBuffer()).toString("base64"), error: null };
  } catch {
    return { data: null, error: "Could not reach the resume's file." };
  }
}
