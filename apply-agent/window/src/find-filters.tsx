// Find jobs' filter row and All Filters panel, as the website's Jobs page draws them (frontend/src/app/(seeker)/jobs:
// filters.tsx, all-filters.tsx): Sort, Location, Role, Workplace and Job Type in the row, every filter in the panel.
import {
  ArrowsDownUpIcon,
  ArrowsLeftRightIcon,
  BackpackIcon,
  BuildingOfficeIcon,
  CalendarBlankIcon,
  CaretDownIcon,
  CheckIcon,
  ClockIcon,
  ClockUserIcon,
  LaptopIcon,
  LightningIcon,
  MagnifyingGlassIcon,
  MapPinIcon,
  MoneyIcon,
  PlusIcon,
  SealCheckIcon,
  SlidersHorizontalIcon,
  StampIcon,
  StepsIcon,
  UserIcon,
  XIcon,
  type Icon,
} from "@phosphor-icons/react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";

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
import { Button, GLYPH, cx, useDismiss } from "./ui.tsx";

export const STYLE_ICON: Record<string, Icon> = { onsite: BuildingOfficeIcon, hybrid: ArrowsLeftRightIcon, remote: LaptopIcon };
const LEVEL_ICON: Record<string, Icon> = { new_grad: BackpackIcon, experienced: SealCheckIcon };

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
      <Facet label="Role" Icon={UserIcon} count={(filters.role?.length ?? 0) + (filters.custom_role?.length ?? 0)} disabled={!options.roles.length && !filters.custom_role?.length && !failed} className={STEPS.role}>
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
// longer label moves them. The smallest window (900px) shows all four.
const STEPS = {
  location: "hidden @min-[26.5rem]:block",
  role: "hidden @min-[35rem]:block",
  workplace: "hidden @min-[44rem]:block",
  jobType: "hidden @min-[52.5rem]:block",
};

export const ROW = "flex w-full cursor-pointer items-center justify-between gap-3 rounded-control px-2 py-2 text-left hover:bg-hover";

// A filter's button and the list it opens: a press outside or Escape closes it. A closed one with a pick takes the
// brand tint. Applied's Sort is one too (tracker.tsx), so the two pages' Sorts are the same control.
export function Facet({ label, name = label, Icon, count = 0, disabled, className, children }: { label: string; name?: string; Icon: Icon; count?: number; disabled?: boolean; className?: string; children: (close: () => void) => ReactNode }) {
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

// Every filter, as a draft until Show: its button counts the draft, and closing without it drops it. A <dialog>, so
// Escape closes it and the page behind stays still.
function AllFilters({ app, filters, options, loading, retry, close, apply }: { app: App; filters: Filters; options: FilterOptions; loading: boolean; retry: ReactNode; close: () => void; apply: (filters: Filters) => void }) {
  const [draft, setDraft] = useState(filters);
  const [cleared, setCleared] = useState(0); // the salary boxes keep what is typed in them: Clear All makes them anew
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
  const chips = (name: FilterName, list: Option[], icons: Record<string, Icon> = {}, one = false) =>
    list.map((o) => {
      const values = draft[name] ?? [];
      return (
        <Chip key={o.value} Icon={icons[o.value]} pressed={values.includes(o.value)} press={() => pick(name, one ? (values.includes(o.value) ? [] : [o.value]) : toggled(values, o.value))}>
          {o.label}
        </Chip>
      );
    });
  return (
    <dialog
      ref={dialog}
      aria-label="All Filters"
      onClose={close}
      onMouseDown={(e) => e.target === dialog.current && close()}
      className="m-auto max-h-[min(44rem,calc(100dvh-2rem))] w-[min(42rem,calc(100%-2rem))] rounded-card bg-panel p-0 text-ink shadow-lift backdrop:bg-ink/40 open:flex open:flex-col"
    >
      <div className="flex items-center justify-between border-b border-border px-5 py-3.5">
        <h2 className="text-subtitle">All Filters</h2>
        <button aria-label="Close" className={cx(GLYPH, "-mr-1.5")} onClick={close}>
          <XIcon className="size-4" />
        </button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-none px-5">
        {retry}
        <Section Icon={MapPinIcon} label="Location" first>
          <Picker
            placeholder="Search a state or country"
            empty={loading ? LOADING : "No place by that name has jobs."}
            options={options.locations.map((o) => ({ value: o.code, label: o.label, nested: isState(o.code) }))}
            values={draft.location ?? []}
            set={(v) => pick("location", v)}
          />
        </Section>
        <Section Icon={UserIcon} label="Role">
          <Picker
            placeholder="Search a role"
            empty={loading ? LOADING : "No role by that name."}
            options={options.roles}
            values={draft.role ?? []}
            set={(v) => pick("role", v)}
            typed={draft.custom_role ?? []}
            setTyped={(v) => pick("custom_role", v)}
          />
        </Section>
        <div className="grid grid-cols-2 gap-x-6">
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
          <Salary key={cleared} filters={draft} set={setDraft} />
        </Section>
        <div className="grid grid-cols-2 gap-x-6">
          <Section Icon={CalendarBlankIcon} label="Start Date">
            {options.start_terms.length ? (
              <Picker
                placeholder="Search a season"
                empty="No season by that name has jobs."
                options={options.start_terms.map((t) => ({ value: t.value, label: seasonLabel(t.value) }))}
                values={draft.start_term ?? []}
                set={(v) => pick("start_term", v)}
              />
            ) : (
              <p className="text-note text-ink-meta">{loading ? LOADING : "No start dates in the feed yet."}</p>
            )}
          </Section>
          <Section Icon={StampIcon} label="Visa">
            {chips("visa", VISA)}
          </Section>
        </div>
        <Section Icon={LightningIcon} label="Auto Apply">
          {chips("auto_apply", [{ value: "true", label: "Auto Apply Supported" }])}
        </Section>
      </div>
      <div className="flex items-center justify-between gap-3 border-t border-border px-5 py-3">
        <Button tone="quiet" onClick={() => (setDraft({ ...NO_FILTERS, q: draft.q }), setCleared((c) => c + 1))}>
          Clear All
        </Button>
        <Button tone="primary" onClick={() => apply(ready)}>
          {n == null ? "Show Jobs" : `Show ${n.toLocaleString("en-US")} ${n === 1 ? "Job" : "Jobs"}`}
        </Button>
      </div>
    </dialog>
  );
}

function Section({ Icon, label, first, children }: { Icon: Icon; label: string; first?: boolean; children: ReactNode }) {
  return (
    <section className={cx("py-4", !first && "border-t border-border")}>
      <h3 className="mb-2.5 flex items-center gap-2 font-semibold">
        <Icon className="size-4 text-ink-meta" />
        {label}
      </h3>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </section>
  );
}

function Chip({ pressed, press, Icon, children }: { pressed: boolean; press: () => void; Icon?: Icon; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={press}
      className={cx(
        "flex h-9 cursor-pointer items-center gap-1.5 rounded-full border px-3.5 text-label",
        pressed ? "border-brand bg-brand-tint text-brand" : "border-border-surface bg-panel text-ink-muted hover:border-ink-meta hover:text-ink",
      )}
    >
      {Icon && <Icon className="size-3.5" />}
      {children}
    </button>
  );
}

// A search that opens its list under it, and what is picked as chips below, each with a cross. The list is in the
// panel's flow, so none of it is cut off.
function Picker(props: Parameters<typeof Searched>[0]) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useDismiss(open, () => setOpen(false), [root]);
  const { options, values, set, typed = [], setTyped, placeholder } = props;
  const name = (value: string) => options.find((o) => o.value === value)?.label ?? value;
  const picked = [...typed.map((role) => ({ label: role, off: () => setTyped?.(typed.filter((r) => r !== role)) })), ...values.map((v) => ({ label: name(v), off: () => set(values.filter((x) => x !== v)) }))];
  return (
    <div
      ref={root}
      className="flex w-full flex-col gap-2.5"
      // Escape shuts the list, not the panel around it.
      onKeyDown={(e) => e.key === "Escape" && open && (e.preventDefault(), e.stopPropagation(), setOpen(false))}
    >
      {open ? (
        <Searched {...props} />
      ) : (
        <button type="button" onClick={() => setOpen(true)} className="flex h-9 cursor-text items-center gap-2 rounded-control border border-border-control px-2.5 text-label text-ink-meta hover:border-ink-meta">
          <MagnifyingGlassIcon className="size-4" />
          {placeholder}
          <CaretDownIcon className="ml-auto size-3" />
        </button>
      )}
      {picked.length > 0 && (
        <ul aria-label={`Picked: ${placeholder}`} className="flex flex-wrap gap-2">
          {picked.map((p) => (
            <li key={p.label} className="flex h-9 items-center gap-1 rounded-full border border-brand bg-brand-tint pr-1.5 pl-3.5 text-label text-brand">
              {p.label}
              <button type="button" aria-label={`Remove ${p.label}`} className="grid size-6 cursor-pointer place-items-center rounded-full hover:bg-brand-pale" onClick={p.off}>
                <XIcon className="size-3.5" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// Pay as a range in US dollars, by the hour or the year: presets fill the minimum, the boxes take any figures.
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
  const box = (label: string, value: string, type: (text: string) => void, example: string) => (
    <span className="flex h-9 w-36 items-center gap-1 rounded-control border border-border-control px-2.5 focus-within:border-brand">
      <label htmlFor={`${id}-${label}`} className="sr-only">
        {label}
      </label>
      <span className="text-ink-meta">$</span>
      <input id={`${id}-${label}`} inputMode="decimal" value={value} placeholder={example} onChange={(e) => type(e.target.value)} className="min-w-0 flex-1 bg-transparent outline-none!" />
      <span className="text-ink-meta">/{per === "hour" ? "hr" : "yr"}</span>
    </span>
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
        {box("Minimum Pay", min, (text) => change(text, max, per), per === "hour" ? "30" : "80000")}
        <span className="text-ink-meta">–</span>
        {box("Maximum Pay", max, (text) => change(min, text, per), per === "hour" ? "50" : "120000")}
        {(["hour", "year"] as const).map((unit) => (
          <Chip key={unit} pressed={per === unit} press={() => change(min, max, unit)}>
            {unit === "hour" ? "/hr" : "/yr"}
          </Chip>
        ))}
      </div>
    </div>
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
