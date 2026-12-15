// The four cells on the connect screen's right half (KAN-934): the website's auth frame shows the home hero's pipeline
// two by two there (PipelineQuad in frontend/src/app/(landing)/hero-pipeline.tsx), and the window shows the same picture
// (the user's call, 2026-11-22). Copied, not imported, as the frame is: the window builds on its own, and Apply moves
// to its own repo (W0). Change it with the website's.
//
// What the copy keeps: the four products in the order a search meets them (Resume Builder, Job Matching, Auto Apply,
// Application Tracker), each with its mark and name over a framed box on its own colour blend, every scene showing the
// one followed application (Stripe's Software Engineer Intern posting at 91%), and the loop (pipeline.css): a line in
// the product's colour fills along the cell's top, its scene plays once, the next cell starts, and after the fourth
// all four clear and it goes round again. On load each cell is drawn out from its corner.
//
// What it changes: its fixed data is written here, not read from the marketing files; the company logos are the
// window's own (Brandfetch by the company's website, as every logo in the window, then the initials), where the
// website loads Google's favicons; and the Auto Apply mark is Phosphor's bolt, the website's rounded bolt being a
// custom icon. The whole picture is decoration (aria-hidden): beside a form, nothing in it takes a click.
import { CheckIcon, CursorIcon, FileTextIcon, KanbanIcon, LightningIcon, TargetIcon } from "@phosphor-icons/react";
import { useState, type CSSProperties, type ReactNode } from "react";

import { logoSources } from "./logo.ts";
import { cx } from "./ui.tsx";

import "./pipeline.css";

// The followed application, and the two the tracker shows beside it (the website's followedJob and heroFits).
const FOLLOWED = { title: "Software Engineer Intern", company: "Stripe", domain: "stripe.com", score: 91 };
const SAVED = [
  { company: "Datadog", domain: "datadoghq.com" },
  { company: "Figma", domain: "figma.com" },
];
// The keywords the student picked for the posting (the website's resumeFeature).
const KEYWORDS = ["TypeScript", "REST APIs"];
// 91 is an Excellent Match (frontend/src/lib/match.ts's TIERS).
const MATCH = { label: "Excellent Match", color: "var(--color-match-excellent)" };

// Each product's mark and colour (the website's features/catalog.ts): `glow` fills the line and blends the box,
// `fill` is the mark's tile.
const STAGES: { name: string; icon: ReactNode; glow: string; fill: string; mesh: [string, string, string, string]; scene: ReactNode }[] = [
  {
    name: "Resume Builder",
    icon: <FileTextIcon />,
    glow: "var(--color-advanced)",
    fill: "var(--color-advanced)",
    mesh: ["#3f8cf0", "#2fd6dc", "#8d86f4", "#a8d6f8"],
    scene: <ResumeScene />,
  },
  {
    name: "Job Matching",
    icon: <TargetIcon />,
    glow: "var(--color-matching)",
    fill: "var(--color-matching-ink)",
    mesh: ["#fb8f45", "#ffcc55", "#f76f8e", "#ffdcb8"],
    scene: <MatchScene />,
  },
  {
    name: "Auto Apply",
    icon: <LightningIcon weight="fill" />,
    glow: "var(--color-positive)",
    fill: "var(--color-positive-ink)",
    mesh: ["#27bd84", "#a3e065", "#22b4cc", "#baf1d2"],
    scene: <ApplyScene />,
  },
  {
    name: "Application Tracker",
    icon: <KanbanIcon />,
    glow: "var(--color-updates)",
    fill: "var(--color-updates)",
    mesh: ["#d655b0", "#ff9274", "#9a6ff2", "#f8c8e8"],
    scene: <TrackerScene />,
  },
];

// A box's ground: the product's colour with a neighbour hue pooled at the lower left, another at the upper right and a
// pale streak between them, each 46% colour and the rest white (the website's studioGround and MESH).
function ground([base, low, high, light]: [string, string, string, string]) {
  const tone = (color: string) => `color-mix(in oklab, ${color} 46%, white)`;
  return [
    `radial-gradient(62% 58% at 84% -6%, ${tone(high)}, transparent 72%)`,
    `radial-gradient(78% 72% at -10% 70%, ${tone(low)}, transparent 68%)`,
    `radial-gradient(58% 40% at 34% 34%, ${tone(light)}, transparent 74%)`,
    tone(base),
  ].join(", ");
}

export function PipelineQuad() {
  return (
    <div aria-hidden className="pipe h-full">
      <ul className="grid h-full grid-cols-2 grid-rows-2">
        {STAGES.map(({ name, icon, glow, fill, mesh, scene }, i) => (
          <li key={name} className="relative flex flex-col justify-center p-[16px]" style={{ "--i": i } as CSSProperties}>
            <span className="pipe-anim pipe-fill absolute inset-x-0 top-0 h-[2px] origin-left" style={{ background: glow }} />
            <p className="flex items-center gap-[8px] text-[14px] leading-[20px] font-medium text-ink">
              <span className="grid size-[24px] shrink-0 place-items-center rounded-[6px] text-white [&>svg]:size-[14px]" style={{ background: fill }}>
                {icon}
              </span>
              {name}
            </p>
            <div className="pipe-scene relative isolate mt-[12px] aspect-[5/4] overflow-hidden rounded-[16px]" style={{ background: ground(mesh) }}>
              <div className="pipe-stage">{scene}</div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** A white piece of mock UI on a scene's colour, its corner and place in em. */
function Card({ className, children }: { className?: string; children?: ReactNode }) {
  return <div className={cx("absolute rounded-[0.75em] bg-white shadow-[var(--shadow-float)]", className)}>{children}</div>;
}

/** A grey bar that stands for a line of text. */
function Bar({ className }: { className?: string }) {
  return <span className={cx("block h-[0.34em] rounded-full bg-slate-900/[0.12]", className)} />;
}

/** A company's logo at a scene's size: the window's own sources (logo.ts), over the initial till one loads. */
function SceneLogo({ company, domain, className }: { company: string; domain: string; className?: string }) {
  const [shown, setShown] = useState(0);
  const url = logoSources({ company_domain: domain }, __BRANDFETCH_CLIENT_ID__)[shown];
  return (
    <span className={cx("relative grid shrink-0 place-items-center overflow-hidden bg-inert-tint font-semibold text-ink-meta", className)}>
      <span className="text-[0.6em]">{company.charAt(0)}</span>
      {url && <img src={url} alt="" className="absolute inset-0 size-full object-cover" onError={() => setShown((n) => n + 1)} />}
    </span>
  );
}

/** Resume Builder: the resume, two lines reworded for the posting in the product's blue as the keywords tick off. */
function ResumeScene() {
  return (
    <>
      <Card className="top-[1.2em] left-[1.1em] h-[12em] w-[7.6em] rounded-b-none px-[0.85em] py-[1em]">
        <span className="block h-[0.5em] w-1/2 rounded-full bg-ink" />
        <Bar className="mt-[0.55em] w-4/5" />
        <Bar className="mt-[1em] w-1/3 bg-slate-900/30" />
        <Bar className="mt-[0.55em]" />
        <span className="pipe-anim pipe-grow-a mt-[0.55em] block h-[0.34em] w-[88%] rounded-full bg-advanced" />
        <span className="pipe-anim pipe-grow-b mt-[0.55em] block h-[0.34em] w-3/5 rounded-full bg-advanced" />
        <Bar className="mt-[1em] w-1/3 bg-slate-900/30" />
        <Bar className="mt-[0.55em]" />
        <Bar className="mt-[0.55em] w-3/4" />
        <Bar className="mt-[0.55em]" />
      </Card>
      <div className="absolute top-[1.5em] left-[9.4em] grid justify-items-start gap-[0.45em]">
        {KEYWORDS.map((keyword, i) => (
          <span
            key={keyword}
            className={cx(
              "pipe-anim flex items-center gap-[0.3em] rounded-full bg-white px-[0.6em] py-[0.3em] shadow-[var(--shadow-float)]",
              i === 0 ? "pipe-pop-a" : "pipe-pop-b",
            )}
          >
            <CheckIcon weight="bold" className="size-[0.7em] text-advanced" />
            <span className="text-[0.66em] font-medium">{keyword}</span>
          </span>
        ))}
      </div>
    </>
  );
}

// The match ring's glyph (frontend/src/components/match-badge.tsx's MatchGlyph).
const RADIUS = 5.4;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/** Job Matching: the posting's card, its match filling to its band. */
function MatchScene() {
  const { title, company, domain, score } = FOLLOWED;
  return (
    <>
      <Card className="inset-x-[2.2em] top-[2em] h-[4em] bg-white/55 shadow-none" />
      <Card className="inset-x-[1.2em] top-[3em] p-[0.8em]">
        <div className="flex items-center gap-[0.55em]">
          <SceneLogo company={company} domain={domain} className="size-[1.9em] rounded-[0.45em]" />
          <div className="min-w-0">
            <p className="truncate text-[0.74em] leading-tight font-semibold">{title}</p>
            <p className="text-[0.68em] leading-tight text-ink-meta">{company}</p>
          </div>
        </div>
        <div className="mt-[0.85em] flex items-center gap-[0.35em]">
          <svg viewBox="0 0 14 14" className="pipe-anim pipe-pop-b size-[0.95em] shrink-0">
            <circle cx="7" cy="7" r={RADIUS} fill="none" strokeWidth="1.7" className="stroke-border-strong" />
            <circle
              cx="7"
              cy="7"
              r={RADIUS}
              fill="none"
              strokeWidth="1.7"
              strokeLinecap="round"
              strokeDasharray={CIRCUMFERENCE}
              strokeDashoffset={CIRCUMFERENCE * (1 - score / 100)}
              transform="rotate(-90 7 7)"
              style={{ stroke: MATCH.color }}
            />
          </svg>
          <span className="pipe-anim pipe-pop-b text-[0.7em] font-semibold" style={{ color: MATCH.color }}>
            {MATCH.label}
          </span>
          <span className="ml-auto text-[0.74em] font-semibold tabular-nums">{score}%</span>
        </div>
        <div className="mt-[0.45em] h-[0.3em] overflow-hidden rounded-full bg-slate-900/[0.08]">
          <span className="pipe-anim pipe-grow-a block h-full rounded-full" style={{ width: `${score}%`, background: MATCH.color }} />
        </div>
      </Card>
    </>
  );
}

/** Auto Apply: the form's basic fields fill, and Submit is the student's. */
function ApplyScene() {
  const field = (grow: string, pop: string, width: string) => (
    <div className="mt-[0.6em]">
      <Bar className="h-[0.28em] w-1/3 bg-slate-900/30" />
      <div className="mt-[0.35em] flex h-[1.6em] items-center justify-between rounded-[0.4em] px-[0.5em] shadow-[inset_0_0_0_1px_rgb(15_23_42/0.14)]">
        <span className={cx("pipe-anim block h-[0.34em] rounded-full bg-ink/45", grow, width)} />
        <CheckIcon weight="bold" className={cx("pipe-anim size-[0.75em] text-positive", pop)} />
      </div>
    </div>
  );
  return (
    <Card className="inset-x-[1.2em] top-[1.1em] p-[0.8em]">
      <p className="truncate text-[0.66em] leading-tight font-medium text-ink-meta">
        {FOLLOWED.company} · {FOLLOWED.title}
      </p>
      {field("pipe-grow-a", "pipe-pop-a", "w-3/5")}
      {field("pipe-grow-b", "pipe-pop-b", "w-2/5")}
      <div className="relative mt-[0.8em]">
        <span className="inline-flex h-[1.7em] items-center rounded-[0.45em] bg-ink px-[0.9em] text-white">
          <span className="text-[0.68em] font-semibold">Submit</span>
        </span>
        <CursorIcon
          weight="fill"
          className="pipe-anim pipe-in-c absolute top-[0.9em] left-[3.4em] size-[1.15em] text-ink drop-shadow-[0_1px_1px_rgb(255_255_255/0.9)]"
        />
      </div>
    </Card>
  );
}

const STAGE_PILL = "ml-auto rounded-full px-[0.75em] py-[0.25em]";
const STAGE_TEXT = "block text-[0.62em] leading-tight font-semibold";

/** One row of the tracker's table: a company and its stage. */
function TrackerRow({ company, domain, className, children }: { company: string; domain: string; className?: string; children: ReactNode }) {
  return (
    <div className={cx("flex h-[2.3em] items-center gap-[0.5em] border-t border-slate-900/[0.07] px-[0.8em]", className)}>
      <SceneLogo company={company} domain={domain} className="size-[1.35em] rounded-[0.35em]" />
      <span className="text-[0.72em] font-medium">{company}</span>
      {children}
    </div>
  );
}

/** Application Tracker: the application lands as a row, at Applied. */
function TrackerScene() {
  return (
    <Card className="inset-x-[1.2em] top-[1.5em] overflow-hidden">
      <div className="flex justify-between px-[0.8em] py-[0.55em] text-ink-meta">
        <span className="text-[0.56em] font-semibold tracking-[0.06em] uppercase">Company</span>
        <span className="text-[0.56em] font-semibold tracking-[0.06em] uppercase">Stage</span>
      </div>
      <TrackerRow company={FOLLOWED.company} domain={FOLLOWED.domain} className="pipe-anim pipe-in-a">
        <span className={cx("pipe-anim pipe-pop-b bg-brand-tint text-brand-ink", STAGE_PILL)}>
          <span className={STAGE_TEXT}>Applied</span>
        </span>
      </TrackerRow>
      {SAVED.map((job) => (
        <TrackerRow key={job.domain} company={job.company} domain={job.domain}>
          <span className={cx("bg-slate-900/[0.06] text-ink-meta", STAGE_PILL)}>
            <span className={STAGE_TEXT}>Saved</span>
          </span>
        </TrackerRow>
      ))}
    </Card>
  );
}
