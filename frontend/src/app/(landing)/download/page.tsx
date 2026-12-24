import { CheckIcon, DownloadSimpleIcon } from "@phosphor-icons/react/ssr";
import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";

import {
  DESKTOP_DOWNLOAD_URL,
  DESKTOP_NEEDS,
  WINDOWS_DOWNLOAD_URL,
} from "@/lib/auto-apply-desktop";
import { EXTENSION_INSTALL_URL } from "@/lib/autofill-extension";
import { cn } from "@/lib/cn";
import { publicPageMetadata } from "@/lib/share-card";

import { BUTTON_SHAPE, BUTTON_SIZES, SecondaryButton } from "../buttons";
import { ClosingCta } from "../closing-cta";
import { AppleMark, ChromeMark, WindowsMark } from "./brand-marks";
import { FaqList } from "../faq-list";
import { getStarted } from "../data";
import { FEATURES } from "../features/catalog";
import { CONTAINER, SectionHeading, StudioBox, studioGround, TYPE } from "../layout-parts";

/** The app's pictures, taken from its own window page with sample jobs by
 *  apply-agent/scripts/download_page_pictures.py, never drawn: the window
 *  at 1280 x 770 points (the file has twice the pixels) and the app's Dock
 *  icon. Retake them after a change to the window's look. */
const WINDOW = { src: "/download/workit-for-mac.webp", width: 2560, height: 1540 };
const APP_ICON = "/download/app-icon.webp";

export const metadata: Metadata = publicPageMetadata({
  title: "Download WorkIt for Mac and Windows",
  description:
    "Auto Apply works through your queue while you do other things, and sends only the applications you approve.",
  path: "/download",
});

/**
 * Why Auto Apply is better on Mac, as a feature table (the user's asks,
 * 2026-12-21: first a row a step of a run with a sentence for each way;
 * then "a table with proper columns like a product comparison, with
 * checkmarks"; then that it "sound more like an improvement"; then "we
 * don't need to show the features where they overlap, purely show why
 * WorkIt for Mac is better"). So every row is a step the app takes off the
 * student: WorkIt for Mac's cell is a tick, and WorkIt for Chrome's says
 * in a few words how the student does that step there ("One tab at a
 * time"). What both do (the profile, the queue) is the cards' line ("Same
 * profile, same queue, either way."), and where each runs is the cards'
 * own; this section's line says only what the table is. A
 * row's name is a feature's name, a few words a reader takes in at a
 * glance, never a sentence about how it works ("Leaves your own Chrome
 * free while it fills" read as an explanation). No row says the app is
 * faster: nothing measures the two against each other (the app fills with
 * one to four Workers, the extension in up to five tabs), and the site
 * sells quality, never volume. **No row is about WorkIt's AI** (the
 * user's call, the same day): the app's written answers come from
 * WorkIt's models (D5, W1), a cost WorkIt pays per call, free only in the
 * beta under a daily cap (D6), and the extension leaves them to the
 * student's own Claude by choice (its essay route, KAN-164, went), not
 * because a browser can't. That is a plan's feature, not a platform's: a
 * row selling it would go wrong once billing ships. Each is a claim:
 * - The cards' line: both fill the Auto Apply queue from the student's
 *   WorkIt profile (docs/desktop_application_auto_apply.md, 1.2;
 *   autofiller_extension/CLAUDE.md, Batch apply).
 * - Missing answers: the app asks in its window and fills the answer in
 *   (apply-agent/CLAUDE.md, "what Apply can't do is the student's, in the
 *   Apply window"); the extension's tab joins Needs you and the student
 *   fills that form.
 * - One window: the app's window shows each form's tile as it fills; the
 *   extension's student opens each tab.
 * - Own Chrome: the app's Workers are Chromes of its own; the extension
 *   fills tabs of the student's Chrome.
 * - Submit: the app presses Submit only on a form the student approved
 *   (ADR 0006); the extension never submits.
 */
const COMPARE: { feature: string; chrome: string }[] = [
  { feature: "Fill in missing answers from the app", chrome: "You fill the form" },
  { feature: "Every form in one window", chrome: "One tab at a time" },
  { feature: "Keeps your own Chrome free", chrome: "Fills in your tabs" },
  { feature: "Submits once you approve", chrome: "You press Submit" },
];

/** The two systems the app runs on (KAN-1154): each one's name on a page,
 *  its mark and where its file comes from, null while there is none. */
const SYSTEMS = {
  mac: { name: "Mac", Mark: AppleMark, href: DESKTOP_DOWNLOAD_URL },
  windows: { name: "Windows", Mark: WindowsMark, href: WINDOWS_DOWNLOAD_URL },
} as const;

/** The two columns' heads, each with its platforms' marks; a phone shows
 *  the short name. The app's column speaks for both systems, so it is
 *  "The WorkIt app" (the root GLOSSARY.md). */
const WAYS = [
  { key: "app", name: "The WorkIt app", short: "App", marks: [AppleMark, WindowsMark] },
  { key: "chrome", name: "WorkIt for Chrome", short: "Chrome", marks: [ChromeMark] },
] as const;

/** The questions the page above leaves open. Each fact on the page is said
 *  once (the user's copy review, 2026-12-21): what the Macs need is the
 *  Mac card's, the price the hero's, so neither is a question here. */
const FAQS = [
  {
    question: "Does the app submit applications for me?",
    answer: "Only after you check them. Each form waits on its last page until you say it can go.",
  },
  {
    // The app's Workers are Chromes of its own, set up at first launch
    // (section 3.1 of the design doc); a posting a site blocks goes to the
    // student's everyday Chrome, where the extension fills it (1.3).
    question: "Do I need Google Chrome or WorkIt for Chrome?",
    answer:
      "Just Google Chrome. The app fills forms in a Chrome of its own, apart from yours. If a job site blocks the app, it opens that application in your own Chrome, where the extension can fill it.",
  },
  {
    question: "What do I need on WorkIt first?",
    answer:
      "Your account, your Application Info and a few jobs in your Auto Apply queue. The app reads them when you sign in, and walks you through the rest the first time you open it.",
  },
];

/**
 * /download — the one page that offers WorkIt for Mac, the desktop app
 * (KAN-922): the header's Download link, the home hero's Download for Mac
 * and the Auto Apply feature page's `onMac` link lead here, and the
 * signed-in Desktop App tab's old address forwards here (next.config.ts).
 *
 * ONE DOWNLOAD PAGE, FOR THE APP (KAN-1126, the user's calls, 2026-12-21).
 * The signed-in Desktop App tab was a second download page, and it and
 * this one sold the app and Auto Apply at once, which confused the user.
 * The app's sidebar holds the website's own sections as well as Auto
 * Apply, so it is the WorkIt app for Mac, sold here as "WorkIt for Mac";
 * how Auto Apply works, with the app's Queue scene, is the Auto Apply
 * feature page's. The app itself is named WorkIt (D19, revised the same
 * day); its identifiers keep its old name, WorkIt Auto Apply (the root
 * GLOSSARY.md, WorkIt for Mac).
 *
 * IT IS LAID OUT AS CLAUDE'S DOWNLOAD PAGE (claude.com/download, the
 * user's ask): a centred hero on the white page, under the app's own Dock
 * icon, that names the download, says in one line what the app is and
 * gives the buttons, each with its platform's mark (Apple's on Download
 * for Mac, Chrome's on Add to Chrome); under them the app's real window,
 * a screenshot of its own page, in a StudioBox; then sections with their heading on the left and the cards on the right
 * from lg, under a hairline: Pick your version, a card for each way to
 * fill the queue (the app and the Chrome extension), each its name, one
 * line and its button, and Why Auto Apply is better on Mac, a feature table of the
 * steps the app takes off the student (COMPARE; it was What's in the app,
 * a row a thing the app does, which never said how the two differ). It was a
 * green hero with a drawing of the app's window, four tiles of drawings of
 * a run and "Two ways to auto apply" (components/auto-apply-desktop/
 * graphics.tsx and needs.tsx, in git's history); the user found such
 * drawings AI-made, so the one picture now is the app itself (WINDOW).
 * Then the page had no picture and no icons, which the user found bare
 * (2026-12-21).
 *
 * It is public with or without a build (the user's call, 2026-11-19), and
 * its copy is the launch copy either way (the user's call, 2026-12-21:
 * "make this page's content sound like WorkIt for Mac exists"): the
 * headline is Download WorkIt for Mac and the hero's two buttons are the
 * two ways, Download for Mac and Add to Chrome. While `DESKTOP_DOWNLOAD_URL`
 * is null it still offers no file: the Mac buttons are drawn disabled with
 * Coming soon on them, never a link to nothing. Setting the address makes
 * them links, with no other change and no shift in the layout. Its copy follows what
 * the app does (section 3 of docs/desktop_application_auto_apply.md): it
 * submits a form only after the student approves it (ADR 0006), so the
 * page never says it applies or submits by itself.
 *
 * MAC AND WINDOWS (KAN-1154, 2026-12-23). The page offers the app for
 * both systems: the headline is Download WorkIt, the hero has Download for
 * Mac and Download for Windows beside Add to Chrome, Pick your version has
 * a card for each, and the comparison's column is "The WorkIt app" under
 * both marks. Each system's buttons follow its own address (`SYSTEMS`), so
 * Windows says Coming soon until its Setup is published. The notes above
 * that say "Download WorkIt for Mac" or "the Mac buttons" describe the page
 * before this.
 *
 * It follows the marketing design system (docs/marketing-design-system.md):
 * `TYPE`, headings with no label above them and no full stop,
 * `.surface-card`s, Download for Mac in the primary button's solid violet
 * and Add to Chrome as a `SecondaryButton`.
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
          WorkIt as a desktop app for Mac and Windows, with Auto Apply built in. It works through
          your queue while you do other things, and sends only what you approve.
        </p>
        <div className="mt-8 flex flex-col flex-wrap items-center justify-center gap-3 sm:flex-row">
          <DownloadButton os="mac" />
          <DownloadButton os="windows" />
          <SecondaryButton href={EXTENSION_INSTALL_URL} size="lg">
            <ChromeMark className="size-5" />
            Add to Chrome
          </SecondaryButton>
        </div>
        <p className="text-ink-meta mx-auto mt-5 max-w-xl text-sm text-balance">
          {DESKTOP_NEEDS.price}.
        </p>
        <StudioBox
          ground={studioGround({ glow: "var(--color-brand)" })}
          className="mt-12 px-3 pt-5 sm:mt-16 sm:px-10 sm:pt-10 lg:px-16 lg:pt-14"
        >
          <Image
            src={WINDOW.src}
            width={WINDOW.width}
            height={WINDOW.height}
            sizes="(min-width: 72rem) 64rem, 90vw"
            priority
            alt="The WorkIt app's window on the Auto Apply queue: a Nike job waits for one answer, a Spotify job is ready to submit, a Stripe job is filling and an Airbnb job waits its turn."
            className="mx-auto block h-auto w-full max-w-5xl rounded-t-[10px] shadow-[0_0_0_0.5px_rgb(15_23_42/0.18),0_24px_60px_-12px_rgb(46_16_101/0.35)]"
          />
        </StudioBox>
      </section>

      <Section title="Pick your version" line="Same profile, same queue, either way.">
        <div className="grid gap-4 md:grid-cols-3">
          <WayCard
            icon={<AppleMark className="size-6" />}
            title="WorkIt for Mac"
            body={`The desktop app, for ${DESKTOP_NEEDS.mac}.`}
          >
            <DownloadButton os="mac" compact />
          </WayCard>
          <WayCard
            icon={<WindowsMark className="size-6" />}
            title="WorkIt for Windows"
            body={`The desktop app, for ${DESKTOP_NEEDS.windows}.`}
          >
            <DownloadButton os="windows" compact />
          </WayCard>
          <WayCard
            icon={<ChromeMark className="size-6" />}
            title="WorkIt for Chrome"
            // Windows and the Mac are the systems the team runs it on; no line
            // claims Linux, which nobody has tested.
            body="The browser extension, for Windows and any Mac."
          >
            <SecondaryButton href={EXTENSION_INSTALL_URL}>
              <ChromeMark className="size-4" />
              Add to Chrome
            </SecondaryButton>
          </WayCard>
        </div>
      </Section>

      <Section
        title="Why Auto Apply is better in the app"
        line="What the WorkIt app takes off your hands."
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

      <section className="py-20 sm:py-28">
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
 *  a row for each step the app takes off the student, WorkIt for Mac's
 *  cell a tick (the Pricing page's violet disc) and WorkIt for Chrome's a
 *  few words on how the student does that step there. */
function Compare() {
  return (
    <div className="surface-card overflow-hidden rounded-2xl">
      <table className="w-full table-fixed border-collapse text-left">
        <caption className="sr-only">
          What the WorkIt app does for you, and how you do it in WorkIt for Chrome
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
            {WAYS.map(({ key, name, short, marks }) => (
              <th
                key={key}
                scope="col"
                className="text-ink px-2 py-5 text-center align-bottom text-sm font-medium sm:text-base"
              >
                <span className="mb-2 flex justify-center gap-2">
                  {marks.map((Mark, i) => (
                    <Mark key={i} className="size-6" />
                  ))}
                </span>
                <span aria-hidden className="sm:hidden">
                  {short}
                </span>
                <span className="whitespace-nowrap max-sm:sr-only">{name}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-border-subtle divide-y">
          {COMPARE.map(({ feature, chrome }) => (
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
                  {chrome}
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
      <div className="border-border-subtle grid gap-8 border-t py-16 sm:py-20 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] lg:gap-12">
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

/** One way to fill the queue: its platform's mark, its name, one line on
 *  what it is and whom it is for, and its button. The two cards share their
 *  rows (`grid-rows-subgrid`), so each part stands level with the other
 *  card's whatever its words' length: with a row and a foot of their own,
 *  the pair's hairlines and buttons stood at different heights (the user's
 *  catch, 2026-12-21). */
function WayCard({
  icon,
  title,
  body,
  children,
}: {
  /** The platform's mark (Apple's, Chrome's), on a neutral tile. */
  icon: ReactNode;
  title: string;
  body: string;
  /** The card's one button. */
  children: ReactNode;
}) {
  return (
    <div className="surface-card row-span-4 grid grid-rows-subgrid gap-y-0 rounded-2xl p-6">
      <span className="text-ink mb-4 grid size-11 place-items-center rounded-xl bg-slate-900/[0.06]">
        {icon}
      </span>
      <h3 className={cn(TYPE.item, "text-ink")}>{title}</h3>
      <p className="text-ink-meta mt-1.5 text-pretty">{body}</p>
      <div className="border-border-subtle mt-5 flex items-center border-t pt-5">{children}</div>
    </div>
  );
}

/** Download for Mac, Download for Windows: the primary button's look
 *  (`.primary-btn`, solid violet) on a plain link, since the file is not a
 *  page next/link can route to. With no build (the system's `href` null) it
 *  is the same button, faded, with Coming soon on it and no link: the page
 *  reads as the launch page, and offers no file that does not exist.
 *  `compact` is a card's button: the card names the system, so it says
 *  Download, with the system in hidden words. */
function DownloadButton({ os, compact = false }: { os: keyof typeof SYSTEMS; compact?: boolean }) {
  const { name, Mark, href } = SYSTEMS[os];
  const size = compact ? "md" : "lg";
  const parts = compact ? (
    <>
      <DownloadSimpleIcon aria-hidden className="size-5" />
      Download
      <span className="sr-only"> WorkIt for {name}</span>
    </>
  ) : (
    <>
      <Mark className="size-5" />
      Download for {name}
    </>
  );
  if (!href) {
    return (
      <span
        aria-disabled="true"
        className={cn(
          "primary-btn pointer-events-none opacity-60",
          BUTTON_SHAPE,
          BUTTON_SIZES[size],
        )}
      >
        {/* A card's button says Coming soon alone: with Download beside it,
            it ran out of a card a third of the row wide (1024px). */}
        {compact ? (
          <>
            Coming soon
            <span className="sr-only">: WorkIt for {name}</span>
          </>
        ) : (
          <>
            {parts}
            <span className="rounded-full bg-white/20 px-2 py-0.5 text-[11px] leading-4 font-semibold">
              Coming soon
            </span>
          </>
        )}
      </span>
    );
  }
  return (
    <a href={href} download className={cn("primary-btn", BUTTON_SHAPE, BUTTON_SIZES[size])}>
      {parts}
    </a>
  );
}
