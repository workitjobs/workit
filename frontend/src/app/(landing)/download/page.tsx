import { BrowserIcon, CheckIcon, DesktopIcon } from "@phosphor-icons/react/ssr";
import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import type { ComponentType, ReactNode } from "react";

import {
  DESKTOP_DOWNLOAD_URL,
  DESKTOP_NEEDS,
  WHO_SUBMITS,
  WINDOWS_DOWNLOAD_URL,
} from "@/lib/auto-apply-desktop";
import { cn } from "@/lib/cn";
import { publicPageMetadata } from "@/lib/share-card";

import { BUTTON_SHAPE, BUTTON_SIZES } from "../buttons";
import { ClosingCta } from "../closing-cta";
import { AppleMark, WindowsMark } from "./brand-marks";
import { ExtensionSection } from "./extension-section";
import { FaqList, type FaqItem } from "../faq-list";
import { getStarted } from "../data";
import { FEATURES } from "../features/catalog";
import { CONTAINER, SectionHeading, StudioBox, studioGround, TYPE } from "../layout-parts";

/** The app's pictures, taken from its own window page with sample jobs by
 *  apply-agent/scripts/download_page_pictures.py, never drawn: the window
 *  at 1280 x 770 points (the file has twice the pixels) and the app's Dock
 *  icon. Retake them after a change to the window's look. */
const WINDOW = { src: "/download/workit-for-mac.webp", width: 2560, height: 1540 };
const APP_ICON = "/download/app-icon.webp";

/** The browser section's address on the page, which the hero's link jumps to. */
const BROWSER = "browser";

export const metadata: Metadata = publicPageMetadata({
  title: "Download WorkIt",
  description:
    "Auto Apply works through your queue while you do other things, and you decide what gets sent.",
  path: "/download",
});

/**
 * What Auto Apply does for the student in the desktop app and leaves to
 * them in a browser, as a feature table. Every row is a step the app takes
 * off the student (the user's calls, 2026-12-21: "purely show why" the app
 * is better, never a feature both have): the app's cell is a tick, the
 * browser's says in at most four words how the student does that step. A
 * row's name is a feature's name, never a sentence about how it works. No
 * row says the app is faster (nothing measures the two), and none is about
 * WorkIt's AI, which is a plan's feature and not a platform's
 * (docs/screens.md). Each is a claim, read from both apps' code on
 * 2026-12-24:
 * - Submit: the app presses it, on a form the student approved (ADR 0006)
 *   or, once a build with KAN-1037's switch is published, by Auto-submit;
 *   the extension never does (autofiller_extension/CLAUDE.md).
 * - One window: a form held for the student is checked and fixed in the
 *   app's window (Watch and Fix here, apply-agent/docs/apply-window.md);
 *   the extension leaves each form in a tab.
 * - Own browser: the app's Workers are Chromes of its own; the extension
 *   fills tabs of the student's Chrome.
 * - Workday: each of the app's Workers can hold one (only an Oracle site's
 *   forms take turns, rehearsal.py's `sign_in_alone`); the extension holds
 *   one Workday tab at a time (batch.js, KAN-373).
 * Two rows were wrong and went that day. "Fill in missing answers from the
 * app": the extension's panel asks for them too, and keeps written ones for
 * later forms. "One tab at a time": the extension fills five at once, more
 * than the app's two to four.
 */
const COMPARE: { feature: string; browser: string }[] = [
  { feature: "Presses Submit for you", browser: "You press Submit" },
  { feature: "Review every form in one window", browser: "A tab for each form" },
  { feature: "Keeps your own browser free", browser: "Fills in your tabs" },
  { feature: "Fills Workday forms side by side", browser: "One at a time" },
];

/** The two columns' heads; a phone shows the short name. The browser wears
 *  a plain window, not Chrome's logo: it is what the app is compared with,
 *  never a second download. */
const WAYS = [
  { key: "desktop", name: "Desktop app", short: "Desktop", Icon: DesktopIcon },
  { key: "browser", name: "Browser", short: "Browser", Icon: BrowserIcon },
] as const;

/** The questions the page above leaves open. Each fact on the page is said
 *  once (the user's copy review, 2026-12-21): the price and the Macs it
 *  needs are the hero's, so neither is a question here. An answer that
 *  differs by version says both (the user's copy review, 2026-12-24: they
 *  spoke for the app alone, under a section that sells the extension). */
const FAQS: FaqItem[] = [
  WHO_SUBMITS,
  {
    // A captcha is always the student's, in both. A posting a site blocks
    // opens in the student's everyday Chrome (KAN-850).
    question: "What will I still do myself?",
    answer: {
      desktop:
        "Any captcha, and any answer WorkIt doesn't have yet. If a job site blocks the app, that application opens in your own Chrome for you to finish.",
      browser: "Any captcha, any answer WorkIt doesn't have yet, and pressing Submit.",
    },
  },
  {
    // Two extensions: the app's own (the Worker extension, added to a
    // Chrome of its own at first launch, section 3.1 of the design doc)
    // and WorkIt for Chrome, for a student with no app.
    question: "What do I need to install?",
    answer: {
      desktop:
        "The app and Google Chrome. Setup also walks you through adding the app's own extension, which is separate from the one in the Chrome Web Store.",
      browser: "Just the WorkIt extension, from the Chrome Web Store.",
    },
  },
  {
    question: "What do I need before I start?",
    answer:
      "A free WorkIt account with your Application Info filled in, and a few jobs in your Auto Apply queue. The desktop app and the extension both use them.",
  },
];

/**
 * /download — the one page that offers the desktop app (KAN-922): the
 * header's Download link, /login's Download desktop app and the Auto Apply
 * feature page's `onDesktop` link lead here, and the signed-in Desktop App tab's old address forwards here
 * (next.config.ts).
 *
 * ITS HERO OFFERS THE DESKTOP APP AND NOTHING ELSE (the user's call, 2026-12-24):
 * Download for Mac and Download for Windows. Add to Chrome stood beside
 * them, and a card beside the Mac's, as if the extension were a third
 * version of WorkIt; each way needs an extension of its own, and WorkIt
 * would rather a student take the app. So the browser is a quiet link
 * under the buttons, the other column of the table, and under that a
 * section that sells the extension and opens its Chrome Web Store page
 * (`ExtensionSection`, the user's ask the same day), so the hero stays the
 * app's alone. Pick your
 * version went with it: with no Chrome card it was the hero's two buttons
 * again.
 *
 * It sells the app, not Auto Apply (KAN-1126, 2026-12-21): how that works
 * is the feature page's. It is laid out as claude.com/download, with one
 * picture, the app's real window, never a drawing. Its history and rules
 * are in docs/screens.md, "The desktop app on the website".
 *
 * A system with no build has a grey button that says it is coming soon,
 * with no link (Windows had one until its first Setup, 2026-12-25). The copy
 * follows what the app does (section 3 of
 * docs/desktop_application_auto_apply.md): it submits a form only after
 * the student approves it (ADR 0006), so the page never says it applies or
 * submits by itself.
 */
export default function DownloadPage() {
  return (
    <main id="main" className="flex-1">
      <section className={cn(CONTAINER, "pt-12 pb-16 text-center sm:pt-20 sm:pb-20")}>
        <Image
          src={APP_ICON}
          alt=""
          width={256}
          height={256}
          priority
          className="mx-auto mb-4 size-24 drop-shadow-[0_10px_18px_rgb(76_29_149/0.22)] sm:size-28"
        />
        <h1 className={cn(TYPE.display, "text-ink mx-auto max-w-4xl")}>Download WorkIt</h1>
        <p className={cn(TYPE.lead, "text-ink-muted mx-auto mt-6 max-w-2xl")}>
          WorkIt as a desktop app, with Auto Apply built in. It works through your queue while you
          do other things, and you decide what gets sent.
        </p>
        <div className="mt-8 flex flex-col flex-wrap items-center justify-center gap-3 sm:flex-row">
          <DownloadButton Mark={AppleMark} system="Mac" href={DESKTOP_DOWNLOAD_URL} />
          <DownloadButton Mark={WindowsMark} system="Windows" href={WINDOWS_DOWNLOAD_URL} />
        </div>
        <p className="mt-5">
          <BrowserLink />
        </p>
        <p className="text-ink-meta mt-5 text-sm text-balance">
          <span className="block">{DESKTOP_NEEDS.price}.</span>
          <span className="block">
            For {DESKTOP_NEEDS.mac}, and {DESKTOP_NEEDS.windows}.
          </span>
        </p>
        <StudioBox
          ground={studioGround({ glow: "var(--color-brand)" })}
          className="mt-12 px-3 pt-5 sm:mt-16 sm:px-10 sm:pt-10 lg:px-16 lg:pt-14"
        >
          <Image
            src={WINDOW.src}
            width={WINDOW.width}
            height={WINDOW.height}
            sizes="(min-width: 84rem) 75rem, 90vw"
            priority
            alt="The desktop app's window on the Auto Apply queue: a Nike job waits for one answer, a Spotify job is ready to submit, a Stripe job is filling and an Airbnb job waits its turn."
            className="mx-auto block h-auto w-full max-w-[75rem] rounded-t-[10px] shadow-[0_0_0_0.5px_rgb(15_23_42/0.18),0_24px_60px_-12px_rgb(46_16_101/0.35)]"
          />
        </StudioBox>
      </section>

      <Section
        title="Auto Apply does more on desktop"
        line="The app takes these steps off your hands."
        more={
          <Link
            href={FEATURES["auto-apply"].href}
            className="group text-ink mt-5 inline-flex items-center gap-1.5 font-medium"
          >
            See how Auto Apply works
            <span
              aria-hidden="true"
              className="transition-transform duration-200 group-hover:translate-x-0.5"
            >
              →
            </span>
          </Link>
        }
      >
        <Compare />
      </Section>

      <ExtensionSection id={BROWSER} />

      <section className="py-20 sm:py-28 lg:py-32">
        <div className={CONTAINER}>
          <SectionHeading title="Questions, answered" />
          <FaqList items={FAQS} className="mt-12" />
        </div>
      </section>

      {/* The home page's own get started, word for word and on its violet
          (the user's call, 2026-12-21): this page sells WorkIt, not Auto
          Apply, and gold is Auto Apply's colour on the site. */}
      <ClosingCta
        title={getStarted.title}
        subtitle={getStarted.subtitle}
        background={studioGround({ glow: "var(--color-brand)", strength: 22 })}
      />
    </main>
  );
}

/** The comparison as a product's feature table: a column for each way and
 *  a row for each step the app takes off the student, the app's cell a
 *  tick (the Pricing page's violet disc) and the browser's a few words on
 *  how the student does that step there. */
function Compare() {
  return (
    <div className="surface-card overflow-hidden rounded-2xl">
      <table className="w-full table-fixed border-collapse text-left">
        <caption className="sr-only">
          What the desktop app does for you, and how you do it in a browser
        </caption>
        <colgroup>
          <col />
          <col className="w-[5.5rem] sm:w-[10.5rem]" />
          <col className="w-[5.5rem] sm:w-[10.5rem]" />
        </colgroup>
        <thead>
          <tr className="border-border-subtle border-b">
            <th scope="col" className="px-4 py-5 sm:px-6">
              <span className="sr-only">Feature</span>
            </th>
            {WAYS.map(({ key, name, short, Icon }) => (
              <th
                key={key}
                scope="col"
                className="text-ink px-2 py-5 text-center align-bottom text-sm font-medium sm:text-base"
              >
                <Icon aria-hidden className="mx-auto mb-2 size-6" />
                <span aria-hidden className="sm:hidden">
                  {short}
                </span>
                <span className="whitespace-nowrap max-sm:sr-only">{name}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-border-subtle divide-y">
          {COMPARE.map(({ feature, browser }) => (
            <tr key={feature}>
              <th
                scope="row"
                className="text-ink px-4 py-4 text-sm font-normal text-pretty sm:px-6 sm:text-base"
              >
                {feature}
              </th>
              <td className="px-2 py-4 text-center align-middle">
                <span className="bg-landing-brand-600 inline-flex size-6 items-center justify-center rounded-full text-white">
                  <CheckIcon className="size-3.5" weight="bold" aria-hidden="true" />
                  <span className="sr-only">Yes</span>
                </span>
              </td>
              <td className="px-2 py-4 text-center align-middle">
                <span className="text-ink-muted block text-xs leading-snug text-balance sm:text-sm">
                  {browser}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** A section as claude.com/download sets one: a hairline above, the heading
 *  and its line on the left, the cards on the right; stacked below lg. */
function Section({
  title,
  line,
  more,
  children,
}: {
  title: string;
  line: string;
  /** A link under the line, to read more somewhere else. */
  more?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className={CONTAINER}>
      <div className="border-border-subtle grid gap-8 border-t py-16 sm:py-20 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] lg:gap-12 lg:py-32">
        <div>
          <h2 className={cn(TYPE.product, "text-ink")}>{title}</h2>
          <p className="text-ink-muted mt-3 text-lg text-pretty">{line}</p>
          {more}
        </div>
        {children}
      </div>
    </section>
  );
}

/** Down to the browser's section (`BROWSER`), for a computer with no build
 *  or a student who wants no download. It went straight to sign-up, which
 *  never said what the browser version is. A Link, never a plain anchor:
 *  an anchor's click fires popstate, which smooth-scroll.tsx reads as Back
 *  and answers by holding the page at its top. Its ::after widens the tap
 *  to about 44px. */
function BrowserLink() {
  return (
    <Link
      href={`#${BROWSER}`}
      className="text-ink relative font-medium underline decoration-slate-300 underline-offset-4 after:absolute after:-inset-x-2 after:-inset-y-2.5 after:content-[''] hover:decoration-current"
    >
      Or use WorkIt in your browser
    </Link>
  );
}

/** Download for Mac: the primary button's look (`.primary-btn`, solid
 *  violet) on a plain link, since the file is not a page next/link can
 *  route to. With no build (`href` null) it says "<system> coming soon" in
 *  the secondary's grey, with no link, so the one button a student can
 *  press is the one violet button. With "Download for" and a Coming soon
 *  tag it was the wider of the two, the loudest thing on a phone. */
function DownloadButton({
  Mark,
  system,
  href,
}: {
  Mark: ComponentType<{ className?: string }>;
  system: string;
  href: string | null;
}) {
  const shape = cn(BUTTON_SHAPE, BUTTON_SIZES.lg, "w-full max-w-72 sm:w-auto");
  if (!href) {
    return (
      <span className={cn(shape, "text-ink-muted cursor-default bg-slate-900/[0.06]")}>
        <Mark className="size-5" />
        {system} coming soon
      </span>
    );
  }
  return (
    <a href={href} download className={cn("primary-btn", shape)}>
      <Mark className="size-5" />
      Download for {system}
    </a>
  );
}
