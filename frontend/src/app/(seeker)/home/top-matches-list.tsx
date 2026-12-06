"use client";

import { useState, useSyncExternalStore } from "react";

import { CompanyLogo } from "@/components/company-logo";
import { ChevronDownIcon } from "@/components/icons";
import { MatchBadge } from "@/components/match-badge";
import { matchTier } from "@/lib/match";
import { cn } from "@/lib/cn";

import { hasApplied } from "../applied";
import type { ApplicationStage } from "../auto-apply/actions";
import { ApplyButton } from "../jobs/apply-button";
import { ApplySplitButton } from "../jobs/apply-split-button";
import { stagesNow } from "../jobs/feed-stages";
import { SaveJobButton } from "../jobs/save-job-button";
import { readStageChanges, subscribeStageChanges } from "../jobs/shown-list";
import { SectionHeader } from "./section-header";
import { TopMatchLink } from "./top-match-link";
import { LIST, SHOWN, TOP_MATCHES_LINK } from "./top-matches-frame";
import type { LogoSrc } from "@/lib/job-logo";

/** One Top Matches row, as ./top-matches.tsx reads it: plain data, so it can
 *  cross into this client component. `posted` and `facts` are already words. */
export type TopMatchRow = {
  id: string;
  title: string;
  company: string;
  logoUrl: LogoSrc;
  applyUrl: string;
  match: number | null;
  posted: string | null;
  /** Where, how and what kind, as the compact card's line reads them
   *  ("San Francisco, CA · On-Site · Internship"), then the pay; each only
   *  where the posting states it. */
  facts: string[];
  /** Its hiring system is one auto apply can fill. */
  autoApply: boolean;
  stage: ApplicationStage | null;
};

/**
 * Top Matches' heading and rows (KAN-342).
 *
 * THE ROW IS THE COMPACT CARD'S CONTENT IN A ROW (KAN-1030, 2026-12-06): the logo, the
 * title, the company with where, how and what kind of job it is and the pay
 * (the line `compact-job-card.tsx` draws), when it was posted, and the
 * match: the rows' ring pill with its tier beside it. The rows showed
 * only the company and the age, so two rows titled "Software Engineering
 * Intern" read alike, and the match was a bare "90%" where the Jobs page says
 * "Excellent Match". The title is the row's link, and its `after` layer takes
 * a click anywhere on the row (the compact card's way): only the 18px title
 * opened the job, inside a 64px box that looked clickable everywhere. Save
 * and Apply sit above that layer, since a button inside a link is invalid.
 *
 * APPLY IS THE SECONDARY LOOK HERE (`quiet`): five brand-filled buttons
 * down the list made a wall of violet with no one place to look. The job
 * card keeps its filled Apply; a list of rows leads with its titles.
 *
 * NO PICKING MODE (KAN-1030, 2026-12-06). An Auto Apply button in the heading turned
 * the list into checkboxes to queue several jobs at once. It shared its name
 * with every row's Auto Apply, which queues that one job, and it swapped the
 * list for the best matches auto apply can fill without saying so. Auto
 * Apply fills about nine in ten scraped jobs now, so each row's own button is
 * one click a job.
 *
 * THE LIST SHOWS `SHOWN` ROWS (KAN-828): it scrolled inside its tile, so the
 * mouse wheel over it moved the list and not the page. The strip across the
 * tile's foot shows the rest in place ("Show 7 More") and folds them back
 * ("Show Less"); the whole strip is the button, not the words alone (77 by
 * 18px in a strip 1280px wide). "Show" opens in place, and the heading's
 * "View All" goes to the Jobs page: the two read "See More" and "See More
 * Matches", one word apart for two different moves.
 *
 * Each row's stage is the server's, with the seeker's changes since
 * `drawnAt` laid over it (../jobs/feed-stages, as the Jobs page does), so a
 * job queued or saved from its row keeps that stage when the list draws again.
 */
export function TopMatchesList({
  rows,
  canMarkApplied,
  drawnAt,
}: {
  rows: TopMatchRow[];
  canMarkApplied: boolean;
  /** When the server read the stages (ms since the epoch). */
  drawnAt: number;
}) {
  const [all, setAll] = useState(false);
  // Each job's stage as of now: the server's, with the seeker's changes since.
  const changes = useSyncExternalStore(subscribeStageChanges, readStageChanges, () => null);
  const stages = stagesNow(
    Object.fromEntries(rows.map((row) => [row.id, row.stage])),
    changes,
    drawnAt,
  );
  const withStage = rows.map((row) => ({ ...row, stage: stages[row.id] ?? null }));
  const shown = all ? withStage : withStage.slice(0, SHOWN);
  const more = withStage.length - SHOWN;

  return (
    <>
      <div>
        <SectionHeader id="top-matches" title="Top Matches" link={TOP_MATCHES_LINK} />
        <p className="text-body text-ink-meta mt-1">Your highest-scoring jobs right now.</p>
      </div>

      <ul id="top-matches-rows" aria-label="Top Matches" className={LIST}>
        {shown.map((row, i) => (
          // The rows rise in as the scores arrive, 30ms apart and capped
          // at the eighth, so the list never makes anyone wait.
          <li
            key={row.id}
            style={{ animationDelay: `${Math.min(i, 8) * 30}ms` }}
            className="animate-rise flex shrink-0"
          >
            <TopMatchRowView row={row} canMarkApplied={canMarkApplied} />
          </li>
        ))}
      </ul>

      {/* The rest of the list in place, under a rule across the card's
          foot, as Experiences' Show All sits under its rows. The strip is
          the button, edge to edge, its hover the well's grey. */}
      {more > 0 && (
        <div className="border-border-subtle -mx-5 mt-4 -mb-5 border-t">
          <button
            type="button"
            aria-expanded={all}
            aria-controls="top-matches-rows"
            onClick={() => setAll((open) => !open)}
            className="text-label text-ink-muted hover:text-ink hover:bg-well focus-visible:ring-brand-ring rounded-b-card flex h-11 w-full items-center justify-center gap-1 transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none focus-visible:ring-inset"
          >
            {all ? "Show Less" : `Show ${more} More`}
            <ChevronDownIcon className={cn("size-3.5", all && "rotate-180")} />
          </button>
        </div>
      )}
    </>
  );
}

/** One row: the job, its match, then Save and Apply above the row's link. */
function TopMatchRowView({ row, canMarkApplied }: { row: TopMatchRow; canMarkApplied: boolean }) {
  const line = row.facts.join(" · ");
  return (
    <article className="bg-well hover:bg-hover rounded-card relative flex w-full flex-col gap-3 p-3 transition-colors duration-150 @xl/main:flex-row @xl/main:items-center">
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <CompanyLogo
          name={row.company}
          src={row.logoUrl}
          className="text-note rounded-control size-10 shrink-0"
        />
        <div className="min-w-0 flex-1">
          {/* The row's link: its after layer takes a click anywhere on the
              row. Its Back returns here (./top-match-link.tsx). */}
          <TopMatchLink
            href={`/jobs/${encodeURIComponent(row.id)}`}
            className="text-label text-ink focus-visible:ring-brand-ring rounded-control block font-medium after:absolute after:inset-0 focus-visible:ring-2 focus-visible:outline-none @max-4xl/main:line-clamp-2 @4xl/main:truncate"
          >
            {row.title}
          </TopMatchLink>
          {/* The company in ink, then the facts and the age in grey, as the
              compact card's lines read: the facts truncate first, so the
              company and the age always show. Below @xl/main the facts take
              a line of their own: on one 280px line a phone showed
              "Sunnyvale, C…". */}
          <div className="text-note text-ink-meta mt-1 flex min-w-0 items-center gap-x-1.5">
            <span className="text-ink max-w-[45%] shrink-0 truncate">{row.company}</span>
            {line && (
              <>
                <span aria-hidden="true" className="@max-xl/main:hidden">
                  ·
                </span>
                <span title={line} className="min-w-0 truncate @max-xl/main:hidden">
                  {line}
                </span>
              </>
            )}
            {row.posted && (
              <>
                <span aria-hidden="true">·</span>
                <span className="shrink-0">{row.posted}</span>
              </>
            )}
          </div>
          {line && (
            <p title={line} className="text-note text-ink-meta mt-0.5 truncate @xl/main:hidden">
              {line}
            </p>
          )}
        </div>
        {/* The match, its pill and its tier, in a column of its own from
            @4xl/main so the scores line up. */}
        {row.match != null && <RowMatch score={row.match} className="hidden @4xl/main:flex" />}
      </div>

      {/* Save, then Apply, above the row's link: their own full-width line
          below @xl/main, since beside the text on a phone they squeezed the
          title to two words a line. Below @4xl/main the match leads it. */}
      <div className="relative z-2 flex shrink-0 items-center gap-3 @max-xl/main:w-full">
        {row.match != null && (
          <RowMatch score={row.match} className="mr-auto flex @4xl/main:hidden" />
        )}
        <SaveJobButton jobId={row.id} title={row.title} stage={row.stage} quiet />
        {/* One slot wide enough for the split button, which Apply Now fills
            too, so Save and the match sit at one place down the list
            whichever Apply a row has. */}
        <div className="flex @max-xl/main:flex-1 @xl/main:min-w-38">
          {row.autoApply ? (
            <ApplySplitButton
              jobId={row.id}
              title={row.title}
              company={row.company}
              applyUrl={row.applyUrl}
              stage={row.stage}
              canMarkApplied={canMarkApplied}
              applied={hasApplied(row.stage)}
              quiet
              className="flex-1 *:first:grow"
            />
          ) : (
            <ApplyButton
              jobId={row.id}
              title={row.title}
              applyUrl={row.applyUrl}
              canMarkApplied={canMarkApplied}
              applied={hasApplied(row.stage)}
              variant="secondary"
              className="flex-1"
            />
          )}
        </div>
      </div>
    </article>
  );
}

/** The score as a list row draws it, the ring pill (`MatchBadge`, as the
 *  Tracker's and Auto Apply's rows do: docs/design.md, "One score display
 *  per context"), with its tier beside it, as the Jobs page names it. The
 *  pill already says the tier to a screen reader, so the words are hidden
 *  from one. A fixed width keeps Save in one place down the list. Below
 *  @md/main the pill stands alone, as the compact card's score is its ring
 *  alone on a narrow card: with the tier, a phone's row of match, Save and
 *  the split button ran 95px past the row's edge. */
function RowMatch({ score, className }: { score: number; className?: string }) {
  return (
    <span className={cn("shrink-0 items-center gap-2", className)}>
      <MatchBadge score={score} />
      <span aria-hidden="true" className="text-note text-ink w-24 font-medium @max-md/main:hidden">
        {matchTier(score)}
      </span>
    </span>
  );
}
