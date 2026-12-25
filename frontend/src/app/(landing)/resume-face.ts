import localFont from "next/font/local";

/**
 * The face the resumes WorkIt makes are set in (Latin Modern, Tectonic's
 * own, the files the editor draws its open line in), so a page drawn on the
 * site looks like the PDF a student downloads. It was named and never
 * loaded, so visitors saw Georgia (2026-12-24). Not preloaded: a browser
 * fetches it (about 30 KB a style) only where a drawn page is on screen's
 * layout.
 */
const latinModern = localFont({
  src: [
    {
      path: "../(seeker)/resumes/[resumeId]/fonts/lmroman10-regular.woff2",
      weight: "400",
      style: "normal",
    },
    {
      path: "../(seeker)/resumes/[resumeId]/fonts/lmroman10-bold.woff2",
      weight: "700",
      style: "normal",
    },
    {
      path: "../(seeker)/resumes/[resumeId]/fonts/lmroman10-italic.woff2",
      weight: "400",
      style: "italic",
    },
  ],
  display: "swap",
  preload: false,
});

export const RESUME_FACE = `${latinModern.style.fontFamily}, Georgia, serif`;
