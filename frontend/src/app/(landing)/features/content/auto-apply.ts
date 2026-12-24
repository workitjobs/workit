/*
 * The Auto Apply page. Every line is a product claim, checked against auto
 * apply as built (autofiller_extension/CLAUDE.md):
 * the student queues jobs; the extension fills up to five applications at
 * once, each in its own tab, from the profile, the bank and the saved
 * answers; it attaches the default resume, which the student can change in
 * its panel; WorkIt writes no answer to a new written question; and it never
 * submits. Never say WorkIt submits, sends or applies.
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
 * `onMac` is the one part about the WorkIt app, the desktop app for Mac
 * and Windows (the field keeps its name from when it was Mac only), and its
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

import { DESKTOP_DOWNLOAD_URL } from "@/lib/auto-apply-desktop";

import { AutoApplyAnimation, QueueSceneAnimation } from "../animations";
import type { FeatureContent } from "../types";
import { AttachVisual, FillVisual, QueueVisual, SubmitVisual } from "../visuals/auto-apply";

const content: FeatureContent = {
  line: "Applications filled in for you. You click Submit.",
  meta: {
    title: "Auto Apply",
    description:
      "Type your details once. WorkIt fills in each application, and nothing is sent until you approve it.",
  },
  hero: {
    title: "Type your details once. Apply in parallel.",
    subtitle:
      "Queue the jobs you want. The WorkIt Chrome extension opens each application on the company’s site and fills it in from your profile, and you check every one before you submit it.",
  },
  animation: AutoApplyAnimation,
  onMac: {
    title: "In the WorkIt app, your queue fills while you work",
    body: "The WorkIt app, for Mac and Windows, opens each job in its own Chrome window, fills out the form and writes the essay answers from your experiences. When a form needs you, it asks. Nothing is sent until you approve it.",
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
        "A new written question waits for your answer",
      ],
      visual: FillVisual,
    },
    {
      title: "Applications that run side by side",
      // Browser windows: each form opens in its own tab (the user's pick,
      // 2026-11-21).
      icon: BrowsersIcon,
      body: "Pick jobs from your list. Each one opens in its own tab and gets completed in the background while you do something else.",
      visual: QueueVisual,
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
      visual: AttachVisual,
    },
    {
      title: "Submit it yourself, or let WorkIt",
      // AHEAD OF THE APP (the user's call, 2026-11-21): letting WorkIt
      // submit is being built by a teammate while this page is written, and
      // the extension does not submit today (autofiller_extension/CLAUDE.md:
      // the student always clicks the real Submit). Do not ship this line
      // before that option is live; until then the true line is "Look each
      // form over and click Submit yourself." It was "You click Submit,
      // every time", with "Up to five applications fill at once" in its
      // body: no count of forms on the site now.
      icon: CursorClickIcon,
      body: "Review each form and click Submit yourself, or let WorkIt submit for you.",
      visual: SubmitVisual,
    },
  ],
  howItWorks: {
    title: "From your matches to filled applications",
    steps: [
      { title: "Add the extension", body: "Add WorkIt to Chrome from the Chrome Web Store." },
      { title: "Queue your jobs", body: "Add jobs to Up Next, then pick the ones to fill." },
      { title: "Check each one", body: "The extension fills each application in its own tab." },
      { title: "Click Submit", body: "You send every application yourself." },
    ],
  },
  faqs: [
    {
      question: "Does WorkIt submit applications for me?",
      answer:
        "No. WorkIt fills in each application, and you check it and click Submit yourself, every time.",
    },
    {
      question: "How many applications does it fill at once?",
      answer: "Up to five, each in its own tab. The rest wait in Up Next.",
    },
    {
      question: "What about written questions?",
      answer:
        "A question you answered before fills from your saved answers. A new one is yours to write: the form waits for you.",
    },
    {
      question: "Do I need the Chrome extension?",
      // The Mac app's answer only once there is a build to download
      // (lib/auto-apply-desktop.ts, KAN-922).
      answer: DESKTOP_DOWNLOAD_URL
        ? "Not with the WorkIt app. The WorkIt extension fills applications in your own Chrome. The WorkIt app, on the Download page, fills several at once in its own Chrome windows."
        : "Yes. Auto Apply fills applications in your own Chrome, through the WorkIt extension.",
    },
  ],
  cta: {
    title: "Let WorkIt do the typing",
    subtitle: "Sign up free and queue your first best matches.",
  },
};

export default content;
