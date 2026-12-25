"use client";

import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";

import { CheckIcon, ChevronDownIcon, PlusIcon, SearchIcon } from "./icons.tsx";
import { Chip, RemovableChip } from "./chip.tsx";
import { FIELD_LABEL } from "./field.ts";
import { addLabel, hasName, namesToAdd, ranked, toggledName, withPicked } from "./pick-list.ts";
import { SegmentedToggle } from "./segmented-control.tsx";
import { cn } from "./cn.ts";

/**
 * The Jobs page's filter controls, shared with onboarding, which asks a new
 * seeker the same questions the filters do (KAN-231). Written for All Filters
 * ((seeker)/jobs/all-filters.tsx) and promoted when onboarding became the
 * second consumer.
 */

/** As the API takes ?pay_per=; the same values filter-query's PayPer holds. */
export type PayPer = "hour" | "year";

type Glyph = ComponentType<{ className?: string }>;

/** `lg` is for a screen where the control is the main question (onboarding):
 *  taller targets, every answer in 16px (text-subtitle, its weight set
 *  explicitly since the token's own is 600) and every note beside one in
 *  14px. `default` fits All Filters' panel. */
export type ControlSize = "default" | "lg";

/** One option: a choice Chip (ui/chip.tsx), pressed or not. Pressed is the
 *  brand's tint, as a picked facet button is in the row. `lg` is the Chip's
 *  own large size. It drew its own pill until KAN-251, and showed its job
 *  count after the label until KAN-252.
 *
 *  `iconClassName` is the glyph's own colour, as a dropdown's option takes it
 *  (field-facet.tsx's `FacetOption`): a status's or a match band's
 *  (2026-12-03). Without it All Filters drew every stage's glyph in ink while
 *  the Status dropdown beside it drew them in colour. The label stays ink:
 *  amber or green words at 13px fail 4.5:1, and colour is never the only cue,
 *  the glyph's shape and the word carry it too (WCAG 1.4.1). Picked, the chip
 *  takes the brand's tint as every chip does, and the glyph keeps its colour. */
export function OptionChip({
  pressed,
  Icon,
  iconClassName,
  onClick,
  size = "default",
  children,
}: {
  pressed: boolean;
  Icon?: Glyph;
  iconClassName?: string;
  onClick: () => void;
  size?: ControlSize;
  children: ReactNode;
}) {
  return (
    <Chip pressed={pressed} size={size} onClick={onClick}>
      {Icon && <Icon aria-hidden className={cn("size-3.5", iconClassName)} />}
      {children}
    </Chip>
  );
}

/** The dropdown's tallest (15rem), its shortest before it would rather flip,
 *  and its gap from the field. */
const LIST_MAX = 240;
const LIST_MIN = 120;
const LIST_GAP = 8;
/** The lg list's full height: six and a half 44px rows and the list's
 *  padding, so the half row says there is more (onboarding's pickers). */
const LIST_MAX_LG = 296;

export type PickOption = {
  value: string;
  label: string;
  /** Drawn indented under the option before it (a state under its country, a
   *  specialty under its category) while nothing is typed. */
  nested?: boolean;
};

/** A search field that opens a dropdown checklist, and what is ticked as
 *  pills under it, each with a cross to take it off: Location (every place,
 *  each country followed by its states), Role (the twelve categories, each
 *  followed by its specialties) and Start Date (the seasons). The list opens
 *  only from the field (a click, typing or ArrowDown) and floats over the
 *  panel like any dropdown, so the sections below don't move; it stays open
 *  while options are ticked, and
 *  closes on Escape (which stops there, short of closing the panel), on a
 *  press outside, or when focus leaves it. Nothing is suggested before the
 *  seeker looks.
 *
 *  A combobox in the ARIA sense: focus stays in the field, Up and Down move
 *  the active option (aria-activedescendant), Enter ticks it, and the options
 *  are out of the Tab order, so a keyboard user leaves the list with one Tab
 *  rather than one per option. A press on any part of the field or list keeps
 *  focus in the field (preventDefault), so it never blurs the list shut.
 *
 *  Not portaled: it stays inside the panel's scroll area, which has room for
 *  it below the field.
 *
 *  `typed` makes it a list the student writes (KAN-894: the entry editor's
 *  Coursework and Tools, and a minor next): each value is its own name in
 *  the student's spelling, a name no option has is picked too, from "Add
 *  “…”" at the list's foot or with Enter, a pick clears the search for the
 *  next name, and a search lists the name typed whole first, then the names
 *  that start with it (pick-list.ts holds these rules). Without it nothing
 *  of this changes for the filters. `field` draws it as a form's field. */
export function SearchPicker({
  label,
  placeholder,
  empty,
  options,
  values,
  onChange,
  size = "default",
  field,
  typed,
  create,
  inline = false,
}: {
  /** The list's accessible name, and the picks' ("Picked Places"). */
  label: string;
  placeholder: string;
  /** What the list says when the search matches nothing. */
  empty: string;
  options: PickOption[];
  values: string[];
  onChange: (values: string[]) => void;
  size?: ControlSize;
  /** A form's field (the entry editor): this label shown over the box in a
   *  field label's type, and the box a TextField's (`FIELD_CONTROL`'s edge,
   *  fill, height and focus), so it sits among the form's other fields.
   *  Without it the label is for screen readers only, as in the filters. */
  field?: string;
  /** A list the student writes (above). `split` reads a typed line as
   *  several names (a pasted "A, B"); `maxLength` caps one name;
   *  `onTyping` hears the search as it changes, so the form can save a name
   *  typed and never added (`pendingNames`). */
  typed?: {
    split?: (text: string) => string[];
    maxLength?: number;
    onTyping?: (text: string) => void;
  };
  /** Lets the student add what they typed when no option has that name
   *  (2026-11-16: a role the Role filter doesn't list). The list's last row
   *  says `label(typed)`, reached by the arrows and Enter like any option;
   *  its press calls `onCreate` with the typed text, trimmed, and the caller
   *  adds the new value to `options` and `values`. */
  create?: { label: (typed: string) => string; onCreate: (typed: string) => void };
  /** The list always open under the field, in the flow, filling the room
   *  its parent gives it and scrolling inside (2026-11-17: onboarding's
   *  Find Your Role dialog). A list in a dialog of its own is the whole
   *  point of the dialog, so it opens already shown, as a phone's picker
   *  does: a collapsed field that unfolded into the dialog's empty room
   *  read as odd. No chevron, no lift, no picks under it (the page behind
   *  shows them), and Escape is the dialog's. */
  inline?: boolean;
}) {
  const lg = size === "lg";
  const id = useId();
  const listId = `${id}-list`;
  const optionId = (i: number) => `${id}-option-${i}`;
  const [search, setSearch] = useState("");
  const [opened, setOpen] = useState(false);
  const open = inline || opened;
  const [active, setActive] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const full = lg ? LIST_MAX_LG : LIST_MAX;
  const [place, setPlace] = useState<{ above: boolean; height: number }>({
    above: false,
    height: full,
  });

  // Where the list fits: below the field, as a dropdown opens, unless the
  // panel's scroll area has less room there than above it (Start Date sits
  // near the panel's foot), and never taller than the room it has. Measured
  // each time it opens; the list used to run past the panel's edge, cut off.
  useLayoutEffect(() => {
    if (inline || !open || !root.current) return;
    const area = root.current.closest("[data-panel-scroll]") ?? document.documentElement;
    const box = area.getBoundingClientRect();
    const top = Math.max(box.top, 0);
    const field = root.current.getBoundingClientRect();
    // A sticky foot inside the scroll area (onboarding's buttons,
    // `data-panel-foot`) covers its lower edge, so the room below ends at
    // the foot's top: measured to the area's edge, Start Date's and
    // Location's lists ran under onboarding's footer, cut off (2026-11-16).
    const foot = area.querySelector("[data-panel-foot]")?.getBoundingClientRect();
    const floor = foot ? Math.min(box.bottom, foot.top) : box.bottom;
    const below = floor - field.bottom - LIST_GAP;
    const above = field.top - top - LIST_GAP;
    // NO LIFT (2026-11-17): under a sticky foot (onboarding) the list once
    // scrolled the page up to open at full height, adding room under the
    // picker; the page then scrolled, which the user found annoying, and
    // onboarding's long lists moved into dialogs (`inline`) instead.
    // Under a sticky foot, the list opens down whenever it has its shortest
    // height there: flipped up, it covered the page's own question and
    // tiles. Elsewhere it flips once the full height won't fit.
    const flip = (foot ? below < LIST_MIN : below < full) && above > below;
    setPlace({ above: flip, height: Math.max(LIST_MIN, Math.min(full, flip ? above : below)) });
    // `full` follows `size`, which a picker never changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);
  const input = useRef<HTMLInputElement>(null);
  const needle = search.trim().toLowerCase();
  const byValue = new Map(options.map((o) => [o.value, o]));
  // A written list also offers what is picked, typed names included
  const listed: PickOption[] = typed ? withPicked(options, values) : options;
  const shown = typed
    ? ranked(listed, search)
    : needle
      ? options.filter((o) => o.label.toLowerCase().includes(needle))
      : options;
  // A written list's add row, last, while the search names something not in
  // the list
  const adding = typed ? namesToAdd(search, values, listed, typed.split) : [];
  // `create`'s "Add" row: only for two or more characters holding a letter
  // or digit (the API's own rule) that no option is already named. A written
  // list has its own add row, so it never shows both.
  const typedText = search.trim();
  const canCreate =
    !typed &&
    create != null &&
    typedText.length >= 2 &&
    /[A-Za-z0-9]/.test(typedText) &&
    !options.some((o) => o.label.toLowerCase() === needle);
  const rows = shown.length + (adding.length > 0 || canCreate ? 1 : 0);
  const current = Math.min(active, Math.max(rows - 1, 0));
  const onCreateRow = canCreate && current === shown.length;
  function createTyped() {
    create?.onCreate(typedText);
    setSearch("");
    setActive(0);
  }
  const isPicked = (value: string) => (typed ? hasName(values, value) : values.includes(value));
  // A written list starts the search over after each pick, for the next name
  const done = () => {
    if (!typed) return;
    setSearch("");
    setActive(0);
    typed.onTyping?.("");
  };
  const toggle = (value: string) => {
    if (typed) onChange(toggledName(values, value));
    else onChange(values.includes(value) ? values.filter((v) => v !== value) : [...values, value]);
    done();
  };
  const add = () => {
    onChange([...values, ...adding]);
    done();
  };
  // Enter or a press on row `i`: an option, or the add row after them
  const pick = (i: number) => {
    if (i < shown.length) toggle(shown[i].value);
    else if (canCreate) createTyped();
    else add();
  };

  function openList() {
    setOpen(true);
    input.current?.focus();
  }

  // A press anywhere outside the field and its list closes it.
  useEffect(() => {
    if (inline || !open) return;
    const outside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open, inline]);

  // Keep the active option in view as the arrows move it; only when it moves,
  // so a wheel scroll through the list isn't pulled back by a re-render.
  const activeId = optionId(current);
  useEffect(() => {
    if (open) document.getElementById(activeId)?.scrollIntoView({ block: "nearest" });
  }, [open, activeId]);

  return (
    <div
      className={cn("flex w-full flex-col gap-2.5", field && "gap-2", inline && "min-h-0 flex-1")}
    >
      <div
        ref={root}
        className={cn(
          "relative",
          field && "flex flex-col gap-1",
          inline && "flex min-h-0 flex-1 flex-col",
        )}
        // A name typed and not added stays in the box when focus leaves; the
        // form saves it (`onTyping`). Added as a pill here, it grew the
        // dialog and moved Save from under the pointer, and the click was lost
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOpen(false);
        }}
        onKeyDown={(event) => {
          // Closes the list, not the panel around it, wherever focus is.
          if (event.key === "Escape" && open && !inline) {
            event.stopPropagation();
            setOpen(false);
          }
        }}
      >
        <label htmlFor={id} className={field ? FIELD_LABEL : "sr-only"}>
          {field ?? placeholder}
        </label>
        {/* A press on the field's padding opens the list and keeps focus in
            the input rather than blurring it shut; a press on the chevron
            opens it or, when open, closes it.

            THE FIELD IS DRAWN AS EVERY FIELD IS (`FIELD_CONTROL`,
            ui/text-field.tsx): the `border-control` edge, the hover grey
            that stops at focus, and focus as one 2px brand edge. It had the
            light `border` edge, no hover state and a 2px ring outside the
            edge, so it read as a dead box beside the app's other fields
            (2026-11-16). The text area keeps the I-beam, since typing is
            how the list is searched; the chevron takes the hand, as the
            button it acts as. */}
        <div
          onPointerDown={(event) => {
            if (event.target === input.current) return;
            event.preventDefault();
            const onChevron = (event.target as Element).closest("[data-picker-toggle]");
            if (onChevron && open) setOpen(false);
            else openList();
          }}
          className={cn(
            "rounded-control border-border-control bg-panel hover:not-focus-within:border-ink-meta focus-within:border-brand focus-within:ring-brand-ring flex cursor-text items-center gap-2 border transition-colors duration-150 focus-within:ring-1",
            // A form's field takes a TextField's padding and height
            field ? "px-3.5 py-2.5" : "h-9 px-2.5",
            lg && "h-12 gap-3 px-4",
          )}
        >
          <SearchIcon className={cn("text-ink-meta size-4 shrink-0", lg && "size-5")} />
          <input
            ref={input}
            id={id}
            role="combobox"
            aria-expanded={open}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={open && rows > 0 ? optionId(current) : undefined}
            autoComplete="off"
            maxLength={typed?.maxLength}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setActive(0);
              setOpen(true);
              typed?.onTyping?.(event.target.value);
            }}
            onClick={() => setOpen(true)}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                if (!open) return setOpen(true);
                const step = event.key === "ArrowDown" ? 1 : -1;
                setActive(Math.min(Math.max(current + step, 0), rows - 1));
              } else if (event.key === "Enter" && (open || (typed && needle)) && rows > 0) {
                // A written list takes a typed name on Enter even with the
                // list shut (after Escape), rather than submitting the form
                event.preventDefault();
                setOpen(true);
                pick(current);
              }
            }}
            placeholder={placeholder}
            className={cn(
              "text-body text-ink placeholder:text-ink-meta min-w-0 flex-1 bg-transparent outline-none",
              field && "sm:text-body text-base/5",
              lg && "text-subtitle font-normal",
            )}
          />
          {!inline && (
            <span
              data-picker-toggle
              aria-hidden
              className="text-ink-meta hover:text-ink -m-1.5 flex shrink-0 cursor-pointer p-1.5 transition-colors duration-150"
            >
              <ChevronDownIcon
                className={cn("size-4 transition-transform duration-150", open && "rotate-180")}
              />
            </span>
          )}
        </div>

        {open && (
          // overscroll-none: the list's own scroll stops at its ends
          // instead of moving the panel behind it.
          <div
            id={listId}
            role="listbox"
            aria-multiselectable="true"
            aria-label={label}
            // Presses anywhere in the list keep focus in the field.
            onPointerDown={(event) => event.preventDefault()}
            style={inline ? undefined : { maxHeight: place.height }}
            className={cn(
              "flex flex-col overflow-y-auto overscroll-none",
              inline
                ? "-mx-1 mt-2 min-h-0 flex-1 px-1"
                : "bg-popover ring-foreground/10 absolute inset-x-0 z-20 rounded-md p-1 shadow-md ring-1",
              !inline && (place.above ? "bottom-full mb-1" : "top-full mt-1"),
            )}
          >
            {rows === 0 ? (
              <p className={cn("text-note text-ink-meta px-2 py-1.5", lg && "text-body")}>
                {empty}
              </p>
            ) : (
              <>
                {shown.map((o, i) => {
                  // Indented under its parent, unless a search has pulled it
                  // out of that order.
                  const nested = o.nested && !needle;
                  const checked = isPicked(o.value);
                  return (
                    <div
                      key={o.value}
                      id={optionId(i)}
                      role="option"
                      aria-selected={checked}
                      onClick={() => toggle(o.value)}
                      onPointerMove={() => i !== current && setActive(i)}
                      className={cn(
                        "text-body flex w-full cursor-pointer items-center gap-2.5 rounded-md py-1.5 pr-2 text-left",
                        lg && "text-subtitle py-2.5 font-normal",
                        i === current && "bg-accent",
                        nested ? "pl-7" : "pl-2",
                      )}
                    >
                      <span
                        aria-hidden
                        className={cn(
                          "border-ink-meta text-primary-foreground flex size-4 shrink-0 items-center justify-center rounded-[4px] border transition-colors",
                          checked && "border-primary bg-primary",
                        )}
                      >
                        <CheckIcon className={cn("size-3.5", !checked && "opacity-0")} />
                      </span>
                      <span className={cn("min-w-0 flex-1 truncate", !nested && "font-medium")}>
                        {o.label}
                      </span>
                    </div>
                  );
                })}
                {canCreate && (
                  <div
                    id={optionId(shown.length)}
                    role="option"
                    aria-selected={false}
                    onClick={createTyped}
                    onPointerMove={() => current !== shown.length && setActive(shown.length)}
                    className={cn(
                      "text-body text-brand-ink flex w-full cursor-pointer items-center gap-2.5 rounded-md py-1.5 pr-2 pl-2 text-left font-medium",
                      lg && "text-subtitle py-2.5",
                      onCreateRow && "bg-accent",
                      shown.length > 0 && "border-border-subtle mt-1 border-t",
                    )}
                  >
                    <PlusIcon className="size-4 shrink-0" />
                    <span className="min-w-0 flex-1 truncate">{create.label(typedText)}</span>
                  </div>
                )}
              </>
            )}
            {adding.length > 0 && (
              <div
                id={optionId(shown.length)}
                role="option"
                aria-selected={false}
                onClick={add}
                onPointerMove={() => shown.length !== current && setActive(shown.length)}
                className={cn(
                  "text-body text-brand flex w-full cursor-pointer items-center gap-2.5 rounded-md py-1.5 pr-2 pl-2 text-left font-medium",
                  lg && "text-subtitle py-2.5",
                  current === shown.length && "bg-accent",
                )}
              >
                <PlusIcon className="size-4 shrink-0" />
                <span className="min-w-0 flex-1 truncate">{addLabel(adding)}</span>
              </div>
            )}
          </div>
        )}
      </div>

      {!inline && values.length > 0 && (
        <ul aria-label={`Picked ${label}`} className="flex flex-wrap gap-2">
          {values.map((value, i) => {
            const name = typed ? value : (byValue.get(value)?.label ?? value);
            return (
              // A written list may hold a name twice from before (an import)
              <li key={typed ? `${i}:${value}` : value}>
                <RemovableChip
                  removeLabel={`Remove ${name}`}
                  onRemove={() => {
                    toggle(value);
                    // The × goes with its pill: a written list hands focus
                    // back to its field, not to the dialog around it
                    if (typed) input.current?.focus();
                  }}
                  size={lg ? "lg" : "default"}
                >
                  {name}
                </RemovableChip>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

/** Pay as a range, in US dollars, by the hour or the year. A row of presets
 *  per unit in `units` (the caller's, from payUnits in jobs/filter-query:
 *  hourly for internships, yearly for the rest, both for a mix or none) fills
 *  the minimum and leaves the maximum open;
 *  the fields take any figures, either end left empty. A posting matches when
 *  its own pay range overlaps this one, whatever unit it was posted in
 *  (backend queries/jobs/filters.py). */
export function SalaryPicker({
  units,
  presets,
  minPay,
  maxPay,
  payPer,
  onChange,
  size = "default",
}: {
  units: PayPer[];
  presets: Record<PayPer, { value: number; label: string }[]>;
  minPay: number | null;
  maxPay: number | null;
  payPer: PayPer;
  onChange: (minPay: number | null, maxPay: number | null, payPer: PayPer) => void;
  size?: ControlSize;
}) {
  const id = useId();
  const [minText, setMinText] = useState(minPay != null ? String(minPay) : "");
  const [maxText, setMaxText] = useState(maxPay != null ? String(maxPay) : "");
  const parse = (text: string) => {
    const n = Number(text);
    return text.trim() !== "" && Number.isFinite(n) && n > 0 ? n : null;
  };
  const per = payPer === "hour" ? "/hr" : "/yr";

  return (
    <div className="flex w-full flex-col gap-3">
      {units.map((unit) => (
        <div key={unit} className="flex flex-wrap items-center gap-2">
          {units.length > 1 && (
            <span className={cn("text-note text-ink-meta w-14", size === "lg" && "text-body w-16")}>
              {unit === "hour" ? "Hourly" : "Yearly"}
            </span>
          )}
          {presets[unit].map((o) => {
            const checked = minPay === o.value && maxPay == null && payPer === unit;
            return (
              <OptionChip
                size={size}
                key={o.value}
                pressed={checked}
                onClick={() => {
                  setMinText(checked ? "" : String(o.value));
                  setMaxText("");
                  onChange(checked ? null : o.value, null, unit);
                }}
              >
                {o.label}
              </OptionChip>
            );
          })}
        </div>
      ))}

      <div className="flex flex-wrap items-center gap-2">
        <MoneyField
          size={size}
          id={`${id}-min`}
          label="Minimum Pay"
          placeholder={payPer === "hour" ? "30" : "80000"}
          unit={per}
          value={minText}
          onChange={(text) => {
            setMinText(text);
            onChange(parse(text), parse(maxText), payPer);
          }}
        />
        <span aria-hidden className="text-ink-meta">
          –
        </span>
        <MoneyField
          size={size}
          id={`${id}-max`}
          label="Maximum Pay"
          placeholder={payPer === "hour" ? "50" : "120000"}
          unit={per}
          value={maxText}
          onChange={(text) => {
            setMaxText(text);
            onChange(parse(minText), parse(text), payPer);
          }}
        />
        <SegmentedToggle
          size={size === "lg" ? "lg" : "sm"}
          label="Pay Unit"
          options={[
            { value: "hour", label: "/hr", ariaLabel: "Per hour" },
            { value: "year", label: "/yr", ariaLabel: "Per year" },
          ]}
          value={payPer}
          // The figures stay; only what they are per changes.
          onValueChange={(value) => onChange(parse(minText), parse(maxText), value as PayPer)}
        />
      </div>
    </div>
  );
}

/** A dollar amount: "$" before the figure and its unit after, inside one
 *  field, so it reads as "$ 30 /hr" without a label to decode. */
function MoneyField({
  id,
  label,
  placeholder,
  unit,
  value,
  onChange,
  size,
}: {
  id: string;
  label: string;
  placeholder: string;
  unit: string;
  value: string;
  onChange: (value: string) => void;
  size: ControlSize;
}) {
  return (
    <div
      className={cn(
        "border-border focus-within:ring-brand-ring text-body flex h-9 w-36 items-center gap-1 rounded-md border px-2.5 focus-within:ring-2",
        size === "lg" && "text-subtitle h-11 w-44 px-3.5 font-normal",
      )}
    >
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      <span aria-hidden className="text-ink-meta">
        $
      </span>
      <input
        id={id}
        type="number"
        inputMode="decimal"
        min={1}
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        className="text-ink placeholder:text-ink-meta min-w-0 flex-1 [appearance:textfield] bg-transparent tabular-nums outline-none [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
      />
      <span aria-hidden className={cn("text-note text-ink-meta", size === "lg" && "text-body")}>
        {unit}
      </span>
    </div>
  );
}
