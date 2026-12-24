"use server";

import { apiFetch, extractErrorMessage } from "@/lib/auth";
import { getApplicantSession } from "@/lib/session";
import { applicantCall, encodeId, OFFLINE, type Result } from "@/lib/applicant-call";

/**
 * The experience bank's API (backend/app/routers/bank.py), as server
 * actions. Types mirror backend/app/schemas/bank.py field for field; a field
 * added here does nothing until the schema declares it. Months are
 * "YYYY-MM". Every action returns `error: string | null` and never throws.
 */

export type Section =
  "education" | "experience" | "projects" | "leadership" | "awards" | "certifications";
/** An entry's section: a fixed one, or "custom", a section the student
 *  named (KAN-498), which `custom_section_id` names. */
export type EntrySection = Section | "custom";
/** How a custom section prints: "entries" as a project does (title |
 *  organization, dates, bullets), "lines" as plain lines with no heading. */
export type SectionLayout = "entries" | "lines";
/** A section the student named (KAN-498). `resume_ids`: the upload that
 *  owns it, then the built resumes that show one of its entries. */
export type CustomSection = {
  id: string;
  name: string;
  layout: SectionLayout;
  resume_ids: string[];
};

export type EndKind = "month" | "present" | "expected";

/** Every field of an entry except its id and bullets. The section fields
 *  (degree … award_date) stay null, or empty, outside their own section.
 *  `tools` is a project's stack (KAN-738), in the order the student gave:
 *  only the sections `holdsTools` names may fill it, or the API answers 422. */
export type EntryFields<S extends EntrySection = EntrySection> = {
  section: S;
  /** The custom section it is in; null on a fixed section's entry. */
  custom_section_id: string | null;
  title: string;
  organization: string | null;
  /** What the resume says about the organization in brackets after its
   *  name ("Series A Fintech Startup", KAN-893). A resume prints it after
   *  the name; a form gets the name alone. Optional, so a bank read from
   *  an API before the field still types. */
  organization_note?: string | null;
  location: string | null;
  start_month: string | null;
  end_month: string | null;
  end_kind: EndKind | null;
  degree: string | null;
  /** The major alone (KAN-891): a form's Discipline gets it as it is. A
   *  second major stays in it ("Computer Science and Economics"). */
  field_of_study: string | null;
  /** Each minor's name ("Economics"), in the resume's order. */
  minors: string[];
  /** With the resume's word: "Concentration in Human-Computer Interaction",
   *  "Specialization in AI/ML". The subject alone prints as "Concentration
   *  in ..." (`concentrationText`). */
  concentration: string | null;
  gpa: number | null;
  gpa_scale: number | null;
  coursework: string[];
  honors: string | null;
  link: string | null;
  /** A project's link on its title in place of its address after the bar
   *  (KAN-892): the resume prints the title clickable. Optional, as
   *  `year_only`: a web live before the API that sends it reads it as off. */
  link_on_title?: boolean;
  tools: string[];
  issuer: string | null;
  award_date: string | null;
  /** The dates given as a year alone (KAN-808), shown as the year. Read
   *  only: an edit leaves it out, and a date the edit changes loses its mark. */
  year_only?: ("start_month" | "end_month" | "award_date")[];
};

export type Bullet = { id: string; position: number; text: string };
/** `resume_ids`: the resumes that hold it (KAN-343), in `Bank.resumes`
 *  order: uploads whose import found it, built resumes that show it. */
export type BankEntry<S extends EntrySection = EntrySection> = EntryFields<S> & {
  id: string;
  bullets: Bullet[];
  resume_ids: string[];
  /** Shared by entries that are copies of one: the API's rule (KAN-440). */
  copy_group: string;
};
/** `resume_ids`: as an entry's. */
export type Skill = {
  id: string;
  name: string;
  group: string | null;
  resume_ids: string[];
};
/** One resume in the Experiences view's dropdown. `posting` names a tailored
 *  resume's job posting; `primary` is the starred resume, of either kind. */
export type BankResume = {
  id: string;
  kind: "uploaded" | "base" | "tailored";
  name: string;
  posting: string | null;
  primary: boolean;
  created_at: string;
  /** The resume table's date (KAN-361): a built resume's last edit, an
   *  upload's upload time. */
  edited_at: string;
};
/** Entries in section order, ongoing first and then newest. `resumes`:
 *  uploads, then base, then tailored resumes, each newest first.
 *  `sections`: the ones the student named, oldest first (KAN-498). */
export type Bank = {
  entries: BankEntry[];
  skills: Skill[];
  resumes: BankResume[];
  sections: CustomSection[];
};

const id = encodeId;

function call<T>(path: string, init?: RequestInit, read?: (res: Response) => Promise<T>) {
  return applicantCall<T>(`/bank${path}`, init, read);
}

/** `builtResumeId` adds that built resume's own skills, which are not in
 *  the bank (Tailor's picked skills, docs/tailor_resume.md): its editor
 *  names them. */
export async function getBank(builtResumeId?: string): Promise<Result<Bank>> {
  return call<Bank>(builtResumeId ? `?built_resume_id=${id(builtResumeId)}` : "");
}

/** Saves a new entry with its bullets, into `resumeId` when given (ADR
 *  0005): an upload owns it, a built resume shows it. When it matches an
 *  entry of the same owner (same section, title and organization, ignoring
 *  case), `duplicate` is that entry and nothing is saved, unless
 *  `allowDuplicate` ("Save as New"). */
export async function createEntry(
  fields: EntryFields,
  bullets: string[],
  allowDuplicate = false,
  resumeId?: string,
): Promise<{ entry: BankEntry | null; duplicate: BankEntry | null; error: string | null }> {
  try {
    const session = await getApplicantSession();
    const params = new URLSearchParams();
    if (allowDuplicate) params.set("allow_duplicate", "true");
    if (resumeId) params.set("resume_id", resumeId);
    const query = params.toString() ? `?${params}` : "";
    const res = await apiFetch(
      `/applicants/${id(session.id)}/bank/entries${query}`,
      { method: "POST", body: JSON.stringify({ ...fields, bullets }) },
      session.token,
    );
    if (res.status === 409) {
      const body = (await res.json()) as { duplicate: BankEntry };
      return { entry: null, duplicate: body.duplicate, error: null };
    }
    if (!res.ok) return { entry: null, duplicate: null, error: await extractErrorMessage(res) };
    return { entry: (await res.json()) as BankEntry, duplicate: null, error: null };
  } catch {
    return { entry: null, duplicate: null, error: OFFLINE };
  }
}

/** Changes only the fields given; null clears one. The section is fixed. */
export async function updateEntry(
  entryId: string,
  changes: Partial<Omit<EntryFields, "section" | "custom_section_id">>,
): Promise<Result<BankEntry>> {
  return call<BankEntry>(`/entries/${id(entryId)}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
}

/** How many built resumes show the entry, for the delete confirm (story 18). */
export async function entryResumeCount(entryId: string): Promise<Result<number>> {
  const res = await call<{ built_resumes: number }>(`/entries/${id(entryId)}/resumes`);
  return { ...res, data: res.data?.built_resumes ?? null };
}

export async function deleteEntry(entryId: string): Promise<Result<null>> {
  return call<null>(`/entries/${id(entryId)}`, { method: "DELETE" });
}

/** Clear All (KAN-352): every entry given, or none when one is not yours. */
export async function deleteEntries(entryIds: string[]): Promise<Result<null>> {
  return call<null>("/entries/delete", { method: "POST", body: JSON.stringify({ ids: entryIds }) });
}

export async function addBullet(entryId: string, text: string): Promise<Result<Bullet>> {
  return call<Bullet>(`/entries/${id(entryId)}/bullets`, {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

/** New wording and/or a new place in the entry (0 is first). */
export async function updateBullet(
  bulletId: string,
  changes: { text?: string; position?: number },
): Promise<Result<Bullet>> {
  return call<Bullet>(`/bullets/${id(bulletId)}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
}

export async function deleteBullet(bulletId: string): Promise<Result<null>> {
  return call<null>(`/bullets/${id(bulletId)}`, { method: "DELETE" });
}

/** Saves a skill, into `resumeId` when given, as `createEntry` does. */
export async function addSkill(
  name: string,
  group: string | null,
  resumeId?: string,
): Promise<Result<Skill>> {
  const query = resumeId ? `?resume_id=${id(resumeId)}` : "";
  return call<Skill>(`/skills${query}`, { method: "POST", body: JSON.stringify({ name, group }) });
}

export async function updateSkill(
  skillId: string,
  changes: { name?: string; group?: string | null },
): Promise<Result<Skill>> {
  return call<Skill>(`/skills/${id(skillId)}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
}

export async function deleteSkill(skillId: string): Promise<Result<null>> {
  return call<null>(`/skills/${id(skillId)}`, { method: "DELETE" });
}

/** Adds a section the student names (KAN-498), into `resumeId` as
 *  `createEntry` does (under a built resume it is the student's own).
 *  `error` says when the owner has five, or one of that name. */
export async function createSection(
  name: string,
  layout: SectionLayout,
  resumeId?: string,
): Promise<Result<CustomSection>> {
  const query = resumeId ? `?resume_id=${id(resumeId)}` : "";
  return call<CustomSection>(`/sections${query}`, {
    method: "POST",
    body: JSON.stringify({ name, layout }),
  });
}

export async function renameSection(
  sectionId: string,
  name: string,
): Promise<Result<CustomSection>> {
  return call<CustomSection>(`/sections/${id(sectionId)}`, {
    method: "PATCH",
    body: JSON.stringify({ name }),
  });
}

/** Deletes the section with every entry in it. */
export async function deleteSection(sectionId: string): Promise<Result<null>> {
  return call<null>(`/sections/${id(sectionId)}`, { method: "DELETE" });
}

/** Deletes these skills in one call, all or none, as `deleteEntries`:
 *  Skills' Clear All and a group's Delete Group (KAN-816). */
export async function deleteSkills(skillIds: string[]): Promise<Result<null>> {
  return call<null>("/skills/delete", { method: "POST", body: JSON.stringify({ ids: skillIds }) });
}

/** The Skills dialog's save (KAN-816): these skills in this order, each in
 *  its group (null: no group), so a rename, a merge and a move are one call.
 *  They take the places they held in the bank; the rest keep theirs. */
export async function orderSkills(
  skills: { id: string; group: string | null }[],
): Promise<Result<null>> {
  return call<null>("/skills/order", { method: "PUT", body: JSON.stringify({ skills }) });
}

/** What one import wrote into the bank: an upload's own reading, or Import
 *  Again, each replacing what the upload owned (ADR 0005). `found` is what
 *  the reading found, so 0 means it read nothing. */
export type ImportResult = {
  found: number;
  entries_added: number;
  skills_added: number;
  /** Other uploads' rows the reading replaced: only an upload confirming a
   *  parse preview replaces any (KAN-372, ADR 0006). */
  entries_replaced: number;
  skills_replaced: number;
  /** Who read the resume: the model, or the heuristic parser behind it
   *  (KAN-732). */
  read_by: "parser" | "model";
  /** AI readings the student has left today. */
  uses_left: number;
  /** What the resume's header filled on the profile (KAN-436). Absent
   *  from an API a deploy behind. */
  header?: HeaderFill;
};

/** A resume header's effect on the profile (the API's `HeaderFill`,
 *  KAN-436): each empty field it filled, with the value; a value that
 *  differs from the profile's, offered with Use This; and whether it held
 *  more free text than the Additional line takes. It never overwrites. */
export type HeaderFill = {
  added: Partial<Record<HeaderFillField, string>>;
  offers: { field: HeaderFillField; value: string }[];
  overflow: boolean;
};
export type HeaderFillField =
  | "contact_email"
  | "phone_number"
  | "location"
  | "linkedin_url"
  | "github_url"
  | "portfolio_url"
  | "other_url"
  | "resume_header_extra";
export type ImportResponse = ImportResult & { resume_id: string; filename: string | null };

/** Import Again: reads an uploaded resume (`resumeId`, else the default one,
 *  else the newest) into the bank, replacing the entries and skills it owns,
 *  as every upload is read: with AI first while the student has a reading
 *  left today, the parser behind it (KAN-732). With no uploaded resume,
 *  `error` says so. */
export async function importResume(
  options: { resumeId?: string } = {},
): Promise<Result<ImportResponse>> {
  return call<ImportResponse>("/import", {
    method: "POST",
    body: JSON.stringify(options.resumeId ? { resume_id: options.resumeId } : {}),
  });
}
