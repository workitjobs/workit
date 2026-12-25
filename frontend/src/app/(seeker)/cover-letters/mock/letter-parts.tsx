"use client";

import {
  ArrowSquareOutIcon,
  ClipboardTextIcon,
  FileArrowDownIcon,
} from "@phosphor-icons/react/ssr";
import { useRef } from "react";

import { EllipsisIcon, PencilIcon, TrashIcon } from "@/components/icons";
import { RESUME_TYPE_ICON } from "@/components/resume-row";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/shadcn/dropdown-menu";
import { IconButton } from "@/components/ui/icon-button";
import { useToast } from "@/components/ui/toast";

import type { Letter, LetterType } from "./fake-letters";

/** The Type filter's options and the Type column's words, with the Resumes
 *  tab's glyphs for the two types it shares. */
export const LETTER_TYPES = [
  { value: "tailored", label: "Tailored", Icon: RESUME_TYPE_ICON.tailored },
  { value: "pasted", label: "Pasted", Icon: ClipboardTextIcon },
  { value: "uploaded", label: "Uploaded", Icon: RESUME_TYPE_ICON.uploaded },
] as const;

/** A letter's job in one line, as a tailored resume's reads under its name;
 *  null for an upload, which belongs to no one job. */
export function letterJob(letter: Letter) {
  const job = letter.type === "uploaded" ? null : letter.applications[0];
  return job ? `${job.role} at ${job.company}` : null;
}

/** A type is a kind, not a status: its grey glyph and its word, no colour
 *  (docs/design.md, "A kind is not a status"). */
export function LetterTypeLabel({ type }: { type: LetterType }) {
  const { Icon, label } = LETTER_TYPES.find((t) => t.value === type)!;
  return (
    <span className="text-ink-muted flex items-center gap-1.5">
      <Icon aria-hidden className="text-ink-meta size-4 shrink-0" />
      {label}
    </span>
  );
}

export const MOCK_LETTERS = "/cover-letters/mock";

/** A letter's own page. */
export const letterHref = (letter: Letter) => `${MOCK_LETTERS}/${letter.id}`;

/** What deleting these letters leaves behind. An application not sent yet
 *  still needs the letter it names. */
export function deleteNote(letters: Letter[]) {
  const waiting = letters.some((l) =>
    l.applications.some((a) => ["queued", "needs_you", "skipped"].includes(a.stage)),
  );
  return waiting
    ? "An application you haven't sent yet will have no cover letter. Files you already sent are kept."
    : "Files you already sent are kept.";
}

/** What a letter's menu can do. */
export type LetterActions = {
  onOpen: () => void;
  onRename: () => void;
  onDelete: () => void;
};

/** Whatever needs the API, which this page never calls. */
export function useMockOnly() {
  const toast = useToast();
  return () => toast.show({ message: "This is a mock page, so that does nothing here." });
}

/** ⋮: every action a letter has, as a resume's row (`RowMoreMenu`): Open,
 *  Rename, Download, then Delete in red, which asks first. */
export function LetterMenu({ letter, actions }: { letter: Letter; actions: LetterActions }) {
  const mockOnly = useMockOnly();
  const { onOpen, onRename, onDelete } = actions;
  // What takes the focus opens once the menu has closed, and the menu then
  // hands none back (as RowMoreMenu's do).
  const then = useRef<(() => void) | null>(null);
  // A flag of its own: the menu asks where the focus goes after `then` ran.
  const keepFocus = useRef(false);
  const after = (run: () => void) => {
    then.current = run;
    keepFocus.current = true;
  };

  return (
    <DropdownMenu
      onOpenChangeComplete={(open) => {
        if (open) return;
        const next = then.current;
        then.current = null;
        next?.();
      }}
    >
      <DropdownMenuTrigger
        render={
          <IconButton place="row" label={`More actions for ${letter.name}`} tooltip={false}>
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
        <DropdownMenuItem onClick={() => after(onOpen)}>
          <ArrowSquareOutIcon aria-hidden className="text-ink size-4" />
          Open
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => after(onRename)}>
          <PencilIcon className="text-ink size-4" />
          Rename
        </DropdownMenuItem>
        <DropdownMenuItem onClick={mockOnly}>
          <FileArrowDownIcon aria-hidden className="text-ink size-4" />
          Download
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem variant="destructive" onClick={() => after(onDelete)}>
          <TrashIcon className="size-4" />
          Delete
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
