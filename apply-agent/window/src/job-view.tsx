// Find jobs' Split View (find.tsx): its compact card and a job's own page, as the website's Jobs page draws them
// (frontend/src/app/(seeker)/jobs: compact-job-card.tsx, jobs-rail.tsx, [jobId]/job-view.tsx and the files it uses),
// copied since the window can't import frontend/; change them with the website's. First ported on 2026-11-24
// (branch claude/cranky-gagarin-666d2c), and redrawn here with the window's own parts (ui.tsx, jobs-ui.tsx).
//
// What differs from the website, and why: Auto Apply picks the job for this window's run (as a Card View card's
// does), not the WorkIt queue; Tailor and View on WorkIt open WorkIt in the student's browser, which has the editor;
// there is no Ask Scout (Scout lives on WorkIt) and no Share or I Already Applied (⋯ has View on WorkIt, as a card's).
import {
  ArrowLeftIcon,
  ArrowSquareOutIcon,
  ArticleIcon,
  BuildingIcon,
  CaretDownIcon,
  CheckIcon,
  GiftIcon,
  InfoIcon,
  ListDashesIcon,
  ListNumbersIcon,
  MoneyIcon,
  TargetIcon,
  ThumbsUpIcon,
  type Icon,
} from "@phosphor-icons/react";
import { memo, useEffect, useId, useRef, useState, type ReactNode } from "react";

import type { JobDetail, Match } from "./bridge.ts";
import { ago, facts, tier, type RunStage } from "./find-view.ts";
import { Badge, Bone, FactGrid, JobActions, JobGlyphs, MatchTile, Ring, Stage } from "./jobs-ui.tsx";
import { companyFromPosting, description, requirementGroups, type Block } from "./posting.ts";
import { Button, cx, Logo } from "./ui.tsx";

export type Tab = "overview" | "company";

// What a job shows and what its controls do, the same on a card and on its page.
export type JobProps = {
  job: Match;
  picked: boolean;
  stage?: RunStage; // where this run is with it
  mark: string; // else what WorkIt has of it already ("In your queue"), or ""
  saved: boolean;
  save?: (job: Match, on: boolean) => void;
  hide: (job: Match) => void;
  toggle: (job: Match) => void; // pick it for this window's run, or take it out
  open: (key: string) => void; // its to-do on home
};

// The Split View's row (compact-job-card.tsx), laid out as a list item:
//
//   [logo]  Title, two lines at most       [⊘ Save]  [ring ]
//           Company                                  [tier ]
//           Place · work style · job type            [     ]
//           pay                              posted  [     ]
//           (the run's stage, or Added, or WorkIt's mark: the window's own line)
//
// BELOW 26rem OF CARD THE SCORE IS ITS RING ALONE, under Save, and the title may take a third line (KAN-917): the
// window's list is 320px wide at its narrowest, where the tile left the title a word a line. The card is its own
// container, so this follows its own width. The title is the button that opens the job, and its `after` layer takes a
// press anywhere on the card; the glyphs sit over that layer. `framed`: beside the open job, each card is edged in
// border-surface, the open one in brand over its tint (jobs-rail.tsx's SPLIT_ROW); in the list alone (a narrow window)
// the rows share one white card, split by hairlines.
export const CompactCard = memo(function CompactCard({ job, current, framed, openJob, picked, stage, mark, saved, save, hide }: Omit<JobProps, "toggle" | "open"> & { current: boolean; framed: boolean; openJob: (job: Match) => void }) {
  const f = facts(job);
  const where = f.places.length > 1 ? `${f.places.length} locations` : (f.places[0] ?? "");
  const meta = [[where, f.style].filter(Boolean).join(" · "), f.type].filter(Boolean).join(" · ");
  const metaTitle = [f.places.join(" · "), f.style, f.type].filter(Boolean).join(" · ");
  const note = stage ? <Stage stage={stage} /> : picked ? <Badge tone="bg-brand-tint text-brand"><CheckIcon className="size-3.5" /> Added</Badge> : mark ? <Badge tone="bg-inert-tint text-ink-meta">{mark}</Badge> : null;
  return (
    <article
      data-job={job.id}
      data-open={current || undefined}
      className={cx(
        "@container/card relative transition-colors",
        framed ? cx("overflow-hidden rounded-card border", current ? "border-brand bg-brand-tint" : "border-border-surface bg-panel hover:bg-hover") : "hover:bg-hover",
      )}
    >
      {/* The grid inside the card, since a container's own classes cannot ask its width. */}
      <div className="grid grid-cols-[2.5rem_minmax(0,1fr)_auto_auto] gap-x-3 px-4 py-3.5 @max-[26rem]/card:grid-cols-[2.5rem_minmax(0,1fr)_auto]">
        <span className="row-span-2 self-start">
          <Logo company={job.company ?? ""} src={job} size="xl" />
        </span>
        <h3 className="text-subtitle font-medium text-ink">
          <button
            type="button"
            onClick={() => openJob(job)}
            title={job.title ?? ""}
            // Named by the whole title: Chromium names a button by the lines its clamp shows.
            aria-label={job.title || "A job"}
            aria-current={current ? "page" : undefined}
            className="inline-block max-w-full cursor-pointer rounded-control text-left align-top after:absolute after:inset-0 after:z-1 focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none"
          >
            <span className="line-clamp-2 @max-[26rem]/card:line-clamp-3">{job.title || "A job"}</span>
          </button>
        </h3>
        <JobGlyphs job={job} saved={saved} save={save} hide={hide} more={false} className="relative z-2 -mt-1.5 -mr-2 justify-self-end" />
        <p title={job.company ?? ""} className={cx("col-start-2 truncate text-label font-normal text-ink", TEXT_END)}>
          {job.company}
        </p>
        {meta && (
          <p title={metaTitle} className={cx("col-start-2 mt-1.5 truncate text-label font-normal text-ink-muted", TEXT_END)}>
            {meta}
          </p>
        )}
        <div className="col-start-2 col-end-4 mt-2.5 flex min-w-0 items-center gap-2 text-label">
          {f.pay && (
            <span title={f.pay} className="min-w-0 truncate font-medium text-ink">
              {f.pay}
            </span>
          )}
          {/* The age in the row's right corner, where it is easy to find; a long pay gives way to it. */}
          {job.posted_at && <span className="ml-auto shrink-0 text-note text-ink-meta">{ago(job.posted_at)}</span>}
        </div>
        {note && <div className="col-start-2 col-end-4 mt-2.5 flex min-w-0 items-center">{note}</div>}
        {job.match != null && (
          <>
            <div role="img" aria-label={`${job.match}% match, ${tier(job.match).label}`} className="col-start-4 row-span-5 row-start-1 ml-1 flex w-22 flex-col items-center justify-center gap-1 self-stretch rounded-card bg-well px-2 py-2.5 @max-[26rem]/card:hidden">
              <Ring score={job.match} small />
              <p aria-hidden className="text-note font-semibold whitespace-nowrap text-ink">
                {tier(job.match).label}
              </p>
            </div>
            <div role="img" aria-label={`${job.match}% match, ${tier(job.match).label}`} className="col-start-3 row-span-2 row-start-2 mt-1 hidden justify-self-end @max-[26rem]/card:block">
              <Ring score={job.match} small />
            </div>
          </>
        )}
      </div>
    </article>
  );
}, (a, b) => a.job === b.job && a.current === b.current && a.framed === b.framed && a.picked === b.picked && a.mark === b.mark && a.saved === b.saved && JSON.stringify(a.stage) === JSON.stringify(b.stage));

// Where the company and place lines end: beside the score's tile, or, on a narrow card, beside its ring under Save.
const TEXT_END = "col-end-4 @max-[26rem]/card:col-end-3";

// A job's own page ([jobId]/job-page.tsx): its action bar (Back when it stands alone, the tabs, then Tailor and Auto
// Apply), then the job in one panel: the header beside its match tile, and under a rule the open tab's pane. `split`:
// in the pane beside the list, where the bar and its rule run across the pane and the job under it stops at 736px
// (job-view.tsx's JOB_COLUMN), with no edge of its own, since the frame is its edge. `detail` is undefined while it
// is read, and an Error when it couldn't be; `retry` reads it again.
export function JobPage({ detail, tab, setTab, back, split, retry, ...props }: JobProps & { detail: JobDetail | Error | undefined; tab: Tab; setTab: (tab: Tab) => void; back?: () => void; split: boolean; retry: () => void }) {
  const { job } = props;
  const panel = useId();
  return (
    <div data-job-page={job.id} className="w-full">
      <ActionBar split={split}>
        {back && (
          <Button size="sm" onClick={back} className="group/back">
            <ArrowLeftIcon aria-hidden className="size-3.5 transition-transform duration-200 ease-glide group-hover/back:-translate-x-0.5" />
            Back
          </Button>
        )}
        <Tabs tab={tab} setTab={setTab} panel={panel} />
        <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
          <JobActions job={job} picked={props.picked} stage={props.stage} toggle={props.toggle} open={props.open} />
        </div>
      </ActionBar>
      <div className={cx(split && "max-w-[46rem]")}>
        {/* A container, so the header beside its match tile breaks on the panel's width (576px), as the website's does. */}
        <article className={cx("@container", !split && "rounded-card border border-border-surface bg-panel p-5")}>
          <JobHeader {...props} />
          {/* The open tab's pane under a rule; a pane that opens on a titled section starts at the rule's padding. */}
          <div role="tabpanel" id={panel} aria-labelledby={`${panel}-${tab}`} className="mt-6 border-t border-border-subtle pt-6 [&>section:first-child]:mt-0">
            {detail === undefined ? (
              <BodySkeleton />
            ) : detail instanceof Error ? (
              <div role="alert" className="flex flex-col items-start gap-3 text-ink-meta">
                {detail.message}
                <Button size="sm" onClick={retry}>
                  Try Again
                </Button>
              </div>
            ) : tab === "company" ? (
              <CompanyTab job={job} detail={detail} />
            ) : (
              <Overview job={job} detail={detail} />
            )}
          </div>
        </article>
      </div>
    </div>
  );
}

// action-bar.tsx: Back, the tabs and the job's actions, held at the top while the job scrolls under them. Standing
// alone it sticks under the window's bar on the page's ground, and its hairline fades in once something is under it.
// In the Split View's pane it is 60px, the list heading's height, on white, with a rule that always shows in the
// frame's own edge colour, so the two rules meet.
function ActionBar({ split, children }: { split: boolean; children: ReactNode }) {
  const bar = useRef<HTMLDivElement>(null);
  const [stuck, setStuck] = useState(false);
  useEffect(() => {
    const at = bar.current;
    if (split || !at) return;
    const check = () => setStuck(window.scrollY > 0 && at.getBoundingClientRect().top - (parseFloat(getComputedStyle(at).top) || 0) <= 0.5);
    check();
    window.addEventListener("scroll", check, { passive: true });
    return () => window.removeEventListener("scroll", check);
  }, [split]);
  return (
    <div
      ref={bar}
      data-stuck={stuck || undefined}
      className={cx(
        "sticky z-10 flex flex-wrap items-center justify-between gap-2 pt-3 pb-3",
        "after:absolute after:inset-x-0 after:bottom-0 after:h-px after:transition-opacity after:duration-200",
        split ? "top-0 -mx-4 mb-5 bg-panel px-4 after:bg-border-surface" : "top-(--top-bar) -mx-6 mb-3 bg-app px-6 after:bg-border-subtle after:opacity-0 data-stuck:after:opacity-100",
      )}
    >
      {children}
    </div>
  );
}

// job-tabs.tsx, drawn as ui/tabs.tsx's tabs: Overview and Company, the open one in brand over a 3px underline, each
// label holding its semibold width so a tab never shifts the row. One tab stop; the arrow keys move between them.
function Tabs({ tab, setTab, panel }: { tab: Tab; setTab: (tab: Tab) => void; panel: string }) {
  const options: { value: Tab; label: string }[] = [
    { value: "overview", label: "Overview" },
    { value: "company", label: "Company" },
  ];
  return (
    <div
      role="tablist"
      aria-label="Job Tabs"
      className="flex items-center gap-7"
      onKeyDown={(e) => {
        if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
        e.preventDefault();
        const next = options[(options.findIndex((o) => o.value === tab) + 1) % options.length].value;
        setTab(next);
        const list = e.currentTarget;
        requestAnimationFrame(() => list.querySelector<HTMLElement>(`[data-tab="${next}"]`)?.focus());
      }}
    >
      {options.map((o) => {
        const open = o.value === tab;
        return (
          <button
            key={o.value}
            type="button"
            role="tab"
            id={`${panel}-${o.value}`}
            aria-controls={panel}
            data-tab={o.value}
            aria-selected={open}
            tabIndex={open ? 0 : -1}
            onClick={() => setTab(o.value)}
            className={cx(
              "relative cursor-pointer rounded-xs py-2 text-subtitle whitespace-nowrap transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none",
              "before:absolute before:inset-x-0 before:bottom-0 before:h-[3px] before:rounded-full before:transition-colors before:duration-150",
              open ? "font-semibold text-brand before:bg-brand" : "font-medium text-ink-meta before:bg-transparent hover:text-ink hover:before:bg-border-strong",
            )}
          >
            <span className="grid">
              <span aria-hidden className="invisible col-start-1 row-start-1 font-semibold">
                {o.label}
              </span>
              <span className="col-start-1 row-start-1 text-center">{o.label}</span>
            </span>
          </button>
        );
      })}
    </div>
  );
}

// job-detail-header.tsx in a panel: the 40px logo, the company and when it was posted, then the glyphs (Not
// Interested, Save, ⋯); the title; the six facts under a rule, in their own container so they take three columns only
// once they have 448px; and the match tile beside the whole header from 576px of it. Below 448px of header the timing
// takes its own line with no dot. The title is an h2: the list beside it is the page's.
function JobHeader({ job, mark, stage, saved, save, hide }: JobProps) {
  return (
    <header className="@container/header flex flex-col gap-4 @xl:flex-row @xl:items-stretch @xl:gap-6">
      <div className="flex min-w-0 flex-1 flex-col gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-3">
            <Logo company={job.company ?? ""} src={job} size="xl" />
            <p className="min-w-0 flex-1 text-label font-normal text-ink-muted">
              <span className="text-subtitle text-ink">{job.company}</span>
              <span aria-hidden className="mx-1.5 text-ink-faint @max-md/header:hidden">
                ·
              </span>
              <span className="whitespace-nowrap @max-md/header:block">{job.posted_at ? ago(job.posted_at) : "Post date not listed"}</span>
            </p>
            <JobGlyphs job={job} saved={saved} save={save} hide={hide} className="shrink-0" />
          </div>
          <h2 className="mt-2 text-heading text-ink">{job.title || "A job"}</h2>
          {mark && !stage && (
            <div className="mt-2 flex">
              <Badge tone="bg-inert-tint text-ink-meta">{mark}</Badge>
            </div>
          )}
        </div>
        <div className="@container/facts border-t border-border-subtle pt-4">
          <FactGrid job={job} columns="grid-cols-2 @md/facts:grid-cols-3" wrap />
        </div>
      </div>
      <MatchTile job={job} className="@xl:w-60" />
    </header>
  );
}

// The Overview tab (job-view.tsx's JobViewBody): Key Requirements, then About the Role, ruled apart. About the Role's
// title is for screen readers when the description's own section headings carry it on screen.
function Overview({ job, detail }: { job: Match; detail: JobDetail }) {
  const places = facts(job).places;
  const groups = requirementGroups(detail.requirements, detail.min_years_experience);
  return (
    <div className="flex flex-col divide-y divide-border-subtle [&>*]:py-6 [&>*:first-child]:pt-0 [&>*:last-child]:pb-0">
      {groups.length > 0 && (
        <KeyRequirements>
          <dl className="mt-4 flex flex-col gap-4">
            {groups.map((g) => (
              <div key={g.kind}>
                <dt className="text-base font-semibold text-ink">{g.label}</dt>
                <dd className="mt-1 text-base text-ink">{g.line}</dd>
              </div>
            ))}
          </dl>
        </KeyRequirements>
      )}
      <section aria-label="About the Role" className="[&>.sr-only+*]:mt-0 [&>.sr-only+*>:first-child]:mt-0">
        <h2 className={cx("text-subtitle text-ink", !!detail.description && "sr-only")}>About the Role</h2>
        {/* The card names one place and how many more; here, all of them. */}
        {places.length > 1 && <p className="mt-3 text-base text-ink">Open in {places.join(" · ")}.</p>}
        {detail.description ? (
          <Description text={detail.description} job={job} />
        ) : (
          <p className="mt-3 text-body text-ink-meta">This posting has no description here. Apply Manually opens it on {job.company}&apos;s site.</p>
        )}
      </section>
    </div>
  );
}

// key-requirements-visibility.tsx: Key Requirements with Hide and Show, remembered on this computer (storage that
// throws shows them). Its heading is drawn as the description's sections' are, 20px beside a 24px grey glyph.
const HIDDEN_KEY = "workit:key-requirements-hidden";
function KeyRequirements({ children }: { children: ReactNode }) {
  const [hidden, setHidden] = useState(() => {
    try {
      return localStorage.getItem(HIDDEN_KEY) === "true";
    } catch {
      return false;
    }
  });
  const title = useId();
  const content = useId();
  const toggle = () => {
    setHidden(!hidden);
    try {
      localStorage.setItem(HIDDEN_KEY, String(!hidden));
    } catch {
      // Not kept: they show again next time.
    }
  };
  return (
    <section aria-labelledby={title}>
      <div className="flex items-center justify-between gap-4">
        <h2 id={title} className="flex items-center gap-2 text-title text-ink">
          <TargetIcon aria-hidden className="size-6 shrink-0 text-ink-meta" />
          Key Requirements
        </h2>
        <Button tone="quiet" size="sm" onClick={toggle} aria-expanded={!hidden} aria-controls={content} aria-label={hidden ? "Show Key Requirements" : "Hide Key Requirements"}>
          {hidden ? "Show" : "Hide"}
        </Button>
      </div>
      <div id={content} hidden={hidden}>
        {children}
      </div>
    </section>
  );
}

// The website's Requirements glyph (custom-icons.tsx's ClipboardCheck), which Phosphor lacks.
function ClipboardCheckIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden className={className}>
      <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />
      <path d="m9 14 2 2 4-4" />
      <rect width="8" height="4" x="8" y="2" rx="1" ry="1" />
    </svg>
  );
}

// The website's glyph for each fixed section (components/icons.tsx).
const SECTION_ICONS: Record<string, Icon | typeof ClipboardCheckIcon> = {
  Overview: ArticleIcon,
  Responsibilities: ListDashesIcon,
  Requirements: ClipboardCheckIcon,
  "Preferred Qualifications": ThumbsUpIcon,
  Pay: MoneyIcon,
  Details: InfoIcon,
  Benefits: GiftIcon,
  "How to Apply": ListNumbersIcon,
  "About the Company": BuildingIcon,
};

// An inline link to the employer's site, opened in the student's browser (pywebview opens a target=_blank there).
const INLINE = "text-brand underline decoration-current underline-offset-2 transition-colors duration-150 hover:text-brand-hover";

// description.tsx: the posting in its sections, each heading with its glyph, the extras folded under "More from the
// posting", and where it was cut, a link to the rest on the employer's site.
function Description({ text, job }: { text: string; job: Match }) {
  const d = description(text, facts(job).pay || null);
  const company = job.company ?? "the company";
  const full = (label: string) => (
    <a href={job.url} target="_blank" rel="noreferrer noopener" className={INLINE}>
      {label}
    </a>
  );
  const draw = (block: Block, i: number) => drawBlock(block, i, d.sectioned, company, full);
  return (
    <div className="mt-3 flex flex-col gap-3 text-base">
      {d.blocks.map(draw)}
      {d.extras.length > 0 && (
        <details className="group mt-3 rounded-control border border-border">
          <summary className="flex cursor-pointer list-none items-center gap-2 rounded-control px-4 py-3 hover:bg-hover [&::-webkit-details-marker]:hidden">
            <span className="flex min-w-0 flex-1 items-center gap-2">
              <span className="shrink-0 text-base font-semibold text-ink">More from the posting</span>
              <span className="min-w-0 truncate text-note text-ink-meta">{d.extraNames.join(", ")}</span>
            </span>
            <CaretDownIcon aria-hidden className="size-4 shrink-0 text-ink-meta transition-transform duration-150 group-open:rotate-180" />
          </summary>
          <div className="flex flex-col gap-3 px-4 pb-4">{d.extras.map(draw)}</div>
        </details>
      )}
      {d.cut && (
        <p className="text-base text-ink-meta">
          This is the start of the posting. {full(`Read the full posting on ${company}'s site`)}.
        </p>
      )}
    </div>
  );
}

// description.tsx's drawBlock: a fixed section's heading with its glyph, an employer's own inside a sectioned
// description as a 16px subheading, or any heading of an older description at a section's size with no glyph.
function drawBlock(block: Block, i: number, sectioned: boolean, company: string, full: (label: string) => ReactNode) {
  if (block.kind === "heading") {
    const Glyph = SECTION_ICONS[block.text];
    if (Glyph)
      return (
        <h3 key={i} className="mt-4 flex items-center gap-2 text-title text-ink">
          <Glyph aria-hidden className="size-6 shrink-0 text-ink-meta" />
          {block.text}
        </h3>
      );
    return sectioned ? (
      <h4 key={i} className="text-subtitle text-ink">
        {block.text}
      </h4>
    ) : (
      <h3 key={i} className="mt-4 text-title text-ink">
        {block.text}
      </h3>
    );
  }
  if (block.kind === "list")
    return (
      <ul key={i} className="flex flex-col gap-1.5 pl-4">
        {block.items.map((item, j) => (
          <li key={j} className="flex items-start gap-2 text-base text-ink">
            <span aria-hidden className="mt-2.5 size-1.5 shrink-0 rounded-full bg-ink" />
            {item}
          </li>
        ))}
      </ul>
    );
  if (block.kind === "listed-pay")
    return (
      <p key={i} className="text-base text-ink">
        {block.pay} <span className="text-ink-meta">(from {company}&apos;s listing, not the posting&apos;s text)</span>
      </p>
    );
  if (block.kind === "missing")
    return (
      <p key={i} className="text-base text-ink-meta">
        {block.why === "cut" ? "Not in the part shown here. It may be further down the posting. " : "Not under its own heading in this posting. It may be in the text above. "}
        {full(`Read the full posting on ${company}'s site`)}.
      </p>
    );
  return (
    <p key={i} className="text-base text-ink">
      {block.text}
    </p>
  );
}

const CATEGORIES: [string, string][] = [
  ["products", "Products"],
  ["launches", "Recent Launches"],
  ["engineering", "Engineering"],
  ["team", "Team"],
];

// company-tab.tsx: the company's site, the posting's own About the Company, and WorkIt's notes by kind, each with its
// source, every link opened in the student's browser.
function CompanyTab({ job, detail }: { job: Match; detail: JobDetail }) {
  const name = job.company || "this company";
  const notes = detail.company?.facts ?? [];
  const website = detail.company?.website;
  const about = detail.description ? companyFromPosting(detail.description) : [];
  return (
    <section aria-label={`About ${name}`}>
      <h2 className="flex items-center gap-2 text-title text-ink">
        <BuildingIcon aria-hidden className="size-6 shrink-0 text-ink-meta" />
        About {name}
      </h2>
      {website && (
        <a href={website} target="_blank" rel="noreferrer noopener" className="mt-3 inline-flex items-center gap-1 text-body text-brand hover:text-brand-hover">
          {website.replace(/^https?:\/\//, "")}
          <ArrowSquareOutIcon aria-hidden className="size-4" />
        </a>
      )}
      {about.length > 0 && (
        <section className="mt-5">
          <h3 className="text-label text-ink">From the Job Posting</h3>
          <div className="mt-2 flex flex-col gap-3 text-base">{about.map((b, i) => drawBlock(b, i, true, name, () => null))}</div>
        </section>
      )}
      {notes.length === 0
        ? !about.length && <p className="mt-3 text-body text-ink-meta">WorkIt has no notes on {name} yet.</p>
        : CATEGORIES.map(([category, heading]) => {
            const here = notes.filter((n) => n.category === category);
            if (!here.length) return null;
            return (
              <section key={category} className="mt-5 text-body">
                <h3 className="text-label text-ink">{heading}</h3>
                <ul className="mt-2 flex list-disc flex-col gap-2 pl-5">
                  {here.map((n) => (
                    <li key={n.url + n.fact} className="text-body text-ink">
                      {n.fact}{" "}
                      {n.url && (
                        <a href={n.url} target="_blank" rel="noreferrer noopener" className={INLINE}>
                          Source
                        </a>
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
    </section>
  );
}

// [jobId]/loading.tsx's body, while the job's page is read: Key Requirements' heading row with its glyph, three
// label-and-line groups, a rule, then a section's heading and its lines, so the body lands in the same shape.
function BodySkeleton() {
  return (
    <div role="status">
      <span className="sr-only">Loading the job posting</span>
      <BodyBones />
    </div>
  );
}

function BodyBones() {
  return (
    <div aria-hidden className="flex flex-col divide-y divide-border-subtle">
      <div className="pb-6">
        <div className="flex h-7 items-center gap-2">
          <Bone className="size-6 rounded-full" />
          <Bone className="h-5 w-44" />
        </div>
        <div className="mt-4 flex flex-col gap-4">
          {[0, 1, 2].map((i) => (
            <div key={i} className="flex flex-col gap-1">
              <div className="flex h-6 items-center">
                <Bone className="h-4 w-28" />
              </div>
              <div className="flex h-6 items-center">
                <Bone className="h-4 w-2/3" />
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="pt-6">
        <div className="flex h-7 items-center gap-2">
          <Bone className="size-6 rounded-full" />
          <Bone className="h-5 w-32" />
        </div>
        <div className="mt-3 flex flex-col gap-2">
          {["w-full", "w-11/12", "w-full", "w-4/5", "w-full", "w-2/3"].map((width, i) => (
            <Bone key={i} className={cx("h-4", width)} />
          ))}
        </div>
      </div>
    </div>
  );
}

// A job's page before there is a job to show (the Split View's pane while its list is read): the bar with the tabs and
// the actions as bars, then the header and the body in their shapes.
export function JobPageSkeleton() {
  return (
    <div aria-hidden className="w-full">
      <ActionBar split>
        <span className="flex items-center gap-7">
          <Bone className="h-5 w-20" />
          <Bone className="h-5 w-20" />
        </span>
        <span className="ml-auto flex items-center gap-2">
          <Bone className="h-9 w-44" />
          <Bone className="h-9 w-36" />
        </span>
      </ActionBar>
      <div className="max-w-[46rem]">
        <div className="flex gap-6">
          <div className="flex min-w-0 flex-1 flex-col gap-4">
            <div>
              <div className="flex items-center gap-3">
                <Bone className="size-10 shrink-0" />
                <Bone className="h-4 w-48" />
              </div>
              <div className="mt-2 flex h-8 items-center">
                <Bone className="h-6 w-3/4" />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-x-4 gap-y-2.5 border-t border-border-subtle pt-4">
              {[0, 1, 2, 3, 4, 5].map((i) => (
                <Bone key={i} className="h-5 w-4/5" />
              ))}
            </div>
          </div>
          <Bone className="w-60 shrink-0 rounded-card" />
        </div>
        <div className="mt-6 border-t border-border-subtle pt-6">
          <BodyBones />
        </div>
      </div>
    </div>
  );
}

// jobs-rail.tsx's RailSkeleton, in the compact card's shape: the 40px logo, the title's two lines, the company, the
// place, the pay with the age, and the score's tile (or below 26rem its ring).
export function RailSkeleton({ framed }: { framed: boolean }) {
  return (
    <ul aria-hidden className={framed ? "flex flex-col gap-2 px-3 pt-3" : "divide-y divide-border-subtle overflow-hidden rounded-card border border-border-surface bg-panel"}>
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <li key={i} className={cx("@container/card", framed && "overflow-hidden rounded-card border border-border-surface bg-panel")}>
          <div className="grid grid-cols-[2.5rem_minmax(0,1fr)_auto] gap-x-3 px-4 py-3.5 @min-[26rem]/card:grid-cols-[2.5rem_minmax(0,1fr)_auto_auto]">
            <Bone className="row-span-2 size-10 self-start" />
            <span className="flex flex-col gap-1.5 py-1">
              <Bone className="h-4 w-4/5" />
              <Bone className="h-4 w-1/2" />
            </span>
            <span className="size-8" />
            <span className="col-start-2 mt-1 flex h-4.5 items-center">
              <Bone className="h-3 w-2/5" />
            </span>
            <span className="col-start-2 mt-1.5 flex h-4.5 items-center">
              <Bone className="h-3 w-3/5" />
            </span>
            <span className="col-start-2 col-end-4 mt-2.5 flex h-4.5 items-center justify-between gap-2">
              <Bone className="h-3 w-1/4" />
              <Bone className="h-3 w-10" />
            </span>
            <Bone className="col-start-4 row-span-4 row-start-1 ml-1 hidden w-22 self-stretch rounded-card @min-[26rem]/card:block" />
          </div>
        </li>
      ))}
    </ul>
  );
}
