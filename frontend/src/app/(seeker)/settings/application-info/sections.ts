import {
  ChatCenteredTextIcon,
  FolderSimpleIcon,
  KeyIcon,
  NotebookIcon,
  PenNibIcon,
  PuzzlePieceIcon,
  ScrollIcon,
  SealQuestionIcon,
  StampIcon,
  UserFocusIcon,
} from "@phosphor-icons/react/ssr";

/**
 * Application Info's cards, with each one's glyph (./card-head.tsx)
 * and the id of its card (`hash`).
 *
 * EACH GLYPH IS ITS OWN (2026-11-11): no other screen draws it, so it means
 * this card only. The first set borrowed the Tracker's checklist (the
 * sidebar's), the Documents table's Tailored pencil and the job facts'
 * Student backpack, which said those things here too.
 */
export const INFO_SECTIONS = [
  {
    key: "work-authorization",
    label: "Work Authorization",
    Icon: StampIcon,
    hash: "#section-work-authorization",
  },
  {
    key: "self-identification",
    label: "Self-Identification",
    Icon: UserFocusIcon,
    hash: "#section-self-identification",
  },
  {
    key: "application-answers",
    label: "Application Answers",
    Icon: ChatCenteredTextIcon,
    hash: "#section-application-answers",
  },
  // W11's Answer bank: the one-off answers every later form takes. New, so its hash is no old address.
  { key: "answer-bank", label: "Answer Bank", Icon: NotebookIcon, hash: "#section-answer-bank" },
  // W11: what WorkIt Auto Apply's Needs You kept, a card under the Answer Bank in its part.
  {
    key: "app-answers",
    label: "Answers From WorkIt Auto Apply",
    Icon: SealQuestionIcon,
    hash: "#section-app-answers",
  },
  // The door to Written Answers, the Chrome extension's essays: its glyph is the extension's, as the page's line is.
  {
    key: "written-answers",
    label: "Written Answers",
    Icon: PuzzlePieceIcon,
    hash: "#section-written-answers",
  },
  { key: "transcript", label: "Transcript", Icon: ScrollIcon, hash: "#section-transcript" },
  {
    key: "writing-samples",
    label: "Writing Samples",
    Icon: PenNibIcon,
    hash: "#writing-samples",
  },
  { key: "workday", label: "Workday Sign-Up", Icon: KeyIcon, hash: "#section-workday" },
] as const;

export type InfoSectionKey = (typeof INFO_SECTIONS)[number]["key"];

/**
 * Application Info's parts, in their order in Settings' menu (../settings-nav.tsx):
 * each a Settings section of its own at `/settings/<key>`.
 *
 * IN SETTINGS SINCE 2026-12-21 (the user's call): Auto Apply was the queue
 * under three tabs, Queue, Application Info and Desktop App, and the user
 * found the page cluttered. With My Profile gone into Home (2026-12-19),
 * Settings is where a student's own details live: Personal Details holds
 * the contact details the extension fills too, so everything a form takes
 * from WorkIt is in one place. The parts already worked as Settings'
 * sections do (a menu beside one part, each card an open form with Save).
 *
 * A PART IS A PAGE BECAUSE ITS CARD IS AN OPEN FORM (2026-11-24). The two
 * go together: cards that show answers first are short, so they fit one
 * page (2026-11-23, for a day); cards that are open forms are tall, and
 * six of them down one page is the long form the user rejected on
 * 2026-11-11. Application Info sets WorkIt up, so its cards are forms, as
 * Settings' are; My Profile was what an employer sees, so its cards read
 * first (it went into Home on 2026-12-19). Keep the pair: a part goes back to the one page only if its card
 * goes back to reading first.
 *
 * FILES & SIGN-UP HOLDS THREE CARDS: Transcript, Writing Samples and
 * Workday Sign-Up are each about 150px tall, and a page each was a card
 * over an empty screen, which Settings hides in a modal and a full page
 * does not. Their old addresses (`TRANSCRIPT`...) forward here
 * (`MOVED_PARTS`).
 */
export const INFO_PARTS = [
  { key: "work-authorization", label: "Work Authorization", Icon: StampIcon },
  { key: "self-identification", label: "Self-Identification", Icon: UserFocusIcon },
  { key: "application-answers", label: "Application Answers", Icon: ChatCenteredTextIcon },
  // W11: the one-off answers every later form takes, a list the student edits one answer at a time.
  { key: "answer-bank", label: "Answer Bank", Icon: NotebookIcon },
  { key: "files", label: "Files & Sign-Up", Icon: FolderSimpleIcon },
] as const;

export type InfoPartKey = (typeof INFO_PARTS)[number]["key"];

export const partHref = (key: InfoPartKey) => `/settings/${key}`;

export function infoPart(key: string) {
  return INFO_PARTS.find((part) => part.key === key) ?? null;
}

/** The part a Settings address shows, or null (another section). */
export function partOf(pathname: string): InfoPartKey | null {
  if (!pathname.startsWith("/settings/")) return null;
  return infoPart(pathname.slice("/settings/".length).split("/")[0])?.key ?? null;
}

/** Where a card that was a page of its own until 2026-11-24 is now: its
 *  old address under /auto-apply/info forwards here
 *  (../../auto-apply/info, Application Info's home until 2026-12-21). */
export const MOVED_PARTS: Record<string, string> = {
  transcript: `${partHref("files")}#section-transcript`,
  "writing-samples": `${partHref("files")}#writing-samples`,
  workday: `${partHref("files")}#section-workday`,
};

/** Where an old hash on the old bare root leads (../../auto-apply/info/page.tsx):
 *  the WorkIt Autofiller opens `/auto-apply/info#writing-samples`. */
export function hashHref(hash: string): string {
  const card = INFO_SECTIONS.find((section) => section.hash === hash);
  if (!card) return partHref("work-authorization");
  return MOVED_PARTS[card.key] ?? partHref(card.key as InfoPartKey);
}
