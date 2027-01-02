// The frame every screen before the Apply window draws (KAN-934): the connect screen (sign-in.tsx) and first run
// (first-run.tsx). Its look is the website's auth screens', copied: change the two together.
import { ArrowRightIcon, ArrowUpRightIcon } from "@phosphor-icons/react";

import { WorkItLogo } from "./workit-logo.tsx";

// The marketing site's primary button, as the app's window draws it: violet, an arrow on a small white tile at 16%,
// whose arrow leaves as a second comes in on hover (`up`: up and to the right, for a button that opens the browser;
// else to the right). Transform only; still with reduced motion. The one main action of a frame screen.
export function ArrowButton({ up = false, children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { up?: boolean }) {
  const Arrow = up ? ArrowUpRightIcon : ArrowRightIcon;
  const leave = up
    ? "group-hover:translate-x-[200%] group-hover:-translate-y-[200%] group-focus-visible:translate-x-[200%] group-focus-visible:-translate-y-[200%]"
    : "group-hover:translate-x-[200%] group-focus-visible:translate-x-[200%]";
  const enter = up ? "-translate-x-[200%] translate-y-[200%]" : "-translate-x-[200%]";
  const arrow = "[grid-area:1/1] size-[14px] transition-transform duration-350 ease-[cubic-bezier(0.2,0.8,0.2,1)] motion-reduce:transition-none";
  return (
    <button
      {...props}
      className="group inline-flex h-[48px] w-full cursor-pointer items-center justify-center gap-[8px] rounded-[8px] bg-brand pr-[10px] pl-[14px] text-[16px] font-semibold whitespace-nowrap text-on-brand shadow-[inset_0_1px_0_rgb(255_255_255/0.16),0_1px_2px_rgb(15_23_42/0.2)] transition hover:bg-brand-hover active:scale-98 disabled:cursor-default disabled:opacity-60 min-[360px]:pl-[24px]"
    >
      {children}
      <span aria-hidden className="grid size-[28px] place-items-center overflow-hidden rounded-[5px] bg-white/16">
        <Arrow weight="bold" className={`${arrow} ${leave}`} />
        <Arrow weight="bold" className={`${arrow} ${enter} group-hover:translate-0 group-focus-visible:translate-0`} />
      </span>
    </button>
  );
}

// The website's auth frame (frontend/src/components/auth-frame.tsx, the login redesign of 2026-11-22), as the window
// draws it: a white page on the marketing pages' drafting grid. A top row with the logo and a hairline under it (the
// window's one bar, --bar tall, its logo past the Mac's close, minimize and zoom buttons, --lights: apply/title_bar.py), the
// grid's two rails 0.5rem inside a 72rem bar, a foot row with its own hairline, and an ink square where lines meet.
// The form is the left half's column, with no card (the grid's cell is its card), and the right half is the screen's
// `scene`: the home hero's four products two by two on the connect screen, as on the website (pipeline.tsx, with
// `quad`, which rules the half in four), and first run's floating coin (coin.tsx), on the half whole. Below 768px, which
// only Linux's window reaches, the form has the page alone; the website drops its lines below lg. Its sizes are the website's, in px, but for the top
// row, which is the window's bar (52px on a Mac, the website's 76px would put the logo off the buttons' line). Copied,
// not imported: change the two together.
const MARK = "absolute size-[6px] -translate-x-1/2 -translate-y-1/2 bg-ink";
const RAILS = "inset-x-[max(8px,calc((100%-1152px)/2+8px))]";

export function Frame({ scene, quad = false, children }: { scene: React.ReactNode; quad?: boolean; children: React.ReactNode }) {
  return (
    <div className="relative flex min-h-dvh flex-col bg-white">
      <header className="relative h-(--bar) shrink-0">
        {/* The logo starts 32px into the bar's 1152px, or past the window's buttons where they reach further. */}
        <div className="mx-auto flex h-full w-full max-w-[1152px] items-center pr-[32px] pl-[max(32px,calc(var(--lights)-max(0px,(100vw-1152px)/2)))]">
          <WorkItLogo />
        </div>
        <span aria-hidden className="absolute inset-x-0 bottom-0 h-px bg-grid" />
      </header>

      <div className="relative mx-auto grid w-full max-w-[1152px] flex-1 px-[8px] md:grid-cols-2">
        {/* Centred on the half's height, so it sits on the right half's middle rule (the user's call,
            2026-11-22). The website's auth column hangs from the top instead, since its forms grow as they
            fail; here each state is a whole screen of its own, so a swap moves the column once, not under a
            pointer mid-form. */}
        <main className="flex min-w-0 items-center px-[24px]">
          <div className="mx-auto w-full max-w-[360px] py-[40px]">{children}</div>
        </main>
        {/* The right half: the scene, then its left divider and its marks, drawn over it; `quad` adds the rule across
            its middle and the divider between its two columns. */}
        <div aria-hidden className="relative hidden md:block">
          {scene}
          <span className="absolute inset-y-0 left-0 w-px bg-grid" />
          <i className={`${MARK} top-0 left-0`} />
          <i className={`${MARK} top-full left-full`} />
          {quad ? (
            <>
              <span className="absolute inset-x-0 top-1/2 h-px bg-grid" />
              <span className="absolute inset-y-0 left-1/2 w-px bg-grid" />
              <i className={`${MARK} top-0 left-1/2`} />
              <i className={`${MARK} top-1/2 left-0`} />
              <i className={`${MARK} top-1/2 left-1/2`} />
              <i className={`${MARK} top-1/2 left-full`} />
              <i className={`${MARK} top-full left-1/2`} />
            </>
          ) : (
            <i className={`${MARK} top-full left-0`} />
          )}
        </div>
      </div>

      <footer className="mx-auto flex h-[56px] w-full max-w-[1152px] shrink-0 items-center justify-between px-[32px] text-[14px] text-ink-meta">
        <p>© {new Date().getFullYear()} WorkIt</p>
        {/* A new window's link opens in the default browser (pywebview). */}
        <p className="flex gap-[20px]">
          <a href="https://workitjobs.ai/privacy" target="_blank" rel="noreferrer" className="transition-colors hover:text-ink">
            Privacy
          </a>
          <a href="https://workitjobs.ai/terms" target="_blank" rel="noreferrer" className="transition-colors hover:text-ink">
            Terms
          </a>
        </p>
      </footer>

      {/* The window's lines, last so they draw over the halves: the rails from the top row's hairline to the
          window's foot, the foot row's hairline, and a mark where each rail meets a hairline. */}
      <span aria-hidden className="pointer-events-none absolute inset-0">
        <span className="absolute inset-x-0 bottom-[56px] h-px bg-grid" />
        <span className={`absolute top-(--bar) bottom-0 ${RAILS}`}>
          <span className="absolute inset-y-0 left-0 w-px bg-grid" />
          <span className="absolute inset-y-0 right-0 w-px bg-grid" />
          <i className={`${MARK} top-0 left-0`} />
          <i className={`${MARK} top-0 left-full`} />
          <i className={`${MARK} top-[calc(100%-56px)] left-0`} />
        </span>
      </span>
    </div>
  );
}

export const LINK = "cursor-pointer rounded-sm text-brand hover:text-brand-hover";
// A frame screen's heading and the line under it: the website's auth column's, in px (AuthCard).
export const H1 = "font-display text-[28px] leading-[1.25] font-medium tracking-[-0.015em] text-balance text-ink";
export const SUB = "mt-[8px] text-[16px] leading-[24px] text-pretty text-ink-meta";
