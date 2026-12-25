/*
 * The Resume Builder page. Every line is a product claim, checked against
 * the app: the bank's sections and upload (frontend/docs/screens.md),
 * Generate Resume in Jake's Resume (the one template), the editor (click a
 * line on the PDF page and type; the page is typeset in LaTeX by Tectonic,
 * frontend/docs/screens.md, Resume editor; docs/live_page.md), the Download
 * menu (PDF, Word, LaTeX), Tailor (docs/tailor_resume.md: the student picks the
 * missing keywords, one click rewords, each change marked with its Undo),
 * Fit to One Page (docs/cut_to_one_page.md) and sent resumes
 * (docs/sent_resume.md).
 *
 * The first point leads with making a resume (the user's picks,
 * 2026-11-21): "Start from scratch, or from your resume", then "Add what
 * you have done and WorkIt builds the resume. Already have one? Upload it
 * and skip the typing." A student with no resume starts on Experiences,
 * whose intake asks about their experience one thing at a time, and
 * Generate builds the first resume from it; an upload is read into the
 * bank. It led with the upload before.
 *
 * The headline is "The easiest way to make a resume for every job"
 * (2026-11-21, the user's pick from four rounds of options; it was "A
 * tailored resume for every job"): the user wanted the editor's ease up
 * front. "Easiest" is the user's selling word, a claim no test backs; what
 * stands behind it is the editor (click a line and type) and one-click
 * Tailor. "For every job" carries the tailoring.
 */
import {
  CursorTextIcon,
  FilePlusIcon,
  FoldersIcon,
  NotePencilIcon,
} from "@phosphor-icons/react/ssr";

import { ResumeAnimation } from "../animations";
import type { FeatureContent } from "../types";
import { EditorVisual } from "../visuals/resume-editor";
import { VersionsVisual } from "../visuals/resume-shelf";
import { TailorVisual } from "../visuals/resume-tailor";
import { ImportVisual } from "../visuals/resumes";

const content: FeatureContent = {
  line: "One experience bank, a tailored resume for every job.",
  meta: {
    title: "Resume Builder",
    description:
      "Make a resume for every job. Add your experience once, tailor it to each job posting, and download it as PDF, Word or LaTeX.",
  },
  hero: {
    title: "The easiest way to make a resume for every job",
    subtitle:
      "Put everything you have done in one experience bank, or upload the resume you have. WorkIt builds your resume from it and tailors a copy to each job posting you pick.",
  },
  animation: ResumeAnimation,
  sections: [
    {
      title: "Start from scratch, or from your resume",
      // A page with a plus: making a resume (the user's pick from eight
      // icons of creation, 2026-11-21). It was a database, a technical mark.
      icon: FilePlusIcon,
      body: "Add what you have done and WorkIt builds the resume. Already have one? Upload it and skip the typing.",
      points: [
        "Start from the resume you already have",
        "Edit every entry in one place",
        "Your skills feed your match scores too",
      ],
      visual: ImportVisual,
      fills: true,
      // Two stories, one after the other: 8.5s, then a look at the end.
      turn: 10500,
    },
    {
      title: "Edit freely. The layout keeps up.",
      // The text cursor: click anywhere and type (the user's pick,
      // 2026-11-21). The point covers everything done on the page since
      // the editor's KAN-920 work: typing, drag handles, Add Experiences,
      // the Format tab, Fit to One Page and Undo. It named one template and
      // LaTeX before, and none of the moving or formatting.
      icon: CursorTextIcon,
      body: "Type on any line. Drag to reorder. Add from your experience. Restyle the whole page, or fit it to one page in a click. Undo anything.",
      points: ["The page reflows as you type", "Download as PDF, Word or LaTeX"],
      visual: EditorVisual,
      fills: true,
      // Move, add, and what that causes: 16s, then a look at the end.
      turn: 18500,
    },
    {
      title: "Reworded for the job, never invented",
      // The app's own Tailor mark, a pencil on a page (`TailorIcon` in
      // components/icons.tsx draws this glyph on a job card's Tailor My
      // Resume button), so the site and the app match (the user's call,
      // 2026-11-21). It was the sparkle, the mark for AI.
      icon: NotePencilIcon,
      body: "See the keywords a job asks for. Pick the ones you have really used. One click rewords your bullets, and every change is marked, so you can undo it.",
      points: [
        "A keyword you do not pick is never added",
        "Every change is marked on the resume",
        "Undo one change, or all of them",
      ],
      visual: TailorVisual,
      fills: true,
      // Pick, tailor, each skill to its line, undo: 14.7s, then a look at
      // the end.
      turn: 17000,
    },
    // Fit to One Page, in place of "Know which resume went where": the
    // Tracker's last row says the same about the sent resume with the same
    // scene, and both showed on the home page (the copy review, 2026-11-20).
    // The sent resume stays in How it works below.
    {
      title: "Every version, labelled by job",
      // Folders (the user's pick, 2026-11-21). The Documents page
      // (frontend/docs/screens.md, Resumes): one list of every resume,
      // uploaded, generated and tailored; a tailored one shows its Target
      // Job, the posting it was made for (never the jobs it was sent to:
      // the Tracker keeps each application's sent resume); a search over
      // names and jobs, a Type filter (the Company one went on 2026-12-03),
      // Sort; the star marks the primary resume, which Auto Apply attaches
      // when no resume is tailored to that posting
      // (backend/app/auto_apply/queries.py, `pick_resume`). This point replaced
      // "Too long? Fit it to one page", which moved into the editing point.
      icon: FoldersIcon,
      body: "One list for every resume. Each tailored one shows its job. Search, sort and star your main one.",
      points: [
        "Filter by type, or search by company",
        "Auto Apply uses the one for that job, or your main one",
        "Rename, download or delete any resume",
      ],
      visual: VersionsVisual,
      fills: true,
      // A new version arrives, is found by its company and downloaded:
      // 12.8s, then a look at the end.
      turn: 15000,
    },
  ],
  howItWorks: {
    title: "From your experience to a tailored resume",
    steps: [
      { title: "Fill your bank", body: "Upload a resume or add your experience yourself." },
      { title: "Generate a resume", body: "WorkIt lays it out from your bank." },
      { title: "Tailor it", body: "Pick the keywords you have used for a job posting." },
      { title: "Apply with it", body: "WorkIt keeps the resume you sent." },
    ],
  },
  faqs: [
    {
      question: "Do I need a resume to start?",
      answer:
        "No. Add your entries yourself. If you upload a resume, WorkIt reads it into your bank.",
    },
    {
      question: "Does tailoring make things up?",
      answer:
        "Tailor rewords what is in your bank. It adds a keyword only when you pick it, so pick only skills you have used: an interviewer can ask about each one.",
    },
    {
      question: "Which files can I download?",
      answer: "PDF, Word and LaTeX.",
    },
    {
      question: "Which templates are there?",
      answer: "One for now: Jake’s Resume, a plain one-column layout.",
    },
  ],
  cta: {
    title: "Build your first resume",
    subtitle: "Sign up free and start from the resume you already have.",
  },
};

export default content;
