import {
  ArrowDownIcon,
  ArrowUUpLeftIcon,
  ArrowUUpRightIcon,
  CheckIcon,
  DotsSixVerticalIcon,
  FileArrowDownIcon,
  FilePdfIcon,
  FolderUserIcon,
  PencilSimpleIcon,
} from "@phosphor-icons/react/ssr";
import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";

import { STAGE_COLOR, STAGE_LABEL, type StageKey } from "@/app/(seeker)/stage-colors";
import { Cursor } from "@/components/cursor";
import { cn } from "@/lib/cn";
import { matchColor, matchTier } from "@/lib/match";

import { heroFits } from "./data";
import { FaviconLogo } from "./favicon-logo";
import { autoApplyFeature, followedJob, resumeFeature } from "./feature-data";
import { FEATURES, type FeatureSlug } from "./features/catalog";
import { FeatureIcon } from "./features/feature-icon";
import { HoldOffscreen } from "./hold-offscreen";
import { GLASS_SKY, StudioBox, studioGround } from "./layout-parts";
import { RESUME_FACE } from "./resume-face";

/**
 * The whole pipeline (KAN-923's hero, redrawn 2026-11-21; under That's why
 * WorkIt exists since 2026-11-23, why-exists.tsx): one application start
 * to finish, as four cells of the page's own drafting grid. Each cell is a product, in the
 * order a search meets them, with its mark and name over one framed box
 * (`StudioBox`, on the product's own sky, as its section further down the
 * page): the resume reworded for the posting, the posting's match, the
 * form filled and sent by the student, and the application moving to
 * Applied in the tracker. Every cell shows the followed application
 * (`followedJob`), so the four read as one story.
 *
 * **Every line of text is real words** (the user's call, 2026-12-24: grey
 * bars for text "don't resemble the real app and look like AI"). A picture
 * this small holds one piece of the app close up, never a whole screen
 * shrunk, and each does one thing: what it was, then what WorkIt or the
 * student made of it (`Swap`).
 *
 * **Each card stands in a glass frame, and the piece the scene is about
 * steps out over its edge** (`Glass`, `LIFTED`; the user, 2026-12-24:
 * "they still look kind of boring"). Four white cards centred on four
 * pastels had one depth and no focal point. Now the reworded line, the
 * match ring, the Submit button and the Stripe row are the largest thing
 * in their picture and rise as they change, and a glint crosses the glass
 * as the scene lands. Shapes in the feature's colour behind the glass were
 * tried and turned down: under a card this large only their corners
 * showed.
 *
 * It plays as a wave (2026-12-08): a line in the product's colour fills
 * along each cell's top rule (the product rows' own fill line,
 * `.row-fill`) while its 1.6s scene plays, each cell starting 0.25s
 * after the one before, so all four payoffs are on screen within about
 * 3s; they hold, then clear and play again in the same wave. One cell
 * at a time, the last payoff came 14.5s in, after most readers had
 * scrolled on; at 2.4s a scene, the wave still read as slow. As
 * the section arrives (`.pipe-arrive`) the cells are drawn left to right,
 * each dragged out from its corner with an ink square as its handle, and
 * each scene starts as its frame closes (the `load-*` rules and
 * `.pipe-anim` in landing.css). All CSS on the server's HTML,
 * opacity and transform only, stopped off screen (`HoldOffscreen`) and
 * finished and still with reduced motion.
 *
 * Why this shape (the user's calls): the first makeover hero was a mosaic
 * of flat pastel tiles on a grey panel, built in a look the rest of the
 * page did not have, and it read as off beside the untouched sections. So
 * the hero is drawn from what the page already uses (the drafting grid,
 * the framed boxes, the feature marks, white cards with slate shadows),
 * and it shows all four products where the tile grid before it showed Job
 * Matching alone.
 *
 * Each scene is drawn at 252 × 201px with every size in em, and the box
 * sets the em from its own width (`.pipe-stage`), so a scene is the same
 * picture at any width. On a phone the cells are one row that swipes
 * sideways, so a box is about 268px wide and its words can be read. Each
 * cell is a link to its product's section; its name is the link's text
 * and the scene is hidden from screen readers.
 */
const STAGES: { slug: FeatureSlug; scene: ReactNode }[] = [
  { slug: "resumes", scene: <ResumeScene /> },
  { slug: "matching", scene: <MatchScene /> },
  { slug: "auto-apply", scene: <ApplyScene /> },
  { slug: "tracker", scene: <TrackerScene /> },
];

export function HeroPipeline({ className }: { className?: string }) {
  return (
    <HoldOffscreen className={cn("pipe relative lg:-mx-6", className)}>
      {/* Below sm the cells are one row that swipes sideways, a cell at
          78% of the row so the next one shows at the edge: two by two on a
          phone, each box was 165px wide and the words in its scene 6 to
          8px tall. The row runs to the screen's edges (`-mx-4`). From sm
          it is the grid: two by two, then four across from lg. */}
      <ul className="relative -mx-4 flex snap-x snap-mandatory scroll-pl-4 [scrollbar-width:none] gap-3 overflow-x-auto px-4 sm:mx-0 sm:grid sm:grid-cols-2 sm:gap-4 sm:overflow-visible sm:px-0 lg:grid-cols-4 lg:gap-0 [&::-webkit-scrollbar]:hidden">
        {STAGES.map(({ slug, scene }, i) => {
          const feature = FEATURES[slug];
          return (
            <li
              key={slug}
              className="relative w-[78%] shrink-0 snap-start sm:w-auto lg:px-4 lg:pt-4"
              style={{ "--i": i } as CSSProperties}
            >
              {/* The whole cell is a link to its product's section further
                  down the page (the sections' ids are the slugs, as
                  the product sections' ids): a visitor who sees a product
                  here tries to click it. Its name is the link's text; the
                  scene is decoration. */}
              <Link href={`/#${slug}`} className="group block rounded-2xl">
                <span
                  aria-hidden="true"
                  className="pipe-anim pipe-fill absolute inset-x-0 top-0 hidden h-0.5 origin-left lg:block"
                  style={{ background: feature.glow }}
                />
                <p className="text-ink flex items-center gap-2 text-sm font-medium">
                  <FeatureIcon feature={feature} />
                  {feature.name}
                  <ArrowDownIcon
                    aria-hidden="true"
                    className="text-ink-meta ml-auto size-4 transition-transform duration-200 group-hover:translate-y-0.5"
                  />
                </p>
                <StudioBox
                  ground={studioGround({ glow: feature.glow, strength: GLASS_SKY })}
                  className="pipe-scene mt-3 aspect-[5/4]"
                >
                  <div aria-hidden="true" className="pipe-stage">
                    {scene}
                  </div>
                </StudioBox>
              </Link>
            </li>
          );
        })}
      </ul>
      {/* The grid's own lines, from lg up: a rule across the window at the
          cells' top, one down between each pair of cells to the frame's
          foot (1.5rem below, `DraftLines`' gap in why-exists.tsx), and an ink
          square at every crossing, as the frame's corners have. */}
      <span aria-hidden="true" className="pipe-lines">
        <span className="draft-h top-0" />
        {[25, 50, 75].map((x, k) => (
          <span key={x} className="pipe-v" style={{ left: `${x}%`, "--k": k } as CSSProperties} />
        ))}
        {[0, 25, 50, 75, 100].map((x, k) => (
          <i key={x} className="top-0" style={{ left: `${x}%`, "--k": k } as CSSProperties} />
        ))}
        {/* The foot's squares, the frame's two corners among them
            (`DraftLines first` draws none). Each but the first is a cell's
            handle on load (`.pipe-handle`): it rides the cell's corner as
            the cell is drawn, then rests here. `--k` is that cell. */}
        {[0, 25, 50, 75, 100].map((x, k) => (
          <i
            key={x}
            className={k === 0 ? "top-full" : "pipe-handle top-full"}
            style={{ left: `${x}%`, "--k": k - 1 } as CSSProperties}
          />
        ))}
      </span>
    </HoldOffscreen>
  );
}

/**
 * The same four cells two by two, for the auth screens' scene half
 * (components/auth-frame.tsx, the user's pick of two directions,
 * 2026-11-22): the right half of that frame is two of the hero's columns
 * wide, so each cell keeps the width it has on the home page, and the
 * frame's own lines rule the half in four. The rows share the frame's
 * height and each cell's content is centred in its own. The cells are no
 * links here and the whole block is decoration: beside a form, a picture
 * that takes a click would take it from the form. It plays the hero's
 * loop on the hero's clock, and each cell is drawn out from its corner on
 * load by the same rule (`.pipe li` in landing.css), with the frame's
 * handles (auth-frame.css).
 */
export function PipelineQuad() {
  return (
    <HoldOffscreen className="pipe h-full">
      <ul className="grid h-full grid-cols-2 grid-rows-2">
        {STAGES.map(({ slug, scene }, i) => {
          const feature = FEATURES[slug];
          return (
            <li
              key={slug}
              className="relative flex flex-col justify-center p-4"
              style={{ "--i": i } as CSSProperties}
            >
              <span
                className="pipe-anim pipe-fill absolute inset-x-0 top-0 h-0.5 origin-left"
                style={{ background: feature.glow }}
              />
              <p className="text-ink flex items-center gap-2 text-sm font-medium">
                <FeatureIcon feature={feature} />
                {feature.name}
              </p>
              <StudioBox
                ground={studioGround({ glow: feature.glow, strength: GLASS_SKY })}
                // Held to half the window less the frame's two bars, so a
                // short window is not made to scroll by a decoration.
                className="pipe-scene mt-3 aspect-[5/4] max-w-[max(15.75rem,calc((100svh-16.75rem)*0.625))]"
              >
                <div className="pipe-stage">{scene}</div>
              </StudioBox>
            </li>
          );
        })}
      </ul>
    </HoldOffscreen>
  );
}

/** A white card in a glass frame on a scene's sky (`.pipe-glass`,
 *  landing.css): a clear band with a bright rim, and a glint that crosses it
 *  once as the scene lands. `className` places the frame, `inner` pads the
 *  card. */
function Glass({
  className,
  inner,
  face,
  children,
}: {
  className?: string;
  inner?: string;
  /** The card's typeface, where it is a page of its own. */
  face?: string;
  children?: ReactNode;
}) {
  return (
    <div
      className={cn("pipe-glass absolute inset-x-[0.85em] rounded-[1.15em] p-[0.42em]", className)}
    >
      <span className="absolute inset-0 overflow-hidden rounded-[inherit]">
        <span className="pipe-anim pipe-glint absolute inset-y-0 left-0 w-1/2" />
      </span>
      <div
        className={cn("relative h-full rounded-[0.75em] bg-white", inner)}
        style={{ fontFamily: face }}
      >
        {children}
      </div>
    </div>
  );
}

/** The one piece a scene is about, lifted out over the glass frame's edge
 *  as it changes. */
const LIFTED = "pipe-lift absolute bg-white shadow-[var(--pipe-lift)]";

/** One moment of a scene, in the order they play (`.pipe-a` to `.pipe-e`,
 *  landing.css). */
type Beat = "a" | "b" | "c" | "d" | "e";
const BEAT: Record<Beat, string> = {
  a: "pipe-anim pipe-a",
  b: "pipe-anim pipe-b",
  c: "pipe-anim pipe-c",
  d: "pipe-anim pipe-d",
  e: "pipe-anim pipe-e",
};

/** What a piece becomes, laid over what it was: `after` is opaque and
 *  covers `before` in one grid cell, so nothing has to fade out first and
 *  the finished picture is right with no motion at all. */
function Swap({
  at,
  before,
  after,
  className,
}: {
  at: Beat;
  before: ReactNode;
  after: ReactNode;
  className?: string;
}) {
  return (
    <span className={cn("grid *:[grid-area:1/1]", className)}>
      {before}
      <span className={cn(BEAT[at], "grid")}>{after}</span>
    </span>
  );
}

/** A keyword the rewording put on the page: the tint draws in under it. */
function Marked({ children }: { children: ReactNode }) {
  return (
    <span className="relative isolate whitespace-nowrap">
      <span
        className={cn(
          BEAT.d,
          "pipe-draw bg-advanced/20 absolute -inset-x-[0.1em] inset-y-0 -z-10 rounded-[0.25em]",
        )}
      />
      {children}
    </span>
  );
}

/** Resume Builder: the editor close up, its toolbar over the page. The
 *  bullet under the pointer shows the six dots that drag it, is reworded
 *  with the posting's keywords, and says so with an Undo. The bullet says
 *  the same work before and after: Tailor rewords, it never invents. It was
 *  two keyword chips over a loose page, with no tool in it (2026-12-24, the
 *  user: "I don't see any tools or editor related assets"). */
function ResumeScene() {
  const [typescript, rest] = resumeFeature.job.keywords;
  return (
    <>
      <Glass className="top-[0.9em] -bottom-[1.2em]" inner="overflow-hidden">
        <div className="flex h-[2.1em] items-center gap-[0.5em] border-b border-slate-900/10 px-[0.7em]">
          <Swap
            at="b"
            before={<ArrowUUpLeftIcon className="text-ink-faint size-[0.85em]" />}
            after={<ArrowUUpLeftIcon className="size-[0.85em] bg-white" />}
          />
          <ArrowUUpRightIcon className="text-ink-faint size-[0.85em]" />
          <span className="flex h-[1.5em] items-center gap-[0.3em] rounded-[0.4em] border border-slate-900/15 px-[0.45em]">
            <FolderUserIcon className="size-[0.75em]" />
            <span className="text-[0.6em] font-medium whitespace-nowrap">Add Experiences</span>
          </span>
          <span className="bg-brand ml-auto grid size-[1.5em] place-items-center rounded-[0.4em] text-white">
            <FileArrowDownIcon className="size-[0.85em]" />
          </span>
        </div>
        <div className="px-[1.1em] pt-[0.4em] lining-nums" style={{ fontFamily: RESUME_FACE }}>
          <PageHeading>Projects</PageHeading>
          <p className="mt-[0.3em] flex items-baseline justify-between">
            <span className="text-[0.74em] font-bold">Budget Tracker</span>
            <span className="text-[0.64em] italic">React, Node.js</span>
          </p>
          <PageHeading className="mt-[5.3em]">Technical Skills</PageHeading>
        </div>
      </Glass>
      <div
        className={cn(
          BEAT.b,
          LIFTED,
          "inset-x-[0.4em] top-[6.35em] flex gap-[0.25em] rounded-[0.6em] py-[0.55em] pr-[0.7em] pl-[0.4em]",
        )}
      >
        <DotsSixVerticalIcon
          weight="bold"
          className="text-ink-meta mt-[0.05em] size-[0.9em] shrink-0"
        />
        <div className="lining-nums" style={{ fontFamily: RESUME_FACE }}>
          <Swap
            at="b"
            before={<Bullet>Built a budget tracker that 200 students use every week</Bullet>}
            after={
              <Bullet>
                Built a <Marked>{typescript}</Marked> budget tracker on <Marked>{rest}</Marked> that
                200 students use every week
              </Bullet>
            }
          />
        </div>
        <span
          className={cn(
            BEAT.d,
            "pipe-rise absolute right-[0.7em] -bottom-[1.2em] flex items-center gap-[0.35em] rounded-full bg-white py-[0.3em] pr-[0.6em] pl-[0.35em] shadow-[var(--mk-shadow-float)]",
          )}
        >
          <span className="bg-advanced-tint text-advanced grid size-[1.15em] place-items-center rounded-full">
            <PencilSimpleIcon weight="bold" className="size-[0.6em]" />
          </span>
          <span className="text-[0.62em] font-semibold">Reworded</span>
          <span className="mx-[0.1em] h-[0.9em] w-px bg-slate-900/15" />
          <ArrowUUpLeftIcon className="size-[0.75em]" />
          <span className="text-[0.62em] font-medium">Undo</span>
        </span>
      </div>
    </>
  );
}

function PageHeading({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className={cn("border-b border-slate-900/40 pb-[0.15em]", className)}>
      <span className="block text-[0.66em] leading-tight tracking-[0.05em] uppercase">
        {children}
      </span>
    </div>
  );
}

/** Three lines' room, before and after, so the piece keeps its height. */
function Bullet({ children }: { children: ReactNode }) {
  return (
    <span className="block bg-white">
      <span className="flex min-h-[3.9em] gap-[0.4em] text-[0.76em] leading-[1.3]">
        <span>•</span>
        <span>{children}</span>
      </span>
    </span>
  );
}

/** Job Matching: the posting's match fills to its score, then says why, in
 *  the app's own reasons (backend matching/highlights.py). */
function MatchScene() {
  const { title, company, domain, score } = followedJob;
  return (
    <>
      <Glass className="top-[1em]" inner="px-[0.85em] pt-[0.85em] pb-[1em]">
        <div className="flex items-center gap-[0.6em]">
          <FaviconLogo domain={domain} eager className="size-[2em] rounded-[0.5em]" />
          <div className="min-w-0">
            <p className="truncate text-[0.74em] leading-tight font-semibold">{title}</p>
            <p className="text-ink-meta mt-[0.1em] text-[0.68em] leading-tight">{company}</p>
          </div>
        </div>
        <div className="mt-[0.85em] border-t border-slate-900/[0.08] pt-[0.85em]">
          <p className={cn(BEAT.c, "text-[0.86em] font-semibold whitespace-nowrap")}>
            {matchTier(score)}
          </p>
          {REASONS.map((reason, i) => (
            <p
              key={reason}
              className={cn(
                BEAT[i === 0 ? "d" : "e"],
                "pipe-rise mt-[0.45em] flex items-center gap-[0.3em] whitespace-nowrap",
              )}
            >
              <CheckIcon weight="bold" className="text-positive-ink size-[0.75em] shrink-0" />
              <span className="text-[0.68em]">{reason}</span>
            </p>
          ))}
        </div>
      </Glass>
      <div
        className={cn(
          BEAT.c,
          LIFTED,
          "right-[0.35em] bottom-[0.55em] grid size-[5.2em] place-items-center rounded-full",
        )}
      >
        <svg viewBox="0 0 40 40" className="absolute inset-[0.45em] -rotate-90">
          <circle
            cx="20"
            cy="20"
            r="17"
            fill="none"
            strokeWidth="5"
            className="stroke-slate-900/10"
          />
          <circle
            cx="20"
            cy="20"
            r="17"
            fill="none"
            strokeWidth="5"
            strokeLinecap="round"
            pathLength={100}
            strokeDasharray="100"
            className="pipe-anim pipe-ring"
            style={
              {
                stroke: matchColor(score),
                strokeDashoffset: "var(--ring-rest)",
                "--ring-rest": 100 - score,
              } as CSSProperties
            }
          />
        </svg>
        <span className={cn(BEAT.c, "pipe-pop text-[1.12em] font-semibold tabular-nums")}>
          {score}%
        </span>
      </div>
    </>
  );
}

const REASONS = ["Uses 3 of your skills", "Fits your major"];

/** The three fields the scene fills, from the tour's sample application. */
const applyField = (id: string) =>
  autoApplyFeature.sections.flatMap((section) => section.fields).find((field) => field.id === id)!;

/** One field of the company's form: empty, then typed in, in the green the
 *  extension leaves on what it filled. */
function FormField({ id, at, file }: { id: string; at: Beat; file?: boolean }) {
  const { label, value } = applyField(id);
  return (
    <div className="min-w-0">
      <p className="text-ink-muted text-[0.62em] leading-tight font-medium">{label}</p>
      <div className="relative mt-[0.2em] h-[1.45em] overflow-hidden rounded-[0.4em] shadow-[inset_0_0_0_1px_rgb(15_23_42/0.16)]">
        <span
          className={cn(
            BEAT[at],
            "bg-positive-tint absolute inset-0 rounded-[0.4em] shadow-[inset_0_0_0_1px_color-mix(in_srgb,var(--color-positive)_45%,transparent)]",
          )}
        />
        {/* Typed: a window slides in from the left while its words slide
            the other way, so the words stand still and are uncovered. */}
        <span className={cn(BEAT[at], "pipe-type absolute inset-0 overflow-hidden")}>
          <span
            className={cn(
              BEAT[at],
              "pipe-typed flex h-full items-center gap-[0.35em] px-[0.55em] whitespace-nowrap",
            )}
          >
            {file && <FilePdfIcon className="text-danger size-[0.95em] shrink-0" />}
            <span className="text-[0.7em]">{value}</span>
            {file && (
              <CheckIcon weight="bold" className="text-positive-ink ml-auto size-[0.75em]" />
            )}
          </span>
        </span>
      </div>
    </div>
  );
}

/** Auto Apply: the company's own form fills in, the tailored resume
 *  attached, and the student's pointer presses Submit. */
function ApplyScene() {
  const button = "flex h-[2.35em] items-center justify-center gap-[0.35em] rounded-[0.65em]";
  return (
    <>
      <Glass className="top-[0.75em]" inner="px-[0.85em] pt-[0.7em] pb-[1.75em]">
        <p className="truncate text-[0.74em] leading-tight font-semibold">
          Apply to {followedJob.company}
        </p>
        <div className="mt-[0.45em] grid grid-cols-2 gap-x-[0.6em] gap-y-[0.4em]">
          <FormField id="first" at="a" />
          <FormField id="last" at="b" />
          <div className="col-span-2">
            <FormField id="resume" at="c" file />
          </div>
        </div>
      </Glass>
      <div className={cn(BEAT.e, LIFTED, "inset-x-[0.4em] bottom-[0.85em] rounded-[0.65em]")}>
        <Swap
          at="e"
          before={
            <span className={cn(button, "bg-ink text-white")}>
              <span className="text-[0.8em] font-semibold">Submit application</span>
            </span>
          }
          after={
            <span className={cn(button, "bg-positive-ink text-white")}>
              <CheckIcon weight="bold" className="size-[0.9em]" />
              <span className="text-[0.8em] font-semibold">Submitted</span>
            </span>
          }
        />
        <Cursor
          shape="hand"
          className={cn(BEAT.d, "pipe-point absolute top-[1.45em] left-[10.9em]")}
        />
      </div>
    </>
  );
}

/** Application Tracker: the application that was just sent moves from Saved
 *  to Applied, in the list with the student's others. The stages' names and
 *  colours are the app's (stage-colors.ts). */
function TrackerScene() {
  const [datadog, figma] = heroFits.filter((fit) => fit.company !== followedJob.company);
  const day = "text-ink-meta block bg-white text-[0.64em] leading-tight whitespace-nowrap";
  return (
    <>
      <Glass className="top-[0.75em]">
        <div className="text-ink-muted flex justify-between px-[0.85em] pt-[0.6em]">
          <span className="text-[0.62em] font-semibold">Company</span>
          <span className="text-[0.62em] font-semibold">Stage</span>
        </div>
        {/* The lifted row's own place in the list. */}
        <div className="h-[3.45em]" />
        <TrackerRow {...datadog} day={<span className={day}>Nov 12, 1 PM</span>}>
          <StagePill stage="interviewing" />
        </TrackerRow>
        <TrackerRow {...figma} day={<span className={day}>Applied Sep 28</span>}>
          <StagePill stage="applied" />
        </TrackerRow>
      </Glass>
      <div className={cn(BEAT.b, LIFTED, "inset-x-[0.4em] top-[2.75em] rounded-[0.75em]")}>
        <TrackerRow
          {...followedJob}
          className="h-[3em] border-t-0 px-[1.3em]"
          day={
            <Swap
              at="b"
              before={<span className={day}>Saved Oct 1</span>}
              after={<span className={day}>Applied today</span>}
            />
          }
        >
          <Swap
            at="b"
            className="justify-items-end"
            before={<StagePill stage="saved" />}
            after={<StagePill stage="applied" />}
          />
        </TrackerRow>
      </div>
    </>
  );
}

function StagePill({ stage }: { stage: StageKey }) {
  const { tint, onTint } = STAGE_COLOR[stage];
  return (
    <span className="rounded-full bg-white">
      <span className={cn("block rounded-full px-[0.55em] py-[0.32em]", tint, onTint)}>
        <span className="block text-[0.64em] leading-tight font-medium">{STAGE_LABEL[stage]}</span>
      </span>
    </span>
  );
}

/** One application in the tracker's list. */
function TrackerRow({
  company,
  domain,
  day,
  className,
  children,
}: {
  company: string;
  domain: string;
  day: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "flex h-[2.6em] items-center gap-[0.5em] border-t border-slate-900/[0.07] px-[0.85em]",
        className,
      )}
    >
      <FaviconLogo domain={domain} eager className="size-[1.75em] rounded-[0.45em]" />
      <div className="mr-auto min-w-0">
        <p className="text-[0.74em] leading-tight font-semibold">{company}</p>
        <div className="mt-[0.1em]">{day}</div>
      </div>
      {children}
    </div>
  );
}
