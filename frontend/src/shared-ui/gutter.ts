/**
 * The side gutter every seeker page takes inside the shell's page panel, and
 * the top bar takes too (./shell.tsx, TopBar), so the bar's title starts at
 * the page's left edge and the account ends at its right edge at every width
 * (KAN-1069). 16px on a phone, where 48px each side would leave a 279px
 * column; 32px from lg (it was 48px until 2026-11-02: the room went to the
 * page's content). Here, not in the website's (seeker)/gutter.ts, because
 * WorkIt Auto Apply's window draws the same bar over the website's pages.
 */
export const PAGE_GUTTER = "px-4 sm:px-6 lg:px-8";

/** The same gutter as a negative margin, for something that paints across
 *  it while its content stays in the column (pair it with PAGE_GUTTER).
 *  The two change together. */
export const PAGE_BLEED = "-mx-4 sm:-mx-6 lg:-mx-8";
