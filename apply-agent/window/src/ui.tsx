// The window's small parts, styled as WorkIt's (frontend/src/components/ui).
import { ArrowSquareOutIcon, CaretDownIcon, GoogleChromeLogoIcon, KeyIcon } from "@phosphor-icons/react";
import { useEffect, useState, type ButtonHTMLAttributes, type RefObject, type SelectHTMLAttributes } from "react";

import { buttonClasses } from "../../../frontend/src/shared-ui/button.tsx";
import { cn } from "../../../frontend/src/shared-ui/cn.ts";
import { Notice } from "../../../frontend/src/shared-ui/notice.tsx";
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

// Google Chrome is missing (view.chromeMissing): the one thing a run can't go without, so the page asks for it in the
// website's notice (frontend/src/shared-ui/notice.tsx) with where to get it, a bordered button since it goes somewhere
// new. Download Chrome opens Google's page in the student's own browser (pywebview opens a target=_blank there).
export function ChromeNotice({ line, className }: { line: string; className?: string }) {
  return (
    <Notice
      Icon={GoogleChromeLogoIcon}
      className={className}
      actions={
        <a href={CHROME_DOWNLOAD} target="_blank" rel="noreferrer noopener" className={buttonClasses({ variant: "secondary", size: "sm" })}>
          Download Chrome
          <ArrowSquareOutIcon aria-hidden className="size-3.5" />
        </a>
      }
    >
      {line}
    </Notice>
  );
}

// No run starts without the general job-site password (view.ts's passwordMissing): `set` opens its field. The words alone
// named a tab and a part, and a student had to look for them (KAN-860).
export function PasswordNotice({ line, set, className }: { line: string; set?: () => void; className?: string }) {
  return (
    <Notice
      Icon={KeyIcon}
      className={className}
      actions={
        set && (
          <button type="button" onClick={set} className={buttonClasses({ variant: "secondary", size: "sm" })}>
            Set Password
          </button>
        )
      }
    >
      {line}
    </Notice>
  );
}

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

// A tile's size and its initial's: a Find jobs card's, a Split View card's and job page's, a to-do card's, a row's,
// a waiting job's; `xs` the small logo beside a company's name on a Queue card (the website's resume cards' 20px,
// resume-row.tsx).
const SIZES = { "2xl": "size-20 text-heading", xl: "size-10 text-label", lg: "size-9 text-body", md: "size-8 text-label", sm: "size-7 text-note", xs: "size-5 text-[9px]" };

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
