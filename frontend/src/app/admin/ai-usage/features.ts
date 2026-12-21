import { ListMagnifyingGlassIcon } from "@phosphor-icons/react/ssr";
import type { ComponentType } from "react";

import { LightningRoundedIcon } from "@/components/custom-icons";
import { SparkleIcon, TailorIcon, UploadIcon } from "@/components/icons";
import { featureName, OTHER } from "@/lib/ai-usage";

/**
 * The AI Usage page's features and the text behind each "?" (KAN-439, the
 * layout the user asked for on 2026-12-09): every AI feature a student can
 * use, then the Mac app, in the order a student meets them. Each keeps one
 * name, one icon, one colour and one text in every card, so the chart's
 * key and tooltip, the table's rows and the tips say the same thing.
 *
 * AN ICON NAMES A FEATURE; ITS COLOUR ONLY TIES IT TO THE CHART (the
 * user's ask, 2026-12-09: "icons rather than just colors"). The icon is
 * the mark the website already uses for that feature where it has one:
 * the upload button's arrow, Tailor's note and pencil (KAN-518), Auto
 * Apply's bolt from the sidebar. The colours are the chart palette
 * (`--chart-1`, `-2`, `-3`, `-5`), each at least 3:1 on white, so a 14px
 * glyph drawn in one still reads; red (`--chart-4`) stays for failures.
 *
 * Job matching is not one: it runs free on the team computer, with no
 * limit. Scout, Intake and the Editor Assistant are hidden on the website,
 * and the Chrome extension calls no model. A feature not listed here shows
 * only when the period called it (`featureOf`): the AI mark in grey, since
 * grey is the admin pages' colour for what is by design.
 */

export type AiFeature = {
  key: string;
  name: string;
  /** What it does in a few words, under its name in the Features card and on its tile's hover in Models. */
  line: string;
  /** What the feature is, in full. */
  help: string;
  /** Its mark, before its name in every card. */
  Icon: ComponentType<{ className?: string }>;
  /** Its colour: its bars in the chart and its icon everywhere. A CSS colour. */
  color: string;
  /** A grey tag after the name: a feature no student can use yet. */
  note?: string;
};

export const AI_FEATURES: readonly AiFeature[] = [
  {
    key: "parsing",
    name: featureName("parsing"),
    line: "Reads an uploaded resume",
    help: "The AI reads an uploaded resume into the student's Experiences. Only AI readings count. After the day's limit, the rule-based parser reads uploads, and they do not count.",
    Icon: UploadIcon,
    color: "var(--color-chart-1)",
  },
  {
    key: "tailor",
    name: featureName("tailor"),
    line: "Rewrites a resume for one job",
    help: "The AI rewrites a resume's bullets for one job posting. Each Tailor run is one call.",
    Icon: TailorIcon,
    color: "var(--color-chart-2)",
  },
  {
    key: "keywords",
    name: featureName("keywords"),
    line: "Finds a posting's keywords",
    help: "The AI reads a job posting's keywords once: the job import reads each new posting, and Tailor reads one the import missed. After that, every student uses the saved keywords for free.",
    Icon: ListMagnifyingGlassIcon,
    color: "var(--color-chart-3)",
  },
  {
    key: "mac",
    name: featureName("mac"),
    line: "Fills forms in WorkIt Auto Apply",
    help: "WorkIt Auto Apply, the Mac app, asks WorkIt's server to write and check answers. No student can download it yet, so these calls are the team's tests.",
    Icon: LightningRoundedIcon,
    color: "var(--color-chart-5)",
    note: "Not Public Yet",
  },
];

/**
 * A feature's look by its key: its own, or, for a feature hidden on the
 * website or a call that named none, the AI mark in grey.
 */
export function featureOf(key: string): AiFeature {
  return (
    AI_FEATURES.find((f) => f.key === key) ?? {
      key,
      name: featureName(key === OTHER ? null : key),
      line: key === OTHER ? "Calls that named no feature" : "Hidden on the website",
      help:
        key === OTHER
          ? "AI calls that named no feature. A model call added without its feature= lands here."
          : "A feature hidden on the website. Only a direct call to its route reaches the model.",
      Icon: SparkleIcon,
      color: "var(--color-ink-subtle)",
    }
  );
}

/** What each other "?" says. One text per idea, so a label says the same thing wherever it shows. */
export const AI_HELP = {
  calls:
    "Each time WorkIt asked a model for an answer, in the period you picked. A call one model refused and the next model answered counts twice.",
  tokens:
    "The text a model reads and writes, counted in pieces of about four letters. Free plans limit tokens each minute and each day.",
  cost: "What these tokens would cost at each model's paid price. WorkIt pays nothing today: every call uses a free plan.",
  uploadToday:
    "AI readings today, against the pool that all students share each day. When the pool is used up, the rule-based parser reads uploads until it resets at 7 PM ET (8 PM in summer).",
  // One tip for the table, none per column (the user's call, 2026-12-09):
  // a column's own name says what it holds, and a tip on each read as noise.
  features:
    "Every AI feature a student can use, and the Mac app, in the period you picked. Paid Cost is what the tokens would cost at each model's paid price; WorkIt pays nothing today. Limit a Student is the most one student can use a day.",
  models:
    "Each model WorkIt called in the period, the features that called it, and its limits now. Groq sends its limits with every answer, so they are as of the model's last call. Gemini sends none: its daily limit comes from the MODEL_LIMITS setting, counted from today's calls. Refused Today counts the calls a provider turned away for a limit; WorkIt then asks the next model.",
  accounts:
    "The 100 accounts that used the most AI in the period, by tokens. Only the account id shows, never a name. Developer marks a team account: the Mac App AI cap never stops it.",
} as const;
