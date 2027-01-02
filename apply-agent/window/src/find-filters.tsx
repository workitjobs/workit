// Find jobs' filter row and All Filters panel, as the website's Jobs page draws them (frontend/src/app/(seeker)/jobs:
// filters.tsx, all-filters.tsx): Sort, Location, Role, Workplace and Job Type in the row, every filter in the panel.
import {
  ArrowsDownUpIcon,
  ArrowsLeftRightIcon,
  BuildingOfficeIcon,
  CalendarBlankIcon,
  CaretDownIcon,
  CheckIcon,
  ClockIcon,
  ClockUserIcon,
  LaptopIcon,
  MagnifyingGlassIcon,
  MapPinIcon,
  MoneyIcon,
  PlusIcon,
  SealCheckIcon,
  StampIcon,
  StepsIcon,
  XIcon,
  type Icon,
} from "@phosphor-icons/react";
import { useEffect, useId, useLayoutEffect, useRef, useState, type ComponentType, type ReactNode } from "react";

import type { App, FilterName, FilterOptions, Filters, Sort } from "./bridge.ts";
import {
  countryOf,
  CUSTOM_ROLES,
  DATE_POSTED,
  EXPERIENCE,
  isRole,
  isState,
  JOB_TYPE,
  NO_FILTERS,
  PAY,
  payTyped,
  payUnits,
  picksOn,
  placesFrom,
  seasonLabel,
  SORTS,
  ticksFrom,
  toggled,
  VISA,
  withPay,
  WORKPLACE,
  type Option,
  type PayPer,
} from "./find-view.ts";
import { ScrollEdges } from "../../../frontend/src/shared-ui/scroll-edges.tsx";
import { Button, cx, useDismiss } from "./ui.tsx";

export const STYLE_ICON: Record<string, Icon> = { onsite: BuildingOfficeIcon, hybrid: ArrowsLeftRightIcon, remote: LaptopIcon };
// The website's levelIcon (components/icons.tsx): steps for a new grad, as Experience Level's own glyph, a check badge
// for someone experienced.
const LEVEL_ICON: Record<string, Icon> = { new_grad: StepsIcon, experienced: SealCheckIcon };

const NO_OPTIONS: FilterOptions = { locations: [], roles: [], start_terms: [] };
const LOADING = "Loading…";
// WorkIt's own lists, read once while the window's page is loaded.
let read: FilterOptions | null = null;

// `set` changes the filters; `pick` one of them, the rest as they stand.
export function FilterRow({ app, filters, set, sort, setSort }: { app: App; filters: Filters; set: (f: Filters) => void; sort: Sort; setSort: (s: Sort) => void }) {
  const [all, setAll] = useState(false);
  // Location and Role stand disabled until WorkIt's lists land; when they can't be read, each offers to try again.
  const [options, setOptions] = useState(read ?? NO_OPTIONS);
  const [failed, setFailed] = useState(false);
  const load = () => {
    setFailed(false);
    app.filter_options?.().then(
      (got) => setOptions((read = { ...NO_OPTIONS, ...got })),
      () => setFailed(true),
    );
  };
  useEffect(() => {
    if (!read) load();
  }, [app]);
  const retry = (
    <p className="px-2 py-1.5 text-label text-ink-meta">
      Couldn't load this list.{" "}
      <button type="button" className="cursor-pointer font-medium text-brand hover:text-brand-hover" onClick={load}>
        Try Again
      </button>
    </p>
  );
  const pick = (name: FilterName, values: string[]) => set({ ...filters, [name]: values });
  const picks = picksOn(filters);
  // On a narrow window the facets step out one at a time, from the right, rather than wrap to a second line (STEPS).
  // All Filters holds every facet, and counts their picks. A container, so the facets step out on the row's own width,
  // not the window's.
  return (
    <div className="@container mt-3 flex items-center gap-2">
      <Facet label={SORTS.find((s) => s.value === sort)!.label} name="Sort" Icon={ArrowsDownUpIcon}>
        {(close) =>
          SORTS.map((s) => (
            <button key={s.value} role="menuitemradio" aria-checked={s.value === sort} className={ROW} onClick={() => (setSort(s.value), close())}>
              {s.label}
              {s.value === sort && <CheckIcon className="size-4 text-brand" />}
            </button>
          ))
        }
      </Facet>
      <Facet label="Location" Icon={MapPinIcon} count={filters.location?.length} disabled={!options.locations.length && !failed} className={STEPS.location}>
        {() => (failed ? retry : <Places options={options.locations} values={filters.location ?? []} set={(v) => pick("location", v)} />)}
      </Facet>
      <Facet label="Role" Icon={UserTieIcon} count={(filters.role?.length ?? 0) + (filters.custom_role?.length ?? 0)} disabled={!options.roles.length && !filters.custom_role?.length && !failed} className={STEPS.role}>
        {() => failed ? retry : (
          <Searched
            placeholder="Search roles"
            empty="No role by that name."
            options={options.roles}
            values={filters.role ?? []}
            set={(v) => pick("role", v)}
            typed={filters.custom_role ?? []}
            setTyped={(v) => pick("custom_role", v)}
          />
        )}
      </Facet>
      <Facet label="Workplace" Icon={BuildingOfficeIcon} count={filters.work_style?.length} className={STEPS.workplace}>
        {() => WORKPLACE.map((o) => <Tick key={o.value} option={o} Icon={STYLE_ICON[o.value]} values={filters.work_style ?? []} set={(v) => pick("work_style", v)} />)}
      </Facet>
      <Facet label="Job Type" Icon={ClockUserIcon} count={filters.job_type?.length} className={STEPS.jobType}>
        {() => JOB_TYPE.map((o) => <Tick key={o.value} option={o} values={filters.job_type ?? []} set={(v) => pick("job_type", v)} />)}
      </Facet>
      <div className="ml-auto flex items-center gap-2">
        {picks > 0 && (
          <Button tone="quiet" className="h-9 px-2" onClick={() => set({ ...NO_FILTERS, q: filters.q })}>
            <XIcon className="size-4" /> Clear
          </Button>
        )}
        {/* The website's All Filters (components/filter-actions.tsx): a 36px soft round button, its three-line glyph. */}
        <button
          aria-label={picks ? `All Filters, ${picks} on` : "All Filters"}
          title="All Filters"
          className="relative grid size-9 cursor-pointer place-items-center rounded-full border border-border-surface bg-panel text-ink hover:bg-hover"
          onClick={() => setAll(true)}
        >
          <FilterLinesIcon />
          {picks > 0 && (
            <span aria-hidden className="absolute -top-1.5 -right-1.5 grid h-4.5 min-w-4.5 place-items-center rounded-full bg-brand px-1 text-[11px] font-semibold text-on-brand tabular-nums">
              {picks}
            </span>
          )}
        </button>
      </div>
      {all && <AllFilters app={app} filters={filters} options={options} loading={options === NO_OPTIONS && !failed} retry={failed ? retry : null} close={() => setAll(false)} apply={(next) => (set(next), setAll(false))} />}
    </div>
  );
}

// The row width each facet needs to show: Sort, the facets up to it, Clear and All Filters, with their gaps. Each
// leaves room for Clear whether it shows or not, so a pick never pushes a facet out. Measured in the window's own
// type (2026-11-30: Sort 136px, each facet 128 to 132, Clear with All Filters 136, gaps 8), with a little to spare: a
// longer label moves them. A 900px window, the smallest on a Mac or
// Windows, shows all four; Linux's goes to 600px, which shows Sort and Location.
const STEPS = {
  location: "hidden @min-[26.5rem]:block",
  role: "hidden @min-[35rem]:block",
  workplace: "hidden @min-[44rem]:block",
  jobType: "hidden @min-[52.5rem]:block",
};

export const ROW = "flex w-full cursor-pointer items-center justify-between gap-3 rounded-control px-2 py-2 text-left hover:bg-hover";

// A filter's button and the list it opens: a press outside or Escape closes it. A closed one with a pick takes the
// brand tint. Applied's Sort is one too (tracker.tsx), so the two pages' Sorts are the same control.
export function Facet({ label, name = label, Icon, count = 0, disabled, className, children }: { label: string; name?: string; Icon: Icon | ((props: { className?: string }) => ReactNode); count?: number; disabled?: boolean; className?: string; children: (close: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [root], button);
  return (
    <div ref={root} className={cx("relative", className)}>
      <button
        ref={button}
        disabled={disabled}
        aria-expanded={open}
        aria-label={name === label ? (count ? `${label}, ${count} selected` : label) : `${name} by ${label}`}
        onClick={() => setOpen(!open)}
        className={cx(
          "flex h-9 min-w-32 cursor-pointer items-center justify-between gap-1.5 rounded-control border px-3 text-label disabled:cursor-default disabled:opacity-50",
          count && !open ? "border-brand bg-brand-tint text-brand" : "border-border-surface bg-panel hover:bg-hover",
        )}
      >
        <span className="flex items-center gap-1.5">
          <Icon className="size-4" />
          {label}
        </span>
        <CaretDownIcon className="size-3 text-ink-meta" />
      </button>
      {open && (
        <div role="group" aria-label={name} className="absolute top-10 left-0 z-30 max-h-96 w-max min-w-full overflow-y-auto overscroll-none rounded-card border border-border bg-panel p-1.5 shadow-lift">
          {children(() => setOpen(false))}
        </div>
      )}
    </div>
  );
}

// One option as a row with its box.
function Tick({ option, Icon, values, set, nested }: { option: Option; Icon?: Icon; values: string[]; set: (values: string[]) => void; nested?: boolean }) {
  return (
    <label className={cx(ROW, nested && "pl-7")}>
      <span className="flex min-w-0 items-center gap-2">
        {Icon && <Icon className="size-4 shrink-0" />}
        <span className="truncate">{option.label}</span>
      </span>
      <input type="checkbox" checked={values.includes(option.value)} onChange={() => set(toggled(values, option.value))} className="size-4 shrink-0 accent-brand" />
    </label>
  );
}

// Location's two panels: countries, and the states of the last one ticked that has any. Ticking a country means all of
// it; ticking states narrows it to those.
function Places({ options, values, set }: { options: FilterOptions["locations"]; values: string[]; set: (values: string[]) => void }) {
  const [last, setLast] = useState("");
  const ticks = ticksFrom(values);
  const statesOf = (country: string) => options.filter((o) => isState(o.code) && countryOf(o.code) === country);
  const countries = options.filter((o) => !isState(o.code));
  const shown = [last, ...countries.map((c) => c.code)].find((code) => ticks.includes(code) && statesOf(code).length);
  const tick = (code: string) => {
    if (isState(code)) return set(placesFrom(toggled(ticks, code)));
    if (!ticks.includes(code)) setLast(code);
    set(placesFrom(ticks.includes(code) ? ticks.filter((t) => countryOf(t) !== code) : [...ticks, code]));
  };
  const rows = (places: FilterOptions["locations"]) => places.map((o) => <Tick key={o.code} option={{ value: o.code, label: o.label }} values={ticks} set={() => tick(o.code)} />);
  return (
    <div className="flex gap-2">
      <div className="min-w-44">
        <p className="px-2 py-1 text-note text-ink-meta">Country</p>
        {rows(countries)}
      </div>
      <div className="w-56 border-l border-border pl-2">
        <p className="px-2 py-1 text-note text-ink-meta">State</p>
        {shown ? <div className="max-h-72 overflow-y-auto overscroll-none">{rows(statesOf(shown))}</div> : <p className="px-2 pb-2 text-label text-ink-meta">Tick a country to narrow it by state.</p>}
      </div>
    </div>
  );
}

// A long list found by typing. `typed` are the student's own roles, first in it; `setTyped` lets them add one that no
// option names.
function Searched({ placeholder, empty, options, values, set, typed = [], setTyped }: {
  placeholder: string;
  empty: string;
  options: (Option & { nested?: boolean })[];
  values: string[];
  set: (values: string[]) => void;
  typed?: string[];
  setTyped?: (typed: string[]) => void;
}) {
  const [search, setSearch] = useState("");
  const needle = search.trim().toLowerCase();
  const matching = (label: string) => label.toLowerCase().includes(needle);
  const own = typed.filter(matching);
  const shown = options.filter((o) => matching(o.label));
  const add = setTyped && isRole(search.trim()) && typed.length < CUSTOM_ROLES && ![...options.map((o) => o.label), ...typed].some((l) => l.toLowerCase() === needle);
  return (
    <div className="w-72 max-w-full">
      <label className="mb-1 flex h-9 items-center gap-2 rounded-control border border-border-control px-2.5 text-ink-meta focus-within:border-brand">
        <MagnifyingGlassIcon className="size-4" />
        <input autoFocus value={search} onChange={(e) => setSearch(e.target.value)} placeholder={placeholder} aria-label={placeholder} className="min-w-0 flex-1 bg-transparent text-label text-ink outline-none!" />
      </label>
      <div className="max-h-72 overflow-y-auto overscroll-none">
        {own.map((role) => (
          <Tick key={role} option={{ value: role, label: role }} values={typed} set={(v) => setTyped?.(v)} />
        ))}
        {shown.map((o) => (
          <Tick key={o.value} option={o} nested={o.nested && !needle} values={values} set={set} />
        ))}
        {add && (
          <button className={cx(ROW, "justify-start text-brand-ink")} onClick={() => (setTyped([...typed, search.trim()]), setSearch(""))}>
            <PlusIcon className="size-4 shrink-0" /> Add “{search.trim()}” as your own role
          </button>
        )}
        {!own.length && !shown.length && !add && <p className="px-2 py-2 text-label text-ink-meta">{empty}</p>}
      </div>
    </div>
  );
}

// Every filter, as a draft until Show: its button counts the draft, and closing without it drops it. The website's
// panel (jobs/all-filters.tsx) in its frame (components/all-filters-dialog.tsx), drawn here with plain elements: the
// window has no shadcn. A <dialog>, so Escape closes it and the page behind stays still.
function AllFilters({ app, filters, options, loading, retry, close, apply }: { app: App; filters: Filters; options: FilterOptions; loading: boolean; retry: ReactNode; close: () => void; apply: (filters: Filters) => void }) {
  const [draft, setDraft] = useState(filters);
  const [cleared, setCleared] = useState(0); // the pickers keep what is typed in them: Clear All makes them anew
  const [count, setCount] = useState<{ of: string; jobs: number } | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);
  const pick = (name: FilterName, values: string[]) => setDraft((d) => ({ ...d, [name]: values }));
  // A picked state narrows its country here too, as the row's Location does.
  const places = (draft.location ?? []).filter((p) => isState(p) || !draft.location!.some((q) => q.startsWith(`${p}-`)));
  // The search is the box's, which may have taken its words since the panel opened.
  const ready: Filters = { ...draft, ...(draft.location && { location: places }), q: filters.q ?? [] };
  const of = JSON.stringify(ready);
  // Counted a quarter second after the picks stop changing; the last one asked for wins.
  useEffect(() => {
    let live = true;
    const t = setTimeout(() => {
      app.count_matches?.(JSON.parse(of)).then(
        (got) => live && setCount({ of, jobs: got.jobs }),
        () => {}, // the button then says Show Jobs, with no count
      );
    }, 250);
    return () => ((live = false), clearTimeout(t));
  }, [app, of]);
  const n = count?.of === of ? count.jobs : null;
  const chips = (name: FilterName, list: Option[], icons: Record<string, Glyph> = {}, one = false) =>
    list.map((o) => {
      const values = draft[name] ?? [];
      return (
        <Chip key={o.value} Icon={icons[o.value]} pressed={values.includes(o.value)} press={() => pick(name, one ? (values.includes(o.value) ? [] : [o.value]) : toggled(values, o.value))}>
          {o.label}
        </Chip>
      );
    });
  // Role's picker holds the listed roles and the student's own typed ones, as the website's does (filter-query's
  // roleValues): a typed role is "custom:" and its words, first in the list, and unticking it drops it.
  const typed = draft.custom_role ?? [];
  const roleValues = [...(draft.role ?? []), ...typed.map((r) => CUSTOM + r)];
  const setRoles = (next: string[]) =>
    setDraft((d) => ({ ...d, role: next.filter((v) => !v.startsWith(CUSTOM)), custom_role: next.filter((v) => v.startsWith(CUSTOM)).map((v) => v.slice(CUSTOM.length)) }));
  return (
    <dialog
      ref={dialog}
      aria-labelledby="all-filters-title"
      onClose={close}
      onMouseDown={(e) => e.target === dialog.current && close()}
      className={cx(
        "m-auto max-h-[min(44rem,calc(100dvh-2rem))] w-full max-w-[calc(100%-2rem)] overflow-hidden rounded-shell bg-panel p-4 text-body text-ink shadow-dialog backdrop:bg-ink/32 open:flex open:flex-col open:gap-5 sm:max-w-2xl sm:p-6",
        PHOSPHOR,
      )}
    >
      <div className="flex shrink-0 items-center pr-8">
        <h2 id="all-filters-title" className="text-title leading-tight">
          All Filters
        </h2>
        {/* The dialog's corner Close (shadcn/dialog.tsx, an IconButton in its `row` place): 32px, a 16px cross. First
            in the order, so it takes the focus as the panel opens rather than the Location field. */}
        <button
          type="button"
          aria-label="Close"
          onClick={close}
          className="absolute top-3 right-2 inline-flex size-8 cursor-pointer items-center justify-center rounded-full text-ink transition-[color,background-color,transform] duration-150 ease-out hover:bg-hover hover:text-brand focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none active:scale-90 sm:top-5 sm:right-4"
        >
          <XIcon aria-hidden className="size-4" />
        </button>
      </div>
      {/* overscroll-none: a fling past the end stops here instead of scrolling the page behind. A picker's list
          measures the room it has inside this (data-panel-scroll). */}
      {/* Sized by its content and shrunk to the panel's most (flex-auto, never flex-1): the dialog has no height of its own,
          and WebKit, which draws the app's window, gave a basis-0 body none, so the panel opened as its title and foot
          alone (2026-12-01). Chromium sized it from its content either way. */}
      <ScrollEdges className="-mx-4 -my-1 flex-auto sm:-mx-6">
      <div data-panel-scroll className="flex min-h-0 flex-auto flex-col gap-6 overflow-y-auto overscroll-none px-4 py-1 *:shrink-0 sm:px-6">
        {retry}
        <Section Icon={MapPinIcon} label="Location">
          <Picker
            key={`places-${cleared}`}
            label="Places"
            placeholder="Search a state or country"
            empty={loading ? LOADING : "No place by that name has jobs."}
            options={options.locations.map((o) => ({ value: o.code, label: o.label, nested: isState(o.code) }))}
            values={draft.location ?? []}
            onChange={(v) => pick("location", v)}
          />
        </Section>
        <Section Icon={UserTieIcon} label="Role">
          <Picker
            key={`roles-${cleared}`}
            label="Roles"
            placeholder="Search a role"
            empty={loading ? LOADING : "No role by that name."}
            options={[...typed.map((r) => ({ value: CUSTOM + r, label: r })), ...options.roles]}
            values={roleValues}
            onChange={setRoles}
            create={typed.length < CUSTOM_ROLES ? { label: (t) => `Add “${t}” as your own role`, onCreate: (t) => setRoles([...roleValues, CUSTOM + t]) } : undefined}
          />
        </Section>
        <div className="grid gap-6 sm:grid-cols-2">
          <Section Icon={ClockUserIcon} label="Job Type">
            {chips("job_type", JOB_TYPE)}
          </Section>
          <Section Icon={BuildingOfficeIcon} label="Workplace">
            {chips("work_style", WORKPLACE, STYLE_ICON)}
          </Section>
          <Section Icon={StepsIcon} label="Experience Level">
            {chips("experience", EXPERIENCE, LEVEL_ICON)}
          </Section>
          <Section Icon={ClockIcon} label="Date Posted">
            <Chip pressed={!draft.posted_within?.length} press={() => pick("posted_within", [])}>
              Any Time
            </Chip>
            {chips("posted_within", DATE_POSTED, {}, true)}
          </Section>
        </div>
        <Section Icon={MoneyIcon} label="Salary">
          <Salary key={`pay-${cleared}`} filters={draft} set={setDraft} />
        </Section>
        <div className="grid gap-6 sm:grid-cols-2">
          <Section Icon={CalendarBlankIcon} label="Start Date">
            {options.start_terms.length ? (
              <Picker
                key={`seasons-${cleared}`}
                label="Start Dates"
                placeholder="Search a season"
                empty="No season by that name has jobs."
                options={options.start_terms.map((t) => ({ value: t.value, label: seasonLabel(t.value) }))}
                values={draft.start_term ?? []}
                onChange={(v) => pick("start_term", v)}
              />
            ) : (
              <p className="text-note text-ink-meta">{loading ? LOADING : "No start dates in the feed yet."}</p>
            )}
          </Section>
          <Section Icon={StampIcon} label="Visa">
            {chips("visa", VISA, {}, true)}
          </Section>
        </div>
        {/* Under the rail's Auto Apply glyph, as on the website. One chip: on, only the job postings Auto Apply can
            fill; off, every job posting. */}
        <Section Icon={LightningRoundedIcon} label="Auto Apply">
          {chips("auto_apply", [{ value: "true", label: "Auto Apply Supported" }], {}, true)}
        </Section>
      </div>
      </ScrollEdges>
      {/* The foot: Clear All a ghost button, Show a primary one, both the website's sm size (36px, 13px type). */}
      <div className="flex shrink-0 items-center justify-between gap-3">
        <button type="button" className={cx(BUTTON, "text-brand hover:text-brand-hover")} onClick={() => (setDraft({ ...NO_FILTERS, q: draft.q }), setCleared((c) => c + 1))}>
          Clear All
        </button>
        <button type="button" className={cx(BUTTON, "bg-brand text-on-brand hover:bg-brand-hover focus-visible:ring-offset-2 active:bg-brand-active")} onClick={() => apply(ready)}>
          {n == null ? "Show Jobs" : `Show ${n.toLocaleString("en-US")} ${n === 1 ? "Job" : "Jobs"}`}
        </button>
      </div>
    </dialog>
  );
}

// The website's Button at its sm size (ui/button.tsx): 36px, 8px over and under 13px type and a 1px edge each variant
// colours, pressing in to 98%.
const BUTTON =
  "inline-flex cursor-pointer items-center justify-center gap-2 rounded-control border border-transparent px-3 py-2 text-label font-medium whitespace-nowrap transition-[color,background-color,border-color,transform] duration-150 ease-out focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none active:scale-[0.98]";

// The website draws each Phosphor glyph a touch heavier (globals.css, KAN-365): a 5-unit outline on its 256 grid, about
// a 2px line. The window draws them at Phosphor's own weight, so the panel adds the outline inside itself.
const PHOSPHOR = "[&_svg[viewBox='0_0_256_256']]:stroke-current [&_svg[viewBox='0_0_256_256']]:stroke-5 [&_svg[viewBox='0_0_256_256']]:[stroke-linejoin:round]";

type Glyph = ComponentType<{ className?: string; "aria-hidden"?: boolean }>;

// One field's section (all-filters-dialog.tsx's FilterSection): its glyph and name over its options, set apart from
// the next by space.
function Section({ Icon, label, children }: { Icon: Glyph; label: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="mb-2.5 flex items-center gap-2 text-body font-semibold text-ink">
        <Icon aria-hidden className="size-4 shrink-0 text-ink-meta" />
        {label}
      </h3>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </section>
  );
}

// The website's choice chip (ui/chip.tsx, through filter-controls.tsx's OptionChip): a 36px pill, 13px type and a 14px
// glyph; pressed is the brand's tint. It presses to 96% and its colours ease over 150ms.
const CHIP =
  "inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full border px-3.5 text-label font-medium whitespace-nowrap transition-[background-color,border-color,color,scale] duration-150 ease-out focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none [&_svg]:pointer-events-none [&_svg]:shrink-0";
const CHIP_ON = "border-brand bg-brand-tint text-brand";

function Chip({ pressed, press, Icon, children }: { pressed: boolean; press: () => void; Icon?: Glyph; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={press}
      className={cx(CHIP, "cursor-pointer active:scale-96", pressed ? CHIP_ON : "border-border-surface bg-panel text-ink-muted hover:border-ink-meta hover:text-ink")}
    >
      {Icon && <Icon aria-hidden className="size-3.5" />}
      {children}
    </button>
  );
}

// A typed role's value in Role's picker (the website's filter-query CUSTOM).
const CUSTOM = "custom:";

// The list's tallest (15rem), its shortest before it would rather open upward, and its gap from the field.
const LIST_MAX = 240;
const LIST_MIN = 120;
const LIST_GAP = 8;

type PickOption = Option & { nested?: boolean };

// The website's SearchPicker (filter-controls.tsx): a search field, always shown, that opens a checklist floating
// under it, and what is ticked as chips under the field, each with a cross. The list opens only from the field (a
// press, typing or ArrowDown), stays open while options are ticked, and closes on Escape (which stops there, short of
// closing the panel), on a press outside, or when focus leaves it.
//
// A combobox: focus stays in the field, Up and Down move the active option, Enter ticks it. A press on the field or the
// list keeps focus in the field, so it never blurs the list shut. `create` adds what was typed when no option has that
// name (Role: the student's own role), as the list's last row.
function Picker({ label, placeholder, empty, options, values, onChange, create }: {
  label: string;
  placeholder: string;
  empty: string;
  options: PickOption[];
  values: string[];
  onChange: (values: string[]) => void;
  create?: { label: (typed: string) => string; onCreate: (typed: string) => void };
}) {
  const id = useId();
  const listId = `${id}-list`;
  const optionId = (i: number) => `${id}-option-${i}`;
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [place, setPlace] = useState({ above: false, height: LIST_MAX });

  // Where the list fits: below the field, unless the panel's scroll area has less room there than above it (Start
  // Date sits near the foot), and never taller than the room it has. Measured each time it opens.
  useLayoutEffect(() => {
    if (!open || !root.current) return;
    const area = (root.current.closest("[data-panel-scroll]") ?? document.documentElement).getBoundingClientRect();
    const field = root.current.getBoundingClientRect();
    const below = area.bottom - field.bottom - LIST_GAP;
    const above = field.top - Math.max(area.top, 0) - LIST_GAP;
    const flip = below < LIST_MAX && above > below;
    setPlace({ above: flip, height: Math.max(LIST_MIN, Math.min(LIST_MAX, flip ? above : below)) });
  }, [open]);

  const needle = search.trim().toLowerCase();
  const byValue = new Map(options.map((o) => [o.value, o]));
  const shown = needle ? options.filter((o) => o.label.toLowerCase().includes(needle)) : options;
  const typed = search.trim();
  const canCreate = create != null && isRole(typed) && !options.some((o) => o.label.toLowerCase() === needle);
  const rows = shown.length + (canCreate ? 1 : 0);
  const current = Math.min(active, Math.max(rows - 1, 0));
  const onCreateRow = canCreate && current === shown.length;
  const createTyped = () => (create?.onCreate(typed), setSearch(""), setActive(0));
  const toggle = (value: string) => onChange(toggled(values, value));
  const openList = () => (setOpen(true), input.current?.focus());

  // A press anywhere outside the field and its list closes it.
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => root.current?.contains(e.target as Node) || setOpen(false);
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);

  // Keeps the active option in view as the arrows move it; only when it moves, so a wheel scroll isn't pulled back.
  const activeId = optionId(current);
  useEffect(() => {
    if (open) document.getElementById(activeId)?.scrollIntoView({ block: "nearest" });
  }, [open, activeId]);

  return (
    <div className="flex w-full flex-col gap-2.5">
      <div
        ref={root}
        className="relative"
        onBlur={(e) => !e.currentTarget.contains(e.relatedTarget as Node | null) && setOpen(false)}
        // Escape shuts the list, not the panel around it: preventDefault keeps the <dialog> from closing.
        onKeyDown={(e) => e.key === "Escape" && open && (e.preventDefault(), e.stopPropagation(), setOpen(false))}
      >
        <label htmlFor={id} className="sr-only">
          {placeholder}
        </label>
        {/* Drawn as the website's every field: the control edge, a grey hover that stops at focus, and focus as one
            brand edge. A press on its padding opens the list; a press on the caret opens it or, when open, closes it. */}
        <div
          onPointerDown={(e) => {
            if (e.target === input.current) return;
            e.preventDefault();
            if ((e.target as Element).closest("[data-picker-toggle]") && open) setOpen(false);
            else openList();
          }}
          className="flex h-9 cursor-text items-center gap-2 rounded-control border border-border-control bg-panel px-2.5 transition-colors duration-150 focus-within:border-brand focus-within:ring-1 focus-within:ring-brand hover:not-focus-within:border-ink-meta"
        >
          <MagnifyingGlassIcon aria-hidden className="size-4 shrink-0 text-ink-meta" />
          <input
            ref={input}
            id={id}
            role="combobox"
            aria-expanded={open}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={open && rows > 0 ? optionId(current) : undefined}
            autoComplete="off"
            value={search}
            placeholder={placeholder}
            onChange={(e) => (setSearch(e.target.value), setActive(0), setOpen(true))}
            onClick={() => setOpen(true)}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                if (!open) return setOpen(true);
                setActive(Math.min(Math.max(current + (e.key === "ArrowDown" ? 1 : -1), 0), rows - 1));
              } else if (e.key === "Enter" && open && onCreateRow) {
                e.preventDefault();
                createTyped();
              } else if (e.key === "Enter" && open && shown[current]) {
                e.preventDefault();
                toggle(shown[current].value);
              }
            }}
            className="min-w-0 flex-1 bg-transparent text-body text-ink outline-none! placeholder:text-ink-meta"
          />
          <span data-picker-toggle aria-hidden className="-m-1.5 flex shrink-0 cursor-pointer p-1.5 text-ink-meta transition-colors duration-150 hover:text-ink">
            <CaretDownIcon className={cx("size-4 transition-transform duration-150", open && "rotate-180")} />
          </span>
        </div>
        {open && (
          <div
            id={listId}
            role="listbox"
            aria-multiselectable="true"
            aria-label={label}
            onPointerDown={(e) => e.preventDefault()}
            style={{ maxHeight: place.height }}
            className={cx(
              "absolute inset-x-0 z-20 flex flex-col overflow-y-auto overscroll-none rounded-md bg-panel p-1 shadow-md ring-1 ring-ink/10",
              place.above ? "bottom-full mb-1" : "top-full mt-1",
            )}
          >
            {shown.length === 0 && !canCreate ? (
              <p className="px-2 py-1.5 text-note text-ink-meta">{empty}</p>
            ) : (
              <>
                {shown.map((o, i) => {
                  // Indented under its parent (a state under its country), unless a search has pulled it out of order.
                  const nested = o.nested && !needle;
                  const checked = values.includes(o.value);
                  return (
                    <div
                      key={o.value}
                      id={optionId(i)}
                      role="option"
                      aria-selected={checked}
                      onClick={() => toggle(o.value)}
                      onPointerMove={() => i !== current && setActive(i)}
                      className={cx(
                        "flex w-full cursor-pointer items-center gap-2.5 rounded-md py-1.5 pr-2 text-left text-body",
                        i === current && "bg-hover",
                        nested ? "pl-7" : "pl-2",
                      )}
                    >
                      <span
                        aria-hidden
                        className={cx("flex size-4 shrink-0 items-center justify-center rounded-[4px] border text-on-brand transition-colors", checked ? "border-brand bg-brand" : "border-ink-meta")}
                      >
                        <CheckIcon className={cx("size-3.5", !checked && "opacity-0")} />
                      </span>
                      <span className={cx("min-w-0 flex-1 truncate", !nested && "font-medium")}>{o.label}</span>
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
                    className={cx(
                      "flex w-full cursor-pointer items-center gap-2.5 rounded-md py-1.5 pr-2 pl-2 text-left text-body font-medium text-brand-ink",
                      onCreateRow && "bg-hover",
                      shown.length > 0 && "mt-1 border-t border-border-subtle",
                    )}
                  >
                    <PlusIcon aria-hidden className="size-4 shrink-0" />
                    <span className="min-w-0 flex-1 truncate">{create.label(typed)}</span>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>
      {values.length > 0 && (
        <ul aria-label={`Picked ${label}`} className="flex flex-wrap gap-2">
          {values.map((value) => {
            const name = byValue.get(value)?.label ?? value;
            // The website's RemovableChip: a pressed chip whose cross is the button, named for what it removes.
            return (
              <li key={value}>
                <span className={cx(CHIP, CHIP_ON, "gap-1 pr-1.5")}>
                  {name}
                  <button
                    type="button"
                    aria-label={`Remove ${name}`}
                    onClick={() => toggle(value)}
                    className="flex size-6 cursor-pointer items-center justify-center rounded-full transition-colors duration-150 hover:bg-brand/10 focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none active:scale-90"
                  >
                    <XIcon aria-hidden className="size-3.5" />
                  </button>
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

// Pay as a range in US dollars, by the hour or the year (the website's SalaryPicker): a row of presets for each unit
// fills the minimum and leaves the maximum open; the fields take any figures, and the toggle says what they are per.
function Salary({ filters, set }: { filters: Filters; set: (filters: Filters) => void }) {
  const id = useId();
  const [min, setMin] = useState(filters.min_pay?.[0] ?? "");
  const [max, setMax] = useState(filters.max_pay?.[0] ?? "");
  const [per, setPer] = useState<PayPer>((filters.pay_per?.[0] as PayPer) ?? payUnits(filters.job_type ?? [])[0]);
  const units = payUnits(filters.job_type ?? []);
  const change = (low: string, high: string, unit: PayPer) => {
    setMin(low), setMax(high), setPer(unit);
    set(withPay(filters, payTyped(low), payTyped(high), unit));
  };
  // A dollar figure: "$" before it and its unit after, inside one field, so it reads as "$ 30 /hr".
  const field = (label: string, value: string, type: (text: string) => void, example: string) => (
    <div className="flex h-9 w-36 items-center gap-1 rounded-md border border-border px-2.5 text-body focus-within:ring-2 focus-within:ring-brand">
      <label htmlFor={`${id}-${label}`} className="sr-only">
        {label}
      </label>
      <span aria-hidden className="text-ink-meta">
        $
      </span>
      <input
        id={`${id}-${label}`}
        type="number"
        inputMode="decimal"
        min={1}
        value={value}
        placeholder={example}
        onChange={(e) => type(e.target.value)}
        className="min-w-0 flex-1 [appearance:textfield] bg-transparent text-ink tabular-nums outline-none! placeholder:text-ink-meta [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
      />
      <span aria-hidden className="text-note text-ink-meta">
        {per === "hour" ? "/hr" : "/yr"}
      </span>
    </div>
  );
  return (
    <div className="flex w-full flex-col gap-3">
      {units.map((unit) => (
        <div key={unit} className="flex flex-wrap items-center gap-2">
          {units.length > 1 && <span className="w-14 text-note text-ink-meta">{unit === "hour" ? "Hourly" : "Yearly"}</span>}
          {PAY[unit].map((o) => {
            const pressed = min === o.value && !max && per === unit;
            return (
              <Chip key={o.value} pressed={pressed} press={() => change(pressed ? "" : o.value, "", unit)}>
                {o.label}
              </Chip>
            );
          })}
        </div>
      ))}
      <div className="flex flex-wrap items-center gap-2">
        {field("Minimum Pay", min, (text) => change(text, max, per), per === "hour" ? "30" : "80000")}
        <span aria-hidden className="text-ink-meta">
          –
        </span>
        {field("Maximum Pay", max, (text) => change(min, text, per), per === "hour" ? "50" : "120000")}
        {/* The figures stay; only what they are per changes. */}
        <Segmented
          label="Pay Unit"
          options={[
            { value: "hour", label: "/hr", name: "Per hour" },
            { value: "year", label: "/yr", name: "Per year" },
          ]}
          value={per}
          pick={(unit) => change(min, max, unit as PayPer)}
        />
      </div>
    </div>
  );
}

// The website's SegmentedToggle at its sm size (ui/segmented-control.tsx): a 36px grey track and a white thumb that
// slides to the choice. One stop in the Tab order; Left and Right move between the options, as Base UI's group does.
// An option drawn as a glyph alone (`label` not a string) is named by `name`, which is its tooltip too, as the
// website's glyph options are (Find jobs' Card View and Split View).
export function Segmented({ label, options, value, pick }: { label: string; options: { value: string; label: ReactNode; name: string }[]; value: string; pick: (value: string) => void }) {
  const at = options.findIndex((o) => o.value === value);
  return (
    <div
      role="group"
      aria-label={label}
      className="relative isolate grid w-fit auto-cols-fr grid-flow-col rounded-full bg-ink/5 p-0.5 inset-ring inset-ring-border-surface"
      onKeyDown={(e) => {
        if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
        e.preventDefault();
        const buttons = [...e.currentTarget.querySelectorAll("button")];
        const from = buttons.indexOf(document.activeElement as HTMLButtonElement);
        buttons[(from + (e.key === "ArrowRight" ? 1 : -1) + buttons.length) % buttons.length]?.focus();
      }}
    >
      <span
        aria-hidden
        style={{ width: `calc((100% - 4px) / ${options.length})`, transform: `translateX(${Math.max(at, 0) * 100}%)`, opacity: at < 0 ? 0 : 1 }}
        className="pointer-events-none absolute inset-y-0.5 left-0.5 rounded-full bg-panel shadow-[0_1px_2px_rgb(18_26_40/0.08),0_2px_8px_rgb(18_26_40/0.08)] transition-[transform,opacity] duration-300 ease-glide"
      />
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={o.value === value}
          aria-label={o.name}
          title={typeof o.label === "string" ? undefined : o.name}
          tabIndex={o.value === value || at < 0 ? 0 : -1}
          onClick={() => o.value !== value && pick(o.value)}
          className={cx(
            "relative z-10 flex h-8 cursor-pointer items-center justify-center gap-1.5 rounded-full text-note font-medium whitespace-nowrap transition-[color,transform] duration-200 ease-glide select-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none active:scale-[0.96]",
            typeof o.label === "string" ? "px-3" : "px-2",
            o.value === value ? "text-ink" : "text-ink-meta hover:text-ink",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

// Glyphs Phosphor lacks, as the website draws them (custom-icons.tsx) on a 24 grid at its regular stroke of 2. Copied:
// change them with the website's.
function CustomGlyph({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <svg aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className={className}>
      {children}
    </svg>
  );
}

// Auto Apply's mark: Phosphor's Lightning has sharp tips, and this bolt rounds them (app.tsx draws the rail's copy).
function LightningRoundedIcon({ className }: { className?: string }) {
  return (
    <CustomGlyph className={className}>
      <path d="M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z" />
    </CustomGlyph>
  );
}

// A role, the job a person does (the website's RoleIcon): someone in a suit and tie.
function UserTieIcon({ className }: { className?: string }) {
  return (
    <CustomGlyph className={className}>
      <circle cx="12" cy="5.5" r="3.25" />
      <path d="M4 22v-1.5a7 7 0 0 1 7-7h2a7 7 0 0 1 7 7V22" />
      <path d="M10.5 13.5h3l-.75 2.25h-1.5z" />
      <path d="M11.25 15.75 9.5 19.75 12 22l2.5-2.25-1.75-4z" />
    </CustomGlyph>
  );
}

// The website's filter glyph (components/icons.tsx's FilterIcon, after Notion's): three centred lines, each a quarter
// shorter than the one above. Copied: change it with the website's.
function FilterLinesIcon() {
  return (
    <svg aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" className="size-4">
      <line x1="3" y1="7" x2="21" y2="7" />
      <line x1="5.25" y1="12" x2="18.75" y2="12" />
      <line x1="7.5" y1="17" x2="16.5" y2="17" />
    </svg>
  );
}
