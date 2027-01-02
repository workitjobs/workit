// The parts a Find jobs job is drawn from, in Card View's cards (find.tsx) and in Split View's cards and job page
// (job-view.tsx), so the two views show a job with the same controls: the website's (frontend/src/app/(seeker)/jobs).
import {
  ArrowSquareOutIcon,
  BookmarkSimpleIcon,
  BuildingOfficeIcon,
  CalendarBlankIcon,
  CaretDownIcon,
  CheckIcon,
  CircleNotchIcon,
  ClockIcon,
  ClockUserIcon,
  DotsThreeIcon,
  ExportIcon,
  LightningIcon,
  MapPinIcon,
  MoneyIcon,
  NotePencilIcon,
  ProhibitIcon,
  StepsIcon,
  WarningCircleIcon,
} from "@phosphor-icons/react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import type { Match } from "./bridge.ts";
import { STYLE_ICON } from "./find-filters.tsx";
import { facts, STEPS, tier, type RunStage } from "./find-view.ts";
import { ACT_LOOK, ActIcon } from "./acts.tsx";
import { Button, cx, GLYPH, useDismiss } from "./ui.tsx";

// Handed to a run that hasn't shown its stage yet.
export const STARTING: RunStage = { words: "Starting", step: 1, tone: "working" };

// Not Interested shows only once WorkIt can keep it, as on the website (not-interested-button.tsx's
// NOT_INTERESTED_LIVE, off): until then a hidden job came back on the next read, and the website shows no such button
// (2026-12-01, the user's call to match it). Turn the two on together.
export const NOT_INTERESTED_LIVE = false;

// The window is no secure page, so it has no navigator.clipboard: text is copied through a box and execCommand, as
// live.tsx's copy does. False when the copy was refused.
export function copyText(text: string): boolean {
  const box = document.createElement("textarea");
  box.value = text;
  box.setAttribute("readonly", "");
  box.style.position = "fixed";
  box.style.opacity = "0";
  document.body.append(box);
  box.select();
  const done = document.execCommand("copy");
  box.remove();
  return done;
}

// A job's bare glyphs, as the website's card and job page draw them (listing-card.tsx's headerAction, job-view.tsx's
// JobCardActions): Not Interested, Save, then ⋯ with View on WorkIt (`more`; the Split View card has none). A press
// on one never picks or opens the card it is on. `className` places them: over a Split View card's click layer, say.
export function JobGlyphs({ job, saved, save, hide, more = true, className }: { job: Match; saved: boolean; save?: (job: Match, on: boolean) => void; hide: (job: Match) => void; more?: boolean; className?: string }) {
  const [shared, setShared] = useState("");
  useEffect(() => {
    if (!shared) return;
    const t = setTimeout(() => setShared(""), 2500);
    return () => clearTimeout(t);
  }, [shared]);
  return (
    <div className={cx("flex items-center gap-1", className)} onClick={(e) => e.stopPropagation()}>
      {NOT_INTERESTED_LIVE && (
        <button title="Not interested" aria-label={`Not Interested in ${job.title}`} className={GLYPH} onClick={() => hide(job)}>
          <ProhibitIcon className="size-4" />
        </button>
      )}
      {save && (
        <button
          title={saved ? "Saved" : "Save"}
          aria-label={saved ? `Remove ${job.title} from saved` : `Save ${job.title}`}
          aria-pressed={saved}
          className={cx(GLYPH, saved && "text-brand hover:text-brand")}
          onClick={() => save(job, !saved)}
        >
          <BookmarkSimpleIcon className="size-4" weight={saved ? "fill" : "regular"} />
        </button>
      )}
      {more && (
        <Menu
          label={`More for ${job.title}`}
          trigger={<DotsThreeIcon className="size-4" weight="bold" />}
          triggerClass={GLYPH}
          items={[
            { label: "View on WorkIt", note: "The job's page, with its description, in your browser.", href: job.page, icon: <ArrowSquareOutIcon className="size-4" /> },
            // The website's Share (job-more-menu.tsx): the device's share sheet where there is one, else the job's link
            // copied with a toast. The window has no share sheet, so it copies.
            { label: "Share", note: "Copy the job's link.", icon: <ExportIcon className="size-4" />, press: () => setShared(copyText(job.page) ? "Link copied." : "Couldn't copy the link.") },
          ]}
        />
      )}
      {shared && (
        <span role="status" className="rise fixed right-4 bottom-4 z-40 rounded-card bg-ink px-4 py-3 text-on-brand shadow-lift">
          {shared}
        </span>
      )}
    </div>
  );
}

// How long a list waits before it says it is still working: the website's LATE_AFTER_MS (still-loading.tsx).
const LATE_AFTER_MS = 5000;

// The website's StillLoading: a sentence a list's loading state adds once the wait runs long, over the skeleton or the
// dimmed list, never on a quick load. Best Match says what it is doing, since scoring every job is what makes it slow.
// A live region, so a screen reader hears it too. Keyed by the list it waits for, so each wait counts afresh.
export function StillLoading({ match, className }: { match: boolean; className?: string }) {
  const [late, setLate] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setLate(true), LATE_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);
  return (
    <p role="status" className={cx("text-body text-ink-meta", !late && "sr-only", className)}>
      {late ? (match ? "Still scoring jobs against your experiences. This can take up to a minute." : "Still loading jobs. This is taking longer than usual.") : ""}
    </p>
  );
}

const STAGE_TEXT = { waiting: "text-ink-meta", working: "text-brand-ink", needs: "text-warning-deep", ready: "text-positive-ink", stopped: "text-warning-deep" };
const STAGE_BAR = { waiting: "bg-ink-faint", working: "bg-brand", needs: "bg-warning-fill", ready: "bg-positive", stopped: "bg-ink-faint" };

// Where Apply is with the job: in words, over a bar with a part for each of STEPS.
export function Stage({ stage }: { stage: RunStage }) {
  const Icon = { waiting: ClockIcon, working: CircleNotchIcon, needs: WarningCircleIcon, ready: CheckIcon, stopped: WarningCircleIcon }[stage.tone];
  return (
    <span role="status" title={stage.why} className="mr-auto min-w-0">
      <span className={cx("flex items-center gap-1.5 text-label font-semibold", STAGE_TEXT[stage.tone])}>
        <Icon aria-hidden className={cx("size-4 shrink-0", stage.tone === "working" && "animate-spin motion-reduce:animate-none")} />
        <span className="truncate">{stage.words}</span>
      </span>
      <span aria-hidden className="mt-1.5 flex gap-1">
        {STEPS.map((name, i) => (
          <span key={name} title={name} className={cx("h-1 w-9 rounded-full", i < stage.step ? STAGE_BAR[stage.tone] : "bg-border")} />
        ))}
      </span>
    </span>
  );
}

export const LINK = "inline-flex h-9 items-center gap-2 rounded-control border border-border-surface bg-panel px-4 font-medium whitespace-nowrap hover:bg-hover";

// The job's own page on WorkIt (its description, Tailor, Save), in the student's browser: pywebview opens a
// target=_blank there, as on the To-dos page. It never picks the card it is on.
export const PageLink = ({ job, className, children }: { job: Match; className: string; children: ReactNode }) => (
  <a href={job.page} target="_blank" rel="noreferrer noopener" aria-label={`${job.title} at ${job.company}, on WorkIt`} className={className} onClick={(e) => e.stopPropagation()}>
    {children}
  </a>
);

export const Badge = ({ tone, children }: { tone: string; children: ReactNode }) => <span className={cx("flex h-6 items-center gap-1 rounded-full px-2 text-note", tone)}>{children}</span>;

export const StyleIcon = ({ style }: { style: Match["work_style"] }) => {
  const Icon = STYLE_ICON[style ?? ""] ?? BuildingOfficeIcon;
  return <Icon />;
};

// A fact the posting doesn't state keeps its place, so each sits in the same column on every card. Cut short on a
// card, with the whole of it on hover; wrapped (`wrap`) on a job's page, as the website's ui/fact.tsx does.
export const Fact = ({ icon, title, wrap = false, children }: { icon: ReactNode; title?: string; wrap?: boolean; children?: ReactNode }) =>
  children ? (
    <span title={title ?? String(children)} className={cx("flex min-w-0 gap-2 text-body [&>svg]:size-4 [&>svg]:shrink-0 [&>svg]:text-ink-muted", wrap ? "items-start [&>svg]:mt-0.5" : "items-center")}>
      {icon}
      {typeof children === "string" ? <span className={wrap ? "min-w-0 break-words" : "truncate"}>{children}</span> : children}
    </span>
  ) : (
    <span className="h-5" />
  );

// A job in more than one place shows the first, then "+2 more", which opens every place in a small list: on hover, a
// press or a key. The first place truncates and "+N more" never does, so the way to the rest always shows. A press on
// it, or in its list, never picks the card. The list sits under the sticky search (z-5) and over the cards below.
export function Places({ places, wrap = false }: { places: string[]; wrap?: boolean }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLSpanElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useDismiss(open, () => setOpen(false), [root], button);
  useEffect(() => () => clearTimeout(timer.current), []);
  // The mouse opens it after a short rest, and closes it a moment after it leaves, so crossing the gap keeps it open.
  const later = (to: boolean) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setOpen(to), to ? 150 : 200);
  };
  const [first, ...rest] = places;
  return (
    <span ref={root} className={cx("relative flex min-w-0 items-baseline gap-1", wrap && "flex-wrap")} onMouseEnter={() => later(true)} onMouseLeave={() => later(false)} onClick={(e) => e.stopPropagation()}>
      <span className={wrap ? "break-words" : "truncate"}>{first}</span>
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-label={`${rest.length} more ${rest.length === 1 ? "place" : "places"}`}
        className="shrink-0 cursor-pointer whitespace-nowrap text-brand-ink underline decoration-dotted underline-offset-2 hover:text-brand-hover"
        onClick={() => (clearTimeout(timer.current), setOpen(!open))}
      >
        +{rest.length} more
      </button>
      {open && (
        <span role="group" aria-label={`${places.length} places`} className="absolute top-full left-0 z-4 mt-1 w-max max-w-[min(18rem,calc(100vw-5rem))] cursor-default rounded-card border border-border bg-panel p-3 shadow-lift">
          <span className="block text-note text-ink-meta">{places.length} places</span>
          <span role="list" className="mt-1.5 flex flex-col gap-1">
            {places.map((place) => (
              <span role="listitem" key={place}>
                {place}
              </span>
            ))}
          </span>
        </span>
      )}
    </span>
  );
}

export const Bone = ({ className }: { className: string }) => <span className={cx("block animate-pulse rounded-control bg-ink/6 motion-reduce:animate-none", className)} />;


// The match ring: 88px on a card, 48px (`small`) on a Split View card or beside Save on a narrow one, as the website's
// MatchScoreRing (match-rail.tsx).
export function Ring({ score, small = false }: { score: number | null; small?: boolean }) {
  const r = (64 - 5) / 2;
  const round = 2 * Math.PI * r;
  const figure = small ? "text-body font-semibold" : "text-heading";
  return (
    <span className={cx("relative grid shrink-0 place-items-center", small ? "size-12" : "size-22")}>
      <svg viewBox="0 0 64 64" aria-hidden className="absolute inset-0 -rotate-90">
        <circle cx="32" cy="32" r={r} fill="none" stroke="var(--color-border-strong)" strokeWidth="5" />
        {score != null && <circle cx="32" cy="32" r={r} fill="none" stroke={tier(score).color} strokeWidth="5" strokeLinecap="round" strokeDasharray={`${(round * score) / 100} ${round}`} />}
      </svg>
      {score == null ? (
        <span aria-hidden className={cx(figure, "text-ink-faint")}>
          –
        </span>
      ) : (
        <span className={figure}>
          {score}
          <small className="text-note font-normal text-ink-meta">%</small>
        </span>
      )}
    </span>
  );
}

// The website's Auto Apply button (apply-split-button.tsx): Auto Apply, which picks the job for this window's run, with
// Apply Manually under its arrow, which opens the job's application on the company's site in the student's browser.
// Picked, it reads Added on the quiet look, as the website's reads Queued.
export function AutoApplySplit({ job, picked, toggle }: { job: Match; picked: boolean; toggle: (job: Match) => void }) {
  const look = picked ? "border border-border-surface bg-panel text-ink hover:bg-hover" : "bg-brand text-on-brand hover:bg-brand-hover";
  return (
    <div className="inline-flex shrink-0" onClick={(e) => e.stopPropagation()}>
      <button aria-pressed={picked} onClick={() => toggle(job)} className={cx("inline-flex h-9 cursor-pointer items-center gap-2 rounded-l-control px-4 font-semibold whitespace-nowrap transition", look)}>
        {picked ? <CheckIcon className="size-4" /> : <LightningIcon className="size-4" />}
        {picked ? "Added" : "Auto Apply"}
      </button>
      <Menu
        label="Ways to apply"
        trigger={<CaretDownIcon className="size-4" />}
        triggerClass={cx("inline-flex h-9 cursor-pointer items-center rounded-r-control px-2.5 transition", look, picked ? "border-l-0 shadow-[inset_1px_0_0_var(--color-border-surface)]" : "shadow-[inset_1px_0_0_rgb(255_255_255/0.3)]")}
        wide
        items={[
          {
            label: picked ? "Take Out of This Run" : "Auto Apply",
            note: picked ? "Leave this job out of the run you start." : "WorkIt fills out the application in Chrome. You review it and submit.",
            icon: <LightningIcon className="size-4 text-brand" />,
            press: () => toggle(job),
          },
          { label: "Apply Manually", note: "Open the application on the company's site.", href: job.url, icon: <ArrowSquareOutIcon className="size-4" /> },
        ]}
      />
    </div>
  );
}

export type MenuItem = { label: string; note?: string; icon?: ReactNode; href?: string; press?: () => void };

// A small menu under its trigger, as the website's dropdowns: a press outside or Escape closes it, and each row is a
// link (opened in the student's browser) or an action.
export function Menu({ label, trigger, triggerClass, items, wide }: { label: string; trigger: ReactNode; triggerClass: string; items: MenuItem[]; wide?: boolean }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => setOpen(false), [root], button);
  const row = "flex w-full cursor-pointer items-start gap-3 rounded-control px-3 py-2.5 text-left hover:bg-hover";
  return (
    <div ref={root} className="relative" onClick={(e) => e.stopPropagation()}>
      <button ref={button} type="button" aria-label={label} title={label} aria-haspopup="menu" aria-expanded={open} className={triggerClass} onClick={() => setOpen(!open)}>
        {trigger}
      </button>
      {open && (
        <div role="menu" aria-label={label} className={cx("absolute top-full right-0 z-10 mt-1 rounded-card border border-border bg-panel p-1.5 shadow-lift", wide ? "w-80 max-w-[calc(100vw-3rem)]" : "w-64")}>
          {items.map((item) => {
            const body = (
              <>
                {item.icon && <span className="mt-0.5 shrink-0 text-ink-meta">{item.icon}</span>}
                <span className="flex flex-col gap-0.5">
                  <span className="font-medium text-ink">{item.label}</span>
                  {item.note && <span className="text-label text-ink-meta">{item.note}</span>}
                </span>
              </>
            );
            return item.href ? (
              <a key={item.label} role="menuitem" href={item.href} target="_blank" rel="noreferrer noopener" className={row} onClick={() => setOpen(false)}>
                {body}
              </a>
            ) : (
              <button key={item.label} role="menuitem" type="button" className={row} onClick={() => (setOpen(false), item.press?.())}>
                {body}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

// The six facts in the website's two rows of three (job-posting-card.tsx's JobFactGrid): where, what kind of job, its
// pay; then work style, level, and the start or the years. A fact the posting doesn't state keeps its place, so each
// sits in the same column on every job. `wrap` on a job's page. `columns`: a job's page takes two, and three once its facts have 448px.
export function FactGrid({ job, columns = "grid-cols-3", wrap = false, className }: { job: Match; columns?: string; wrap?: boolean; className?: string }) {
  const f = facts(job);
  return (
    <div className={cx("grid gap-x-4", wrap ? "gap-y-2.5" : "gap-y-2", columns, className)}>
      <Fact icon={<MapPinIcon />} title={f.places.length > 1 ? "" : undefined} wrap={wrap}>
        {f.places.length > 1 ? <Places places={f.places} wrap={wrap} /> : f.places[0]}
      </Fact>
      <Fact icon={<ClockUserIcon />} wrap={wrap}>{f.type}</Fact>
      <Fact icon={<MoneyIcon />} wrap={wrap}>{f.pay}</Fact>
      <Fact icon={<StyleIcon style={job.work_style} />} wrap={wrap}>{f.style}</Fact>
      <Fact icon={<StepsIcon />} wrap={wrap}>{f.level}</Fact>
      <Fact icon={<CalendarBlankIcon />} wrap={wrap}>{f.start}</Fact>
    </div>
  );
}

// What a job's foot (Card View) or its page's bar (Split View) offers. Before a run has it: Tailor My Resume, which
// opens Tailor on WorkIt in the student's browser, and the split Auto Apply button, which picks it for this window's
// run, or Apply Now for a job Auto Apply can't fill. Once the run has it: where the run is with it, and the button to
// its to-do on home (`open`, by its key).
export function JobActions({ job, picked, stage, toggle, open }: { job: Match; picked: boolean; stage?: RunStage; toggle: (job: Match) => void; open: (key: string) => void }) {
  if (stage)
    return (
      <>
        <Stage stage={stage} />
        {stage.key !== undefined && (
          // The Queue's card's button for the same job (acts.tsx): one job's button looks the same on both pages.
          <Button tone={stage.tone === "stopped" ? "secondary" : undefined} className={stage.tone === "needs" || stage.tone === "ready" ? ACT_LOOK[stage.tone] : undefined} onClick={() => open(stage.key!)}>
            {stage.tone !== "stopped" && <ActIcon ask={stage.ask} ready={stage.tone === "ready"} />}
            {stage.opens ?? "See Why"}
          </Button>
        )}
      </>
    );
  return (
    <>
      <a href={`${job.page}/tailor`} target="_blank" rel="noreferrer noopener" title="Opens Tailor on WorkIt" className={LINK} onClick={(e) => e.stopPropagation()}>
        <NotePencilIcon className="size-4" /> Tailor My Resume
      </a>
      {job.auto_apply ? (
        <AutoApplySplit job={job} picked={picked} toggle={toggle} />
      ) : (
        <a href={job.url} target="_blank" rel="noreferrer noopener" className={LINK}>
          Apply Now <ArrowSquareOutIcon className="size-4" />
        </a>
      )}
    </>
  );
}

// The website's match tile (match-rail.tsx's MatchRail): the ring over its tier, then the reasons, a tick for one in
// the student's favour and a grey dot for one worth weighing, on a grey tile. `className` sizes and insets it: a card's
// 240px column, or a job page's header.
export function MatchTile({ job, className }: { job: Match; className?: string }) {
  return (
    <aside aria-label="Why this matches" className={cx("flex shrink-0", className)}>
      <div className="flex flex-1 flex-col items-center justify-center gap-2 rounded-card bg-well px-4 py-3">
        <Ring score={job.match ?? null} />
        {job.match == null ? (
          <p className="text-note font-semibold text-ink-meta">No score yet</p>
        ) : (
          <>
            <p className="font-semibold">{tier(job.match).label}</p>
            <ul className="mt-1 flex w-fit max-w-full flex-col gap-1.5">
              {job.highlights?.map((h) => (
                <li key={h.text} className="flex items-start gap-1.5">
                  <span className="sr-only">{h.met ? "In your favour:" : "Worth weighing:"}</span>
                  <span aria-hidden className="mt-0.5 grid size-4 shrink-0 place-items-center">
                    {h.met ? <CheckIcon className="size-4 text-positive-ink" /> : <span className="size-1.5 rounded-full bg-ink-faint" />}
                  </span>
                  <span title={h.detail ?? h.text} className={cx("line-clamp-2 text-label", h.met ? "text-ink" : "text-ink-muted")}>
                    {h.text}
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </aside>
  );
}
