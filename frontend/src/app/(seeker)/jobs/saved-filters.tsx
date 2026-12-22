"use client";

import { FloppyDiskIcon, ListMagnifyingGlassIcon, StarIcon } from "@phosphor-icons/react/ssr";
import { createContext, use, useRef, useState, type FormEvent, type ReactNode } from "react";

import { facetClasses } from "@/components/field-facet";
import { ChevronDownIcon, PencilIcon, PlusIcon, TrashIcon } from "@/components/icons";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/shadcn/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/shadcn/dropdown-menu";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/text-field";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/cn";

import { DeleteDialog } from "../resumes/delete-confirm";
import {
  filterValues,
  holdsSavedPicks,
  MAX_SAVED_FILTER_NAME,
  MAX_SAVED_FILTERS,
  sameSavedFilters,
  withSavedPicks,
  type FeedFilters,
  type SavedFilter,
} from "./filter-query";
import {
  changeSavedFilter,
  createSavedFilter,
  deleteSavedFilter,
  type SavedFiltersResult,
} from "./saved-filter-actions";

/**
 * SAVED FILTERS (KAN-1104): up to five named sets of the Jobs page's
 * filters, one of them the default, which a fresh /jobs opens
 * (./(list)/page.tsx) and Home's Top Matches follow (the API's
 * `queries/jobs/home.py`). They replaced Job Preferences, one set kept in
 * Settings and shown on My Profile: the set is used here, so it is kept
 * here.
 *
 * The menu sits in the filter row after Sort (./filters.tsx), drawn as Sort
 * is (`facetClasses`): its button names the saved filter whose picks the row
 * holds, else "Saved Filters". It lists them to pick from (a pick replaces
 * the row's picks and keeps Date Posted and Auto Apply Supported, which no
 * saved filter holds), then Save as New, and for the filter in use Update
 * (once its picks were changed), Rename, Make Default and Delete. Its
 * actions are the resume menu's (`RowMoreMenu`): the same glyphs, a red
 * Delete last that asks first (`DeleteDialog`), and a dialog opened only
 * once the menu has closed, so the menu's focus return cannot land after it.
 *
 * WHICH FILTER IS IN USE. The one whose picks are exactly the row's
 * (`sameSavedFilters`), else the last one picked in this visit (`baseId`),
 * whose picks the student has since changed: Update writes the row's picks
 * into it. Kept in the jobs layout's provider, so a job's page and the
 * split view keep it.
 *
 * THE LIST IS READ ONCE PER VISIT, in the jobs layout, as the filter row's
 * options are (./list-data.tsx). Each write answers the whole list as the
 * API has it after the write (./saved-filter-actions.ts), which the menu
 * then draws: deleting the default makes the oldest other one the default
 * there, not here. The written list holds only until the layout reads the
 * list again (`written.from`).
 */

type Store = {
  list: Promise<SavedFilter[] | null>;
  written: { from: Promise<SavedFilter[] | null>; list: SavedFilter[] } | null;
  setWritten: (list: SavedFilter[]) => void;
  baseId: string | null;
  setBaseId: (id: string | null) => void;
};

const SavedFiltersContext = createContext<Store | null>(null);

/** The jobs layout's read of the student's saved filters, and what the menu
 *  keeps between the views and a job's page. */
export function SavedFiltersProvider({
  list,
  children,
}: {
  list: Promise<SavedFilter[] | null>;
  children: ReactNode;
}) {
  const [written, setWrittenState] = useState<Store["written"]>(null);
  const [baseId, setBaseId] = useState<string | null>(null);
  const setWritten = (next: SavedFilter[]) => setWrittenState({ from: list, list: next });
  return (
    <SavedFiltersContext value={{ list, written, setWritten, baseId, setBaseId }}>
      {children}
    </SavedFiltersContext>
  );
}

/** The button's look below a 29.75rem row: its glyph alone, as All Filters
 *  is, so a phone's row still holds Sort, this, Clear and All Filters. */
const NARROW = "@max-[29.75rem]:size-9 @max-[29.75rem]:justify-center @max-[29.75rem]:px-0";
const WORDS = "hidden truncate @min-[29.75rem]:inline";

/** The button while the list loads: the same box, not yet pressable. */
export function SavedFiltersPlaceholder({ className }: { className?: string }) {
  return (
    <button type="button" disabled className={facetClasses(false, cn(NARROW, className))}>
      <span className="flex min-w-0 items-center gap-1.5">
        <ListMagnifyingGlassIcon aria-hidden className="text-ink size-4 shrink-0" />
        <span className={WORDS}>Saved Filters</span>
      </span>
      <ChevronDownIcon className="text-ink-meta hidden size-4 @min-[29.75rem]:block" />
    </button>
  );
}

type Asking =
  | { kind: "new" }
  | { kind: "rename"; filter: SavedFilter }
  | { kind: "delete"; filter: SavedFilter };

/** What a failed write says when the API sent no sentence of its own. */
const WRITE_FAILED = "WorkIt couldn't save that right now. Try again in a minute.";

/**
 * The row's Saved Filters menu. `shown` is the row's picks as they stand,
 * `onApply` the row's own apply, so a pick here moves the address and the
 * list as any facet's does. Draws nothing without the jobs layout or when
 * the list could not be read.
 */
export function SavedFiltersMenu({
  shown,
  onApply,
  className,
}: {
  shown: FeedFilters;
  onApply: (next: FeedFilters) => void;
  className?: string;
}) {
  const store = use(SavedFiltersContext);
  if (!store) return null;
  return <Menu store={store} shown={shown} onApply={onApply} className={className} />;
}

function Menu({
  store,
  shown,
  onApply,
  className,
}: {
  store: Store;
  shown: FeedFilters;
  onApply: (next: FeedFilters) => void;
  className?: string;
}) {
  const read = use(store.list);
  const toast = useToast();
  const [asking, setAsking] = useState<Asking | null>(null);
  const [busy, setBusy] = useState(false);
  // A dialog opens only once the menu has closed (RowMoreMenu says why).
  const then = useRef<Asking | null>(null);

  const list = store.written?.from === store.list ? store.written.list : read;
  if (list == null) return null;

  const { baseId, setBaseId } = store;
  const matches = list.filter((saved) => sameSavedFilters(shown, saved.filters));
  const matched =
    matches.find((saved) => saved.id === baseId) ??
    matches.find((saved) => saved.is_default) ??
    matches[0] ??
    null;
  const base = list.find((saved) => saved.id === baseId) ?? null;
  const current = matched ?? base;
  const picks = holdsSavedPicks(shown);
  const full = list.length >= MAX_SAVED_FILTERS;

  /** Runs a write and draws the list it answers; its error otherwise. */
  async function write(run: () => Promise<SavedFiltersResult>): Promise<string | null> {
    const result = await run();
    if (result.error || !result.list) return result.error ?? WRITE_FAILED;
    store.setWritten(result.list);
    return null;
  }

  function pick(id: string) {
    const saved = list?.find((item) => item.id === id);
    if (!saved) return;
    setBaseId(saved.id);
    onApply(withSavedPicks(shown, saved.filters));
  }

  /** Update and Make Default ask nothing: each says how it went in a toast. */
  async function quick(run: () => Promise<SavedFiltersResult>, done: string) {
    setBusy(true);
    const error = await write(run);
    setBusy(false);
    toast.show({ message: error ?? done });
  }

  const name = (saved: SavedFilter) => `“${saved.name}”`;

  return (
    <>
      <DropdownMenu
        onOpenChangeComplete={(open) => {
          if (open || !then.current) return;
          setAsking(then.current);
          then.current = null;
        }}
      >
        <DropdownMenuTrigger
          aria-label={matched ? `Saved Filters: ${matched.name}` : "Saved Filters"}
          className={facetClasses(false, cn(NARROW, className))}
        >
          <span className="flex min-w-0 items-center gap-1.5">
            <ListMagnifyingGlassIcon aria-hidden className="text-ink size-4 shrink-0" />
            <span className={cn(WORDS, matched && "text-ink font-medium")} title={matched?.name}>
              {matched?.name ?? "Saved Filters"}
            </span>
          </span>
          <ChevronDownIcon className="text-ink-meta hidden size-4 @min-[29.75rem]:block" />
        </DropdownMenuTrigger>
        <DropdownMenuContent
          align="start"
          className="w-max max-w-[min(22rem,calc(100vw-2rem))] min-w-(--anchor-width)"
        >
          {list.length > 0 ? (
            <DropdownMenuRadioGroup
              value={matched?.id ?? ""}
              onValueChange={(id) => pick(id as string)}
            >
              {list.map((saved) => (
                <DropdownMenuRadioItem key={saved.id} value={saved.id} closeOnClick>
                  <span className="min-w-0 truncate">{saved.name}</span>
                  {saved.is_default && (
                    <span className="text-ink-meta ml-auto shrink-0 pl-3 text-xs">Default</span>
                  )}
                </DropdownMenuRadioItem>
              ))}
            </DropdownMenuRadioGroup>
          ) : (
            <p className="text-ink-meta max-w-64 px-1.5 py-1 text-sm">
              Save the filters you pick to use them again. Your first saved filter opens with the
              Jobs page.
            </p>
          )}
          <DropdownMenuSeparator />
          {base && !matched && (
            <DropdownMenuItem
              disabled={busy || !picks}
              onClick={() =>
                quick(
                  () => changeSavedFilter(base.id, { filters: filterValues(shown) }),
                  `Updated ${name(base)} to these filters.`,
                )
              }
            >
              <FloppyDiskIcon aria-hidden className="text-ink size-4" />
              <span className="min-w-0 truncate">Update {name(base)}</span>
            </DropdownMenuItem>
          )}
          <DropdownMenuItem
            disabled={busy || full || !picks}
            onClick={() => {
              then.current = { kind: "new" };
            }}
          >
            <PlusIcon className="text-ink size-4" />
            Save as New
          </DropdownMenuItem>
          {(full || !picks) && (
            <p className="text-ink-meta max-w-64 px-1.5 pb-1 text-xs">
              {full
                ? `You can keep ${MAX_SAVED_FILTERS} saved filters. Delete one to save another.`
                : "Pick a filter in this row first, then save it here."}
            </p>
          )}
          {current && (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                disabled={busy}
                onClick={() => {
                  then.current = { kind: "rename", filter: current };
                }}
              >
                <PencilIcon className="text-ink size-4" />
                <span className="min-w-0 truncate">Rename {name(current)}</span>
              </DropdownMenuItem>
              {!current.is_default && (
                <DropdownMenuItem
                  disabled={busy}
                  onClick={() =>
                    quick(
                      () => changeSavedFilter(current.id, { is_default: true }),
                      `${name(current)} is now your default. The Jobs page opens with it.`,
                    )
                  }
                >
                  <StarIcon aria-hidden className="text-ink size-4" />
                  <span className="min-w-0 truncate">Make {name(current)} the Default</span>
                </DropdownMenuItem>
              )}
              <DropdownMenuItem
                variant="destructive"
                disabled={busy}
                onClick={() => {
                  then.current = { kind: "delete", filter: current };
                }}
              >
                <TrashIcon className="size-4" />
                <span className="min-w-0 truncate">Delete {name(current)}</span>
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>

      {asking?.kind === "new" && (
        <NameDialog
          title="Save These Filters"
          description={
            list.length === 0
              ? "Your first saved filter is your default: the Jobs page opens with it."
              : "Pick it from Saved Filters to bring these filters back."
          }
          initial=""
          act="Save Filter"
          onClose={() => setAsking(null)}
          onSave={async (typed) => {
            let id: string | null = null;
            const error = await write(async () => {
              const made = await createSavedFilter(typed, filterValues(shown));
              id = made.id;
              return made;
            });
            if (error) return error;
            setBaseId(id);
            toast.show({ message: `Saved “${typed}”.` });
            return null;
          }}
        />
      )}
      {asking?.kind === "rename" && (
        <NameDialog
          title="Rename Saved Filter"
          description="The new name shows in Saved Filters."
          initial={asking.filter.name}
          act="Rename"
          onClose={() => setAsking(null)}
          onSave={async (typed) => {
            const error = await write(() => changeSavedFilter(asking.filter.id, { name: typed }));
            if (error) return error;
            toast.show({ message: `Renamed to “${typed}”.` });
            return null;
          }}
        />
      )}
      {asking?.kind === "delete" && (
        <DeleteSaved
          filter={asking.filter}
          list={list}
          onClose={() => setAsking(null)}
          onDelete={async () => {
            const error = await write(() => deleteSavedFilter(asking.filter.id));
            if (error) return error;
            if (baseId === asking.filter.id) setBaseId(null);
            toast.show({ message: `Deleted ${name(asking.filter)}.` });
            return null;
          }}
        />
      )}
    </>
  );
}

/** Save as New's and Rename's question: a name, up to the API's 60
 *  characters, with the API's refusal (a name the student already uses)
 *  under the field. Open while mounted, as `DeleteDialog` is. */
function NameDialog({
  title,
  description,
  initial,
  act,
  onSave,
  onClose,
}: {
  title: string;
  description: string;
  initial: string;
  /** The save button's words. */
  act: string;
  /** Saves the trimmed name; answers why it failed, or null. */
  onSave: (name: string) => Promise<string | null>;
  onClose: () => void;
}) {
  const [value, setValue] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const typed = value.trim();

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!typed || pending) return;
    setPending(true);
    const failed = await onSave(typed);
    setPending(false);
    if (failed) setError(failed);
    else onClose();
  }

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !pending) onClose();
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="flex min-h-0 flex-auto flex-col gap-5">
          <DialogBody>
            <TextField
              id="saved-filter-name"
              label="Name"
              value={value}
              onChange={(event) => {
                setValue(event.target.value);
                setError(null);
              }}
              placeholder="Software Internships"
              maxLength={MAX_SAVED_FILTER_NAME}
              autoComplete="off"
              autoFocus
              aria-invalid={error != null}
              aria-describedby={error ? "saved-filter-name-error" : undefined}
            />
            {error && (
              <p id="saved-filter-name-error" role="alert" className="text-note text-danger">
                {error}
              </p>
            )}
          </DialogBody>
          <DialogFooter>
            <Button type="button" variant="secondary" disabled={pending} onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={pending || !typed}>
              {pending ? "Saving…" : act}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Delete's question: what goes, and what the Jobs page opens with after. */
function DeleteSaved({
  filter,
  list,
  onDelete,
  onClose,
}: {
  filter: SavedFilter;
  list: SavedFilter[];
  onDelete: () => Promise<string | null>;
  onClose: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // The API makes the oldest one left the default, and the list is oldest
  // first.
  const next = list.find((saved) => saved.id !== filter.id);
  return (
    <DeleteDialog
      title={`Delete “${filter.name}”?`}
      label="Delete Filter"
      busy={busy}
      error={error}
      onKeep={onClose}
      onDelete={async () => {
        setBusy(true);
        const failed = await onDelete();
        setBusy(false);
        if (failed) setError(failed);
        else onClose();
      }}
    >
      {!filter.is_default
        ? "The filters picked in the row now stay. Only this saved filter goes."
        : next
          ? `It is your default, so the Jobs page will open with “${next.name}” instead, and Home's Top Matches will follow it.`
          : "It is your default, so the Jobs page will open with no filters, and Home's Top Matches will look at every job."}
    </DeleteDialog>
  );
}
