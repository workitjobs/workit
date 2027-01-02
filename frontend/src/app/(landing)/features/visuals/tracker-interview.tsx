import { CaretLeftIcon, CaretRightIcon, XIcon } from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { KIND_ICON, STAGE_COLOR } from "@/app/(seeker)/stage-colors";
import { CalendarIcon, ChevronDownIcon } from "@/components/icons";
import { cn } from "@/lib/cn";

import { Act, Change, During, Pointer, Scene } from "./scene";
import {
  ApplicationPage,
  CREATE,
  Dates,
  HIGH,
  JOB_PAGE,
  JobHeader,
  PageTabs,
  Sent,
  Status,
  TO_STATUS,
} from "./tracker-page";
import { Browser, EDGE, GLASS, PAGE_Y, TabName, WorkItMark } from "./tracker-parts";

/** The story's seconds. What the app does at once on Create Event, the row,
 *  the stage and the timeline, comes a beat apart, each in its own turn. */
const T = {
  scroll: 1.3,
  create: 3.1,
  date: 4.9,
  pick: 6.5,
  send: 8,
  close: 8.5,
  land: 8.9,
  stage: 10.4,
  next: 11.9,
};

/** Create Event's middle, once the student has scrolled the status card up
 *  under the bar. */
const CREATE_Y = HIGH.bar + HIGH.status + HIGH.over + HIGH.head / 2;

/** The dialog's places, from its own top. Its width is the box's
 *  (`--sheet`, tracker.css), so its three short fields are never cramped. */
const FORM = { high: 22.9, pad: 1.1, body: 5.9, field: 3.2, row: 3.95, foot: 2.1 };
const DATE_Y = FORM.body + 2 * FORM.row;
/** The calendar opens up from its field, as the app's does with no room under it. */
const MONTH = { pad: 0.6, cell: 1.6, week: 1.5, head: 3.1, high: 11.8 };
const MONTH_Y = DATE_Y + 0.85 - MONTH.high;
const SEND = { wide: 7.4, y: FORM.high - FORM.pad - FORM.foot / 2 };

/** A place in the dialog, in from its left edge or its right, on the canvas:
 *  it stands in the middle of the page. */
const inForm = (from: "left" | "right", x: number, y: number) => ({
  x: `calc(15em ${from === "left" ? "-" : "+"} var(--zoom) * (var(--sheet) / 2 - ${x}em))`,
  y: `calc((100cqh + ${PAGE_Y}em) / 2 + var(--zoom) * ${y - FORM.high / 2}em)`,
});

const TODAY = 6;
const DAY = 14;

/**
 * "Never miss an interview": on the application's own page, scrolled to where
 * it stands, the student presses Create Event, picks a day, and presses Create
 * Event. The interview lands under Interviews & Dates; the page says
 * Interviewing where it said Applied, and turns from violet to amber; and the
 * interview takes its place on the timeline, marked Next.
 *
 * **The form is not filled in for show**: it opens on Interview, at 9:00 AM,
 * and a title left blank is the type's name, so a day is all the student has
 * to give, and all the picture shows. Its last fields, Meeting Link and Note,
 * are under the fold of a window this short, as they are in the app. The page
 * itself is tracker-page.tsx.
 */
export function StageVisual() {
  return (
    <Scene>
      <div className="tracker tracker-app absolute inset-0">
        <Browser tabs={<JobTab />}>
          <ApplicationPage at={T.scroll} length={0.8} up={`${TO_STATUS}em`}>
            <JobHeader />
            <PageTabs />
            <Status turns={T.stage} joins={T.next} />
            <Dates lands={T.land} />
            <Sent />
          </ApplicationPage>
          <Act leave at={T.close} length={0.25} className="absolute inset-0">
            <Act at={T.create + 0.1} length={0.25} className="bg-ink/32 absolute inset-0" />
            <Act
              at={T.create + 0.1}
              length={0.3}
              from="translateY(0.8em)"
              className="absolute inset-x-0 top-0 grid place-items-center"
              style={{ height: `calc(100cqh - ${PAGE_Y}em)` }}
            >
              <div className="tracker-page">
                <CreateEvent />
              </div>
            </Act>
          </Act>
        </Browser>
        <Act leave at={T.close + 0.1} length={0.2}>
          <Pointer
            stops={[
              { x: 19, y: 24.5, at: 0 },
              {
                x: `calc(15em + var(--half) - ${GLASS}em - var(--zoom) * ${EDGE + CREATE / 2}em)`,
                y: `calc(${PAGE_Y}em + var(--zoom) * ${CREATE_Y + 0.5}em)`,
                at: T.create - 0.7,
                leg: 0.6,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                ...inForm("left", FORM.pad + 4, DATE_Y + 2.3),
                at: T.date - 0.7,
                leg: 0.6,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                ...inForm(
                  "left",
                  FORM.pad + MONTH.pad + MONTH.cell * 3.55,
                  MONTH_Y + MONTH.pad + MONTH.head + MONTH.week * 2.85,
                ),
                at: T.pick - 0.7,
                leg: 0.6,
                press: true,
                over: "hand",
                then: "arrow",
              },
              {
                ...inForm("right", FORM.pad + SEND.wide * 0.45, SEND.y + 0.45),
                at: T.send - 0.7,
                leg: 0.6,
                press: true,
                over: "hand",
              },
            ]}
          />
        </Act>
      </div>
    </Scene>
  );
}

/** The page's tab, named as the app names it: with the page scrolled, it is
 *  what still says which job this is. */
const JobTab = () => (
  <div className="w-[15.8em] rounded-t-[0.6em] bg-white">
    <TabName icon={<WorkItMark />}>{JOB_PAGE}</TabName>
  </div>
);

/** A field of the form: its name, a star where it must be filled, its box. */
const Field = ({
  label,
  required,
  children,
}: {
  label: string;
  required?: boolean;
  children: ReactNode;
}) => (
  <div style={{ height: `${FORM.field}em` }}>
    <p className="flex h-[1.1em] items-center text-[1em]">
      <span className="text-[0.7em] font-medium">
        {label}
        {required && <span className="text-danger"> *</span>}
      </span>
    </p>
    <div className="ring-border-control flex h-[2.1em] items-center justify-between gap-[0.3em] rounded-[0.5em] bg-white px-[0.55em] whitespace-nowrap ring-1 ring-inset">
      {children}
    </div>
  </div>
);
const Caret = () => <ChevronDownIcon className="text-ink-meta size-[0.62em] shrink-0" />;

/** The app's Create Event dialog, on its Interview type. */
function CreateEvent() {
  const Icon = KIND_ICON.interview;
  const value = (words: string, className?: string) => (
    <span className={cn("text-[0.68em]", className)}>{words}</span>
  );
  const button = "grid items-center justify-center rounded-[0.6em]";
  return (
    <div
      className="relative rounded-[1em] bg-white shadow-[var(--pipe-lift)]"
      style={{ width: "var(--sheet)", height: `${FORM.high}em`, padding: `${FORM.pad}em` }}
    >
      <XIcon className="text-ink-meta absolute top-[1.35em] right-[1.3em] size-[0.95em]" />
      <p className="text-[1.12em] leading-[1.35] font-semibold">Create Event</p>
      <p className="text-ink-meta mt-[0.45em] max-w-[30em] text-[0.72em] leading-[1.45]">
        Creating it moves the application to Interviewing, unless it is further along.
      </p>
      <div
        className="absolute grid content-start"
        style={{ top: `${FORM.body}em`, insetInline: `${FORM.pad}em`, rowGap: "0.75em" }}
      >
        <Field label="Title">{value("Interview", "text-ink-meta")}</Field>
        <Field label="Type">
          <span className="flex items-center gap-[0.45em]">
            <Icon className={cn("size-[0.95em]", STAGE_COLOR.interviewing.onTint)} />
            {value("Interview")}
          </span>
          <Caret />
        </Field>
        <div className="grid grid-cols-3 gap-[0.5em]">
          <Field label="Date" required>
            <span className="flex items-center gap-[0.3em]">
              <CalendarIcon className="text-ink-meta size-[0.78em]" />
              <Change
                at={T.pick + 0.15}
                before={value("Select a date", "text-ink-meta")}
                after={value(`Oct ${DAY}, 2026`, "bg-white")}
              />
            </span>
            <Caret />
          </Field>
          <Field label="Start">
            {value("9:00 AM")}
            <Caret />
          </Field>
          <Field label="End">
            {value("10:00 AM (1 hr)")}
            <Caret />
          </Field>
        </div>
        <span className="flex items-center gap-[0.45em]">
          <span className="border-ink-meta size-[0.95em] rounded-[0.25em] border" />
          <span className="text-[0.7em] font-medium">All Day</span>
        </span>
      </div>
      <div
        className="absolute flex gap-[0.6em]"
        style={{ right: `${FORM.pad}em`, bottom: `${FORM.pad}em`, height: `${FORM.foot}em` }}
      >
        <span className={cn(button, "border-border-surface border px-[1em]")}>
          <span className="text-[0.74em] font-medium">Cancel</span>
        </span>
        <div className={cn(button, "bg-brand text-white")} style={{ width: `${SEND.wide}em` }}>
          <Change
            at={T.send + 0.1}
            className="place-items-center"
            before={<span className="text-[0.74em] font-medium">Create Event</span>}
            after={
              <span className="bg-brand grid w-[6.4em] place-items-center">
                <span className="text-[0.74em] font-medium">Creating…</span>
              </span>
            }
          />
        </div>
      </div>
      <Act
        leave
        at={T.pick + 0.3}
        length={0.2}
        className="absolute"
        style={{ left: `${FORM.pad}em`, top: `${MONTH_Y}em` }}
      >
        <Act at={T.date + 0.1} length={0.25} from="translateY(0.5em)">
          <Month />
        </Act>
      </Act>
    </div>
  );
}

/** October 2026, from the last days of September. */
const DAYS = Array.from({ length: 35 }, (_, i) => new Date(2026, 8, 27 + i));

/** The date field's calendar: today in grey, the day under the pointer, and
 *  the day picked in the brand's colour. */
function Month() {
  const pick = (name: string) => (
    <span className="flex items-center gap-[0.25em]">
      <span className="text-[0.72em] font-medium">{name}</span>
      <ChevronDownIcon className="text-ink-meta size-[0.65em]" />
    </span>
  );
  return (
    <div
      className="rounded-[0.7em] bg-white shadow-[var(--pipe-lift)]"
      style={{ padding: `${MONTH.pad}em`, height: `${MONTH.high}em` }}
    >
      <div className="flex h-[1.7em] items-center justify-between px-[0.35em]">
        <CaretLeftIcon className="text-ink-meta size-[0.85em]" />
        <span className="flex gap-[0.8em]">
          {pick("Oct")}
          {pick("2026")}
        </span>
        <CaretRightIcon className="text-ink-meta size-[0.85em]" />
      </div>
      <div className="grid" style={{ gridTemplateColumns: `repeat(7, ${MONTH.cell}em)` }}>
        {["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map((day) => (
          <span key={day} className="text-ink-meta grid h-[1.4em] place-items-center">
            <span className="text-[0.6em]">{day}</span>
          </span>
        ))}
        {DAYS.map((date) => {
          const inMonth = date.getMonth() === 9;
          const day = date.getDate();
          const picked = inMonth && day === DAY;
          return (
            <span
              key={date.toISOString()}
              className="relative grid place-items-center"
              style={{ height: `${MONTH.week}em` }}
            >
              {inMonth && day === TODAY && (
                <span className="bg-well absolute inset-[0.04em] rounded-[0.4em]" />
              )}
              {picked && (
                <During from={T.pick - 0.25} to={T.pick} className="absolute inset-[0.04em]">
                  <span className="bg-well block h-full rounded-[0.4em]" />
                </During>
              )}
              <span className={cn("relative text-[0.68em]", !inMonth && "text-ink-faint")}>
                {day}
              </span>
              {picked && (
                <Act
                  at={T.pick}
                  length={0.1}
                  className="bg-brand absolute inset-[0.04em] grid place-items-center rounded-[0.4em] text-white"
                >
                  <span className="text-[0.68em] font-medium">{day}</span>
                </Act>
              )}
            </span>
          );
        })}
      </div>
    </div>
  );
}
