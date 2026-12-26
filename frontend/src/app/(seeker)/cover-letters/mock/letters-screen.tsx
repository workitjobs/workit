"use client";

import { FileArrowDownIcon, SignatureIcon, TagIcon } from "@phosphor-icons/react/ssr";
import { useRouter } from "next/navigation";
import { useRef, useState, type ChangeEvent } from "react";

import { AllFiltersBody, AllFiltersDialog, FilterSection } from "@/components/all-filters-dialog";
import { FieldFacet } from "@/components/field-facet";
import { AllFiltersButton, ClearFiltersButton } from "@/components/filter-actions";
import { OptionChip } from "@/components/filter-controls";
import { PencilIcon, SearchIcon, TrashIcon, UploadIcon } from "@/components/icons";
import { matches, searchWords } from "@/components/resume-list";
import { RenameField, type Rename } from "@/components/resume-row";
import { RESUME_ACCEPT, resumeFileError } from "@/components/resume-upload";
import { SELECTION_ROW, SelectionAction, SelectionBar } from "@/components/selection-bar";
import { TableCell, TableRow } from "@/components/shadcn/table";
import { SortMenu } from "@/components/sort-menu";
import { GroupHeadingRow, useFolds } from "@/components/table-group";
import { useShallowParams, useShallowPush } from "@/components/shallow-routing";
import { GroupByOptions, TableSettingsMenu } from "@/components/table-settings";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { SearchField } from "@/components/ui/search-field";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/cn";

import { DeleteDialog } from "../../resumes/delete-confirm";
import { RESUMES_SEARCH, ResumesHeader } from "../../resumes/header";
import { RESUME_GROUP_BY } from "../../resumes/resume-filters";
import { ResumeList } from "../../resumes/resume-list";
import { LETTER_SORTS, type LetterSort } from "../cover-letters";
import { LETTER_TYPES, LetterRow, type LetterType } from "../letter-row";
import type { Letter } from "./fake-letters";
import {
  deleteNote,
  letterHref,
  letterJob,
  LetterMenu,
  MOCK_LETTERS,
  useMockOnly,
} from "./letter-parts";
import { useLetters } from "./letters-store";

/** Uploads a student may keep, as resumes (docs/cover_letters.md, question
 *  5: not decided). */
const MAX_LETTER_UPLOADS = 5;

/**
 * Documents' Cover Letters tab as KAN-766 designs it, on mock letters
 * (./page.tsx). **It is the Resumes tab's table** (`ResumeList`, the user's
 * call, 2026-12-25), so the two tabs read as one page: a select box, Name,
 * Target Job, Type, Date Modified and ⋮, with the same toolbar and the same
 * bar for picked rows. One list holds every letter: the ones written
 * for a job and the student's uploads. A click opens the letter's own page
 * (./letter-page.tsx), as a resume's row opens the resume.
 */
export function LettersScreen() {
  const toast = useToast();
  const router = useRouter();
  const { letters, setLetters, groupBy, setGroupBy } = useLetters();
  const [query, setQuery] = useState("");
  const params = useShallowParams();
  const push = useShallowPush();
  const picks = params.get("type")?.split(",") ?? [];
  const types = LETTER_TYPES.map((t) => t.value).filter((t) => picks.includes(t));
  const sort = LETTER_SORTS.find((s) => s.value === params.get("sort"))?.value ?? "modified";
  const [folded, fold] = useFolds();
  const [pickedIds, setPickedIds] = useState<ReadonlySet<string>>(new Set());
  const [allOpen, setAllOpen] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<Letter[]>([]);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const allButton = useRef<HTMLButtonElement>(null);
  const mockOnly = useMockOnly();

  // The type and the order ride in the address, as on Resumes, so Back and a
  // reload keep them; each replaces the entry, so a tick is not a step of Back.
  function move(next: { types?: LetterType[]; sort?: LetterSort }) {
    const search = new URLSearchParams(params);
    const t = next.types ?? types;
    const o = next.sort ?? sort;
    if (t.length > 0) search.set("type", t.join(","));
    else search.delete("type");
    if (o !== "modified") search.set("sort", o);
    else search.delete("sort");
    const qs = search.toString();
    push(qs ? `${MOCK_LETTERS}?${qs}` : MOCK_LETTERS, undefined, { replace: true });
  }

  const words = searchWords(query);
  const pass = (picks: LetterType[]) =>
    letters.filter(
      (l) =>
        (picks.length === 0 || picks.includes(l.type)) &&
        // What the row shows and nothing more, or a row stays for a reason
        // the student can't see.
        matches(`${l.name} ${letterJob(l) ?? ""}`, words),
    );
  const shown = pass(types).sort((a, b) =>
    sort === "name"
      ? a.name.localeCompare(b.name, undefined, { numeric: true })
      : (Date.parse(b.modifiedAt) - Date.parse(a.modifiedAt)) * (sort === "oldest" ? -1 : 1),
  );
  const filtered = types.length > 0 || words.length > 0;
  // A pick the filters hide is left out of the count and the actions.
  const picked = shown.filter((l) => pickedIds.has(l.id));
  const clearPick = () => setPickedIds(new Set());

  function clearAll() {
    setQuery("");
    move({ types: [] });
  }

  function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (letters.filter((l) => l.type === "uploaded").length >= MAX_LETTER_UPLOADS) {
      setError(
        `You can upload up to ${MAX_LETTER_UPLOADS} cover letters. Delete one to upload another.`,
      );
      return;
    }
    const problem = resumeFileError(file);
    setError(problem);
    if (problem) return;
    const letter: Letter = {
      id: crypto.randomUUID(),
      type: "uploaded",
      name: file.name,
      file: file.name,
      text: null,
      modifiedAt: new Date().toISOString(),
      applications: [],
    };
    // In view, whatever the filters were.
    clearAll();
    setLetters((all) => [letter, ...all]);
    toast.show({ message: "Cover letter uploaded." });
  }

  const renameOf = (letter: Letter): Rename => {
    const end = () => {
      setRenamingId(null);
      // The field held the focus: back to the name it stood for.
      setTimeout(() => document.getElementById(rowId(letter.id))?.focus());
    };
    return {
      saving: false,
      onCancel: end,
      onSave: (name) => {
        setLetters((all) => all.map((l) => (l.id === letter.id ? { ...l, name } : l)));
        end();
      },
    };
  };

  function remove() {
    const gone = new Set(deleting.map((l) => l.id));
    // The row that had the focus is gone: on to the next one left, once the
    // dialog has closed.
    const at = shown.findIndex((l) => gone.has(l.id));
    const left = shown.filter((l) => !gone.has(l.id));
    const next = shown.slice(at).find((l) => !gone.has(l.id)) ?? left[left.length - 1];
    setLetters((all) => all.filter((l) => !gone.has(l.id)));
    setError(null);
    setDeleting([]);
    clearPick();
    if (next) setTimeout(() => document.getElementById(rowId(next.id))?.focus());
  }

  const drawRow = (letter: Letter) => {
    if (letter.id === renamingId) {
      return (
        <TableRow key={letter.id} className="bg-hover hover:bg-hover">
          <TableCell colSpan={5} className="px-4 py-[7px]">
            <RenameField label="Cover letter name" name={letter.name} rename={renameOf(letter)} />
          </TableCell>
        </TableRow>
      );
    }
    const job = letter.type === "uploaded" ? null : letter.applications[0];
    return (
      <LetterRow
        key={letter.id}
        id={rowId(letter.id)}
        href={letterHref(letter)}
        name={letter.name}
        job={
          job && {
            role: job.role,
            company: { name: job.company, logoUrl: null, domain: job.domain },
            line: letterJob(letter) ?? "",
          }
        }
        type={letter.type}
        modifiedAt={letter.modifiedAt}
        pick={{
          picked: pickedIds.has(letter.id),
          onPick: (on) =>
            setPickedIds((ids) => {
              const next = new Set(ids);
              if (on) next.add(letter.id);
              else next.delete(letter.id);
              return next;
            }),
        }}
        menu={
          <LetterMenu
            letter={letter}
            actions={{
              onOpen: () => router.push(letterHref(letter)),
              onRename: () => setRenamingId(letter.id),
              onDelete: () => setDeleting([letter]),
            }}
          />
        }
      />
    );
  };

  const uploadButton = (variant: "default" | "secondary") => (
    <Button size="sm" variant={variant} onClick={() => input.current?.click()}>
      <UploadIcon className="size-4" />
      Upload Cover Letter
    </Button>
  );

  return (
    <div>
      <input ref={input} type="file" accept={RESUME_ACCEPT} onChange={upload} hidden />
      <ResumesHeader
        view="cover-letters"
        search={
          letters.length > 0 && (
            <SearchField
              id="cover-letters-search"
              label="Search cover letters"
              placeholder="Search by name or job"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className={RESUMES_SEARCH}
            />
          )
        }
        action={letters.length > 0 && uploadButton("default")}
      />

      {letters.length > 0 && (
        <div className={cn("@container mt-3 flex items-center gap-2", SELECTION_ROW)}>
          {picked.length > 0 && (
            <SelectionBar
              count={picked.length}
              onClear={clearPick}
              className="absolute top-1/2 left-0 -translate-y-1/2"
            >
              {picked.length === 1 && (
                <SelectionAction
                  label="Rename"
                  icon={<PencilIcon />}
                  onClick={() => {
                    setRenamingId(picked[0].id);
                    clearPick();
                  }}
                />
              )}
              <SelectionAction
                label="Download"
                icon={<FileArrowDownIcon aria-hidden />}
                onClick={mockOnly}
              />
              <SelectionAction
                danger
                iconOnly
                label="Delete"
                icon={<TrashIcon />}
                onClick={() => setDeleting(picked)}
              />
            </SelectionBar>
          )}
          <SortMenu
            value={sort}
            options={[...LETTER_SORTS]}
            onChange={(next) => move({ sort: next })}
          />
          <FieldFacet
            label="Type"
            Icon={TagIcon}
            options={[...LETTER_TYPES]}
            values={types}
            onChange={(next) => move({ types: next as LetterType[] })}
            className="hidden min-w-36 @min-[30.5rem]:flex"
          />
          {filtered && (
            <ClearFiltersButton
              className="animate-fade ml-auto shrink-0"
              onClick={() => {
                allButton.current?.focus();
                clearAll();
              }}
            />
          )}
          <AllFiltersButton
            ref={allButton}
            count={types.length}
            onClick={() => setAllOpen(true)}
            className={cn("shrink-0", !filtered && "ml-auto")}
          />
          <TableSettingsMenu>
            <GroupByOptions options={RESUME_GROUP_BY} value={groupBy} onChange={setGroupBy} />
          </TableSettingsMenu>
        </div>
      )}
      {error && (
        <p role="alert" className="text-note text-danger mt-3">
          {error}
        </p>
      )}

      {letters.length === 0 ? (
        <EmptyState
          Icon={SignatureIcon}
          title="No Cover Letters Yet"
          className="mt-4"
          action={uploadButton("secondary")}
        >
          Letters WorkIt writes for your applications are saved here. You can also upload your own.
        </EmptyState>
      ) : shown.length === 0 ? (
        <EmptyState
          Icon={SearchIcon}
          title="No Matching Cover Letters"
          className="mt-4"
          action={
            <Button variant="secondary" size="sm" onClick={clearAll}>
              Clear Filters
            </Button>
          }
        >
          None of your cover letters match these filters.
        </EmptyState>
      ) : (
        <ResumeList
          label="Your Cover Letters"
          selectAll={{
            all: picked.length === shown.length,
            some: picked.length > 0,
            onToggle: () => setPickedIds(new Set(picked.length > 0 ? [] : shown.map((l) => l.id))),
          }}
        >
          {groupBy === "none"
            ? shown.map(drawRow)
            : LETTER_TYPES.flatMap(({ value, label, Icon }) => {
                const rows = shown.filter((l) => l.type === value);
                if (rows.length === 0) return [];
                const unfolded = !folded.has(value);
                return [
                  <GroupHeadingRow
                    key={value}
                    colSpan={5}
                    label={label}
                    count={rows.length}
                    open={unfolded}
                    onToggle={() => fold(value)}
                    Icon={Icon}
                    iconClassName="text-ink-meta"
                  />,
                  ...(unfolded ? rows.map(drawRow) : []),
                ];
              })}
        </ResumeList>
      )}

      {deleting.length > 0 && (
        <DeleteDialog
          title={
            deleting.length === 1
              ? `Delete ${deleting[0].name}?`
              : `Delete ${deleting.length} Cover Letters?`
          }
          label={deleting.length === 1 ? "Delete Cover Letter" : "Delete Cover Letters"}
          onKeep={() => setDeleting([])}
          onDelete={remove}
        >
          {deleteNote(deleting)}
        </DeleteDialog>
      )}
      <AllFiltersDialog open={allOpen} onOpenChange={setAllOpen}>
        <LetterFilters
          types={types}
          count={(draft) => pass(draft).length}
          onApply={(draft) => {
            move({ types: draft });
            setAllOpen(false);
          }}
        />
      </AllFiltersDialog>
    </div>
  );
}

const rowId = (id: string) => `letter-${id}`;

/** All Filters: Type as chips, for a row too narrow to show it. */
function LetterFilters({
  types,
  count,
  onApply,
}: {
  types: LetterType[];
  count: (types: LetterType[]) => number;
  onApply: (types: LetterType[]) => void;
}) {
  const [draft, setDraft] = useState(types);
  const shown = count(draft);
  return (
    <AllFiltersBody
      onClear={() => setDraft([])}
      onShow={() => onApply(draft)}
      showLabel={`Show ${shown} ${shown === 1 ? "Cover Letter" : "Cover Letters"}`}
    >
      <FilterSection Icon={TagIcon} label="Type">
        {LETTER_TYPES.map(({ value, label, Icon }) => (
          <OptionChip
            key={value}
            Icon={Icon}
            pressed={draft.includes(value)}
            onClick={() =>
              setDraft(draft.includes(value) ? draft.filter((v) => v !== value) : [...draft, value])
            }
          >
            {label}
          </OptionChip>
        ))}
      </FilterSection>
    </AllFiltersBody>
  );
}
