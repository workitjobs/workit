import IntentLink from "@/components/intent-link";

import { CompanyLogo } from "@/components/company-logo";
import { Badge } from "@/components/ui/badge";
import { jobLogo } from "@/lib/job-logo";
import { cn } from "@/lib/cn";

import type { ApplicationStage } from "../auto-apply/actions";
import { formatPostedShort, placesOf } from "./format";
import { listingFacts } from "./listing-card";
import { MatchScoreRing, MatchScoreTile } from "./match-rail";
import type { JobListing } from "./listings";
import { NotInterestedButton } from "./not-interested-button";
import { SaveJobButton } from "./save-job-button";

/** The facts a posting states, with nothing marked for the rest. */
function stated(...facts: unknown[]): string[] {
  return facts.filter((fact): fact is string => typeof fact === "string");
}

/**
 * One role as a compact card (KAN-519, after Simplify's list), in the split
 * view's list on /jobs and /search. Laid out as a list item (2026-11-09):
 *
 *   [logo]  Title, two lines at most       [Save]  [ring ]
 *           Company                                [tier ]
 *           Place · work style · job type          [     ]
 *           pay                            posted  [     ]
 *
 * The score is a small tile down the card's right side (MatchScoreTile), the
 * large card's tile in small: the ring, the percentage and the tier, no
 * reasons (2026-11-09; a pill in the footer until then).
 *
 * BELOW 26rem OF CARD THE SCORE IS ITS RING ALONE, under Save (KAN-917), the
 * company and place stop beside it, and the title may take a third line:
 *
 *   [logo]  Title, three lines at most     [Save]
 *           Company                       [ring]
 *           Place · work style · type     [    ]
 *           pay                            posted
 *
 * The split view's list is 20rem at its narrowest (a 1180px window), and the
 * tile and Save left the title about 64px of the 296px card: "Business
 * Develop…". With the ring it has about 150px, where a title such as "2027
 * Internship - Software Engineer (AI/ML)" needs three lines. The card is its
 * own container (`@container/card`), so this follows the card's width
 * wherever it is drawn, a phone's list too.
 *
 * The logo has its column alone and every line of text starts on one edge
 * beside it. Until then the place and the type ran under the logo, a second
 * left edge; Not Interested, Save and the match stacked on the right at no
 * line's height; "Internship" took a row of its own; and the post date was a
 * green pill that outshouted the match. The date is plain grey now, the least
 * a student scans for. Ink says what a student scans for (the title, the
 * company), grey the rest, and the pay is a neutral tag (2026-12-13). Each
 * line is one line, cut short with its whole text in a tooltip; a fact the
 * posting does not state closes up.
 *
 * In the split view each card is edged in `border-surface`, the open one in
 * brand over its tint (jobs-rail.tsx). Tailor, Auto Apply and Apply Now sit on
 * the open job. The title is the link, and its `after` layer takes a click
 * anywhere on the card; Save sits above that layer, since a button inside a
 * link is invalid.
 */
export function CompactJobCard({
  job,
  stage,
  current = false,
}: {
  job: JobListing;
  stage: ApplicationStage | null;
  current?: boolean;
}) {
  const facts = listingFacts(job);
  // Several places read as a count ("3 locations"), the whole list in the
  // tooltip: "Novi, MI +1 more" and longer lists pushed the work style and
  // the job type off the line's end (2026-11-09).
  const places = placesOf(job.location_label ?? job.location);
  const where = places.length > 1 ? `${places.length} locations` : (places[0] ?? null);
  const place = stated(where, facts.workStyle).join(" · ");
  const [pay] = stated(facts.salary);
  const [type] = stated(facts.jobType);

  const meta = [place, type].filter(Boolean).join(" · ");
  const metaTitle = [places.join(" · "), facts.workStyle, type]
    .filter((part) => typeof part === "string" && part !== "")
    .join(" · ");

  return (
    <article
      data-current={current || undefined}
      className={cn(
        "hover:bg-hover @container/card relative transition-colors",
        current && "@4xl/main:bg-brand-tint",
      )}
    >
      {/* The grid inside the card, since a container's own classes cannot
          ask its width.
          ONE HEIGHT IN THE SPLIT VIEW'S PANEL (2026-12-14, the user's catch):
          the score's tile stretches down the card, so cards of four heights
          (a one- or two-line title, with or without pay) drew tiles of four
          sizes, 90 to 116px. Where the tile shows, every card keeps the room
          of the tallest: 9rem, the padding (1.75) plus two title lines
          (2.75), the company (1.125), the place line (1.5) and the foot
          (1.875, the pay tag's 1.25 under its margin). The title still stops
          at two lines. The spare room is the last row's (`1fr`), above the
          foot, so the title and the company stay together and the foot sits
          level with the tile's. In the list alone, below @4xl/main, most
          titles fit one line, so the room would be empty there; under 26rem
          the ring does not stretch. */}
      <div className="grid grid-cols-[2.5rem_minmax(0,1fr)_auto_auto] grid-rows-[auto_auto_auto_1fr] gap-x-3 px-4 py-3.5 @max-[26rem]/card:grid-cols-[2.5rem_minmax(0,1fr)_auto] @4xl/main:@min-[26rem]/card:min-h-36">
        <CompanyLogo
          name={job.company}
          src={jobLogo(job)}
          className="text-label rounded-control row-span-2 size-10 self-start"
        />
        {/* 600, as `text-subtitle` and frontend/docs/design.md have a job's
            title (2026-12-14, the user's pick from a trial of two looks): at
            450 it read as barely heavier than the company under it. */}
        <h3 className="text-subtitle text-ink line-clamp-2 @max-[26rem]/card:line-clamp-3">
          <IntentLink
            href={`/jobs/${encodeURIComponent(job.id)}`}
            title={job.title}
            aria-current={current ? "page" : undefined}
            className="focus-visible:ring-brand-ring rounded-control after:absolute after:inset-0 focus-visible:ring-2 focus-visible:outline-none"
          >
            {job.title}
          </IntentLink>
        </h3>
        <div className="relative z-2 -mt-1 -mr-1 flex gap-3 justify-self-end">
          <NotInterestedButton title={job.title} quiet />
          <SaveJobButton jobId={job.id} title={job.title} stage={stage} quiet />
        </div>
        {/* Regular (2026-11-10): at the label's medium the company read as a
          second bold line under the title. */}
        <p
          title={job.company}
          className={cn("text-label text-ink col-start-2 truncate font-normal", TEXT_END)}
        >
          {job.company}
        </p>
        {/* From here every line sits in the text column, beside the logo's
          column, never under it. */}
        {meta && (
          <p
            title={metaTitle}
            className={cn(
              "text-label text-ink-muted col-start-2 mt-1.5 truncate font-normal",
              TEXT_END,
            )}
          >
            {meta}
          </p>
        )}
        {/* The foot is the last row's, at its end, and always the pay tag's
            height (1.25rem), so a card without pay is no shorter. */}
        <div className="text-label col-start-2 col-end-4 row-start-4 mt-2.5 flex min-h-5 min-w-0 items-center gap-2 self-end">
          {/* The pay is a tag (2026-12-13, the user's pick of four drawn
              on this list): as plain 13px ink it was the company line's
              twin and read as a stray footer. A fact about the job, so the
              neutral tag the Badge gives a salary, never a colour: green is
              an Excellent match and an offer (frontend/docs/design.md, "A
              kind is not a status"). The open row is the tag's own tint,
              so there it is white. */}
          {pay && (
            <Badge variant="tag" className={cn("min-w-0 shrink", current && "@4xl/main:bg-panel")}>
              <span title={pay} className="truncate">
                {pay}
              </span>
            </Badge>
          )}
          {/* The age in the row's right corner, where it is easy to find; it
            never shrinks, and a long pay gives way to it instead. The clock
            moves between the server render and hydration. */}
          {job.posted_at && (
            <span suppressHydrationWarning className="text-note text-ink-meta ml-auto shrink-0">
              {formatPostedShort(job.posted_at)}
            </span>
          )}
        </div>
        {/* The score in its own column, a small tile as on the large card,
          down the card's whole height; on a narrow card its ring alone,
          under Save. */}
        {job.match != null && (
          <>
            <MatchScoreTile
              score={job.match}
              className="col-start-4 row-span-4 row-start-1 ml-1 w-[5.5rem] self-stretch @max-[26rem]/card:hidden"
            />
            <MatchScoreRing
              score={job.match}
              className="col-start-3 row-span-2 row-start-2 mt-1 hidden justify-self-end @max-[26rem]/card:block"
            />
          </>
        )}
      </div>
    </article>
  );
}

/** Where the company and place lines end: beside the score's tile, or, on a
 *  narrow card, beside its ring under Save. The pay line under them runs on
 *  under the ring. */
const TEXT_END = "col-end-4 @max-[26rem]/card:col-end-3";
