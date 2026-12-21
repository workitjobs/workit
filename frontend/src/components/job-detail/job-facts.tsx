import type { ComponentType, ReactNode } from "react";

import {
  CalendarIcon,
  CoinIcon,
  JobTypeIcon,
  LevelIcon,
  PinIcon,
  workStyleIcon,
} from "@/components/icons";
import { PlacesValue } from "@/components/places-value";
import { FACT_LABEL, FACT_VALUE } from "@/components/ui/fact";
import { Missing } from "@/components/ui/missing";
import { cn } from "@/lib/cn";

import type { JobPosting } from "./data";

/** The six facts `JobFacts` reads: a job's header passes its whole posting,
 *  a job card these alone (`JobPostingCard`). An empty string is a fact the
 *  posting does not state. */
export type JobFactsData = Pick<
  JobPosting,
  | "locationCity"
  | "places"
  | "jobType"
  | "salary"
  | "workStyle"
  | "level"
  | "starts"
  | "startsLabel"
>;

/** A list card's six facts in one row once they have 800px: Location
 *  twice as wide as each of the five after it, which share one width, so
 *  their columns start at even steps (2026-12-19). Over the feed's first
 *  page nine places in ten fit 186px, and every other fact fits 110px once
 *  a salary range is written short ("$105K–$155K/yr", `formatSalary`).
 *  Until then Salary had 1.6 shares of its own (2.3, 1, 1.6, 1, 1, 1), to
 *  fit "$105.4K - $155K/yr" at 128px: its columns started 131px and then
 *  196px apart, so it looked pushed to the left, and half the cards give no
 *  salary, so the widest middle column was often only a dash (the user's
 *  catch). A wide column belongs at the row's start or end, never in its
 *  middle. Exported for the cards' skeleton. */
export const ONE_ROW_FACTS = "@[50rem]:grid-cols-[minmax(0,2fr)_repeat(5,minmax(0,1fr))]";

/**
 * The facts under the header's title: each one's name, small and grey, over
 * its value in ink (FACT_LABEL, FACT_VALUE), the way Application Info
 * shows a fact, and a fact the posting does not state a
 * faint dash (`Missing`). Two fixed rows of three, in the feed card's order
 * (`JobPostingCard`, KAN-157): location, job type and salary, then
 * workplace, level and the start date (an internship) or the years asked
 * (any other role), so each fact sits in the same column on every job.
 * Under 448px of card it is two columns.
 *
 * NAMED, WITH THE CARD'S GLYPHS (2026-12-15). They were a glyph and a
 * value, as the feed card's were until 2026-12-16: "Student", "0+ yrs exp" and "Start in Summer
 * 2027" each needed its glyph decoded, and an unstated fact was an empty
 * slot that read as a gap in the layout. Named, a value can be bare
 * ("Summer 2027" under Start Date), and a dash under "Salary" says the
 * posting gives none. The glyph stays, small and grey before the name, in
 * the name's colour: the same glyph the feed card and the filters draw for
 * the same fact (components/icons.tsx), so the eye finds a fact by its
 * shape on both, and the value under it stays the one line in ink. The
 * value starts at the glyph's edge, not the name's, so each column has one
 * left edge. For a day they had names and no glyphs, as My Profile had,
 * and the user missed them.
 *
 * In two or three columns they are equal, so the names line up as a
 * table's headings do; in one row (`ONE_ROW_FACTS`) Location is wider.
 * A long value wraps rather than losing its tail: a touch screen has no
 * hover to show the rest.
 *
 * The Jobs page's cards draw them too (`JobPostingCard`, 2026-12-16), so a
 * card and the job it opens name each fact the same way, with `oneLine`.
 * From three columns each value is one line, cut short, so every card in
 * the list is one height and a stack of them scans as a table: wrapped,
 * "Huntington Beach, CA +1 more" made its card 24px taller than the ones
 * round it. In two columns (a phone's or a tablet's card) a value still
 * wraps: there the cards differ in height anyway, by their titles and
 * buttons, and a cut only hid "Peachtree Corners, GA". From 800px the six
 * stand in one row (`ONE_ROW_FACTS`), on the wide cards of a wide window.
 * A cut value shows no hover text: the card's click layer sits over the
 * facts, so the job's own page is where a fact reads whole.
 */
export function JobFacts({
  posting,
  oneLine = false,
}: {
  posting: JobFactsData;
  /** Each value on one line, cut short, once the facts have 448px (three
   *  columns), and the six in one row once they have 800px (a list's
   *  cards). */
  oneLine?: boolean;
}) {
  return (
    <dl
      className={cn("grid grid-cols-2 gap-x-6 gap-y-4 @md:grid-cols-3", oneLine && ONE_ROW_FACTS)}
    >
      <JobFact Icon={PinIcon} label="Location" value={posting.locationCity} oneLine={oneLine}>
        {(posting.places?.length ?? 0) > 1 && (
          // The first place, then "+N more", which opens every place: the
          // hover title only said "Novi, MI +1 more" again (2026-11-10).
          // On one line the first place is cut short and "+N more" never is.
          <PlacesValue places={posting.places ?? []} wrap={oneLine ? "narrow" : true} />
        )}
      </JobFact>
      <JobFact Icon={JobTypeIcon} label="Job Type" value={posting.jobType} oneLine={oneLine} />
      <JobFact Icon={CoinIcon} label="Salary" value={posting.salary} oneLine={oneLine} />
      <JobFact
        Icon={workStyleIcon(posting.workStyle)}
        label="Workplace"
        value={posting.workStyle}
        oneLine={oneLine}
      />
      <JobFact Icon={LevelIcon} label="Level" value={posting.level} oneLine={oneLine} />
      <JobFact
        Icon={CalendarIcon}
        label={posting.startsLabel ?? "Start Date"}
        value={posting.starts}
        oneLine={oneLine}
      />
    </dl>
  );
}

/** One fact: its glyph and name over its value, or over a dash where the
 *  posting states none. `children` draws a value that needs more than its
 *  text (several places). */
function JobFact({
  Icon,
  label,
  value,
  oneLine,
  children,
}: {
  Icon: ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  label: string;
  value: string;
  oneLine: boolean;
  children?: ReactNode;
}) {
  return (
    <div className="min-w-0">
      <dt className={`${FACT_LABEL} flex items-center gap-1.5`}>
        <Icon aria-hidden className="size-3.5 shrink-0" />
        {label}
      </dt>
      {/* A place list cuts its own first place short. On a list card the
          value wraps below 448px of facts (`JobFacts`). */}
      <dd
        className={cn(
          FACT_VALUE,
          !oneLine ? "break-words" : !children && "break-words @md:truncate",
        )}
      >
        {children || (value ? value : <Missing word="Not listed" />)}
      </dd>
    </div>
  );
}
