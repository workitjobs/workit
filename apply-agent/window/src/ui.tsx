// The window's small parts, styled as WorkIt's (frontend/src/components/ui).
import { ArrowSquareOutIcon, CaretDownIcon, DotsThreeIcon, GoogleChromeLogoIcon, type Icon } from "@phosphor-icons/react";
import { useEffect, useRef, useState, type ButtonHTMLAttributes, type ComponentType, type KeyboardEvent as KeyEvent, type ReactNode, type RefObject, type SelectHTMLAttributes } from "react";

import { cn } from "../../../frontend/src/shared-ui/cn.ts";
import { logoSources, type LogoFields } from "./logo.ts";
import { CHROME_DOWNLOAD, shortcut } from "./view.ts";

// The website's class helper (frontend/src/shared-ui/cn.ts, KAN-944): it joins classes and lets a later one win over
// an earlier one of the same kind, with WorkIt's own type, radius and shadow names known. It only joined them until
// 2026-12-01, so a caller's class beside a part's own both stayed, and the stylesheet's order picked the winner.
const cx = cn;

type Look = { tone?: "primary" | "secondary" | "quiet" | "link" | "danger"; size?: "sm" | "md" | "lg" };
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & Look;

// `sm` is a row's own button. `link` reads as a link, with a button's room to press.
export function Button({ tone, size, className, ...props }: ButtonProps) {
  return <button {...props} className={buttonLook({ tone, size }, className)} />;
}

// A button's look, for a link that leaves the window drawn as a button.
export function buttonLook({ tone = "secondary", size = "md" }: Look, className?: string) {
  return cx(
    "inline-flex cursor-pointer items-center justify-center gap-2 rounded-control font-medium whitespace-nowrap transition active:scale-98 disabled:cursor-default disabled:opacity-50",
    size === "lg" ? "h-11 px-5 text-body" : size === "sm" ? "h-8 px-3 text-label" : "h-9 px-4",
    tone === "primary" && "bg-brand font-semibold text-on-brand hover:bg-brand-hover active:bg-brand-active",
    tone === "secondary" && "border border-border-surface bg-panel text-ink hover:bg-hover",
    tone === "quiet" && "text-ink-meta hover:bg-hover hover:text-ink",
    tone === "link" && "text-brand-ink hover:bg-brand-tint",
    tone === "danger" && "bg-danger font-semibold text-on-brand hover:bg-danger/90",
    className,
  );
}

// The website's notice (components/ui/notice.tsx): something waits on the student, in one amber band, a glyph, one
// sentence and the actions that settle it. Every warning line on Auto Apply is one, so they never come in two looks.
// `alert` for news that interrupts (a run that didn't start), else a status. Copied: change it with the website's.
export function Notice({ Icon, children, actions, alert, className }: { Icon: Icon; children: ReactNode; actions?: ReactNode; alert?: boolean; className?: string }) {
  return (
    <div role={alert ? "alert" : "status"} className={cx("flex flex-wrap items-center gap-x-3 gap-y-2 rounded-card border border-warning/25 bg-warning-tint/60 px-4 py-2.5", className)}>
      <Icon aria-hidden className="size-4 shrink-0 text-warning" />
      <p className="min-w-0 flex-1 basis-60 text-ink">{children}</p>
      {actions && <div className="flex shrink-0 items-center gap-4">{actions}</div>}
    </div>
  );
}

// Google Chrome is missing (view.chromeMissing): the one thing a run can't go without, so the page asks for it in a
// notice with where to get it. Download Chrome opens Google's page in the student's own browser (pywebview opens a
// target=_blank there).
export function ChromeNotice({ line, className }: { line: string; className?: string }) {
  return (
    <Notice
      alert
      Icon={GoogleChromeLogoIcon}
      className={className}
      actions={
        <a href={CHROME_DOWNLOAD} target="_blank" rel="noreferrer noopener" className={buttonLook({ size: "sm" })}>
          Download Chrome
          <ArrowSquareOutIcon aria-hidden className="size-3.5" />
        </a>
      }
    >
      {line}
    </Notice>
  );
}

// The website's empty state (components/ui/empty-state.tsx): what a page shows in place of content it doesn't have,
// with what fills it and the one way on. A card, a glyph on the brand's tint, a Title Case title, one line.
export function EmptyState({ Icon, title, children, action, className }: { Icon: Icon | ComponentType<{ className?: string }>; title: string; children?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div role="status" className={cx("flex flex-col items-center rounded-card border border-border-surface bg-panel px-6 py-10 text-center", className)}>
      <span className="grid size-10 place-items-center rounded-control bg-brand-tint text-brand">
        <Icon aria-hidden className="size-5" />
      </span>
      <h2 className="mt-3 max-w-full text-subtitle break-words text-ink">{title}</h2>
      {children && <p className="mt-1 max-w-md text-ink-meta">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

// The website's tabs (components/ui/tabs.tsx, `TabButtons`, ruled): text over a rule, the open one semibold in brand
// on a 3px brand underline, the rest grey with a grey underline under the pointer. Each label keeps its semibold
// width in an invisible copy, so a tab never shifts the row as it opens. The arrows move between them.
export function Tabs<V extends string>({ label, options, value, onChange, className }: { label: string; options: { value: V; label: string }[]; value: V; onChange: (value: V) => void; className?: string }) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className={cx("flex items-center gap-7 border-b border-border-subtle", className)}
      onKeyDown={(e) => {
        const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!step) return;
        e.preventDefault();
        const at = options.findIndex((o) => o.value === value);
        const next = options[(at + step + options.length) % options.length];
        onChange(next.value);
        const row = e.currentTarget;
        requestAnimationFrame(() => row.querySelector<HTMLElement>(`[data-tab="${next.value}"]`)?.focus());
      }}
    >
      {options.map((o) => {
        const open = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="tab"
            data-tab={o.value}
            aria-selected={open}
            tabIndex={open ? 0 : -1}
            onClick={() => onChange(o.value)}
            className={cx(
              "relative -mb-px cursor-pointer rounded-xs py-2 text-subtitle whitespace-nowrap transition-colors duration-150 before:absolute before:inset-x-0 before:bottom-0 before:h-[3px] before:rounded-full before:transition-colors before:duration-150",
              open ? "font-semibold text-brand before:bg-brand" : "font-medium text-ink-meta before:bg-transparent hover:text-ink hover:before:bg-border-strong",
            )}
          >
            <span className="grid">
              <span aria-hidden className="invisible col-start-1 row-start-1 font-semibold">
                {o.label}
              </span>
              <span className="col-start-1 row-start-1 text-center">{o.label}</span>
            </span>
          </button>
        );
      })}
    </div>
  );
}

// The website's view switch (components/ui/segmented-control.tsx, `SegmentedToggle` at `sm`, with views.tsx's glyphs):
// a grey track and a white thumb that slides to the view picked. Each option is a glyph, named by its label.
export function ViewToggle<V extends string>({ label, options, value, onChange }: { label: string; options: { value: V; label: string; Icon: Icon }[]; value: V; onChange: (value: V) => void }) {
  const at = Math.max(0, options.findIndex((o) => o.value === value));
  return (
    <div role="group" aria-label={label} className="relative isolate grid w-fit shrink-0 auto-cols-fr grid-flow-col rounded-full bg-ink/5 p-0.5 inset-ring inset-ring-border-surface">
      <span
        aria-hidden
        style={{ width: `calc((100% - 4px) / ${options.length})`, transform: `translateX(${at * 100}%)` }}
        className="pointer-events-none absolute inset-y-0.5 left-0.5 rounded-full bg-panel shadow-[0_1px_2px_rgb(18_26_40/0.08),0_2px_8px_rgb(18_26_40/0.08)] transition-transform duration-300 ease-glide"
      />
      {options.map(({ value: v, label: name, Icon: Glyph }) => (
        <button
          key={v}
          type="button"
          aria-label={name}
          aria-pressed={v === value}
          title={name}
          onClick={() => onChange(v)}
          className={cx("relative z-10 flex h-8 cursor-pointer items-center justify-center rounded-full px-2.5 transition-[color,transform] duration-200 ease-glide active:scale-[0.96]", v === value ? "text-ink" : "text-ink-meta hover:text-ink")}
        >
          <Glyph aria-hidden className="size-4" />
        </button>
      ))}
    </div>
  );
}

// A row's ⋯ and its menu, as the Tracker's (tracker.tsx's Menu, copied: that file is another page's): a press outside
// or Escape closes it, the arrows move through its items, and Tab leaves it. Items take `MENU_ITEM`.
export function RowMenu({ label, children }: { label: string; children: (close: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [root], button);
  const items = () => [...root.current!.querySelectorAll<HTMLElement>("[role=menuitem]")];
  useEffect(() => void (open && items()[0]?.focus()), [open]);
  const keys = (e: KeyEvent<HTMLDivElement>) => {
    if (e.key === "Tab") setOpen(false);
    const step = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
    if (!open || !step) return;
    e.preventDefault();
    const all = items();
    const at = all.indexOf(document.activeElement as HTMLElement);
    all[at < 0 ? (step > 0 ? 0 : all.length - 1) : (at + step + all.length) % all.length]?.focus();
  };
  return (
    <div ref={root} className="relative inline-block" onKeyDown={keys}>
      <button ref={button} type="button" aria-label={label} aria-haspopup="menu" aria-expanded={open} className={GLYPH} onClick={() => setOpen(!open)}>
        <DotsThreeIcon weight="bold" className="size-5" />
      </button>
      {open && (
        <div role="menu" aria-label={label} className="absolute top-full right-0 z-30 mt-1 w-56 rounded-card border border-border bg-panel p-1 text-left shadow-lift">
          {children(() => setOpen(false))}
        </div>
      )}
    </div>
  );
}

export const MENU_ITEM = "flex w-full cursor-pointer items-center gap-2.5 rounded-control px-2 py-2 text-left text-body hover:bg-hover focus-visible:bg-hover focus-visible:outline-none";

// A glyph to press, such as a close: a circle big enough to hit.
export const GLYPH = "grid size-8 shrink-0 cursor-pointer place-items-center rounded-full text-ink-meta transition hover:bg-hover hover:text-ink active:scale-90";

// A list to pick one from, drawn as Find jobs' filters are: the system's own arrow replaced by theirs. `className` is its
// height and text, whole: the top bar's is larger.
export function Select({ className = "h-9 text-label", ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <span className="relative inline-grid">
      <select {...props} className={cx("cursor-pointer appearance-none rounded-control border border-border-surface bg-panel pr-8 pl-3 hover:bg-hover", className)} />
      <CaretDownIcon aria-hidden className="pointer-events-none absolute top-1/2 right-3 size-3 -translate-y-1/2 text-ink-meta" />
    </span>
  );
}

// A company's tile: its initial on its own soft colour, so rows are told apart at a glance. The website's tints and
// their inks (theme.css), as class pairs Tailwind can see.
const TINTS = [
  "bg-brand-tint text-brand-ink",
  "bg-positive-tint text-positive-ink",
  "bg-warning-tint text-warning-deep",
  "bg-advanced-tint text-advanced",
  "bg-updates-tint text-updates-ink",
  "bg-inert-tint text-ink-meta",
];

// A tile's size and its initial's: a Find jobs card's, a to-do card's, a row's, a waiting job's.
const SIZES = { "2xl": "size-20 text-heading", lg: "size-9 text-body", md: "size-8 text-label", sm: "size-7 text-note" };

// A logo this close to square is a mark that fills the tile; a wider one is a wordmark, fitted on white.
const SQUARE = { min: 0.8, max: 1.25 };

// The company's real logo, as the website's CompanyLogo draws it: the first source that loads (logo.ts), with the
// initials under it until it shows. A source that fails moves on to the next, then to the initials alone, so a
// broken image never shows. Brandfetch's client id is put in at build time (vite.config.ts).
// `square`: a table row's, which the website draws with 4px corners (CompanyLogo's `rounded`).
export function Logo({ company, src = {}, size = "lg", square: corner = false }: { company: string; src?: LogoFields; size?: keyof typeof SIZES; square?: boolean }) {
  const sources = logoSources(src, __BRANDFETCH_CLIENT_ID__);
  const key = sources.join(" ");
  // Kept against the list they were for, so a tile reused for another company starts again.
  const [failed, setFailed] = useState({ key, count: 0 });
  const [shape, setShape] = useState<{ url: string; square: boolean } | null>(null);
  const url = sources[failed.key === key ? failed.count : 0];
  const square = url && shape?.url === url ? shape.square : null;
  const sum = [...company].reduce((n, c) => n + c.charCodeAt(0), 0);
  return (
    <span
      aria-hidden
      className={cx(
        "relative grid shrink-0 place-items-center overflow-hidden font-semibold",
        corner ? "rounded" : "rounded-control",
        SIZES[size],
        square == null ? TINTS[sum % TINTS.length] : "bg-panel",
      )}
    >
      {square == null && company.charAt(0).toUpperCase()}
      {url && (
        <img
          key={url}
          src={url}
          alt=""
          className={cx(
            "absolute inset-0 size-full",
            corner ? "rounded" : "rounded-control",
            square ? "object-cover" : "border border-border object-contain p-[10%]",
            square == null && "opacity-0",
          )}
          onLoad={(e) => {
            const ratio = e.currentTarget.naturalWidth / e.currentTarget.naturalHeight;
            setShape({ url, square: ratio >= SQUARE.min && ratio <= SQUARE.max });
          }}
          onError={() => setFailed((was) => ({ key, count: (was.key === key ? was.count : 0) + 1 }))}
        />
      )}
    </span>
  );
}

// What a key pressed means on the to-do card, read from where the focus is (view.shortcut).
export function pressed(e: KeyboardEvent, options: number) {
  if (document.querySelector("[aria-modal]")) return null; // a form is open over the card (live.tsx): no key is the card's
  const at = e.target instanceof HTMLElement ? e.target : document.body;
  const mods = e.metaKey || e.ctrlKey || e.altKey;
  return shortcut({ key: e.key, tag: at.tagName, type: (at as HTMLInputElement).type, editable: at.isContentEditable, mods }, options);
}

// The time now, again each 30 s, so each "12 min" on the page keeps counting.
export function useNow(): number {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(t);
  }, []);
  return now;
}

// An open panel closes at a click outside it (`inside`), once the click is done: closed as the mouse went down, it took
// the row or chip being pressed from under it. By the click's own path, since what was pressed may have left the page
// by then, and before any of the page's own handlers, since a card's link stops its click there. With its `button`, on
// Escape too, which goes back there.
export function useDismiss(open: boolean, close: () => void, inside: RefObject<HTMLElement | null>[], button?: RefObject<HTMLElement | null>) {
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => inside.some((r) => r.current && e.composedPath().includes(r.current)) || close();
    const escape = (e: globalThis.KeyboardEvent) => button && e.key === "Escape" && (close(), button.current?.focus());
    document.addEventListener("click", away, true);
    document.addEventListener("keydown", escape);
    return () => (document.removeEventListener("click", away, true), document.removeEventListener("keydown", escape));
  }, [open]);
}

export { cx };
