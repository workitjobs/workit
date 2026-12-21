import type { Bank, BankEntry, Bullet, SectionLayout, Skill } from "@/lib/bank-actions";
import type { ChoicesUpdate, Choices, RenderBox } from "@/lib/built-resume-actions";
import type { ApplicantProfile } from "@/lib/profile-actions";

import { ALL, rowsOf, skillCopies, type BankRow } from "../../experiences/holdings.ts";
import { NOUNS, SECTIONS } from "../../experiences/sections.ts";
import { unmarked } from "./text-marks.ts";

/**
 * The editor's reading of the bank and one resume's choices (KAN-218): what
 * a selected box points at, what the Experiences picker lists, and the PATCH body for a
 * move. The API's view (backend `resume_view.py`) decides what the PDF shows;
 * this only mirrors its order rule, by position and then the bank's order,
 * to number siblings for a move.
 */

/** The profile columns the resume's header prints; a header box's `kind`. */
export type HeaderField =
  | "full_name"
  | "phone_number"
  | "email"
  | "location"
  | "linkedin_url"
  | "github_url"
  | "portfolio_url"
  | "other_url"
  | "resume_header_extra";
export type Header = Pick<ApplicantProfile, HeaderField>;

export type Line =
  | { kind: "bullet"; entry: BankEntry; bullet: Bullet }
  | { kind: "entry"; entry: BankEntry; field: string }
  | { kind: "skill"; skill: Skill }
  | { kind: "header"; field: HeaderField };

/** A line from the bank: what the assistant acts on. */
export type BankLine = Exclude<Line, { kind: "header" }>;

/** The header's lines come from the profile, not the bank (the API's
 *  `HEADER` item id). */
export const HEADER = "header";

/** The header's link fields, in the order the header prints them. */
export const LINK_FIELDS = ["linkedin_url", "github_url", "portfolio_url", "other_url"] as const;

/** The entry fields typed in place; they change the bank (user story 61).
 *  The API reads what is typed (`PUT .../lines`, KAN-391): a GPA must be a
 *  number, a label typed back is dropped, and coursework and a project's
 *  tools (KAN-738) are split at commas into their lists. */
const TYPED_ENTRY = new Set([
  "title",
  "organization",
  "location",
  "honors",
  "coursework",
  "gpa",
  "tools",
]);

/** The header fields typed in place; they change the profile. The email is
 *  the profile's contact email, else the sign-in address, so it is set in
 *  Settings' Contact & Links, not typed here. The location is the profile's (KAN-436),
 *  not an entry's, though both boxes are "location". */
const TYPED_HEADER = new Set<string>([
  "full_name",
  "phone_number",
  "location",
  ...LINK_FIELDS,
  "resume_header_extra",
]);

/** True when the line's text is typed in place. */
export function typed(line: Line) {
  if (line.kind === "bullet") return true;
  if (line.kind === "entry") return TYPED_ENTRY.has(line.field);
  if (line.kind === "header") return TYPED_HEADER.has(line.field);
  return false;
}

/** What the line is, for a heading: the entry's title, the skill, or the
 *  header field. */
export function lineName(line: Line) {
  if (line.kind === "skill") return line.skill.name;
  if (line.kind === "header") return "Header";
  return line.entry.title;
}

export function lineOf(bank: Bank, box: Pick<RenderBox, "item_id" | "kind">): Line | null {
  if (box.item_id === HEADER) return { kind: "header", field: box.kind as HeaderField };
  if (box.kind === "skill") {
    const skill = bank.skills.find((s) => s.id === box.item_id);
    return skill ? { kind: "skill", skill } : null;
  }
  for (const entry of bank.entries) {
    if (box.kind === "bullet") {
      const bullet = entry.bullets.find((b) => b.id === box.item_id);
      if (bullet) return { kind: "bullet", entry, bullet };
    } else if (entry.id === box.item_id) {
      return { kind: "entry", entry, field: box.kind };
    }
  }
  return null;
}

/** The text a bullet shows on this resume: its variant's, else the bank's. */
export function wording(choices: Choices, bullet: Bullet) {
  return choices.bullets.find((c) => c.bullet_id === bullet.id)?.text ?? bullet.text;
}

/** A custom section's key on the page (backend `resume_view.custom_key`,
 *  KAN-498): its name, ignoring case and spacing, so two sections of one
 *  name print as one, and the key `section_order` names it by. */
export function customKey(name: string) {
  return `custom:${name.trim().toLowerCase().split(/\s+/).join(" ")}`;
}

/** The group an entry prints in: its fixed section, or its custom section's
 *  key. Entries move within a group. */
export function groupOf(
  bank: Pick<Bank, "sections">,
  entry: Pick<BankEntry, "section" | "custom_section_id">,
): string {
  if (entry.section !== "custom") return entry.section;
  const section = bank.sections.find((s) => s.id === entry.custom_section_id);
  return section ? customKey(section.name) : "custom:";
}

/** A group of entries as the picker and the Sections panel list them. */
export type Group = { id: string; label: string; custom: boolean; layout: SectionLayout | null };

/** Every group the bank can print, fixed sections first, then the custom
 *  ones in the bank's order, a name once (the first section's name and
 *  layout), as the API's view lists them. */
export function groupsOf(bank: Pick<Bank, "sections">): Group[] {
  const custom = new Map<string, Group>();
  for (const s of bank.sections) {
    const id = customKey(s.name);
    if (!custom.has(id)) custom.set(id, { id, label: s.name, custom: true, layout: s.layout });
  }
  return [
    ...SECTIONS.map((s) => ({ id: s.id as string, label: s.label, custom: false, layout: null })),
    ...custom.values(),
  ];
}

// A custom section the order does not name prints first when its name says
// it sums the student up (backend `resume_render._LEADS`)
const LEADS = ["summary", "objective", "profile", "about me"];

/** Every block's key in print order (backend `resume_render.printed_order`):
 *  the page's order, with each custom group it does not name first when it
 *  reads as a summary, else last, in the bank's order. */
export function printedOrder(order: string[], custom: Group[]): string[] {
  const unnamed = custom.filter((g) => !order.includes(g.id));
  const leads = unnamed.filter((g) => LEADS.some((w) => g.label.toLowerCase().includes(w)));
  return [
    ...leads.map((g) => g.id),
    ...order,
    ...unnamed.filter((g) => !leads.includes(g)).map((g) => g.id),
  ];
}

/** Shown siblings in resume order: by position, ties in bank order. */
function ordered<T extends { id: string }>(
  items: T[],
  choice: (id: string) => { shown: boolean; position: number } | undefined,
): T[] {
  return items
    .map((item, i) => ({ item, i, c: choice(item.id) }))
    .filter((x) => x.c?.shown)
    .sort((a, b) => a.c!.position - b.c!.position || a.i - b.i)
    .map((x) => x.item);
}

/** The PATCH that moves a line one place up (-1) or down (1) among its
 *  shown siblings, renumbering them all so ties can never stall a move; null
 *  at either end. Entries move within their section, bullets within their
 *  entry. */
export function move(bank: Bank, choices: Choices, line: Line, by: -1 | 1): ChoicesUpdate | null {
  if (line.kind === "skill" || line.kind === "header") return null;
  const siblings =
    line.kind === "bullet"
      ? ordered(line.entry.bullets, (id) => choices.bullets.find((c) => c.bullet_id === id))
      : ordered(
          bank.entries.filter((e) => groupOf(bank, e) === groupOf(bank, line.entry)),
          (id) => choices.entries.find((c) => c.entry_id === id),
        );
  const id = line.kind === "bullet" ? line.bullet.id : line.entry.id;
  const at = siblings.findIndex((s) => s.id === id);
  const to = at + by;
  if (at < 0 || to < 0 || to >= siblings.length) return null;
  const order = siblings.map((s) => s.id);
  [order[at], order[to]] = [order[to], order[at]];
  return line.kind === "bullet"
    ? { bullets: order.map((bullet_id, position) => ({ bullet_id, position })) }
    : { entries: order.map((entry_id, position) => ({ entry_id, position })) };
}

/** `items` with the one at `from` moved to `to`. */
export function moveItem<T>(items: T[], from: number, to: number): T[] {
  const next = [...items];
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
}

/** The PATCH that puts a bullet or an entry at `to` among its shown
 *  siblings (KAN-920, a drag on the page), renumbering them all as `move`
 *  does; null when it stays where it is or is not shown. */
export function moveTo(
  bank: Bank,
  choices: Choices,
  kind: "bullet" | "entry",
  id: string,
  to: number,
): ChoicesUpdate | null {
  const entry =
    kind === "bullet"
      ? bank.entries.find((e) => e.bullets.some((b) => b.id === id))
      : bank.entries.find((e) => e.id === id);
  if (!entry) return null;
  const siblings =
    kind === "bullet"
      ? ordered(entry.bullets, (b) => choices.bullets.find((c) => c.bullet_id === b))
      : ordered(
          bank.entries.filter((e) => groupOf(bank, e) === groupOf(bank, entry)),
          (e) => choices.entries.find((c) => c.entry_id === e),
        );
  const from = siblings.findIndex((s) => s.id === id);
  if (from < 0 || to === from || to < 0 || to >= siblings.length) return null;
  const order = moveItem(
    siblings.map((s) => s.id),
    from,
    to,
  );
  return kind === "bullet"
    ? { bullets: order.map((bullet_id, position) => ({ bullet_id, position })) }
    : { entries: order.map((entry_id, position) => ({ entry_id, position })) };
}

/** An entry's bullets this resume shows, in its order. */
export function shownBullets(entry: BankEntry, choices: Choices): BankEntry["bullets"] {
  return ordered(entry.bullets, (b) => choices.bullets.find((c) => c.bullet_id === b));
}

/** A bullet typed in on the page (KAN-920), placed on this resume: its
 *  entry's shown bullets in this resume's order, renumbered, with `added`
 *  shown after `after`, or last when `after` is not among them. Each row
 *  says `shown`, so it is one change with Undo (which hides `added` again,
 *  `reverseChoices`), and `swapsOf` draws no swaps for it: the bullets
 *  below make room on the page as it is typed. */
export function bulletsWithNew(
  bank: Bank,
  choices: Choices,
  entryId: string,
  added: string,
  after: string,
): NonNullable<ChoicesUpdate["bullets"]> {
  const entry = bank.entries.find((e) => e.id === entryId);
  const ids = entry
    ? ordered(entry.bullets, (b) => choices.bullets.find((c) => c.bullet_id === b))
        .map((b) => b.id)
        .filter((id) => id !== added)
    : [];
  const at = ids.indexOf(after);
  ids.splice(at < 0 ? ids.length : at + 1, 0, added);
  return ids.map((bullet_id, position) => ({ bullet_id, position, shown: true }));
}

/** The page's section order once the printed section at `from` moves to
 *  `to` (the Sections panel's drag, and the page's, KAN-920). Only the
 *  sections that print move; the rest keep their places after them, so a
 *  section the student adds later lands in its usual spot, and a custom
 *  section that no longer prints leaves the order (KAN-498). */
export function sectionOrderAfter(
  printed: string[],
  order: string[],
  from: number,
  to: number,
): string[] {
  const moved = moveItem(printed, from, to);
  return [...moved, ...order.filter((id) => !moved.includes(id) && !id.startsWith("custom:"))];
}

export type PrintedEntry = {
  id: string;
  title: string;
  detail: string | null;
  bullets: { id: string; text: string }[];
};
/** `noun` names one of its entries ("Job"); `addable` says a new entry can
 *  be added to it from the outline (not Skills, not a Lines section). */
export type PrintedSection = {
  id: string;
  label: string;
  entries: PrintedEntry[];
  noun: string;
  addable: boolean;
  /** Listed with nothing on the resume yet (`withEmpty`), for its Add. */
  empty?: boolean;
};

/** The sections the Sections panel lists even when empty (2026-11-17), so a
 *  resume with nothing in them still has their Add: a new resume, made in
 *  onboarding with only its header, listed no section at all, and its
 *  student had no way to add a first school. */
const ALWAYS_LISTED = new Set(["education", "experience", "projects", "skills"]);

// `fields.py`'s SECTION_LABELS and SKILLS_LABEL, as the page prints them
const SECTION_LABELS: Record<string, string> = {
  education: "Education",
  experience: "Experience",
  projects: "Projects",
  leadership: "Leadership & Activities",
  awards: "Awards",
  certifications: "Certifications",
  skills: "Technical Skills",
};

/** What prints, section by section in `order` (`printedOrder`, so a
 *  custom section prints where the PDF puts it, KAN-498): the outline the
 *  Sections panel drags. A section with nothing on the resume is left out. */
export function printedSections(
  bank: Bank,
  choices: Choices,
  order: string[],
  { withEmpty = false }: { withEmpty?: boolean } = {},
): PrintedSection[] {
  const entry = (id: string) => choices.entries.find((c) => c.entry_id === id);
  const bullet = (id: string) => choices.bullets.find((c) => c.bullet_id === id);
  const custom = groupsOf(bank).filter((g) => g.custom);
  return printedOrder(order, custom).flatMap((id): PrintedSection[] => {
    if (id === "skills") {
      const shown = bank.skills.some((s) => choices.skills.find((c) => c.skill_id === s.id)?.shown);
      return shown || withEmpty
        ? [
            {
              id,
              label: SECTION_LABELS[id],
              entries: [],
              noun: "Skill",
              addable: false,
              ...(!shown && { empty: true }),
            },
          ]
        : [];
    }
    const entries = ordered(
      bank.entries.filter((e) => groupOf(bank, e) === id),
      entry,
    );
    if (!entries.length && withEmpty && ALWAYS_LISTED.has(id))
      return [
        {
          id,
          label: SECTION_LABELS[id],
          noun: NOUNS[id as keyof typeof NOUNS]?.[0] ?? "Entry",
          addable: true,
          entries: [],
          empty: true,
        },
      ];
    if (!entries.length) return [];
    const group = custom.find((g) => g.id === id);
    return [
      {
        id,
        noun: group ? "Entry" : (NOUNS[id as keyof typeof NOUNS]?.[0] ?? "Entry"),
        addable: group ? group.layout !== "lines" : true,
        label: SECTION_LABELS[id] ?? group?.label ?? id,
        entries: entries.map((e) => ({
          id: e.id,
          title: e.title,
          // A school's line is its degree: five rows of one university read
          // the same otherwise
          detail:
            e.section === "education"
              ? [e.degree, e.field_of_study].filter(Boolean).join(", ") || null
              : (e.organization ?? null),
          bullets: ordered(e.bullets, bullet).map((b) => ({
            id: b.id,
            text: unmarked(wording(choices, b)),
          })),
        })),
      },
    ];
  });
}

/** A skill group as the page prints it (KAN-586): `key` is the group's
 *  name, "" for the skills with none, and `label` what the outline shows
 *  ("Other" for those, as the page labels them beside named groups). */
export type PrintedSkillGroup = {
  key: string;
  label: string;
  skills: { id: string; name: string }[];
};

/** The group a skill prints under on this resume: its choice's when the
 *  student moved it (KAN-586; "" no group), else the bank's. The backend's
 *  `resume_view._group`; change both together. */
export function skillGroupOf(skill: Skill, choices: Choices): string {
  const choice = choices.skills.find((c) => c.skill_id === skill.id);
  return choice?.group ?? skill.group ?? "";
}

const GROUP_SMALL = new Set([
  "a",
  "an",
  "and",
  "for",
  "in",
  "of",
  "on",
  "or",
  "the",
  "to",
  "with",
  "&",
]);

/** Which printed group a skill's group name is (KAN-810): case, spacing
 *  and "&" for "and" aside, and "Other" is the skills with no group. The
 *  backend's `resume_view.group_key`; change both together. */
export function groupKey(name: string | null | undefined): string {
  const key = (name ?? "")
    .toLowerCase()
    .replace(/&/g, " and ")
    .split(/\s+/)
    .filter(Boolean)
    .join(" ");
  return key === "other" ? "" : key;
}

/** A printed group's name: the first of its names with a capital letter,
 *  else the first in title case, small words aside; "" for no group. The
 *  backend's `resume_view.group_label`. */
export function groupLabel(names: string[]): string {
  const named = names.filter((n) => groupKey(n));
  if (!named.length) return "";
  const words = (named.find((n) => n !== n.toLowerCase()) ?? "").split(/\s+/).filter(Boolean);
  if (words.length) return words.join(" ");
  return named[0]
    .split(/\s+/)
    .filter(Boolean)
    .map((w, i) => (i && GROUP_SMALL.has(w) ? w : w.charAt(0).toUpperCase() + w.slice(1)))
    .join(" ");
}

/** The resume's skills by group, each group where its first skill prints
 *  (`fields.skill_lines`), skills by position and then the bank's order.
 *  Names that differ only in case or "&" are one group, under its label. */
export function printedSkills(bank: Bank, choices: Choices): PrintedSkillGroup[] {
  const groups = new Map<string, { names: string[]; skills: PrintedSkillGroup["skills"] }>();
  for (const skill of ordered(bank.skills, (id) => choices.skills.find((c) => c.skill_id === id))) {
    const name = skillGroupOf(skill, choices);
    const group = groups.get(groupKey(name)) ?? { names: [], skills: [] };
    groups.set(groupKey(name), group);
    group.names.push(name);
    group.skills.push({ id: skill.id, name: skill.name });
  }
  return [...groups.entries()].map(([key, group]) => {
    const label = key ? groupLabel(group.names) : "";
    return { key: label, label: label || "Other", skills: group.skills };
  });
}

/** The choice changes that print the skills as `groups` lays them out (a
 *  drag in the Sections outline, KAN-586): every shown skill numbered from 0
 *  group by group, so the groups print in this order too, and each skill
 *  that changed group moved there on this resume alone. */
export function arrangeSkills(
  bank: Bank,
  choices: Choices,
  groups: PrintedSkillGroup[],
): ChoicesUpdate {
  const skill = new Map(bank.skills.map((s) => [s.id, s]));
  let position = 0;
  return {
    skills: groups.flatMap((group) =>
      group.skills.map(({ id }) => {
        const moved = groupKey(skillGroupOf(skill.get(id)!, choices)) !== groupKey(group.key);
        return { skill_id: id, position: position++, ...(moved && { group: group.key }) };
      }),
    ),
  };
}

/** `groups` with the skill at `from` (its group's index and its own)
 *  moved to `to`, as a drop or an arrow key leaves them. */
export function moveSkill(
  groups: PrintedSkillGroup[],
  from: { group: number; at: number },
  to: { group: number; at: number },
): PrintedSkillGroup[] {
  const next = groups.map((g) => ({ ...g, skills: [...g.skills] }));
  const [moved] = next[from.group].skills.splice(from.at, 1);
  next[to.group].skills.splice(to.at, 0, moved);
  // A group left empty prints nothing; the outline drops it too
  return next.filter((g) => g.skills.length);
}

/** The choices with a change's plain fields (shown, position, the GPA
 *  and coursework toggles, a skill's group) set at once, for rows the resume already has
 *  (KAN-391): a second move computes from the first, and the copy sent
 *  with the next request holds it. Wording and new rows wait for the
 *  render's answer, which replaces these. */
export function mergeChoices(choices: Choices, changes: ChoicesUpdate): Choices {
  const plain = <T extends object>(row: T, change: object) => ({
    ...row,
    ...Object.fromEntries(
      Object.entries(change).filter(
        ([k, v]) =>
          v !== undefined &&
          ["shown", "position", "show_gpa", "show_coursework", "group"].includes(k),
      ),
    ),
  });
  const entries = new Map(changes.entries?.map((c) => [c.entry_id, c]));
  const bullets = new Map(changes.bullets?.map((c) => [c.bullet_id, c]));
  const skills = new Map(changes.skills?.map((c) => [c.skill_id, c]));
  return {
    ...choices,
    entries: choices.entries.map((r) =>
      entries.has(r.entry_id) ? plain(r, entries.get(r.entry_id)!) : r,
    ),
    bullets: choices.bullets.map((r) =>
      bullets.has(r.bullet_id) ? plain(r, bullets.get(r.bullet_id)!) : r,
    ),
    skills: choices.skills.map((r) =>
      skills.has(r.skill_id) ? plain(r, skills.get(r.skill_id)!) : r,
    ),
  };
}

/** The choices with a typed bullet's saved wording (KAN-391): the save
 *  answers the resume's local variant (`variantId`, null when the original
 *  was typed back), which the render, made before the write, could not
 *  know. Applied only while the bullet still shows those words. */
export function withWording(
  choices: Choices,
  bulletId: string,
  variantId: string | null,
  text: string,
): Choices {
  const row = choices.bullets.find((b) => b.bullet_id === bulletId);
  if (!row || (row.text ?? null) !== (variantId ? text : null)) return choices;
  return {
    ...choices,
    bullets: choices.bullets.map((b) =>
      b.bullet_id === bulletId ? { ...b, variant_id: variantId } : b,
    ),
    variants: [
      ...choices.variants.filter((v) => !(v.local && v.bullet_id === bulletId)),
      ...(variantId
        ? [{ id: variantId, bullet_id: bulletId, text, job_posting_id: null, local: true }]
        : []),
    ],
  };
}

/** Two neighbours a change swaps: an entry within its section, or a
 *  bullet within its entry, `a` the one above before the change. The page
 *  shows the swap at once (KAN-391). */
export type Swap = { kind: "entry" | "bullet" | "section"; a: string; b: string };

/** A reorder as neighbour swaps in order, each against the order after the
 *  ones before it (a bubble sort); empty when the two lists do not hold the
 *  same ids, or nothing moves. */
export function orderSwaps(kind: Swap["kind"], before: string[], after: string[]): Swap[] {
  const want = new Map(after.map((id, i) => [id, i]));
  if (before.length !== after.length || before.some((id) => !want.has(id))) return [];
  const now = [...before];
  const out: Swap[] = [];
  for (let end = now.length - 1; end > 0; end--) {
    for (let i = 0; i < end; i++) {
      if (want.get(now[i])! < want.get(now[i + 1])!) continue;
      out.push({ kind, a: now[i], b: now[i + 1] });
      [now[i], now[i + 1]] = [now[i + 1], now[i]];
    }
  }
  return out;
}

/** Any reorder of one entry's bullets, or of one section's entries, as
 *  neighbour swaps in order, each against the order after the ones before
 *  it (a bubble sort), so the page shows the new order at once: a Tailor
 *  reorder's revert moves several bullets at once (KAN-584). Empty for any
 *  other change, or one that moves nothing. */
export function swapsOf(bank: Bank, choices: Choices, changes: ChoicesUpdate): Swap[] {
  const renumber = (list: { position?: number | null }[] | undefined) =>
    list &&
    list.length >= 2 &&
    list.every((c) => Object.keys(c).length === 2 && c.position != null);
  const steps = orderSwaps;
  if (renumber(changes.bullets) && !changes.entries?.length && !changes.skills?.length) {
    const ids = changes.bullets!.map((c) => c.bullet_id);
    const entry = bank.entries.find((e) => e.bullets.some((b) => b.id === ids[0]));
    if (!entry) return [];
    const before = ordered(entry.bullets, (id) => choices.bullets.find((c) => c.bullet_id === id));
    const after = [...changes.bullets!].sort((x, y) => x.position! - y.position!);
    return steps(
      "bullet",
      before.map((b) => b.id),
      after.map((c) => c.bullet_id),
    );
  }
  if (renumber(changes.entries) && !changes.bullets?.length && !changes.skills?.length) {
    const first = bank.entries.find((e) => e.id === changes.entries![0].entry_id);
    if (!first) return [];
    const before = ordered(
      bank.entries.filter((e) => groupOf(bank, e) === groupOf(bank, first)),
      (id) => choices.entries.find((c) => c.entry_id === id),
    );
    const after = [...changes.entries!].sort((x, y) => x.position! - y.position!);
    return steps(
      "entry",
      before.map((e) => e.id),
      after.map((c) => c.entry_id),
    );
  }
  return [];
}

/** A bullet in the Experiences picker: its words on this resume, and whether
 *  they print. */
export type PickedBullet = { id: string; text: string; on: boolean };

/** One row of the Experiences picker: an entry and its copies, on when any
 *  copy prints. `shownIds` are the copies that do. */
export type PickedEntry = BankRow<BankEntry> & {
  on: boolean;
  shownIds: string[];
  bullets: PickedBullet[];
};

/** A skill name in the picker: the skills that hold it, on when one prints. */
export type PickedSkill = { skill: Skill; copies: Skill[]; on: boolean; shownIds: string[] };

/**
 * The whole bank as the Experiences picker shows it (KAN-440): the resume is
 * the part of the bank that is on. Copies are one row, as in All Experiences,
 * and the row is the copy that prints, so a row and the page agree. Bullets
 * keep their place whether on or off: the resume's order for a bullet with a
 * row on it, then the rest in the bank's order. Off bullets went to the end
 * until 2026-11-01, so a tick moved the list under the pointer and the next
 * click landed on another bullet. A bullet's words are this resume's own
 * where it has them.
 */
export function pickerEntries(bank: Bank, choices: Choices): PickedEntry[] {
  const entry = new Map(choices.entries.map((c) => [c.entry_id, c]));
  const bullet = new Map(choices.bullets.map((c) => [c.bullet_id, c]));
  const prints = (e: BankEntry) => entry.get(e.id)?.shown === true;
  return rowsOf(ALL, bank.entries, bank.resumes, prints).map((row) => {
    const shownIds = [row.entry, ...row.copies].filter(prints).map((e) => e.id);
    const placed = ordered(row.entry.bullets, (id) => {
      const c = bullet.get(id);
      return c && { ...c, shown: true };
    });
    const rowless = row.entry.bullets.filter((b) => !bullet.has(b.id));
    return {
      ...row,
      on: shownIds.length > 0,
      shownIds,
      bullets: [...placed, ...rowless].map((b) => ({
        id: b.id,
        text: unmarked(bullet.get(b.id)?.text ?? b.text),
        on: bullet.get(b.id)?.shown === true,
      })),
    };
  });
}

/** The skills, a name once (`skillCopies`): uploads can each hold one, and
 *  the page would print it twice. A tick shows one copy, the row's `skill`. */
export function pickerSkills(bank: Bank, choices: Choices): PickedSkill[] {
  const skill = new Map(choices.skills.map((c) => [c.skill_id, c]));
  return skillCopies(bank.skills).map((held) => {
    const shown = held.filter((s) => skill.get(s.id)?.shown);
    const first = shown[0] ?? held[0];
    return {
      skill: first,
      copies: held.filter((s) => s !== first),
      on: shown.length > 0,
      shownIds: shown.map((s) => s.id),
    };
  });
}

/** The PATCH that turns a row on or off. Off takes every copy that prints,
 *  so the row does not stay on through a second copy. */
export function pickEntry(row: PickedEntry, on: boolean): ChoicesUpdate {
  return {
    entries: on
      ? [{ entry_id: row.entry.id, shown: true }]
      : row.shownIds.map((entry_id) => ({ entry_id, shown: false })),
  };
}

export function pickBullet(bullet_id: string, on: boolean): ChoicesUpdate {
  return { bullets: [{ bullet_id, shown: on }] };
}

export function pickSkill(row: PickedSkill, on: boolean): ChoicesUpdate {
  return {
    skills: on
      ? [{ skill_id: row.skill.id, shown: true }]
      : row.shownIds.map((skill_id) => ({ skill_id, shown: false })),
  };
}

/** The whole skills section in one PATCH (KAN-435): off takes each skill that
 *  prints, so the section prints no heading, and on adds each one not printing. */
export function pickSkills(rows: PickedSkill[], on: boolean): ChoicesUpdate {
  return {
    skills: rows.filter((row) => row.on !== on).flatMap((row) => pickSkill(row, on).skills ?? []),
  };
}

/** What Fit to One Page cut from this resume, read from each fit's `undo`
 *  body: whole entries, bullets and skills (docs/cut_to_one_page.md), and
 *  Education's coursework lines, which fits before KAN-320 cut. */
export type FitCuts = {
  entries: string[];
  bullets: string[];
  coursework: string[];
  skills: string[];
};

export const NO_CUTS: FitCuts = { entries: [], bullets: [], coursework: [], skills: [] };

/** `cuts` with one more fit's cuts added: a second fit adds to the first. */
export function addCuts(cuts: FitCuts, undo: ChoicesUpdate): FitCuts {
  const add = (list: string[], ids: string[]) => [...new Set([...list, ...ids])];
  const entries = undo.entries ?? [];
  return {
    entries: add(
      cuts.entries,
      entries.filter((e) => e.shown !== undefined).map((e) => e.entry_id),
    ),
    coursework: add(
      cuts.coursework,
      entries.filter((e) => e.show_coursework !== undefined).map((e) => e.entry_id),
    ),
    bullets: add(
      cuts.bullets,
      (undo.bullets ?? []).map((b) => b.bullet_id),
    ),
    skills: add(
      cuts.skills,
      (undo.skills ?? []).map((s) => s.skill_id),
    ),
  };
}

/** One row of Cut From Resume: a picker row with only the bullets Fit cut,
 *  the copies Fit cut whole (`cutIds`), and its coursework line if Fit cut
 *  that. */
export type CutEntry = PickedEntry & {
  cutIds: string[];
  coursework: { entry_id: string; on: boolean } | null;
};

/**
 * Cut From Resume's rows: each entry Fit cut something from, as the
 * Experiences picker shows it (`pickerEntries`), so a row says whether it
 * is back on the page. A row stays after it is added back, ticked, so a
 * click that put the wrong one back can take it off again.
 */
export function cutRows(bank: Bank, choices: Choices, cuts: FitCuts): CutEntry[] {
  const entry = new Map(choices.entries.map((c) => [c.entry_id, c]));
  return pickerEntries(bank, choices).flatMap((row) => {
    const ids = [row.entry, ...row.copies].map((e) => e.id);
    const cutIds = ids.filter((id) => cuts.entries.includes(id));
    const bullets = row.bullets.filter((b) => cuts.bullets.includes(b.id));
    const course = ids.find((id) => cuts.coursework.includes(id));
    if (cutIds.length === 0 && bullets.length === 0 && !course) return [];
    return [
      {
        ...row,
        bullets,
        cutIds,
        coursework: course
          ? { entry_id: course, on: entry.get(course)?.show_coursework === true }
          : null,
      },
    ];
  });
}

/** True when everything Fit cut from the row is on the page again. */
export function isBack(row: CutEntry) {
  return (
    (row.cutIds.length === 0 || row.on) &&
    row.bullets.every((b) => b.on) &&
    (!row.coursework || row.coursework.on)
  );
}

/** Puts a Fit-cut part back and, if the entry was later hidden, puts that
 * entry back too. A bullet or coursework line cannot print without it. */
export function restoreCutEntry(row: CutEntry, changes: ChoicesUpdate): ChoicesUpdate {
  if (row.on) return changes;
  const entries = changes.entries ?? [];
  const hasEntry = entries.some((change) => change.entry_id === row.entry.id);
  return {
    ...changes,
    entries: hasEntry
      ? entries.map((change) =>
          change.entry_id === row.entry.id ? { ...change, shown: true } : change,
        )
      : [...entries, { entry_id: row.entry.id, shown: true }],
  };
}

/** One skill name Fit cut, a picker row (`pickSkill` ticks it): on while
 *  any copy prints. Its `skill` is the first copy Fit cut, so a tick puts
 *  back the copy the page printed, and only that one. */
export type CutSkill = PickedSkill;

/**
 * Cut From Resume's skills, a name once, in the bank's order (KAN-504). A
 * resume that showed two copies of a name printed it twice, Fit cut both,
 * and each was a row of its own. A tick puts one copy back, so the page
 * prints the name once; an untick takes off every copy that prints, as the
 * picker's does. Like an entry's row, one stays once it is back, ticked.
 */
export function cutSkills(bank: Bank, choices: Choices, cuts: FitCuts): CutSkill[] {
  const shown = new Map(choices.skills.map((c) => [c.skill_id, c.shown]));
  return skillCopies(bank.skills).flatMap((held) => {
    const first = held.find((s) => cuts.skills.includes(s.id));
    if (!first) return [];
    const shownIds = held.filter((s) => shown.get(s.id) === true).map((s) => s.id);
    return [
      {
        skill: first,
        copies: held.filter((s) => s !== first),
        on: shownIds.length > 0,
        shownIds,
      },
    ];
  });
}

/** True while anything Fit cut is still off the page: Cut From Resume's
 *  button shows only then (or while its panel is open). */
export function cutLeft(bank: Bank, choices: Choices, cuts: FitCuts) {
  return (
    !cutRows(bank, choices, cuts).every(isBack) || cutSkills(bank, choices, cuts).some((s) => !s.on)
  );
}

/** The page-count chip: "1 page", or "2 pages · 3 lines over 1 page". */
export function pageLabel(pages: number, linesOver: number) {
  if (pages <= 1) return "1 page";
  const over =
    linesOver > 0 ? ` · ${linesOver} ${linesOver === 1 ? "line" : "lines"} over 1 page` : "";
  return `${pages} pages${over}`;
}
