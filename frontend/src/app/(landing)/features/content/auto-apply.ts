/*
 * The Auto Apply page. Every line is a product claim, checked against auto
 * apply as built (autofiller_extension/CLAUDE.md):
 * the student queues jobs; the extension fills up to five applications at
 * once, each in its own tab, from the profile, the bank and the saved
 * answers; it attaches the default resume, which the student can change in
 * its panel; WorkIt writes no answer to a new written question; and it never
 * submits. That is the browser. The desktop app drafts a new answer with
 * WorkIt's AI, and sends a form once the student approves it (ADR 0006),
 * or by itself where they turned on Auto-submit (KAN-1037, off until they
 * do, and not in the published build yet). So a line says that nothing is
 * sent until the student "says so", true of both, and the switch itself is
 * named nowhere until its build is published (`WHO_SUBMITS`,
 * lib/auto-apply-desktop.ts).
 *
 * THE PAGE LEADS WITH THE DESKTOP APP (the user's call, 2026-12-24): the
 * first step is Get the desktop app, and no line sends a visitor to the
 * Chrome Web Store. The extension is named once, in the FAQ, as how the
 * browser does it. A line that speaks for both says only what both do.
 *
 * The profile row is "The basics, from your profile" (2026-11-21): it was
 * "Every field", more than Auto Apply does, since a new written question
 * waits for the student.
 *
 * The headline is "Type your details once. Apply in parallel."
 * (2026-11-21, the user's own words; it was "Applications filled in. You
 * click Submit."). Two ideas: the details are filled for the student, and
 * several forms fill at the same time. "Apply" is the student applying;
 * the user chose it knowing the rule that no line says WorkIt applies or
 * submits, so the row "You click Submit, every time" must stay under it.
 * No count of forms on the site (the user's call): "five" read as a limit.
 *
 * `onDesktop` is the part about the desktop app alone, and its
 * claims are the app's (docs/desktop_application_auto_apply.md, section
 * 3): it fills each form in its own Chrome window, writes the essay
 * answers, asks what the profile doesn't answer, and submits a form only
 * after the student approves it (ADR 0006). Its scene is the app's own
 * Queue (KAN-1126, the user's calls, 2026-12-21: it moved here from the
 * signed-in Desktop App tab, since removed; /download sells the app and
 * this page explains the feature).
 */
import {
  BrowsersIcon,
  CursorClickIcon,
  PencilLineIcon,
  TextboxIcon,
} from "@phosphor-icons/react/ssr";

import { WHO_SUBMITS } from "@/lib/auto-apply-desktop";

import { AutoApplyAnimation, QueueSceneAnimation } from "../animations";
import type { FeatureContent } from "../types";
import { AnswerVisual, FillVisual, QueueVisual, SubmitVisual } from "../visuals/auto-apply";

const content: FeatureContent = {
  line: "Applications filled in for you. You decide what gets sent.",
  meta: {
    title: "Auto Apply",
    description:
      "Type your details once. WorkIt fills in each application, and nothing is sent until you say so.",
  },
  hero: {
    title: "Type your details once. Apply in parallel.",
    subtitle:
      "Queue the jobs you want. WorkIt opens each application on the company’s site and fills it in from your profile, and nothing is sent until you say so.",
  },
  animation: AutoApplyAnimation,
  onDesktop: {
    title: "In the desktop app, your queue fills while you work",
    body: "The app opens each job in its own Chrome window, fills out the form and writes the essay answers from your experiences. When a form needs you, it asks. Nothing is sent until you say so.",
    scene: QueueSceneAnimation,
  },
  sections: [
    // The four points, reviewed with the user one choice at a time
    // (2026-11-21): the details, the forms in parallel, the written
    // answers, and who submits. They were Pick the jobs to fill, The
    // basics from your profile, The right resume on each form, and You
    // click Submit. The pictures are the old points' and wait for real
    // recordings (frontend/CLAUDE.md). A second pass the same day gave
    // each title its own shape and took out repeated words: the second and
    // third both ran "noun, past verb ... time", "filled" stood in three
    // places, and the first's body repeated the heading's "type once".
    {
      title: "Skip the retyping",
      icon: TextboxIcon,
      body: "Your contact details, work history, school and links go into every form, straight from your profile.",
      points: [
        "Contact details, education and work history",
        "On Greenhouse, Lever, Ashby, Workday and more",
        "A new written question waits for you",
      ],
      visual: FillVisual,
      fills: true,
      turn: 14700,
    },
    {
      title: "Applications that run side by side",
      // Browser windows: each form opens in its own tab (the user's pick,
      // 2026-11-21).
      icon: BrowsersIcon,
      body: "Pick jobs from your list. Each one gets filled out in the background while you do something else.",
      visual: QueueVisual,
      fills: true,
      turn: 12700,
    },
    {
      title: "Answer a question only once",
      // The answer to the problems' card on written questions. A student's
      // own Claude drafts essay answers through the connector, or the
      // student writes them on Written Answers; Check and Save runs
      // WorkIt's checks on each; a saved answer fills later forms
      // (frontend/docs/screens.md, Auto Apply). Its icon is a pencil on a line, for
      // writing (the user's pick, 2026-11-21). An article two deep was
      // drawn for it first and went the same day: beside the browser
      // windows of the point above, both read as a box behind a box.
      icon: PencilLineIcon,
      body: "WorkIt keeps your written answers and reuses them on later forms. Your own Claude can draft them, and each one is checked first.",
      visual: AnswerVisual,
      fills: true,
      turn: 13200,
    },
    {
      title: "Submit it yourself, or let WorkIt",
      // True of the desktop app, which presses Submit on a form the student
      // approves (ADR 0006); it was written ahead of it (the user's call,
      // 2026-11-21). The extension never submits: the student always clicks
      // the real Submit. It was "You click Submit,
      // every time", with "Up to five applications fill at once" in its
      // body: no count of forms on the site now.
      icon: CursorClickIcon,
      body: "Review each form and click Submit yourself, or let WorkIt submit for you.",
      visual: SubmitVisual,
      fills: true,
      turn: 12500,
    },
  ],
  howItWorks: {
    title: "From your matches to filled applications",
    steps: [
      { title: "Get the desktop app", body: "Download WorkIt, or use it in your browser." },
      { title: "Queue your jobs", body: "Add jobs to Up Next, then pick the ones to fill." },
      {
        title: "Check each one",
        body: "WorkIt fills each application and flags anything it needs from you.",
      },
      { title: "Approve it", body: "Nothing is sent until you say so." },
    ],
  },
  faqs: [
    WHO_SUBMITS,
    {
      question: "Can it fill more than one application at once?",
      answer: "Yes. It fills several side by side, and the rest wait in Up Next.",
    },
    {
      question: "What about written questions?",
      answer:
        "A question you answered before fills from your saved answers. For a new one, the desktop app drafts an answer for you to check. In your browser, you write it, or your own Claude drafts it.",
    },
    {
      question: "Do I need the desktop app?",
      answer:
        "No, but it does more of the work. The app fills forms in its own Chrome window, so yours stays free, and sends the ones you approve. In your browser, WorkIt’s Chrome extension fills them in your own tabs.",
    },
  ],
  cta: {
    title: "Let WorkIt do the typing",
    subtitle: "Sign up free and queue your first best matches.",
  },
};

export default content;
