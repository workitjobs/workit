// A job's page as the website reads it, kept apart from React so it can be tested: the description in its sections
// (frontend/src/app/(seeker)/jobs/[jobId]/description.tsx) and what the job asks for, grouped as the Key Requirements
// card groups it (key-requirements.tsx). Copied, since the window can't import frontend/; change the two together.
//
// Copied at the website's commits 93d29b0337ed (description.tsx) and 51abe9e308e7 (key-requirements.tsx), for Find
// jobs' Split View (job-view.tsx).
import type { Requirement } from "./bridge.ts";

export type Block =
  | { kind: "paragraph"; text: string }
  | { kind: "heading"; text: string }
  | { kind: "list"; items: string[] }
  | { kind: "missing"; why: "cut" | "unlisted" }
  | { kind: "listed-pay"; pay: string };

// The headings WorkIt's import writes, in the order the page shows them; the last three fold under "More from the
// posting".
export const EXTRA_SECTIONS = ["Benefits", "How to Apply", "About the Company"];
export const SECTIONS = ["Overview", "Responsibilities", "Requirements", "Preferred Qualifications", "Pay", "Details", ...EXTRA_SECTIONS];
const CORE = new Set(["Overview", "Responsibilities", "Requirements", "Pay"]);

const BULLET = /^(?:[-•*·▪●◦]|\d{1,2}[.)])\s+/;
// A description the scraper cut short ends so.
const CUT = " …";
const ITEM_MAX = 300;
const SMALL = new Set("a an and as at but by for from in into nor of on or per the to vs via with".split(" "));

export const isCut = (text: string) => text.endsWith(CUT);

function titleCased(line: string): boolean {
  return line.split(/\s+/).every((word, i) => (i > 0 && SMALL.has(word.toLowerCase())) || !/^[a-z]/.test(word));
}

function headingLike(line: string): boolean {
  const words = line.split(/\s+/);
  if (line.endsWith(":")) return words.length <= 8 && line.length <= 60;
  return words.length <= 6 && line.length <= 50 && titleCased(line) && !/[.!?;,)]$/.test(line);
}

// The description's lines as blocks: a short title-cased line between two others is a heading, bulleted lines a
// list, and the lines under a heading a list when each is short.
export function toBlocks(text: string): Block[] {
  const lines = text.split(/\n+/).map((line) => line.trim()).filter(Boolean);
  const candidate = lines.map((line) => !BULLET.test(line) && headingLike(line));
  const heading = candidate.map(
    (c, i) => SECTIONS.includes(lines[i]) || (c && i < lines.length - 1 && (lines[i].endsWith(":") || (!candidate[i - 1] && !candidate[i + 1]))),
  );
  const blocks: Block[] = [];
  let section: string[] = [];
  let underHeading = false;
  const flush = () => {
    if (!section.length) return;
    if (underHeading && section.length >= 2 && section.every((l) => l.length <= ITEM_MAX)) blocks.push({ kind: "list", items: section });
    else for (const l of section) blocks.push({ kind: "paragraph", text: l });
    section = [];
  };
  lines.forEach((line, i) => {
    if (heading[i]) {
      flush();
      blocks.push({ kind: "heading", text: line.replace(/:$/, "") });
      underHeading = true;
    } else if (BULLET.test(line)) {
      flush();
      const item = line.replace(BULLET, "");
      const last = blocks.at(-1);
      if (last?.kind === "list") last.items.push(item);
      else blocks.push({ kind: "list", items: [item] });
    } else section.push(line);
  });
  flush();
  return blocks;
}

const isSectioned = (blocks: Block[]) => blocks.some((b) => b.kind === "heading" && SECTIONS.includes(b.text) && !EXTRA_SECTIONS.includes(b.text));

// A sectioned posting in the import's order, with each core section it lacks named and said to be missing.
function withCoreSections(blocks: Block[], cut: boolean, pay: string | null): Block[] {
  const at = (name: string) => blocks.findIndex((b) => b.kind === "heading" && b.text === name);
  const starts = SECTIONS.map(at).filter((i) => i >= 0);
  const intro = blocks.slice(0, starts.length ? Math.min(...starts) : blocks.length);
  const out: Block[] = at("Overview") < 0 && intro.length ? [{ kind: "heading", text: "Overview" }, ...intro] : [...intro];
  for (const name of SECTIONS) {
    const start = at(name);
    if (start >= 0) {
      const next = blocks.findIndex((b, i) => i > start && b.kind === "heading" && SECTIONS.includes(b.text));
      out.push(...blocks.slice(start, next < 0 ? blocks.length : next));
    } else if (name !== "Overview" && CORE.has(name)) {
      out.push({ kind: "heading", text: name });
      out.push(name === "Pay" && pay ? { kind: "listed-pay", pay } : { kind: "missing", why: cut ? "cut" : "unlisted" });
    }
  }
  return out;
}

function splitSection(blocks: Block[], name: string): { section: Block[]; rest: Block[] } {
  const start = blocks.findIndex((b) => b.kind === "heading" && b.text === name);
  if (start < 0) return { section: [], rest: blocks };
  const after = blocks.findIndex((b, i) => i > start && b.kind === "heading" && SECTIONS.includes(b.text));
  const end = after < 0 ? blocks.length : after;
  return { section: blocks.slice(start + 1, end), rest: [...blocks.slice(0, start), ...blocks.slice(end)] };
}

// The Overview tab's description: its main blocks, the extra sections folded under them (About the Company is the
// Company tab's), whether it was cut, and whether it has sections (an unsectioned one draws its headings plain).
export function description(text: string, pay: string | null) {
  const cut = isCut(text);
  const parsed = toBlocks(cut ? text.slice(0, -CUT.length) : text);
  const sectioned = isSectioned(parsed);
  const all = sectioned ? withCoreSections(parsed, cut, pay) : parsed;
  const first = sectioned ? all.findIndex((b) => b.kind === "heading" && EXTRA_SECTIONS.includes(b.text)) : -1;
  const extras = first < 0 ? [] : splitSection(all.slice(first), "About the Company").rest;
  return {
    cut,
    sectioned,
    blocks: first < 0 ? all : all.slice(0, first),
    extras,
    extraNames: extras.flatMap((b) => (b.kind === "heading" && EXTRA_SECTIONS.includes(b.text) ? [b.text] : [])),
  };
}

// The posting's own About the Company, for the Company tab; none for an unsectioned posting.
export function companyFromPosting(text: string): Block[] {
  const parsed = toBlocks(isCut(text) ? text.slice(0, -CUT.length) : text);
  return isSectioned(parsed) ? splitSection(parsed, "About the Company").section : [];
}

const LABELS: Record<string, string> = {
  degree: "Education",
  graduation_window: "Graduation",
  enrollment: "Enrollment",
  experience: "Experience",
  gpa: "GPA",
  sponsorship: "Work authorization",
  citizenship: "Citizenship",
  clearance: "Security clearance",
  work_arrangement: "Work arrangement",
  availability: "Availability",
  skills: "Key skills",
};
const PRIORITY = { required: 0, stated: 1, preferred: 2 };

// Key Requirements: each kind the job asks for under its label, required first, a preferred one marked so, each
// summary once; the posting's minimum years join Experience when no requirement says them.
export function requirementGroups(read: Requirement[], minYears: number | null): { kind: string; label: string; line: string }[] {
  const requirements = [...read];
  const says = (r: Requirement) => r.kind === "experience" && r.importance !== "preferred" && (r.summary === `${minYears}+ years of experience` || r.summary === `${minYears} years of experience`);
  if (minYears != null && !requirements.some(says)) {
    requirements.push({ kind: "experience", summary: `${minYears}+ ${minYears === 1 ? "year" : "years"}`, evidence: "", importance: "stated" });
  }
  return Object.entries(LABELS).flatMap(([kind, label]) => {
    const statements = requirements.filter((r) => r.kind === kind && r.summary?.trim()).sort((a, b) => PRIORITY[a.importance] - PRIORITY[b.importance]);
    const once = statements.filter((r, i) => statements.findIndex((o) => o.summary === r.summary) === i);
    if (!once.length) return [];
    return [{ kind, label, line: once.map((r) => `${r.summary}${r.importance === "preferred" ? " (preferred)" : ""}`).join(" · ") }];
  });
}
