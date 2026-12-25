"use client";

import {
  ArrowSquareOutIcon,
  CompassIcon,
  FileArrowDownIcon,
  FileTextIcon,
  StarIcon,
} from "@phosphor-icons/react/ssr";
import Link from "@/components/intent-link";
import { useRouter } from "next/navigation";
import {
  useEffect,
  useRef,
  useState,
  type ComponentType,
  type FormEvent,
  type ReactNode,
} from "react";

import { LocalDate } from "@/app/(seeker)/local-time";
import { ResumeThumbnail } from "@/app/(seeker)/jobs/[jobId]/tailor/resume-preview";
import { THUMBNAIL_RATIO } from "@/app/(seeker)/resumes/view";
import { DeleteResumeConfirm } from "@/app/(seeker)/resumes/delete-confirm";
import {
  EllipsisIcon,
  PdfIcon,
  PencilIcon,
  TailorIcon,
  TrashIcon,
  UploadIcon,
} from "@/components/icons";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/shadcn/dropdown-menu";
import { ClickableRow } from "@/components/clickable-row";
import { rowFill } from "@/components/fill-page";
import { PickBox } from "@/components/selection-bar";
import { Checkbox } from "@/components/shadcn/checkbox";
import { CompanyLogo } from "@/components/company-logo";
import { RESUME_TYPES, type ResumeType } from "@/components/resume-list";
import { TableCell, TableRow } from "@/components/shadcn/table";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { IconButton } from "@/components/ui/icon-button";
import { TextInput } from "@/components/ui/text-field";
import { TEXT } from "@/components/ui/text-roles";
import { cn } from "@/lib/cn";
import { jobLogo } from "@/lib/job-logo";
import type { ResumeItem } from "@/lib/resume-actions";

/** One resume row. The in-flight upload (the Resumes view's
 *  upload-resume.tsx) is the same 52px box, so nothing jumps when the real
 *  row arrives. It is a container: below `@xl` of its own width (576px,
 *  KAN-575) Rename, Download and Delete fold into `RowMoreMenu`. Narrower,
 *  five icons (12px apart on touch) left the name under half the row. A
 *  phone's row is about 317px, and from a 768px window it is 606px. */
export const RESUME_ROW =
  // White since KAN-1107: it was bg-well, a grey fill on every row.
  "border-border-subtle bg-panel rounded-control @container mt-2 flex items-center gap-3 border p-2";

/** The row's icons, side by side with no gap: each is a 32px box already.
 *  On touch they stand 12px apart (KAN-575), so each icon's hit area
 *  (`IconButton`'s, 8px past its box) is 44px and no neighbour's covers
 *  it. Above the stretched link, so a press on an icon is the icon's. */
export const ROW_ACTIONS = "relative z-10 flex shrink-0 items-center pointer-coarse:gap-3";

/** The icons `RowMoreMenu` stands in for, shown from `@xl` of the row. */
export const ROW_WIDE = "hidden items-center pointer-coarse:gap-3 @xl:flex";

/** The file mark, from `@sm` of the row: a phone's card gives its 32px to
 *  the name (KAN-575). */
export const ROW_MARK = "hidden size-5 shrink-0 @sm:block";

/** The name and its line: never under half the row (KAN-575). At 375 the
 *  icons and a badge squeezed one card's name to 0px. */
export const ROW_NAME = "min-w-1/2 flex-1";

/** The Resumes table's heading and cell type: the table roles every seeker
 *  table takes (`ui/text-roles.ts`, KAN-927), so they read as one app. */
export const RESUME_TH = `px-4 ${TEXT.columnHeader}`;
export const RESUME_TD = `px-4 ${TEXT.tableCell}`;

/** The Name column: two fifths of the table from `@4xl`, where Target Job
 *  shows, and the room the other columns leave below that. Name took all
 *  the room the fixed columns left (710px of a 1270px table, 2026-11-11),
 *  so a short name stood far from its job and the job's title was cut at
 *  256px; the user found the two too far apart. */
export const RESUME_NAME_COL = "@4xl:w-2/5";

/** The Target Job column, from `@4xl` of the table (896px: a laptop's
 *  window; narrower, the name kept under 200px): the room Name and the
 *  fixed columns leave. Below that it keeps its
 *  place with no width and no padding, rather than leaving the table: a
 *  rename's row spans every column, which a missing column would break.
 *  The job then reads under the name ("<role> at <company>"). */
export const RESUME_TARGET_COL = "w-0 overflow-hidden p-0 @4xl:w-auto @4xl:px-4";

/** The Type column, from `@2xl` of the table, folded as Target Job is. */
export const RESUME_TYPE_COL = "w-0 overflow-hidden p-0 @2xl:w-32 @2xl:px-4";

/** The Date Modified column: the day ("Nov 10"), nothing over it. */
export const RESUME_DATE_COL = "w-24 @2xl:w-32";

/** The actions column: ⋮ alone (2026-11-11). The picked rows' actions
 *  are in the bar over the table (components/selection-bar.tsx). Four
 *  icons on hover came before: over Date Modified, which they hid, then
 *  in a 144px column of their own, empty at rest, with ⋮ beside them
 *  holding the same four; the user found both wrong. */
export const RESUME_ACTIONS_COL = "w-12";

/** What a card's actions do, as its row hands them over. */
export type CardActions = {
  primary: boolean;
  onMakePrimary: () => void;
  onRename: () => void;
  download: { label: string; busy?: boolean; onPick: () => void };
  onDelete: () => Promise<void>;
};

/** A row's pick (2026-11-11, as Up Next's): its select box, and its
 *  actions handed to the page, which the bar over the table runs for the
 *  picked rows (components/selection-bar.tsx). */
export type RowPick = {
  checked: boolean;
  onChange: (on: boolean) => void;
  /** Keeps the row's current actions for the bar; null when it leaves. */
  register: (actions: CardActions | null) => void;
};

/**
 * A row's actions: ⋮ (More actions) alone, every action worded (Open,
 * Rename, Download PDF, Make Primary on a resume that is not the primary,
 * then Delete in red, which asks first; `RowMoreMenu` with `always`), for
 * one resume at a time. Several at once are picked with the select boxes,
 * and the bar over the table acts on them (2026-11-11, after Notion's).
 * Make Primary, Rename, Download and Delete showed as icons on hover until
 * then. The primary says so in a badge beside its name (`PrimaryBadge`).
 */
function CardActionIcons({
  name,
  href,
  actions,
}: {
  name: string;
  href: string;
  actions: CardActions;
}) {
  const { primary, onMakePrimary, onRename, download, onDelete } = actions;
  return (
    <div className="relative z-10 flex items-center justify-end">
      <RowMoreMenu
        always
        name={name}
        open={href}
        onRename={onRename}
        download={download}
        onMakePrimary={primary ? undefined : onMakePrimary}
        onDelete={onDelete}
      />
    </div>
  );
}

/**
 * One resume on the Resumes page. **In the list** it is a row of a table
 * after the Tracker's (`applications/list.tsx`, the user's call of
 * 2026-11-10), in one white card with grey headings and rules between the
 * rows (`resumes/resume-list.tsx`): **Name** (the name, with a Primary
 * badge on the primary), **Target Job** (a tailored resume's posting, as
 * the Tracker's Role cell draws a job: the company's logo, then the role
 * over the company; a faint dash for a resume made for no job), **Type**
 * (its grey glyph and word, `TypeLabel`), **Date Modified**, then the
 * actions (`CardActionIcons`). After Jobright's resume table, the name stands
 * alone, with no tile beside it: the Type column says what each resume is,
 * and the job has a column of its own, where the logos line up. The
 * headings name each column once: as cards, every resume said "Modified"
 * or "Created" over its own date, which the user found repetitive.
 *
 * Date Modified is the latest of the two events, Google Drive's Date
 * modified: the last edit, or when it was made or uploaded for a resume
 * never edited (`edited` null: an upload, or a built resume as made).
 *
 * The whole row opens the resume (`href`, `ClickableRow`, as a Tracker row
 * opens its application): a click on the name, the posting's link or an
 * icon is left to it. The pickers' rows keep their one-line strip
 * (`ResumeRow` without `page`). `notes` (a download's warning, an error)
 * print under the name.
 *
 * It went through wide white cards first (2026-11-10, after the Tracker's
 * board cards), each with a tile and its date in a labeled column, and
 * 52px grey strips before that. **Rename edits the name in its row**
 * (`rename`, `RenamingRow`, the shared `RenameField`).
 *
 * **In the grid** (`layout="grid"`, KAN-766) the card is the resume's first
 * page over its name, a tailored resume's job as Target Job draws it, then
 * its type as the Type column draws it and its Date Modified
 * (`ResumeGridCard`).
 */
export function ResumeCard({
  name,
  href,
  role,
  about,
  notes,
  created,
  edited,
  actions,
  rename,
  layout = "list",
  thumbnail,
  type,
  company,
  pick,
}: {
  name: string;
  href: string;
  /** The row's select box and its actions for the bar (the list only). */
  pick?: RowPick;
  /** A tailored resume's posting title, a link to it while it is open:
   *  the Target Job column's first line, and a grid card's job line. */
  role?: ReactNode;
  /** The posting in one line ("<role> at <company>"), under the name where
   *  the table is too narrow for the Target Job column. */
  about?: ReactNode;
  /** A table row's messages under the name; a grid card's row prints its
   *  own under the card. */
  notes?: ReactNode;
  created: string | null;
  edited: string | null;
  actions: CardActions;
  /** Set while the student renames it: the row holds the name's field. */
  rename?: Rename;
  layout?: "list" | "grid";
  /** The grid card's picture: the resume's first page. */
  thumbnail?: ReactNode;
  /** The type: Uploaded, Generated or Tailored. */
  type?: ResumeType;
  /** A tailored resume's company: its logo and name in Target Job, and
   *  under the role on a grid card. */
  company?: GridCompany;
}) {
  if (layout === "grid") {
    return (
      <ResumeGridCard
        name={name}
        href={href}
        thumbnail={thumbnail}
        type={type}
        company={company}
        role={role}
        modified={edited ?? created}
        actions={actions}
        rename={rename}
      />
    );
  }
  if (rename) return <RenamingRow name={name} rename={rename} />;
  const modified = edited ?? created;
  return (
    // 56px, so a row with a job's two lines and a row with a name alone
    // stand the same height. A picked row takes the brand tint, as Up
    // Next's does.
    <ClickableRow href={href} className={cn("group h-14", rowFill(pick?.checked ?? false))}>
      <TableCell className={cn(RESUME_TD, "overflow-hidden py-2")}>
        <div className="flex min-w-0 items-center gap-2">
          {pick && <RowPickBox name={name} pick={pick} actions={actions} />}
          <Link
            href={href}
            title={name}
            // Medium, not semibold (2026-11-10): a tailored resume's name
            // runs to a sentence, and a column of them in semibold was the
            // heaviest thing on the page.
            className="text-label text-ink hover:text-brand focus-visible:ring-brand-ring -my-1 min-w-0 truncate rounded-xs py-1 font-medium transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none"
          >
            {name}
          </Link>
          {actions.primary && <PrimaryBadge />}
        </div>
        <div className={cn(pick && "pl-6")}>
          {about && <p className="text-note text-ink-meta truncate @4xl:hidden">{about}</p>}
          {notes && <div className="whitespace-normal">{notes}</div>}
        </div>
      </TableCell>
      <TableCell className={cn(RESUME_TD, RESUME_TARGET_COL)}>
        {/* A faint dash where the resume was made for no job: a blank in
            most rows read as a column that failed to load. */}
        {!role && (
          <span className="hidden @4xl:inline">
            <span aria-hidden="true" className="text-ink-faint">
              —
            </span>
            <span className="sr-only">No target job</span>
          </span>
        )}
        {role && <TargetJob role={role} company={company} className="hidden @4xl:flex" />}
      </TableCell>
      <TableCell className={cn(RESUME_TD, RESUME_TYPE_COL)}>
        {/* flex, never inline-flex: on the text's baseline the 16px glyph
            lifted the word 2px above the date beside it (2026-12-25). */}
        {type && (
          <span className="hidden @2xl:flex">
            <TypeLabel type={type} />
          </span>
        )}
      </TableCell>
      {/* The day, as a file list says it (2026-11-10): "Nov 10, 6:42 PM" in
          every row was a column of noise, and the list is in order anyway. */}
      <TableCell className={cn(RESUME_TD, "overflow-hidden")}>
        {modified && <LocalDate at={modified} />}
      </TableCell>
      <TableCell className="pr-2 pl-0">
        <CardActionIcons name={name} href={href} actions={actions} />
      </TableCell>
    </ClickableRow>
  );
}

/** A row's select box (`PickBox`), which also keeps the row's current
 *  actions with the page for the bar, and drops them when the row leaves. */
function RowPickBox({
  name,
  pick,
  actions,
}: {
  name: string;
  pick: RowPick;
  actions: CardActions;
}) {
  const { register } = pick;
  useEffect(() => {
    register(actions);
  });
  useEffect(() => () => register(null), [register]);
  return (
    <PickBox>
      <Checkbox
        className="border-ink-meta"
        checked={pick.checked}
        onCheckedChange={(on) => pick.onChange(on === true)}
        aria-label={`Select ${name}`}
      />
    </PickBox>
  );
}

/** A tailored resume's job in the Target Job column: the company's 32px
 *  logo, then the posting's title over the company, as the Tracker's Job
 *  cell draws a job. Documents' table and Generate Resume's list of
 *  resumes to start from (app/(seeker)/resumes/new-resume-dialog.tsx). */
export function TargetJob({
  role,
  company,
  className,
}: {
  role: ReactNode;
  company?: GridCompany | null;
  className?: string;
}) {
  return (
    <div className={cn("flex min-w-0 items-center gap-3", className)}>
      {company && (
        <CompanyLogo
          name={company.name}
          src={jobLogo({ logo_url: company.logoUrl, company_domain: company.domain })}
          className="text-meta size-8 shrink-0 rounded"
        />
      )}
      <div className="min-w-0">
        <p className="truncate">{role}</p>
        {company && (
          <p className="text-ink-meta truncate" title={company.name}>
            {company.name}
          </p>
        )}
      </div>
    </div>
  );
}

/** The primary resume's badge (after Jobright's PRIMARY pill, 2026-11-10):
 *  a star and "Primary". **The one mark for the primary resume** (KAN-825):
 *  beside its name in the table, on a grid card's page corner, beside the
 *  title on its own page (the editor's and an upload's), in the resume
 *  pickers and on Experiences' Showing card. A black disc on the grid, a
 *  star with the word on an upload's page, a bare purple star in the
 *  pickers and nothing in the editor came before. `wordClassName` says
 *  where the word shows: by default the star alone below `@2xl` of the
 *  table, a phone's, where the name needs the room. */
export function PrimaryBadge({
  wordClassName = "sr-only @2xl:not-sr-only",
}: {
  wordClassName?: string;
}) {
  return (
    <Badge tone="brand">
      <span title="Primary resume" className="flex items-center gap-1">
        <StarIcon aria-hidden weight="fill" className="size-3" />
        <span className={wordClassName}>Primary</span>
      </span>
    </Badge>
  );
}

/** Each resume type's glyph, the glyph of the button that makes that kind:
 *  Upload Resume's arrow, Generate Resume's page and Tailor's pencil. The
 *  table's Type column, the badges, Documents' Type filter and its group
 *  headings all draw these, so a type reads the same everywhere. */
export const RESUME_TYPE_ICON: Record<ResumeType, ComponentType<{ className?: string }>> = {
  uploaded: UploadIcon,
  generated: GeneratedIcon,
  tailored: TailorIcon,
};

function GeneratedIcon({ className }: { className?: string }) {
  return <FileTextIcon aria-hidden className={className} />;
}

/** A resume's type, as the table's Type column and the grid card's foot
 *  draw it: its glyph in grey and its word, with no pill (2026-11-10). A
 *  tinted pill on every row, in three colours beside the Primary pill, was
 *  the loudest thing in the table and read as statuses; the glyph alone
 *  tells the three apart. A type is a kind, never a status: it never
 *  changes, so it takes no colour (2026-12-03, `docs/design.md`, Colour). */
function TypeLabel({ type }: { type: ResumeType }) {
  const Icon = RESUME_TYPE_ICON[type];
  return (
    <span className="text-ink-muted flex items-center gap-1.5">
      <Icon className="text-ink-meta size-4 shrink-0" />
      {RESUME_TYPES.find((t) => t.value === type)?.label}
    </span>
  );
}

/** A resume's type as its badge, in a resume picker: its colour and its
 *  icon, each the glyph of the button that makes that kind (2026-11-10, so
 *  the three tell apart at a glance and not by colour alone): Upload
 *  Resume's arrow, Generate Resume's page, and Tailor's pencil, which the
 *  Tracker's Tailored chip wears too. The table and the grid card draw the
 *  quieter `TypeLabel` (the grid card wore this badge until 2026-12-03). */
export function TypeBadge({
  type,
  narrow = false,
  wordClassName,
}: {
  type: ResumeType;
  narrow?: boolean;
  /** Where the word shows, in place of `narrow`'s rule: a resume picker's
   *  card drops it below its own `@md` (app/(seeker)/jobs/resume-picker.tsx). */
  wordClassName?: string;
}) {
  const Icon = RESUME_TYPE_ICON[type];
  return (
    <Badge tone={TYPE_TONE[type]}>
      <span className="flex items-center gap-1">
        <Icon className="size-3.5 shrink-0" />
        {/* `narrow`: the icon alone below a 12rem line, where the word left
            no room; a screen reader still hears it. */}
        <span className={wordClassName ?? cn(narrow && "sr-only @min-[12rem]:not-sr-only")}>
          {RESUME_TYPES.find((t) => t.value === type)?.label}
        </span>
      </span>
    </Badge>
  );
}

/** A tailored resume's company, for Target Job and its grid card: the name
 *  and the job card's logo sources (`jobLogo`). */
export type GridCompany = { name: string; logoUrl: string | null; domain: string | null };

/** Each type's badge colour: grey for all three (2026-11-10), the glyph
 *  telling them apart. Three tints (grey, blue, brand) on every card and
 *  every picker row read as statuses and made the lists loud; the user
 *  found them in their face. The Primary badge is then the one tint. */
const TYPE_TONE: Record<ResumeType, BadgeTone> = {
  uploaded: "inert",
  generated: "inert",
  tailored: "inert",
};

/**
 * One resume in the Resumes tab's grid (KAN-766, after Google Drive's and
 * Simplify's): its first page (`thumbnail`, `ResumeThumbnail`), then three
 * lines, one kind of fact each (2026-12-03, the user's pick of three
 * directions):
 *
 * 1. **The name on one line**, cut with "…" and whole on hover, with ⋮.
 *    It is the card's title, so it is `text-subtitle` at 600, as the
 *    Tracker's cards and WorkIt Auto Apply's Grid View name theirs.
 * 2. **A tailored resume's job, as the table's Target Job draws it**
 *    (`TargetJob`: the company's logo, then the role over the company). A
 *    resume made for no job has no line here.
 * 3. **The type as the Type column draws it** (`TypeLabel`) and, at the
 *    right, the Date Modified, at the card's foot, so a row's cards end
 *    level whether or not they have a job.
 *
 * Until then the name took two lines and the type, the company and the day
 * shared one: the company was the one part that could shrink, so it read
 * "Hex Tech…" on a laptop and "T…" on a phone, and at 500px its name was
 * gone and its logo touched the day. The type was a filled grey pill, the
 * loudest thing under the name; on a narrow card it kept only its glyph and
 * read as a button. Tailor's names open with the student's name and the
 * company, so the two lines showed what every card and the job line said,
 * and cut the role. The name broke inside a word ("…Resume.p / df"). One
 * row said "Created" beside "Modified"; every card now says "Modified", the
 * table's word, for the latest of the two events. The cost the user took:
 * on a phone the name holds about a dozen characters, so two names that
 * differ only at the end look alike there; the table shows them whole.
 *
 * ⋮ holds every action (Open, Rename, Download, Make Primary, Delete): the
 * grid has no room for hover icons, as Drive's has none. The primary resume
 * wears the Primary badge on its page's corner, where Simplify puts its
 * star (a black disc with a star until KAN-825). The whole card opens the
 * resume; the role is a link to its posting above that, as in the table.
 * Rename puts `RenameField` under the page. Below a 12rem line the day
 * drops its word. No card shows a Posting Closed badge (2026-11-10): as one
 * more line it made some grid cards taller than the rest of their row, and
 * the user found it not needed in either view.
 */
function ResumeGridCard({
  name,
  href,
  thumbnail,
  type,
  company,
  role,
  modified,
  actions,
  rename,
}: {
  name: string;
  href: string;
  thumbnail: ReactNode;
  type?: ResumeType;
  company?: GridCompany;
  role?: ReactNode;
  modified: string | null;
  actions: CardActions;
  rename?: Rename;
}) {
  return (
    <Card
      padding="none"
      selected={Boolean(rename)}
      className="group hover:border-ink-meta hover:shadow-lift ease-glide relative flex h-full flex-col overflow-hidden transition-[box-shadow,border-color] duration-200"
    >
      <div className="border-border-subtle relative border-b">
        {thumbnail}
        {actions.primary && (
          <span className="absolute top-2 right-2 rounded-full shadow-sm">
            <PrimaryBadge wordClassName="" />
          </span>
        )}
      </div>
      {rename ? (
        <div className="p-3">
          <RenameField name={name} rename={rename} />
        </div>
      ) : (
        <div className="@container flex flex-1 flex-col p-3">
          <div className="flex min-w-0 items-center gap-1">
            <Link
              href={href}
              title={name}
              className="text-subtitle text-ink after:rounded-card focus-visible:after:ring-brand-ring min-w-0 flex-1 truncate leading-5 after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:ring-2"
            >
              {name}
            </Link>
            <div className="relative z-10 -my-1.5 -mr-1 shrink-0">
              <RowMoreMenu
                always
                name={name}
                open={href}
                onRename={actions.onRename}
                download={actions.download}
                onMakePrimary={actions.primary ? undefined : actions.onMakePrimary}
                onDelete={actions.onDelete}
              />
            </div>
          </div>
          {role && <TargetJob role={role} company={company} className="text-note text-ink mt-3" />}
          <div className="mt-auto flex items-center gap-2 pt-3">
            {type && (
              <span className="text-note min-w-0">
                <TypeLabel type={type} />
              </span>
            )}
            {modified && (
              <span className="text-note text-ink-meta ml-auto shrink-0 whitespace-nowrap">
                <span className="sr-only @min-[12rem]:not-sr-only">Modified </span>
                <LocalDate at={modified} />
              </span>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}

/** A card's rename, as its row hands it: the save in flight, the save of a
 *  new name, and Cancel. */
export type Rename = {
  saving: boolean;
  onSave: (name: string) => void;
  onCancel: () => void;
};

/**
 * **The one way to rename a resume** (KAN-825): the name becomes its field
 * in its own place, selected, with Cancel and Save after it (a card edited
 * in place: right, Save last, `docs/design.md`); Enter saves, Escape
 * cancels, and a name left as it was closes it with no call. The table's
 * row (`RenamingRow`), a grid card under its page, and the title on a
 * resume's own page (`ResumeTitle`, the editor's and an upload's, and
 * Tailor's review) all draw it. Where the field would fall under 9rem (a
 * grid card on a phone, the phone editor's title row) Cancel and Save
 * wrap under it, at its right; a phone's table row still fits them beside
 * it. Until KAN-825 there were four: the editor's title saved on a
 * click away with no buttons, an upload's page had a labeled field of its
 * own (`RenameForm`), and the row and the grid card each drew theirs.
 *
 * `size="lg"` is the title's: a 26px name turned into a 14px field.
 */
export function RenameField({
  name,
  rename,
  size = "default",
  label = "Resume name",
}: {
  name: string;
  rename: Rename;
  size?: "default" | "lg";
  /** The field's name for a screen reader. */
  label?: string;
}) {
  const [draft, setDraft] = useState(name);
  const trimmed = draft.trim();

  function submit(event: FormEvent) {
    event.preventDefault();
    if (trimmed === name) return rename.onCancel();
    rename.onSave(trimmed);
  }

  return (
    <form onSubmit={submit} className="flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
      <div className="min-w-0 flex-1 basis-36">
        <TextInput
          aria-label={label}
          size={size}
          autoFocus
          required
          maxLength={80}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onFocus={(event) => event.currentTarget.select()}
          onKeyDown={(event) => {
            if (event.key === "Escape") rename.onCancel();
          }}
        />
      </div>
      <div className="flex shrink-0 gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={rename.onCancel}>
          Cancel
        </Button>
        <Button type="submit" size="sm" disabled={rename.saving || !trimmed}>
          {rename.saving ? "Saving…" : "Save"}
        </Button>
      </div>
    </form>
  );
}

/**
 * A row being renamed (2026-11-10): `RenameField` in one cell that spans
 * the row, so the field and the buttons fit a phone's table too. The row
 * keeps its 56px, so the table does not move, and it opens nothing while
 * it is open. It was a form in the card's place, a labeled field across
 * the list with "Save Name", whose focus ring the list's scroll cut off,
 * which the user found horrible.
 */
function RenamingRow({ name, rename }: { name: string; rename: Rename }) {
  return (
    <TableRow className="bg-hover hover:bg-hover">
      {/* 7px: the 42px field, the row's 56px. */}
      <TableCell colSpan={5} className="px-4 py-[7px]">
        <RenameField name={name} rename={rename} />
      </TableCell>
    </TableRow>
  );
}

/** A tile's box: the Tracker's company tile at `md` (`ApplicationTile`). */
const TILE = "rounded-control flex size-10 items-center justify-center";

/** An upload's file type, from its name or Storage path: "PDF", "DOCX" or
 *  "DOC". */
export function fileType(file: string): string {
  const ext = file.toLowerCase().split(".").pop() ?? "";
  return ext === "pdf" || ext === "docx" || ext === "doc" ? ext.toUpperCase() : "FILE";
}

/**
 * The tiles that say what a resume is, where a grid card has no page to
 * show (a DOCX, or a preview still to come): an upload's file type, or a
 * built resume's small page. Every list row led with one (2026-11-10, with
 * a tailored resume's company logo) until the table took Jobright's shape:
 * the Type column says what each resume is, and Target Job holds the logo.
 *
 * - `FileTypeTile`: an upload, as its file type on a neutral tile.
 * - `BuiltPageTile`: a resume WorkIt built from the student's experiences,
 *   as a small page in the brand tint, the drawing Generate's dialog uses.
 */
export function FileTypeTile({ file }: { file: string }) {
  return (
    <span aria-hidden className={cn(TILE, "bg-well border-border-subtle border")}>
      <span className="text-meta text-ink-muted font-semibold tracking-wide">{fileType(file)}</span>
    </span>
  );
}

export function BuiltPageTile() {
  return (
    <span aria-hidden className={cn(TILE, "bg-brand-tint items-end overflow-hidden")}>
      <span className="bg-panel flex h-8 w-6 flex-col gap-[3px] rounded-t-[2px] px-1 pt-1.5 shadow-sm">
        <span className="bg-ink/60 mx-auto block h-[2px] w-3/5 rounded-full" />
        <span className="bg-ink/30 block h-[1.5px] w-2/5 rounded-full" />
        <span className="bg-ink/15 block h-[1.5px] w-full rounded-full" />
        <span className="bg-ink/15 block h-[1.5px] w-4/5 rounded-full" />
        <span className="bg-ink/30 block h-[1.5px] w-2/5 rounded-full" />
        <span className="bg-ink/15 block h-[1.5px] w-11/12 rounded-full" />
      </span>
    </span>
  );
}

/** A file in flight on the Resumes page, as the row or card it becomes, at
 *  its height, so nothing jumps when the real one arrives. */
export function PendingResumeCard({
  name,
  note,
  layout = "list",
}: {
  name: string;
  note: string;
  layout?: "list" | "grid";
}) {
  if (layout === "grid") {
    return (
      <Card padding="none" className="flex h-full flex-col overflow-hidden">
        <div className="border-border-subtle border-b">
          <div className="bg-well w-full animate-pulse" style={{ aspectRatio: THUMBNAIL_RATIO }} />
        </div>
        {/* The grid card's lines (`ResumeGridCard`): the name, then the
            note where the type and the day will be. */}
        <div className="flex flex-1 flex-col p-3">
          <div className="text-subtitle text-ink truncate leading-5">{name}</div>
          <div className="text-note text-ink-meta mt-auto pt-3">{note}</div>
        </div>
      </Card>
    );
  }
  return (
    <TableRow className="h-14 hover:bg-transparent">
      <TableCell className={cn(RESUME_TD, "overflow-hidden py-2")}>
        <div className="text-label text-ink truncate font-semibold">{name}</div>
        <div className="text-note text-ink-meta">{note}</div>
      </TableCell>
      <TableCell className={cn(RESUME_TD, RESUME_TARGET_COL)} />
      <TableCell className={cn(RESUME_TD, RESUME_TYPE_COL)} />
      <TableCell className={RESUME_TD} />
      <TableCell />
    </TableRow>
  );
}

/**
 * The primary resume's star. On the primary it is filled; on the others it
 * is an outline, always visible (KAN-268): it showed only while the row was
 * hovered, so a student did not know a resume could be made primary. With
 * no `onMakePrimary`, a resume that is not primary shows none. Only an
 * upload's strip (`ResumeRow` without `page`) draws it now: every other
 * place marks the primary with `PrimaryBadge` (KAN-825), the resume
 * pickers and Experiences' Showing card among them.
 */
export function PrimaryStar({
  name,
  primary,
  onMakePrimary,
}: {
  name: string;
  primary: boolean;
  onMakePrimary?: () => void;
}) {
  if (primary)
    return (
      <span title="Primary resume" className="text-brand flex size-8 items-center justify-center">
        <StarIcon aria-hidden className="size-4" weight="fill" />
        <span className="sr-only">Primary resume</span>
      </span>
    );
  if (!onMakePrimary) return null;
  return (
    <IconButton
      place="row"
      label={`Make ${name} your primary resume`}
      tooltip="Make primary"
      onClick={onMakePrimary}
    >
      <StarIcon aria-hidden />
    </IconButton>
  );
}

/**
 * A narrow row's Rename, Download and Delete, worded, in one ⋯ menu
 * (KAN-575), shown below `@xl` of the row in place of their icons. On a
 * phone, five 32px icons and a Posting Closed badge left a card no room
 * for its name, and its trash ended past the card's edge. The star and
 * Preview stay out of it. Delete is last and red, and still asks first:
 * once the menu has closed, the confirm hangs from this menu's button.
 *
 * The Resumes page's cards show it at every width (`always`, 2026-11-10,
 * after Google Drive's rows) with every action a card has: Open (`open`,
 * the card's own page), Rename, Download, Make Primary (`onMakePrimary`,
 * on a resume that is not the primary), then Delete. A resume's own page
 * (the editor's and an upload's) shows it at the end of its title row
 * with Rename, Make Primary and Delete (KAN-825, `ResumeMenu`).
 *
 * Rename, like Delete, runs once the menu has closed, and the menu then
 * hands no focus back to ⋯ (`finalFocus`): on a resume's page the button
 * stays, and its focus return took the focus from the title's new field.
 */
export function RowMoreMenu({
  name,
  always = false,
  open,
  onRename,
  download,
  onMakePrimary,
  onTour,
  onDelete,
}: {
  name: string;
  always?: boolean;
  open?: string;
  onRename?: () => void;
  download?: { label: string; busy?: boolean; onPick: () => void };
  onMakePrimary?: () => void;
  /** Take the Tour: the editor's tour again (a resume's own page, from
   *  64rem, where the tour is drawn). */
  onTour?: () => void;
  onDelete?: () => Promise<void>;
}) {
  const router = useRouter();
  const button = useRef<HTMLButtonElement>(null);
  const [confirming, setConfirming] = useState(false);
  // Delete opens the confirm, and Rename its field, only once the menu has
  // closed, so the menu's focus return cannot land after either has opened.
  const then = useRef<"delete" | "rename" | null>(null);
  // Rename's field takes the focus, so none goes back to ⋯; a flag of its
  // own, since the menu asks only after `then` has run
  const keepFocus = useRef(false);

  return (
    <div className={always ? undefined : "@xl:hidden"}>
      <DropdownMenu
        onOpenChangeComplete={(open) => {
          if (open || !then.current) return;
          const next = then.current;
          then.current = null;
          if (next === "delete") setConfirming(true);
          else onRename?.();
        }}
      >
        <DropdownMenuTrigger
          render={
            <IconButton place="row" ref={button} label={`More actions for ${name}`} tooltip={false}>
              <EllipsisIcon />
            </IconButton>
          }
        />
        <DropdownMenuContent
          align="end"
          className="w-48"
          finalFocus={() => {
            const back = !keepFocus.current;
            keepFocus.current = false;
            return back;
          }}
        >
          {open && (
            <DropdownMenuItem onClick={() => router.push(open)}>
              <ArrowSquareOutIcon aria-hidden className="text-ink size-4" />
              Open
            </DropdownMenuItem>
          )}
          {onRename && (
            <DropdownMenuItem
              onClick={() => {
                then.current = "rename";
                keepFocus.current = true;
              }}
            >
              <PencilIcon className="text-ink size-4" />
              Rename
            </DropdownMenuItem>
          )}
          {download && (
            <DropdownMenuItem disabled={download.busy} onClick={download.onPick}>
              <FileArrowDownIcon aria-hidden className="text-ink size-4" />
              {download.label}
            </DropdownMenuItem>
          )}
          {onMakePrimary && (
            <DropdownMenuItem onClick={onMakePrimary}>
              <StarIcon aria-hidden className="text-ink size-4" />
              Make Primary
            </DropdownMenuItem>
          )}
          {onTour && (
            <DropdownMenuItem className="max-lg:hidden" onClick={onTour}>
              <CompassIcon aria-hidden className="text-ink size-4" />
              Take the Tour
            </DropdownMenuItem>
          )}
          {onDelete && always && <DropdownMenuSeparator />}
          {onDelete && (
            <DropdownMenuItem
              variant="destructive"
              onClick={() => {
                then.current = "delete";
              }}
            >
              <TrashIcon className="size-4" />
              Delete
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {onDelete && (
        <DeleteResumeConfirm
          anchor={button}
          open={confirming}
          onOpenChange={setConfirming}
          onDelete={onDelete}
        />
      )}
    </div>
  );
}

/**
 * One uploaded resume, with its primary, Rename, Download and delete
 * actions. The whole card is one target, as a built resume's is
 * (KAN-268): the name's link stretches over it (`after:inset-0`) and
 * opens the upload's own page (`href`, /resumes/uploaded/[id], KAN-366),
 * the icons sit above that, and the card lifts under the pointer
 * (`docs/motion.md`). It opened the file's Storage link in a new tab
 * until KAN-366, and an eye button did that before KAN-268.
 * It shows no status badge (KAN-268): "Ready" on every row told the
 * student nothing, and a reading that found nothing already says so in
 * the note under the dropzone.
 *
 * The star (`PrimaryStar`) marks the primary resume: the default one auto
 * apply attaches when a job has no tailored resume. Import Updated Resume,
 * a fifth icon that swapped a newer file onto the row, went in KAN-362: a
 * newer version is a delete and an upload, which leaves the bank the same.
 *
 * Delete asks first, in a popover under the trash (`DeleteResumeConfirm`,
 * KAN-347), so `onDelete` runs only on Delete Resume. Below `@xl` of the
 * row, Rename, Download and Delete sit in its More menu (`RowMoreMenu`).
 *
 * The Resumes view passes every action. A screen that only shows a resume passes
 * href alone: the primary's star still marks it, but there is no star
 * to click, no rename, no download and no delete.
 */
type ResumeRowProps = {
  resume: ResumeItem;
  /** The upload's page, which the whole card opens. */
  href: string;
  /** Draw it as the Resumes page's card (`ResumeCard`), not a picker's strip. */
  page?: boolean;
  /** The page card's rename, while it is open. */
  rename?: Rename;
  /** The Resumes tab's layout: a table row or a grid card. */
  layout?: "list" | "grid";
  /** A table row's messages under the name (`ResumeCard`'s `notes`). */
  notes?: ReactNode;
  /** The page row's select box (`ResumeCard`'s `pick`). */
  pick?: RowPick;
  onMakePrimary?: () => void;
  onRename?: () => void;
  onDownload?: () => void;
  /** Runs once the student confirms. */
  onDelete?: () => Promise<void>;
};

export function ResumeRow({
  resume,
  href,
  page = false,
  rename,
  layout = "list",
  notes,
  pick,
  onMakePrimary,
  onRename,
  onDownload,
  onDelete,
}: ResumeRowProps) {
  const name = resume.original_filename ?? "Resume";
  const pdf = resume.storage_path.endsWith(".pdf");
  const downloadLabel = pdf ? "Download PDF" : "Download";

  const actions = (
    <>
      <PrimaryStar name={name} primary={resume.is_default} onMakePrimary={onMakePrimary} />
      <div className={ROW_WIDE}>
        {onRename && (
          <IconButton place="row" label={`Rename ${name}`} tooltip={false} onClick={onRename}>
            <PencilIcon />
          </IconButton>
        )}
        {onDownload && (
          <IconButton place="row" label={`Download ${name}`} tooltip={false} onClick={onDownload}>
            <FileArrowDownIcon aria-hidden />
          </IconButton>
        )}
        {onDelete && (
          <DeleteResumeConfirm
            onDelete={onDelete}
            trigger={
              <IconButton
                place="row"
                label={`Delete ${name}`}
                tooltip={false}
                className={cn("hover:text-danger")}
              >
                <TrashIcon />
              </IconButton>
            }
          />
        )}
      </div>
      {(onRename || onDownload || onDelete) && (
        <RowMoreMenu
          name={name}
          onRename={onRename}
          download={onDownload && { label: downloadLabel, onPick: onDownload }}
          onDelete={onDelete}
        />
      )}
    </>
  );

  if (page && onMakePrimary && onRename && onDownload && onDelete) {
    return (
      <ResumeCard
        name={name}
        href={href}
        layout={layout}
        type="uploaded"
        thumbnail={
          <ResumeThumbnail
            source={{ uploaded_resume_id: resume.id }}
            fallback={<FileTypeTile file={resume.storage_path} />}
          />
        }
        notes={notes}
        created={resume.created_at}
        edited={null}
        actions={{
          primary: resume.is_default,
          onMakePrimary,
          onRename,
          download: { label: downloadLabel, onPick: onDownload },
          onDelete,
        }}
        rename={rename}
        pick={pick}
      />
    );
  }

  return (
    <div
      className={cn(
        "group relative",
        RESUME_ROW,
        "hover:border-ink-meta hover:shadow-lift ease-glide transition-[transform,box-shadow,border-color] duration-200 hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.99]",
      )}
    >
      <PdfIcon className={ROW_MARK} />
      <div className={ROW_NAME}>
        <Link
          href={href}
          className="text-label text-ink after:rounded-control focus-visible:after:ring-brand-ring block truncate after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:ring-2"
        >
          {name}
        </Link>
        {/* The upload's local day, swapped in after hydration: the server
            renders the list too, in UTC (#418 on /resumes, 2026-10-22). */}
        <p className="text-note text-ink-meta">
          Uploaded
          {resume.created_at && (
            <>
              {" "}
              <LocalDate at={resume.created_at} />
            </>
          )}
        </p>
      </div>
      <div className={ROW_ACTIONS}>{actions}</div>
    </div>
  );
}
