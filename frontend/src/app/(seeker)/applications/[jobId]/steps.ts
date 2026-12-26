import { differenceInCalendarDays, format, getYear, parseISO } from "date-fns";

import type { SentResume } from "@/lib/sent-resume-actions";

import type { StageKey } from "../../stage-colors";
import {
  eventsOf,
  isAllDay,
  isUpcoming,
  shortDay,
  sortKey,
  type Application,
  type ApplicationEvent,
  type EventKind,
  type TrackerEvent,
} from "../../tracker.ts";

/**
 * What an application's page says about time (KAN-1162): the steps of its
 * one timeline (`stepsOf`) and its headline (`headlineOf`, then
 * `headlineWords`), apart from the components so the rules can be tested.
 */

const MINUTE_MS = 60 * 1000;
const HOUR_MS = 60 * MINUTE_MS;

/**
 * Whether an event is still ahead. A timed one stays ahead until it ends
 * (an hour on, when it has no end): it left the headline at its first
 * minute otherwise, and took Join Meeting away as the student was joining.
 * An offer or a rejection is something that arrived, so one dated today is
 * already behind, where an assessment due today is not.
 */
export function isAhead(event: Pick<TrackerEvent, "kind" | "at" | "endsAt">, now: Date) {
  if (event.kind === "offer" || event.kind === "rejection") return sortKey(event.at) > +now;
  if (isAllDay(event.at)) return isUpcoming(event.at, now);
  return (event.endsAt ? sortKey(event.endsAt) : sortKey(event.at) + HOUR_MS) >= +now;
}

// --- The timeline ---------------------------------------------------------

export type Step = {
  id: string;
  /** "saved" is the day it was saved, "sent" a resume sent on its own and
   *  "stage" the current stage, when nothing dated says it. */
  kind: EventKind | "saved" | "sent" | "stage";
  title: string;
  /** Null on a "stage" step: WorkIt keeps no day for a stage. */
  at: string | null;
  note?: string | null;
  meetingUrl?: string | null;
  /** The student's own event, which Delete takes away; none on a step that
   *  is no event, or on one read from an email. */
  event?: ApplicationEvent;
};

/** Apply Now and auto apply send the resume, then mark the job applied, two
 *  writes a moment apart. */
const ONE_ACTION_MS = 2 * MINUTE_MS;
/** A save written by the same click as applying: auto apply queues the job,
 *  which stores it, then submits. A save the student made is minutes apart. */
const SAME_CLICK_MS = 5 * 1000;

/** On one instant, saving comes before sending, sending before applying. */
const RANK: Partial<Record<Step["kind"], number>> = { saved: 0, sent: 1, applied: 2 };

/** The stage a dated step puts the application in. An assessment or a
 *  follow-up puts it in none: neither moves the stage (the API's rule). */
const SAYS: Partial<Record<Step["kind"], StageKey>> = {
  saved: "saved",
  applied: "applied",
  interview: "interviewing",
  offer: "offer",
  rejection: "rejected",
};

/**
 * The kept resumes that What You Sent lists. A copy kept after the
 * application went out is one the student picked later (./choose-resume.tsx),
 * so it counts only while the application names it: after Change, the pick
 * it replaced stood beside the new one as a second resume "sent" that day.
 */
export function sentWith(app: Application, sent: SentResume[]): SentResume[] {
  const applied = app.appliedOn ? sortKey(app.appliedOn) : null;
  return sent.filter(
    (resume) =>
      resume.id === app.sentResume?.id ||
      applied == null ||
      sortKey(resume.created_at) - applied <= ONE_ACTION_MS,
  );
}

/**
 * Everything that happened to one application and everything still to come,
 * in two lists: `upcoming` soonest first, `past` latest first, so the two
 * meet at now.
 *
 * WHAT ONE ACTION WROTE IS ONE STEP (KAN-317): a job applied to through
 * WorkIt was saved, sent a resume and marked applied within seconds, and
 * read as three steps of one minute. So a save from the same click is left
 * out, and a resume sent with the application is part of Applied; one sent
 * on an earlier day is a step. One kept after applying is never a step
 * (`sentWith`): its day is when the student picked it, not when it went out.
 *
 * THE LATEST PAST STEP NEVER CONTRADICTS THE STAGE. A stage picked from the
 * menu writes no event, so an application moved to Interviewing by hand
 * ended at Applied. When the last dated step that names a stage names
 * another one, the current stage leads `past` with no day.
 *
 * Apply By and the closing date are not steps: the headline and the
 * job's header show them.
 */
export function stepsOf(app: Application, sent: SentResume[], now: Date) {
  const applied = app.appliedOn ? sortKey(app.appliedOn) : null;

  const upcoming: Step[] = [];
  const past: (Step & { at: string })[] = [];

  if (applied == null || Math.abs(sortKey(app.savedOn) - applied) > SAME_CLICK_MS) {
    past.push({ id: "saved", kind: "saved", title: "Saved", at: app.savedOn });
  }
  for (const resume of sent) {
    if (applied != null && sortKey(resume.created_at) >= applied - ONE_ACTION_MS) continue;
    past.push({ id: resume.id, kind: "sent", title: "Sent a Resume", at: resume.created_at });
  }
  for (const event of eventsOf(app)) {
    if (event.kind === "apply-by" || event.kind === "closes") continue;
    const step = {
      id: event.id,
      kind: event.kind,
      title: event.title,
      at: event.at,
      note: event.note,
      meetingUrl: event.meetingUrl,
      event: app.events.find((own) => own.id === event.id && own.source !== "gmail"),
    };
    if (event.kind !== "applied" && isAhead(event, now)) upcoming.push(step);
    else past.push(step);
  }

  past.sort((a, b) => sortKey(b.at) - sortKey(a.at) || (RANK[b.kind] ?? 3) - (RANK[a.kind] ?? 3));
  const lastSaid = past.map((step) => SAYS[step.kind]).find(Boolean);
  const steps: Step[] = past;
  return {
    upcoming,
    past:
      lastSaid === app.stage
        ? steps
        : [{ id: "stage", kind: "stage" as const, title: "", at: null }, ...steps],
  };
}

// --- The headline ---------------------------------------------------------

/** The one thing the page leads with, before any clock reads it. */
export type Headline =
  /** The next interview, assessment or follow-up. */
  | { kind: "event"; id: string; title: string; at: string; endsAt?: string | null }
  /** A saved job: the student's own day to apply by, else the posting's
   *  closing day, else neither. */
  | { kind: "apply"; by: string | null; closesAt: string | null }
  /** A saved job whose posting has closed. */
  | { kind: "closed" }
  /** Applied or interviewing with nothing ahead: since the last thing that
   *  happened, `after` its title when that was an event. */
  | { kind: "waiting"; since: string | null; after: string | null; interviewing: boolean }
  | { kind: "offer" }
  | { kind: "rejected" };

export function headlineOf(app: Application, now: Date): Headline {
  if (app.stage === "saved") {
    return app.open === false
      ? { kind: "closed" }
      : { kind: "apply", by: app.applyBy ?? null, closesAt: app.closesAt ?? null };
  }
  if (app.stage === "rejected") return { kind: "rejected" };

  const own = eventsOf(app).filter((event) => event.kind !== "applied");
  const next = own.find((event) => isAhead(event, now));
  if (next) {
    return { kind: "event", id: next.id, title: next.title, at: next.at, endsAt: next.endsAt };
  }
  if (app.stage === "offer") return { kind: "offer" };

  const last = own.at(-1);
  const interviewing = app.stage === "interviewing";
  // In interviews with none added, the days since applying say nothing.
  const since = last?.at ?? (interviewing ? null : app.appliedOn);
  return { kind: "waiting", since, after: last?.title ?? null, interviewing };
}

export type HeadlineWords = {
  title: string;
  /** The line under it. */
  line: string;
  /** A second sentence, after the line's own control: a saved job's Change
   *  belongs to its Apply By day, never to the closing day. */
  more?: string;
  /** The square beside it: a day ("30" over "Dec") or a count ("25" over
   *  "days"). Null draws the stage's glyph. */
  tile: { big: string; small: string } | null;
};

/**
 * The headline as one clock reads it. `server` is the first render, which
 * has no zone of its own: it reads days in UTC and leaves the hour out,
 * and the browser swaps in its own words after hydration, as `<When>` does
 * (../../local-time.tsx).
 */
export function headlineWords(headline: Headline, now: Date, server = false): HeadlineWords {
  const dayAt = (at: string) => (server || isAllDay(at) ? parseISO(at.slice(0, 10)) : new Date(at));
  const today = server ? parseISO(now.toISOString().slice(0, 10)) : now;
  const daysTo = (at: string) => differenceInCalendarDays(dayAt(at), today);
  const dayTile = (at: string) => ({
    big: format(dayAt(at), "d"),
    small: format(dayAt(at), "MMM"),
  });
  const longDay = (at: string) =>
    format(dayAt(at), getYear(dayAt(at)) === getYear(today) ? "EEEE, MMM d" : "EEEE, MMM d, yyyy");

  switch (headline.kind) {
    case "event": {
      const { title, at, endsAt } = headline;
      const days = daysTo(at);
      const on = !isAllDay(at) && sortKey(at) <= +now;
      const when = on
        ? "Is On Now"
        : days < 0
          ? "Was Yesterday"
          : days === 0
            ? "Today"
            : days === 1
              ? "Tomorrow"
              : `in ${days} Days`;
      const hours = isAllDay(at) || server ? "" : `, ${hoursOf(new Date(at), endsAt)}`;
      return { title: `${title} ${when}`, line: `${longDay(at)}${hours}`, tile: dayTile(at) };
    }
    case "apply": {
      const { by, closesAt } = headline;
      const closes = closesAt ? `The posting closes ${longDay(closesAt)}.` : "";
      const until = by ?? closesAt;
      if (!until) {
        return {
          title: "Not Applied Yet",
          line: "Pick a day to apply by, and the days left show here.",
          tile: null,
        };
      }
      const days = daysTo(until);
      return {
        title:
          days < 0
            ? by
              ? "Your Apply By Day Has Passed"
              : "The Closing Day Has Passed"
            : days === 0
              ? by
                ? "Apply Today"
                : "Last Day to Apply"
              : `${days} ${days === 1 ? "Day" : "Days"} Left to Apply`,
        line: by ? `Your Apply By day is ${longDay(by)}.` : closes,
        more: by && closes ? closes : undefined,
        tile: dayTile(until),
      };
    }
    case "closed":
      return {
        title: "This Posting Has Closed",
        line: "It takes no more applications. If you sent one, change the stage to Applied.",
        tile: null,
      };
    case "waiting": {
      const { since, after, interviewing } = headline;
      if (!since) {
        return interviewing
          ? {
              title: "In Interviews",
              line: "Add your next interview, and the days until it show here.",
              tile: null,
            }
          : { title: "Waiting to Hear Back", line: "No reply added yet.", tile: null };
      }
      const days = Math.max(0, -daysTo(since));
      return {
        title: "Waiting to Hear Back",
        line: after
          ? `Nothing added since ${after} on ${server ? shortDay(since.slice(0, 10)) : format(dayAt(since), "MMM d")}.`
          : days === 0
            ? "You applied today."
            : "No reply added since you applied.",
        tile: days === 0 ? null : { big: String(days), small: days === 1 ? "day" : "days" },
      };
    }
    case "offer":
      return {
        title: "You Have an Offer",
        line: "Add the day you must answer by, and the days left show here.",
        tile: null,
      };
    case "rejected":
      return {
        title: "Not Moving Forward",
        line: "Your timeline and what you sent stay here.",
        tile: null,
      };
  }
}

/** "2:00 to 2:45 PM", "11:30 AM to 12:15 PM", or the start alone. */
function hoursOf(start: Date, endsAt: string | null | undefined) {
  if (!endsAt) return format(start, "h:mm a");
  const end = new Date(endsAt);
  const half = format(start, "a") === format(end, "a") ? "h:mm" : "h:mm a";
  return `${format(start, half)} to ${format(end, "h:mm a")}`;
}
