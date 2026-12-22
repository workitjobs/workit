import { CalendarBlankIcon, WarningIcon } from "@phosphor-icons/react/ssr";

import { Badge } from "@/components/ui/badge";
import { TimelineDot } from "@/components/ui/timeline-rail";
import type { EntryFields } from "@/lib/bank-actions";
import { cn } from "@/lib/cn";

import { SectionMark, type SectionMarkId } from "./section-icons";
import { dateParts, degreeLine, entryDetails, formatDates, rowGaps } from "./sections";

type RowBullet = { id: string; text: string };
type TimelineFields = EntryFields & { bullets: RowBullet[] };

/** The timeline's line, as `TimelineRail` takes it (ui/timeline-rail.tsx):
 *  an 18px dot column, the heading's glyph's, so every dot sits under the
 *  card's mark; from inside the first dot to the last row's foot, as the
 *  line in a career timeline runs on under its last entry. */
export const ENTRY_RAIL = { dot: "18px", top: "26px", bottom: "16px" } as const;

/**
 * One entry on the Experiences page's timeline (KAN-1129): every section with
 * dates and bullets (Education, Work Experience, Projects, Leadership &
 * Activities, a custom section of entries) draws its rows as one, newest
 * first, as the API sorts them. Awards and Certifications are tiles
 * (`EntryTile`), and the resume editor's panel, onboarding's preview and a
 * section's list keep `EntryRow`, the compact row: this is the page's alone.
 *
 * Top to bottom, as a career timeline reads: the organization and place
 * beside a grey tile (the place a company's logo would take), the title with
 * any badge for what a resume would miss and the dates at the line's right
 * end, as a printed resume sets them, a school's degree, a project's tools as pills, the other details (coursework, honors,
 * a link) and every bullet, whole. **Nothing is folded**: the row had Show
 * More and Show Less, the first bullet cut to two lines, until the user took
 * them out (2026-12-21). The bank is where a student reads what they have
 * written, and a fold hid most of it behind a press per row; the side menu
 * and the section nav keep a long page one click from end to end.
 *
 * Its dot says when it is: a filled green dot for a role that runs to
 * Present, a brand ring for a degree still to come (Expected, "on":
 * docs/design.md, brand means on), and a grey ring for the past. A Present
 * row also says so in words: its dates end in a green Present badge ("Sep
 * 2026 –", then the badge), since the dot's colour alone told no one what it
 * meant. Both are `positive`, so the row's state is one colour (the user's
 * picks over the brand's purple, 2026-12-21). The dot's green (#17b076) is
 * 2.8:1 on white, under the 3:1 a mark that alone carries a meaning needs;
 * it can be, since the badge says Present in words. A halo round the dot
 * that rippled out as the page opened was tried the same day and taken out
 * (the user's call): the badge does the job, and the dot stays plain.
 */
export function TimelineEntry({
  entry,
  mark,
}: {
  entry: TimelineFields;
  /** The tile's glyph: the section's, or a custom section's one mark. */
  mark: SectionMarkId;
}) {
  const dates = formatDates(entry);
  const { start } = dateParts(entry);
  const now = entry.end_kind === "present";
  const place = [entry.organization, entry.location].filter(Boolean).join(" · ");
  const degree = degreeLine(entry);
  const more = entryDetails(entry).filter((line) => line !== degree);
  const bullets = entry.bullets.filter((b) => b.text.trim());
  const gaps = rowGaps(entry);
  const tools = entry.tools ?? [];

  // The dot sits on the entry's first line, its centre on that line's
  // middle: the organization's (beside its 24px tile from sm up) or, with
  // none, the title's. The column is 18px wide and the dot 14px, so it sits
  // 2px in from the column's left.
  const dot = (top: string) => (
    <TimelineDot
      className={cn(
        "ring-panel absolute -left-[22px] size-3.5 ring-4",
        top,
        now
          ? "bg-positive"
          : entry.end_kind === "expected"
            ? "border-brand bg-panel border-2"
            : "border-ink-faint bg-panel border-2",
      )}
    />
  );
  // "Sep 2026 – Present", its end a badge: read aloud, the same words
  const when = now ? (
    <>
      {start && <span>{start} –</span>}
      <Badge tone="positive">Present</Badge>
    </>
  ) : (
    dates
  );

  return (
    <div className="pl-6">
      {place && (
        <p className="text-note text-ink-meta relative flex items-start gap-2 break-words">
          {dot("top-px sm:top-[5px]")}
          <SectionMark id={mark} small className="hidden sm:flex" />
          <span className="min-w-0 sm:py-1">{place}</span>
        </p>
      )}

      {/* The dates stand at the title line's right end, as on a printed
          resume and in `EntryRow`: under the title, a wide card's rows all
          stopped two-thirds across and left its right side bare (the
          user's catch, 2026-12-21). Below @xl/main they go back under the
          title, since beside it they never shrink and left a long title a
          few letters wide. */}
      <div className={cn("flex items-baseline gap-4", place && "mt-1.5")}>
        <p className="relative flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1">
          {!place && dot("top-1")}
          <span className="text-subtitle text-ink min-w-0 break-words">{entry.title}</span>
          {gaps.map((gap) => (
            <Badge key={gap} variant="tag" tone="warning">
              <WarningIcon aria-hidden weight="bold" className="mr-1 size-3.5" />
              No {gap}
            </Badge>
          ))}
        </p>
        {dates && (
          <p className="text-note text-ink-meta hidden shrink-0 items-center gap-1.5 @xl/main:flex">
            {when}
          </p>
        )}
      </div>

      {dates && (
        <p className="text-note text-ink-meta mt-1 flex items-center gap-1.5 @xl/main:hidden">
          <CalendarBlankIcon aria-hidden className="size-3.5 shrink-0" />
          {when}
        </p>
      )}

      {degree && <p className="text-body text-ink-muted mt-1.5 break-words">{degree}</p>}

      {tools.length > 0 && (
        <ul role="list" aria-label="Tools" className="mt-2 flex flex-wrap gap-1.5">
          {tools.map((tool) => (
            <li key={tool}>
              <Badge variant="tag" pill>
                {tool}
              </Badge>
            </li>
          ))}
        </ul>
      )}

      <div className="max-w-[68ch]">
        {more.map((line) => (
          <p key={line} className="text-note text-ink-meta mt-1.5 break-words">
            {line}
          </p>
        ))}
        {bullets.length > 0 && (
          <ul className="text-body text-ink-muted marker:text-ink-meta mt-2 flex list-disc flex-col gap-1 pl-5">
            {bullets.map((bullet) => (
              <li key={bullet.id} className="break-words">
                {bullet.text}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

/**
 * An award or a certification on the Experiences page (KAN-1129): a small
 * grey tile in a grid, two across where the card has the room, since these
 * entries are short and rarely dated twice. The title with any badge for
 * what a resume would miss, who gave it and when, and the first bullet, two
 * lines at most; `open` (a search, Scout) shows every bullet. A tile has no
 * toggle: its whole text is in the section's list.
 */
export function EntryTile({ entry, open = false }: { entry: TimelineFields; open?: boolean }) {
  const dates = formatDates(entry);
  const by = entry.organization || entry.issuer;
  const bullets = entry.bullets.filter((b) => b.text.trim());
  const gaps = rowGaps(entry);
  return (
    <>
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="text-label text-ink min-w-0 font-semibold break-words">{entry.title}</span>
        {gaps.map((gap) => (
          <Badge key={gap} variant="tag" tone="warning">
            <WarningIcon aria-hidden weight="bold" className="mr-1 size-3.5" />
            No {gap}
          </Badge>
        ))}
      </p>
      {(by || dates) && (
        <p className="text-note text-ink-meta mt-0.5 break-words">
          {[by, dates].filter(Boolean).join(" · ")}
        </p>
      )}
      {bullets.length > 0 && (
        <ul className="text-note text-ink-muted mt-1.5 flex flex-col gap-1">
          {(open ? bullets : bullets.slice(0, 1)).map((bullet) => (
            <li key={bullet.id} className={cn("break-words", !open && "line-clamp-2")}>
              {bullet.text}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
