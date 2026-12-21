"use client";

import { DotsSixVerticalIcon, PlusIcon, TrashIcon, XIcon } from "@phosphor-icons/react/ssr";
import { useId, useRef, useState, type FormEvent, type ReactNode } from "react";

import { GrowTextarea } from "@/components/grow-textarea";
import { SearchPicker } from "@/components/filter-controls";
import { pendingNames } from "@/components/pick-list";
import { MonthField } from "@/components/month-field";
import { Checkbox } from "@/components/shadcn/checkbox";
import { Button } from "@/components/ui/button";
import { IconButton } from "@/components/ui/icon-button";
import { SelectField } from "@/components/ui/select-field";
import { SuggestField } from "@/components/ui/suggest-field";
import { FIELD_CONTROL, FIELD_LABEL, TextField } from "@/components/ui/text-field";
import type { BankEntry, EndKind, EntrySection } from "@/lib/bank-actions";
import { cn } from "@/lib/cn";
import { suggestDegrees } from "@/lib/degrees";
import { suggestFields, suggestSchools } from "@/lib/education-actions";

import {
  graduationEnd,
  holdsTools,
  offersOrganizationNote,
  savable,
  sectionOf,
  splitList,
  TOOL_COMMA,
  type EntryDraft,
} from "./sections";
import { useSkillCatalog } from "./skill-catalog";

/**
 * The one entry editor (spec: one screen for forms, intake and import). It
 * edits a draft and hands the whole draft to `onSave`; the caller decides
 * whether that is a new entry or an edit, so intake and import can reuse it
 * with drafts that were never saved. Each section shows its own fields:
 * Education its degree, field of study, minors and concentration (KAN-891),
 * GPA and scale, coursework and honors;
 * Projects its tools (KAN-738, `holdsTools`) and a link, with Put Link on
 * Title (KAN-892: the resume prints the title as the link, no address after
 * the bar); Certifications an issuer; Awards one date in place of the start
 * and end. A company or club has an optional description under its name
 * (KAN-893, `offersOrganizationNote`), which the resume prints after the
 * name in brackets and a form never gets.
 *
 * Only the title is required, so a student can save an entry with a section
 * and a title and add the rest later. The API checks everything again.
 *
 * A section the student named (KAN-498) prints its entries as a project
 * does, so its form has a title, an organization, dates and bullets, and no
 * location. A Lines section (`lines`) is only its lines: the bullets of the
 * one entry that holds them, with no title, place, dates or dots, since
 * none of those print.
 *
 * THE LAYOUT (KAN-257) is two columns at every width. A pair of short
 * fields shares a row (the start and end, a degree and its field, a GPA and
 * its scale) and a long one takes the row; the organization and location
 * pair up where the form is wide. A school leads with its degree, dates and
 * GPA, the facts a resume prints first, and its optional college and
 * location follow. In Scout's panel the form was one column of up to
 * thirteen boxes, with the college and location ahead of the dates intake
 * was asking about. A month is picked from WorkIt's own grid
 * (components/month-field.tsx), coursework and tools are picked from a
 * search list as pills (`ListPicker`, KAN-894), and a GPA has no spin
 * arrows. The form stops at
 * `max-w-3xl` (768px), its buttons with it (KAN-576): on the bank page at
 * 1440 a School or Coursework box ran 1242px, and a school name filled 15%
 * of it.
 */

/** This month, "yyyy-MM", in the student's own time zone. */
function thisMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

const END_OPTIONS = [
  { value: "none", label: "No End Date" },
  { value: "month", label: "Ended" },
  { value: "present", label: "Present" },
  { value: "expected", label: "Expected" },
];

/** "" is "not given", which the API reads as null. */
const text = (value: string) => (value.trim() === "" ? null : value);
const number = (value: string) => (value.trim() === "" ? null : Number(value));

export function EntryEditor<S extends EntrySection = EntrySection>({
  initial,
  onSave,
  onCancel,
  saving = false,
  error,
  duplicate,
  onSaveAsNew,
  onChange,
  onDelete,
  deleteLabel = "Delete Entry",
  saveLabel,
  note,
  cancelLabel = "Cancel",
  lines = false,
  framed = false,
  foot,
  resumeMode = false,
  resumeSwitches,
  courses = [],
  focusBullet,
}: {
  initial: EntryDraft<S>;
  onSave: (draft: EntryDraft<S>) => void;
  onCancel: () => void;
  saving?: boolean;
  error?: string | null;
  /** The bank entry this draft matches (same section, title and
   *  organization, ignoring case). The editor then warns "This looks like
   *  <entry>" and offers Save as New, which hands the draft to
   *  `onSaveAsNew`, or Cancel. */
  duplicate?: Pick<BankEntry, "title" | "organization"> | null;
  onSaveAsNew?: (draft: EntryDraft<S>) => void;
  /** Every edit, as the whole draft: intake sends the card's edits back to
   *  the model with each turn. */
  onChange?: (draft: EntryDraft<S>) => void;
  /** An entry already in the bank: Delete Entry at the foot's left, which
   *  the caller confirms (KAN-363). A row showed its own trash beside the
   *  pencil, under a section heading that already held Clear All and Add,
   *  so four controls in one corner did not say which acted on what. */
  onDelete?: () => void;
  /** Delete's words: "Delete Entry", the default, on every form. */
  deleteLabel?: string;
  /** Save's words, "Save" in the entry form; Save Entry, or Save Lines for
   *  a Lines section, inline. */
  saveLabel?: string;
  /** A line over the foot's buttons: the bank's names the other resumes a
   *  save changes too (KAN-363). */
  note?: ReactNode;
  cancelLabel?: string;
  /** A Lines section's lines (KAN-498): only the bullets show. */
  lines?: boolean;
  /** In the entry form's dialog (`entry-dialog.tsx`): the fields scroll and
   *  the foot stays put under them, so Save never scrolls out of reach on a
   *  school's thirteen fields. Inline (onboarding's preview, intake), the
   *  form is one column of fields and buttons. */
  framed?: boolean;
  /** A question in the foot's place while it is asked: Delete's or Discard
   *  Your Changes? (`ConfirmBar`), never a dialog over the dialog. */
  foot?: ReactNode;
  /** The resume editor's form (KAN-586): a saved bullet has a check box, on
   *  this resume or off, in place of its ×, which deletes from the bank, and
   *  the bullets' order is that resume's. Every form has the handles
   *  (KAN-815); on the Experiences page the order is the bank's. */
  resumeMode?: boolean;
  /** A school in the resume editor's form (KAN-586): whether that resume
   *  prints its GPA and its coursework. They were the toolbar's Hide GPA and
   *  Hide Coursework on an open line until the line kept only its arrows. */
  resumeSwitches?: {
    gpa: boolean;
    coursework: boolean;
    onChange: (next: { gpa: boolean; coursework: boolean }) => void;
  };
  /** A school's Coursework suggestions: the student's courses on their
   *  other schools (`coursesOf`). There is no course catalog. */
  courses?: readonly string[];
  /** The bullet box that takes the cursor as the form opens: the empty row
   *  a page's + opened (KAN-920). The form's dialog reads it
   *  (`data-initial-focus`); without it the School field took the cursor,
   *  and the student had to find the new row to type. */
  focusBullet?: number;
}) {
  // AN ENTRY WITH NO BULLETS OPENS ON ONE EMPTY BOX (2026-11-17), ready to
  // type into as every other field is. A dashed Add Bullet Point alone sat
  // indented by the handles' column with no handle beside it, and asked for
  // a click before the student could write. The empty box is never saved
  // (`savable` drops it) and is not an edit, so it marks nothing changed.
  const [draft, setDraft] = useState(() =>
    initial.bullets.length > 0 ? initial : { ...initial, bullets: [{ text: "" }] },
  );
  /** The bullet the student just added, which takes the cursor. Only that
   *  one: the empty first box must not take it from the form's first field
   *  as the form opens. */
  const [added, setAdded] = useState<number | null>(null);
  const skills = useSkillCatalog(holdsTools(draft.section));
  const uid = useId();
  const section = sectionOf(draft.section);
  // What is typed in Coursework or Tools and not yet a pill. Save keeps it,
  // as the comma box saved every word typed, and `onChange` reports it, so
  // intake's card and the form's unsaved-changes question see it too
  const typing = useRef({ coursework: "", tools: "", minors: "" });
  const latest = useRef(draft);
  // A list is touched only when something is typed in it: a draft from an
  // older API may have no `tools` at all (`toolsLine`)
  const withTyped = (d: EntryDraft<S>): EntryDraft<S> => {
    const coursework = d.coursework ?? [];
    const tools = d.tools ?? [];
    const moreCourses = pendingNames(
      typing.current.coursework,
      coursework,
      named(courses),
      splitList,
    );
    const moreTools = pendingNames(typing.current.tools, tools, named(skills), splitTools);
    const minors = d.minors ?? [];
    const moreMinors = pendingNames(typing.current.minors, minors, named([]), splitList);
    if (moreCourses.length === 0 && moreTools.length === 0 && moreMinors.length === 0) return d;
    return {
      ...d,
      ...(moreCourses.length > 0 ? { coursework: [...coursework, ...moreCourses] } : {}),
      ...(moreTools.length > 0 ? { tools: [...tools, ...moreTools] } : {}),
      ...(moreMinors.length > 0 ? { minors: [...minors, ...moreMinors] } : {}),
    };
  };
  const set = (changes: Partial<EntryDraft<S>>) => {
    const next = { ...latest.current, ...changes };
    latest.current = next;
    setDraft(next);
    onChange?.(withTyped(next));
  };
  function typingIn(list: "coursework" | "tools" | "minors", text: string) {
    typing.current[list] = text;
    onChange?.(withTyped(latest.current));
  }
  const field = (name: string) => `${uid}-${name}`;
  // The drag: the bullet dragged, and the gap it would land in
  const [dragged, setDragged] = useState<number | null>(null);
  const [gap, setGap] = useState<number | null>(null);
  function moveBullet(from: number, to: number) {
    if (to < 0 || to >= draft.bullets.length || from === to) return;
    const bullets = [...draft.bullets];
    bullets.splice(to, 0, ...bullets.splice(from, 1));
    set({ bullets });
  }

  /** A new bullet box at the end, or back to the last one while it is empty. */
  function addBullet() {
    const last = draft.bullets.length - 1;
    if (last >= 0 && draft.bullets[last].text.trim() === "") {
      document.getElementById(field(`bullet-${last}`))?.focus();
    } else {
      setAdded(draft.bullets.length);
      set({ bullets: [...draft.bullets, { text: "" }] });
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    onSave(savable(withTyped(draft)));
  }

  const education = draft.section === "education";
  // A custom section's entries print no location (as a project's)
  const custom = draft.section === "custom";
  // A project's heading prints its name, its context, link, dates and tools
  // (resume_render/fields.py), never a place, so a project has no Location
  // (2026-11-17), as a custom section's entry has none: a box whose text
  // never reaches the resume only read as a job's form.
  const located = !custom && draft.section !== "projects";
  // A project's name and context share a row where the form is wide
  // (2026-11-17), as a job's company and location do: each is short, and on
  // a row of their own the project form ran past onboarding's window.
  const pairs = draft.section === "projects";
  const noun = lines ? "Line" : "Bullet";

  // Stacked where the form is narrow (Scout's panel), side by side where it
  // is wide (the bank page).
  const place = (
    <>
      <div className={cn("col-span-2", (located || pairs) && "@lg/main:col-span-1")}>
        <TextField
          id={field("organization")}
          label={section.organization}
          placeholder={"organizationHint" in section ? section.organizationHint : undefined}
          maxLength={200}
          value={draft.organization ?? ""}
          onChange={(e) => set({ organization: text(e.target.value) })}
        />
      </div>
      {located && (
        <div className="col-span-2 @lg/main:col-span-1">
          <TextField
            id={field("location")}
            label="Location"
            maxLength={200}
            placeholder="City, State"
            value={draft.location ?? ""}
            onChange={(e) => set({ location: text(e.target.value) })}
          />
        </div>
      )}
      {/* Under the organization: what the resume says about it in brackets
          ("Series A Fintech Startup"), printed after its name (KAN-893). */}
      {offersOrganizationNote(draft) && (
        <div className="col-span-2 @lg/main:col-span-1 @lg/main:col-start-1">
          <TextField
            id={field("organization-note")}
            label={
              draft.section === "experience" ? "Company Description" : "Organization Description"
            }
            maxLength={200}
            placeholder="Seed-stage robotics startup"
            value={draft.organization_note ?? ""}
            onChange={(e) => set({ organization_note: text(e.target.value) })}
          />
        </div>
      )}
    </>
  );

  const dates =
    draft.section === "education" ? (
      // A school's end is its Graduation Date, one month and year
      // (2026-11-17): End's four kinds (No End Date, Ended, Present,
      // Expected) asked a student what a date already says.
      <>
        <MonthField
          id={field("start")}
          label="Start Month"
          clearable
          value={draft.start_month ?? ""}
          onValueChange={(start_month) => set({ start_month: text(start_month) })}
        />
        <MonthField
          id={field("graduation")}
          label="Graduation Date"
          clearable
          value={draft.end_kind === "present" ? "" : (draft.end_month ?? "")}
          onValueChange={(month) =>
            set(graduationEnd(month, thisMonth()) as Partial<EntryDraft<S>>)
          }
        />
      </>
    ) : draft.section === "awards" ? (
      <MonthField
        id={field("award-date")}
        label="Award Date"
        clearable
        value={draft.award_date ?? ""}
        onValueChange={(award_date) => set({ award_date: text(award_date) })}
      />
    ) : (
      <>
        <MonthField
          id={field("start")}
          label="Start Month"
          clearable
          value={draft.start_month ?? ""}
          onValueChange={(start_month) => set({ start_month: text(start_month) })}
        />
        <SelectField
          id={field("end-kind")}
          label="End"
          options={END_OPTIONS}
          value={draft.end_kind ?? "none"}
          onValueChange={(v) => set({ end_kind: v === "none" ? null : (v as EndKind) })}
        />
        {/* Under End, the choice it belongs to. */}
        {draft.end_kind && draft.end_kind !== "present" && (
          <div className="col-start-2">
            <MonthField
              id={field("end")}
              label={draft.end_kind === "expected" ? "Expected Month" : "End Month"}
              required
              value={draft.end_month ?? ""}
              onValueChange={(end_month) => set({ end_month: text(end_month) })}
            />
          </div>
        )}
      </>
    );

  const fields = (
    <>
      {/* No spin arrows on a GPA: nobody steps through one. */}
      <div
        hidden={lines}
        className="grid grid-cols-2 gap-3 [&_input::-webkit-inner-spin-button]:appearance-none [&_input::-webkit-outer-spin-button]:appearance-none [&_input[type=number]]:[appearance:textfield]"
      >
        <div className={cn("col-span-2", pairs && "@lg/main:col-span-1")}>
          {/* A school, a degree and a field of study are suggested from
              lists as the student types (2026-11-17): the schools and
              fields from the API (the US Department of Education's lists
              and Hipo's world list), the degrees from lib/degrees.ts. Each
              still saves whatever is typed. */}
          {education ? (
            <SuggestField
              id={field("title")}
              label={section.title}
              required
              maxLength={200}
              placeholder="Search for your school"
              value={draft.title}
              onValueChange={(title) => set({ title } as Partial<EntryDraft<S>>)}
              suggest={suggestSchools}
            />
          ) : (
            <TextField
              id={field("title")}
              label={section.title}
              required
              maxLength={200}
              value={draft.title}
              onChange={(e) => set({ title: e.target.value })}
            />
          )}
        </div>

        {education && (
          <>
            <SuggestField
              id={field("degree")}
              label="Degree"
              placeholder="Bachelor of Science"
              maxLength={200}
              openOnFocus
              browse
              value={draft.degree ?? ""}
              onValueChange={(degree) => set({ degree: text(degree) } as Partial<EntryDraft<S>>)}
              suggest={(typed) => suggestDegrees(typed).map((name) => ({ name }))}
            />
            <SuggestField
              id={field("field-of-study")}
              label="Field of Study"
              placeholder="Computer Science"
              maxLength={200}
              value={draft.field_of_study ?? ""}
              onValueChange={(field_of_study) =>
                set({ field_of_study: text(field_of_study) } as Partial<EntryDraft<S>>)
              }
              suggest={suggestFields}
            />
            {/* Apart from the major (KAN-891), so a form's Discipline gets the
                major alone. Picked as Coursework is (KAN-894): there is no
                list of minors, so each is typed and added as a pill. */}
            <ListPicker
              label="Minors"
              items="Minors"
              placeholder="Add a minor, like Economics"
              empty="Type a minor and press Enter to add it."
              names={[]}
              maxLength={200}
              value={draft.minors ?? []}
              onChange={(minors) => set({ minors })}
              onTyping={(text) => typingIn("minors", text)}
            />
            <TextField
              id={field("concentration")}
              label="Concentration"
              placeholder="Concentration in Finance"
              maxLength={200}
              value={draft.concentration ?? ""}
              onChange={(e) => set({ concentration: text(e.target.value) })}
            />
          </>
        )}
        {!education && place}
        {dates}

        {education && (
          <>
            {
              <>
                <TextField
                  id={field("gpa")}
                  label="GPA"
                  type="number"
                  inputMode="decimal"
                  min="0.01"
                  step="0.01"
                  value={draft.gpa ?? ""}
                  onChange={(e) => set({ gpa: number(e.target.value) })}
                />
                <TextField
                  id={field("gpa-scale")}
                  label="GPA Scale"
                  type="number"
                  inputMode="decimal"
                  min="0.01"
                  step="0.01"
                  placeholder="4.0"
                  value={draft.gpa_scale ?? ""}
                  onChange={(e) => set({ gpa_scale: number(e.target.value) })}
                />
              </>
            }
            {place}
            <div className="col-span-2">
              <ListPicker
                label="Coursework"
                items="Courses"
                placeholder="Add a course, like Data Structures"
                empty="Type a course and press Enter to add it."
                names={courses}
                maxLength={200}
                value={draft.coursework}
                onChange={(coursework) => set({ coursework })}
                onTyping={(text) => typingIn("coursework", text)}
              />
            </div>
            {resumeSwitches && (
              <div
                role="group"
                aria-labelledby={field("on-resume")}
                className="col-span-2 flex flex-wrap items-center gap-x-6 gap-y-2"
              >
                <span id={field("on-resume")} className={FIELD_LABEL}>
                  On this resume
                </span>
                {(
                  [
                    ["gpa", "Show GPA"],
                    ["coursework", "Show Coursework"],
                  ] as const
                ).map(([key, label]) => (
                  <label key={key} className="text-body text-ink flex items-center gap-2">
                    <Checkbox
                      checked={resumeSwitches[key]}
                      onCheckedChange={(on) => {
                        resumeSwitches.onChange({
                          gpa: resumeSwitches.gpa,
                          coursework: resumeSwitches.coursework,
                          [key]: on === true,
                        });
                        // Marks the form changed, so leaving it asks first
                        onChange?.(withTyped(latest.current));
                      }}
                    />
                    {label}
                  </label>
                ))}
              </div>
            )}
            <div className="col-span-2">
              <TextField
                id={field("honors")}
                label="Honors"
                placeholder="Dean's List, cum laude"
                maxLength={500}
                value={draft.honors ?? ""}
                onChange={(e) => set({ honors: text(e.target.value) })}
              />
            </div>
          </>
        )}
        {holdsTools(draft.section) && (
          <div className="col-span-2">
            <ListPicker
              label="Tools"
              items="Tools"
              placeholder="Search a tool, like TypeScript"
              empty="Type a tool and press Enter to add it."
              names={skills}
              split={splitTools}
              maxLength={60}
              value={draft.tools}
              onChange={(tools) => set({ tools })}
              onTyping={(text) => typingIn("tools", text)}
            />
          </div>
        )}
        {draft.section === "projects" && (
          <div className="col-span-2 flex flex-col gap-2">
            <TextField
              id={field("link")}
              label="Link"
              type="url"
              placeholder="https://"
              maxLength={500}
              value={draft.link ?? ""}
              onChange={(e) => set({ link: text(e.target.value) })}
            />
            {/* KAN-892: the resume prints the title as the link, with no
                address after the bar. It needs a link, so it is disabled
                until one is typed; clearing the link keeps the choice. */}
            <label
              className={cn(
                "text-body text-ink flex items-center gap-2",
                !draft.link && "text-ink-meta",
              )}
            >
              <Checkbox
                checked={draft.link_on_title ?? false}
                disabled={!draft.link}
                onCheckedChange={(on) => set({ link_on_title: on === true })}
              />
              Put Link on Title
            </label>
          </div>
        )}
        {draft.section === "certifications" && (
          <div className="col-span-2">
            <TextField
              id={field("issuer")}
              label="Issuer"
              maxLength={200}
              value={draft.issuer ?? ""}
              onChange={(e) => set({ issuer: text(e.target.value) })}
            />
          </div>
        )}
      </div>

      {/* Each bullet is a box with its bullet mark drawn in, so it reads as
          the list it makes; the last row is a dashed box of the same size,
          Add Bullet Point, whose + sits under the marks. Add Bullet used to
          be bare brand text under the label, which read as crowded against
          it. A box Add Bullet Point makes takes the cursor, and while the
          last box is empty the button goes back to it rather than stacking
          another empty one.
          A box grows with its text (field-sizing, as the resume editor's
          lines do), so a long bullet wraps in view rather than scrolling
          sideways in a one-line input; its mark and × stay on the first
          line. A bullet is one line on the resume, so it never holds a line
          break: Enter goes to the next box, as Add Bullet Point does from
          the last, and a pasted break becomes a space. */}
      <div
        role="group"
        aria-labelledby={field("bullets")}

        className="flex flex-col gap-1"
      >
        <span id={field("bullets")} className={FIELD_LABEL}>
          {noun}s
        </span>
        <div className="flex flex-col gap-2">
          {draft.bullets.map((bullet, i) => (
            <div
              key={bullet.id ?? `new-${i}`}
              className={cn(
                "relative flex items-start gap-2",
                dragged === i && "opacity-50",
                gap === i &&
                  "before:bg-brand before:absolute before:inset-x-0 before:-top-1.5 before:h-0.5",
                gap === i + 1 &&
                  i === draft.bullets.length - 1 &&
                  "after:bg-brand after:absolute after:inset-x-0 after:-bottom-1.5 after:h-0.5",
              )}
              onDragOver={(e) => {
                if (dragged === null) return;
                e.preventDefault();
                const box = e.currentTarget.getBoundingClientRect();
                setGap(e.clientY < box.top + box.height / 2 ? i : i + 1);
              }}
              onDrop={(e) => {
                if (dragged === null || gap === null) return;
                e.preventDefault();
                // Taking the bullet out moves every later one up one
                moveBullet(dragged, gap > dragged ? gap - 1 : gap);
                setDragged(null);
                setGap(null);
              }}
            >
              <button
                type="button"
                draggable
                aria-label={`Move ${noun} ${i + 1}`}
                title="Drag to move, or use the arrow keys"
                className="text-ink-meta hover:text-ink focus-visible:ring-brand-ring mt-1.25 flex h-8 w-5 shrink-0 cursor-grab items-center justify-center rounded-xs focus-visible:ring-2 focus-visible:outline-none active:cursor-grabbing"
                onDragStart={(e) => {
                  e.dataTransfer.effectAllowed = "move";
                  e.dataTransfer.setData("text/plain", bullet.text.slice(0, 40));
                  setDragged(i);
                }}
                onDragEnd={() => {
                  setDragged(null);
                  setGap(null);
                }}
                onKeyDown={(e) => {
                  const to = e.key === "ArrowUp" ? i - 1 : e.key === "ArrowDown" ? i + 1 : null;
                  if (to === null) return;
                  e.preventDefault();
                  moveBullet(i, to);
                  // The handle keeps the focus at the bullet's new place
                  requestAnimationFrame(() =>
                    document
                      .querySelector<HTMLElement>(`[aria-label="Move ${noun} ${to + 1}"]`)
                      ?.focus(),
                  );
                }}
              >
                <DotsSixVerticalIcon aria-hidden weight="bold" className="size-4" />
              </button>
              <div
                className={cn(
                  "relative min-w-0 flex-1 transition-opacity",
                  bullet.off && "opacity-60",
                )}
              >
                {!lines && (
                  <span
                    aria-hidden
                    className="pointer-events-none absolute top-0 left-3.5 flex h-10.5 w-4 items-center justify-center"
                  >
                    <span className="bg-ink-meta size-1.5 rounded-full" />
                  </span>
                )}
                <GrowTextarea
                  id={field(`bullet-${i}`)}
                  aria-label={`${noun} ${i + 1}`}
                  rows={1}
                  maxLength={500}
                  placeholder={lines ? "One line" : "One thing you did"}
                  autoFocus={i === added}
                  data-initial-focus={i === focusBullet ? "" : undefined}
                  className={cn(
                    FIELD_CONTROL,
                    "block field-sizing-content min-h-10.5 resize-none py-2.5 pr-3.5",
                    lines ? "pl-3.5" : "pl-9.5",
                  )}
                  value={bullet.text}
                  onChange={(e) =>
                    set({
                      bullets: draft.bullets.map((b, j) =>
                        j === i ? { ...b, text: e.target.value.replace(/\s*\n\s*/g, " ") } : b,
                      ),
                    })
                  }
                  onKeyDown={(e) => {
                    if (e.key !== "Enter" || e.nativeEvent.isComposing) return;
                    e.preventDefault();
                    if (i < draft.bullets.length - 1) {
                      document.getElementById(field(`bullet-${i + 1}`))?.focus();
                    } else {
                      addBullet();
                    }
                  }}
                />
              </div>
              {resumeMode && bullet.id ? (
                // A saved bullet ticks on or off this resume; the bank keeps it
                <span className="mt-1.25 flex size-8 shrink-0 items-center justify-center">
                  <Checkbox
                    checked={!bullet.off}
                    aria-label={`Show ${noun} ${i + 1} on this resume`}
                    onCheckedChange={(on) =>
                      set({
                        bullets: draft.bullets.map((b, j) => (j === i ? { ...b, off: !on } : b)),
                      })
                    }
                  />
                </span>
              ) : (
                <IconButton
                  place="row"
                  label={`Remove ${noun}`}
                  tooltip={false}
                  // Centred on the box's first line, beside the mark.
                  className="mt-1.25"
                  onClick={() => {
                    // The rows after it move up a place and remount, and
                    // none of them was just added.
                    setAdded(null);
                    set({ bullets: draft.bullets.filter((_, j) => j !== i) });
                  }}
                >
                  <XIcon aria-hidden />
                </IconButton>
              )}
            </div>
          ))}
          <div className="flex items-center gap-2">
            {/* Level with the bullets' boxes, past their handles */}
            <span aria-hidden className="w-5 shrink-0" />
            <button
              type="button"
              onClick={addBullet}
              className={cn(
                FIELD_CONTROL,
                "text-ink-meta hover:border-brand hover:text-brand flex min-w-0 flex-1 items-center gap-2 border-dashed px-3.5 py-2.5 text-left transition-colors",
              )}
            >
              <PlusIcon aria-hidden className="size-4 shrink-0" />{" "}
              {lines ? "Add Line" : "Add Bullet Point"}
            </button>
            {/* Keeps the box as wide as the bullets above, beside their × */}
            {draft.bullets.length > 0 && <span aria-hidden className="size-8 shrink-0" />}
          </div>
        </div>
      </div>

      {duplicate && (
        <div role="alert" className="rounded-control bg-warning-tint text-note text-ink p-3">
          This looks like <strong>{duplicate.title}</strong>
          {duplicate.organization ? ` at ${duplicate.organization}` : ""}, already in your bank.
          Save it as a new entry anyway?
        </div>
      )}
      {note}
      {error && (
        <p role="alert" className="text-note text-danger">
          {error}
        </p>
      )}
    </>
  );

  const buttons = (
    <div className="flex items-center justify-end gap-2">
      {onDelete && (
        <Button
          type="button"
          // Where Delete's question gives the focus back (`ConfirmBar`)
          data-entry-delete
          variant="section"
          className="mr-auto"
          onClick={onDelete}
          disabled={saving}
        >
          <TrashIcon aria-hidden /> {deleteLabel}
        </Button>
      )}
      <Button type="button" variant="secondary" onClick={onCancel} disabled={saving}>
        {cancelLabel}
      </Button>
      {duplicate && onSaveAsNew ? (
        <Button
          type="button"
          disabled={saving}
          onClick={() => onSaveAsNew(savable(withTyped(draft)))}
        >
          {saving ? "Saving…" : "Save as New"}
        </Button>
      ) : (
        <Button type="submit" disabled={saving}>
          {saving ? "Saving…" : (saveLabel ?? (lines ? "Save Lines" : "Save Entry"))}
        </Button>
      )}
    </div>
  );

  if (!framed)
    return (
      <form onSubmit={submit} className="flex max-w-3xl flex-col gap-3">
        {fields}
        {foot ?? buttons}
      </form>
    );

  // The dialog's body and foot. The body is the container the row and the
  // fields lay out against (`@container/main`), since a dialog's portal sits
  // outside the page's: without it every pair of fields stacked.
  return (
    <form onSubmit={submit} className="flex min-h-0 flex-1 flex-col">
      <div
        data-slot="dialog-scroller"
        // The area a search list measures to open down or up (SearchPicker)
        data-panel-scroll
        className="@container/main min-h-0 flex-1 overflow-y-auto overscroll-none px-4 py-4 sm:px-6"
      >
        <div className="flex flex-col gap-3">{fields}</div>
      </div>
      <div className="border-border-subtle shrink-0 border-t px-4 py-3 sm:px-6">
        {foot ?? buttons}
      </div>
    </form>
  );
}

/** Names as a search list's options, each its own value. */
const named = (names: readonly string[]) => names.map((name) => ({ value: name, label: name }));

/** A tools line split as the API splits one typed on a resume: a comma
 *  inside parentheses stays in its tool. */
const splitTools = (text: string) => splitList(text, TOOL_COMMA);

/** A list the student writes (KAN-894): a school's courses or a
 *  project's tools, picked from a search list of `names` as pills in the
 *  order picked, each with a × (`SearchPicker`'s `typed` mode, shared with
 *  the Jobs filters). A name the list lacks is added as typed, from "Add
 *  “…”" or Enter, and a pasted comma list becomes one pill per item, split
 *  as the comma box was (`splitTools` keeps a comma inside parentheses, as
 *  the API reads a tools line typed on a resume). A name typed and never
 *  added is saved with the entry (`onTyping`, `pendingNames`). So the lists
 *  saved are the ones that box saved: trimmed names in the student's
 *  spelling and order, never checked against the list. It was a box typed
 *  with commas until then. */
function ListPicker({
  label,
  items,
  placeholder,
  empty,
  names,
  split = splitList,
  maxLength,
  value,
  onChange,
  onTyping,
}: {
  label: string;
  /** The list's name for a screen reader, and its picks' ("Picked
   *  Courses"). */
  items: string;
  placeholder: string;
  empty: string;
  names: readonly string[];
  /** How a typed line splits into names: at commas, unless given. */
  split?: (text: string) => string[];
  maxLength: number;
  value: string[];
  onChange: (value: string[]) => void;
  /** The search as it changes: the form saves a name typed and not added. */
  onTyping: (text: string) => void;
}) {
  return (
    <SearchPicker
      field={label}
      label={items}
      placeholder={placeholder}
      empty={empty}
      options={named(names)}
      values={value}
      onChange={onChange}
      typed={{ split, maxLength, onTyping }}
    />
  );
}
