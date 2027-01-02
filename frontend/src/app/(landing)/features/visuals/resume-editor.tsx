import {
  ArrowRightIcon,
  ArrowsInLineVerticalIcon,
  ArrowUUpLeftIcon,
  ArrowUUpRightIcon,
  DotsSixVerticalIcon,
  FolderUserIcon,
  MinusIcon,
  PencilSimpleIcon,
  PlusIcon,
  RowsIcon,
  SidebarSimpleIcon,
  TextAaIcon,
  XIcon,
} from "@phosphor-icons/react/ssr";
import type { CSSProperties, ReactNode } from "react";

import { cn } from "@/lib/cn";

import { candidate } from "../../feature-data";
import { RESUME_FACE } from "../../resume-face";
import { Line, LineBullet, LineName, LineRow, PageSection, Sheet } from "./resume-page";
import { Act, Change, During, Frame, Moves, Pointer, Scene, Typed } from "./scene";

/** An edit of the fit: its card comes first, so the reader knows what to look
 *  for; its place on the page lights up; then the page changes. */
const MARK = 0.25;
const CHANGE = 0.95;
/** When each thing happens, in seconds. Each step causes the next, and the
 *  fit's edits come one at a time, slow enough to read (the user: "a little
 *  too quick for a user to follow"). */
const T = {
  hoverSection: 0.8,
  liftSection: 1.1,
  dropSection: 2,
  hoverBullet: 2.9,
  liftBullet: 3.3,
  dropBullet: 4,
  gap: 4.8,
  add: 5.5,
  name: 5.7,
  award: 6.3,
  awardTwo: 6.95,
  typed: 7.5,
  over: 7.8,
  fit: 9.5,
  panel: 9.7,
  wording: 10.7,
  spacing: 12.4,
  text: 14.1,
  back: 15.4,
};
const TRIM = T.wording + CHANGE;
const TIGHTEN = T.spacing + CHANGE;

/** The page, in its own em: a letter page (8.5 by 11), its rows on fixed
 *  heights, so each piece moves by exactly what it passes. The last section
 *  fits page 1 until a section is added, and again only once the fit has made
 *  all three of its edits. */
const PAGE = { w: 17.8, h: (17.8 * 11) / 8.5, x: 1.45, y: 1, gap: 0.5 };
const NAME = 2.6;
const ROW = 0.68;
const TITLE = 0.73;
const HEAD = 1.38;
/** What the tighter spacing and the smaller font each take from a section. */
const CLOSER = { space: 0.2, font: 0.08 };
const SLACK = CLOSER.space + CLOSER.font;

/** The sections' heights, each with the room above it that the fit takes
 *  back. Experience has a line more until the fit shortens a bullet. */
const AWARDS = HEAD + TITLE * 2 + SLACK;
const EXPERIENCE = HEAD + TITLE * 2 + ROW * 5 + SLACK;
const PROJECTS = HEAD + TITLE + ROW * 2 + SLACK;
/** Under Education: where Projects is, then Experience, then Awards. */
const SECOND = PAGE.y + NAME + HEAD + TITLE * 2 + SLACK;
const BULLETS = SECOND + HEAD + TITLE * 2;
/** The skills: at the end, before Awards, and on page 2. */
const SKILLS_AT = SECOND + AWARDS + EXPERIENCE + PROJECTS - ROW - SLACK * 4;
const SKILLS_BEFORE = SECOND + EXPERIENCE + PROJECTS;
const PAGE_2 = PAGE.h + PAGE.gap + PAGE.y;

/** The page's top on the canvas, under the bar. Its size and its left edge
 *  follow the box (`.tool-editor` in landing.css). */
const TOP = 4.8;
/** A place on the page while it fills the desk. */
const onPage = (x: number, y: number) => ({
  x: `calc(var(--x1) + ${x}em * var(--s1))`,
  y: `calc(${TOP}em + ${y}em * var(--s1))`,
});

/** What the fit changes, in its own amber, on the page and in the panel. */
const EDIT = "bg-warning/55";
/** The line the fit shortens: the words it drops, and what stays of the
 *  first line and of the few words left on the second. */
const WORDY = { start: 5.4, dropped: 2.8, rest: 4, tail: 2.4, space: 0.25 };

const down = (em: number) => `translateY(${em}em)`;
const rows = (n: number) => down(n * ROW);

/**
 * The resume editor, and one sitting in it (2026-12-24). A section is dragged
 * above another by its six dots, and a bullet to the top of its job; a new
 * section is added in the gap between two, named and typed; the page below
 * moves down and runs onto page 2, so the app says so; and Fit to One Page
 * makes three small edits, each shown on the page and listed in a panel that
 * slides in from the right: fewer words in one line, tighter spacing, a
 * slightly smaller font. The first version played three unrelated tricks (a
 * drag, a font change, a fit) under a title that says "Edit freely".
 *
 * **Placed as the editor places it** (the user: "proper placement like in
 * the editor"; toolbar.tsx, slim-bar.ts, page-handles.tsx, ui/toast.tsx): the
 * bar over a grey desk, the pages in its middle one over the other, the + and
 * the six dots in the page's margin, a drop line, and the message at the
 * bottom right. What the resume says is grey pills; what the student adds is
 * the brand's. **The page fills the desk** (the user: "too much white space
 * around the resume"), and shrinks as the panel opens: the app's own Fit
 * Width (zoom.tsx), its default, does both.
 *
 * **Two things are ahead of the app, on purpose.** The fit (the user,
 * 2026-12-24: "this will be the actual UI in the resume editor later"): the
 * app's hides whole bullets and lists them in Cut From Resume, opened from a
 * button; the picture did too, and read as if it "deleted a whole section".
 * Here the panel opens by itself and nothing is removed. Its names and values
 * are the Format panel's own (page-format.tsx: Section Spacing's stops, Body
 * Text's half points). And **Add Section on the page** (the user, the same
 * day: "adding sections near the portion where you're reordering"): the
 * button is the Experiences page's (custom-sections.tsx); in the editor the +
 * by a heading adds an entry, so this one stands in the gap instead.
 */
export function EditorVisual() {
  const handle = (y: number, into = 0) => onPage(PAGE.x - 0.4 + into, y);
  const gap = onPage(PAGE.w / 2 + 2.3, SECOND + 0.2);
  return (
    <Scene>
      <div className="tool-editor absolute inset-0">
        <Frame
          className="inset-x-[calc(15em-var(--half))] top-[1.1em] -bottom-[2em]"
          inner="bg-slate-100"
        >
          <Bar />
          {/* The canvas again, inside the window, so the page and the panel
              are cut at its edge. */}
          <div className="absolute -top-[1.65em] left-[calc(0em-var(--desk))]">
            <Act
              shown
              at={T.panel}
              length={0.7}
              from="translateX(calc(var(--x1) - var(--x2))) scale(calc(var(--s1) / var(--s2)))"
              className="absolute left-(--x2) origin-top-left"
              style={{ top: `${TOP}em` }}
            >
              <div
                className="relative"
                style={{ fontSize: "calc(1em * var(--s2))", fontFamily: RESUME_FACE }}
              >
                <Pages />
              </div>
            </Act>
          </div>
          <FitPanel />
        </Frame>
        <During
          from={T.over}
          to={T.fit + 0.1}
          className="absolute top-[24.9em] right-[calc(30em-var(--edge))]"
        >
          <Message />
        </During>
        <Pointer
          stops={[
            { x: 25, y: 14, at: 0 },
            { ...handle(SECOND + PROJECTS + HEAD * 0.65), at: 0.4, over: "grab" },
            {
              ...handle(SECOND + HEAD * 0.65),
              drag: true,
              over: "grab",
              at: T.liftSection,
              leg: T.dropSection - T.liftSection,
            },
            { ...handle(BULLETS + ROW * 2.5, 0.45), at: T.hoverBullet - 0.4, over: "grab" },
            {
              ...handle(BULLETS + ROW * 0.5, 0.45),
              drag: true,
              over: "grab",
              at: T.liftBullet,
              leg: T.dropBullet - T.liftBullet,
            },
            { ...gap, at: T.gap - 0.35, press: T.add - 0.05, over: "hand" },
            // Beside the lines while they are typed.
            { ...onPage(13.2, SECOND + HEAD + TITLE), at: T.add + 0.3, over: "text" },
            {
              x: "calc(var(--edge) - 4.4em)",
              y: 26.7,
              at: T.fit - 0.6,
              press: true,
              over: "hand",
              then: "arrow",
            },
          ]}
        />
      </div>
    </Scene>
  );
}

/** What the fit does, an edit at a time, each with its own undo. */
function FitPanel() {
  return (
    <Act
      at={T.panel}
      length={0.6}
      from="translateX(100%)"
      className="absolute top-[2.6em] right-0 bottom-0 w-(--panel) border-l border-slate-900/10 bg-white px-[0.85em] pt-[1em] shadow-[-0.8em_0_1.6em_-1em_rgb(15_23_42/0.25)]"
    >
      <div className="flex items-center gap-[0.5em]">
        <span className="bg-warning-tint text-warning grid size-[2.2em] shrink-0 place-items-center rounded-[0.6em]">
          <ArrowsInLineVerticalIcon className="size-[1.25em]" />
        </span>
        <span className="text-[0.86em] font-semibold whitespace-nowrap">Fit to One Page</span>
        <span className="tool-wide ml-auto">
          <XIcon className="text-ink-muted size-[0.85em]" />
        </span>
      </div>
      <p className="mt-[0.8em] mb-[1em]">
        <span className="text-ink-meta block text-[0.7em] leading-[1.45]">
          Three small edits. Every bullet stays.
        </span>
      </p>
      <Edit
        at={T.wording}
        until={T.spacing}
        icon={<PencilSimpleIcon />}
        name="Shorter Wording"
        was="2 lines"
        is="1 line"
      >
        <span className="mt-[0.7em] flex gap-[0.25em]">
          <span className="h-[0.42em] flex-[5] rounded-full bg-slate-300" />
          <span className={cn("relative h-[0.42em] flex-[3] rounded-full", EDIT)}>
            <span className="bg-warning absolute -inset-x-[0.15em] top-1/2 h-[0.1em] -translate-y-1/2" />
          </span>
          <span className="h-[0.42em] flex-[4] rounded-full bg-slate-300" />
        </span>
        <span className="mt-[0.4em] block h-[0.42em] w-1/4 rounded-full bg-slate-300" />
      </Edit>
      <Edit
        at={T.spacing}
        until={T.text}
        icon={<RowsIcon />}
        name="Section Spacing"
        was="8 pt"
        is="4 pt"
      />
      <Edit
        at={T.text}
        until={T.back}
        icon={<TextAaIcon />}
        name="Body Text"
        was="11 pt"
        is="10.5 pt"
      />
    </Act>
  );
}

/** One edit's card: in before the page changes, ringed while it is the one to
 *  watch, its new value as the page takes it. */
function Edit({
  at,
  until,
  icon,
  name,
  was,
  is,
  children,
}: {
  at: number;
  until: number;
  icon: ReactNode;
  name: string;
  was: string;
  is: string;
  children?: ReactNode;
}) {
  return (
    <Act at={at} length={0.45} from="translateY(0.8em)" className="relative mb-[0.7em]">
      <During from={at + 0.1} to={until} className="absolute inset-0">
        <div className="ring-warning h-full rounded-[0.7em] ring-[0.12em]" />
      </During>
      <div className="ring-warning/30 rounded-[0.7em] px-[0.65em] py-[0.75em] ring-1">
        <p className="flex items-center gap-[0.4em]">
          <span className="text-warning [&_svg]:size-[1em]">{icon}</span>
          <span className="text-[0.73em] leading-[1.3] font-semibold whitespace-nowrap">
            {name}
          </span>
          <ArrowUUpLeftIcon className="text-ink-muted ml-auto size-[0.85em] shrink-0" />
        </p>
        {children}
        <div className="mt-[0.5em] flex items-center gap-[0.4em] whitespace-nowrap tabular-nums">
          <span className="text-ink-meta text-[0.72em]">{was}</span>
          <Act at={at + CHANGE} from="translateX(-0.4em)" className="flex items-center gap-[0.4em]">
            <ArrowRightIcon className="text-ink-meta size-[0.7em]" />
            <span className="text-[0.72em] font-medium">{is}</span>
          </Act>
        </div>
      </div>
    </Act>
  );
}

function Tool({ icon, children }: { icon: ReactNode; children: string }) {
  return (
    <span className="flex h-[1.75em] items-center gap-[0.35em] rounded-[0.5em] border border-slate-900/15 bg-white px-[0.6em] whitespace-nowrap">
      {icon}
      <span className="text-[0.7em] font-medium">{children}</span>
    </span>
  );
}

/** The bar on the desk: Undo and Redo, the page's tools, then the zoom and the side panel's button. */
function Bar() {
  const rule = <span className="mx-[0.1em] h-[1.2em] w-px bg-slate-900/10" />;
  return (
    <div className="flex h-[2.6em] items-center gap-[0.5em] border-b border-slate-900/10 bg-white px-[0.8em]">
      <Change
        at={T.dropSection}
        before={<ArrowUUpLeftIcon className="text-ink-faint size-[1em]" />}
        after={<ArrowUUpLeftIcon className="size-[1em] bg-white" />}
      />
      <ArrowUUpRightIcon className="text-ink-faint size-[1em]" />
      {rule}
      <Tool icon={<FolderUserIcon className="size-[0.9em]" />}>Add Experiences</Tool>
      <div className="ml-auto flex items-center gap-[0.55em]">
        <span className="tool-wide items-center gap-[0.55em]">
          <MinusIcon className="text-ink-muted size-[0.8em]" />
          <Change
            at={T.panel + 0.2}
            className="text-center tabular-nums"
            before={<span className="text-[0.7em]">130%</span>}
            after={<span className="bg-white text-[0.7em]">80%</span>}
          />
          <PlusIcon className="text-ink-muted size-[0.8em]" />
          {rule}
        </span>
        <Change at={T.panel} before={<PanelMark />} after={<PanelMark open />} />
      </div>
    </div>
  );
}

function PanelMark({ open }: { open?: boolean }) {
  return (
    <span
      className={cn(
        "grid size-[1.7em] place-items-center rounded-[0.45em]",
        open ? "bg-brand-tint text-brand" : "text-ink-muted",
      )}
    >
      <SidebarSimpleIcon className="size-[1.1em] -scale-x-100" />
    </span>
  );
}

/** The app's message when a resume runs over, word for word (fit-notice.tsx,
 *  ui/toast.tsx). */
function Message() {
  return (
    <div className="bg-inverse text-on-inverse flex items-center gap-[0.7em] rounded-[0.8em] py-[0.7em] pr-[0.6em] pl-[1em] shadow-[var(--pipe-lift)]">
      <p className="w-[7em]">
        <span className="block text-[0.72em] leading-[1.35]">
          Your resume runs 3 lines onto page 2.
        </span>
      </p>
      <span className="border-on-inverse/50 flex h-[2.1em] items-center rounded-[0.55em] border px-[0.75em]">
        <span className="text-[0.72em] font-medium whitespace-nowrap">Fit to One Page</span>
      </span>
      <span className="tool-wide">
        <XIcon className="size-[0.8em]" />
      </span>
    </div>
  );
}

/** A section's steps up as the fit tightens the page: each by as much as every
 *  section above it, and its own, gave back. */
const closer = (sections: number) => [
  { at: TIGHTEN, from: down(sections * CLOSER.space), length: 0.45 },
  { at: T.text + CHANGE, from: down(sections * CLOSER.font) },
];
/** Down as a section is added above. */
const ADDED = { at: T.add, from: down(-AWARDS), length: 0.4 };

function Pages() {
  const sheet = { width: `${PAGE.w}em`, height: `${PAGE.h}em` };
  return (
    <>
      <Sheet className="top-0 left-0">
        <div style={sheet} />
      </Sheet>
      <Act
        leave
        at={T.back + 0.25}
        length={0.25}
        className="absolute left-0"
        style={{ top: `${PAGE.h + PAGE.gap}em` }}
      >
        <Act at={T.add} length={0.3} from="translateY(1em)">
          <Sheet className="top-0 left-0">
            <div style={sheet} />
          </Sheet>
        </Act>
      </Act>
      <div
        className="tool-smaller absolute top-0 left-0"
        style={
          {
            width: sheet.width,
            padding: `${PAGE.y}em ${PAGE.x}em 0`,
            "--smaller-at": `${T.text + MARK}s`,
          } as CSSProperties
        }
      >
        <LineName name={candidate.name} h={NAME} />
        <Heading>Education</Heading>
        <LineRow left={6.4} right={2.6} strong h={TITLE} />
        <LineRow left={7.4} h={TITLE} />
        <Moves steps={closer(1)}>
          <Awards />
        </Moves>
        {/* Over Projects while it is dragged past it. */}
        <Moves
          className="relative z-10"
          steps={[
            {
              at: T.liftSection,
              from: down(PROJECTS),
              length: T.dropSection - T.liftSection,
            },
            ADDED,
            ...closer(2),
          ]}
        >
          <Experience />
        </Moves>
        <Moves
          steps={[
            { at: T.dropSection, from: down(-EXPERIENCE) },
            ADDED,
            { at: TRIM, from: rows(1), length: 0.45 },
            ...closer(3),
          ]}
        >
          <Heading tighter>Projects</Heading>
          <LineRow left={4.6} right={3.4} strong h={TITLE} />
          <LineBullet w={11.6} h={ROW} />
          <LineBullet w={12.6} h={ROW} />
        </Moves>
        <Moves
          steps={[
            { at: T.add, from: down(SKILLS_BEFORE - PAGE_2), length: 0.4 },
            { at: T.back, from: down(PAGE_2 - SKILLS_AT), length: 0.55 },
          ]}
        >
          <Heading>Technical Skills</Heading>
          <LineRow left={13.6} h={TITLE} />
          <LineRow left={10.2} h={TITLE} />
          <LineRow left={11.8} h={TITLE} />
        </Moves>
        <SectionLeft />
        <AddSection />
      </div>
    </>
  );
}

function Heading({ children, tighter }: { children: ReactNode; tighter?: boolean }) {
  return (
    <div className="relative" style={{ height: `${HEAD}em` }}>
      {/* The room the fit takes back, marked before it goes. */}
      {tighter && (
        <During from={T.spacing + MARK} to={TIGHTEN + 0.25} className="absolute inset-x-0">
          <div
            className="bg-warning/35 rounded-[0.1em]"
            style={{ height: `${CLOSER.space + 0.25}em`, marginTop: `${-CLOSER.space}em` }}
          />
        </During>
      )}
      <PageSection>{children}</PageSection>
    </div>
  );
}

/** The + and the six dots, in the margin of what the pointer is on. */
function Handles({
  from,
  to,
  h,
  into = 0,
}: {
  from: number;
  to: number;
  h: number;
  /** How far past the page's edge a bullet's stand, up to its dot. */
  into?: number;
}) {
  return (
    <div
      className="absolute top-0 flex items-center"
      style={{ right: `calc(100% - ${into}em)`, height: `${h}em` }}
    >
      <During from={from} to={to}>
        <div className="text-ink-meta flex h-full items-center">
          <PlusIcon className="size-[0.75em]" />
          <DotsSixVerticalIcon weight="bold" className="-ml-[0.1em] size-[0.95em]" />
        </div>
      </During>
    </div>
  );
}

/** The white picture of a dragged block, lifted off the page. */
function Lifted({ from, to }: { from: number; to: number }) {
  return (
    <During
      from={from - 0.1}
      to={to}
      className="absolute -inset-y-[0.1em] -right-[0.3em] left-[-0.15em]"
    >
      <div className="h-full rounded-[0.2em] bg-white shadow-[0_0.5em_1em_-0.3em_rgb(15_23_42/0.45),0_0_0_1px_rgb(15_23_42/0.06)]" />
    </During>
  );
}

/** Where a drag will land. */
function DropLine({ from, to }: { from: number; to: number }) {
  return (
    <During from={from} to={to}>
      <div className="bg-brand h-[0.14em] -translate-y-1/2 rounded-full" />
    </During>
  );
}

/** Where Experience was, faint until it is dropped, and the line it will land
 *  on: over Projects, under Education. */
function SectionLeft() {
  const at = (y: number): CSSProperties => ({
    top: `${y}em`,
    left: `${PAGE.x}em`,
    right: `${PAGE.x}em`,
  });
  return (
    <>
      <div className="absolute opacity-35" style={at(SECOND + PROJECTS)}>
        <During from={T.liftSection} to={T.dropSection - 0.05}>
          <PageSection>Experience</PageSection>
          <LineRow left={5.6} right={3.6} strong h={TITLE} />
          <LineRow left={4.4} h={TITLE} />
          <LineBullet w={10.6} h={ROW} />
          <LineBullet w={8.2} h={ROW} />
          <LineBullet w={6.4} h={ROW} />
        </During>
      </div>
      <div className="absolute z-20" style={at(SECOND)}>
        <DropLine from={T.liftSection + 0.15} to={T.dropSection} />
      </div>
    </>
  );
}

/** The button in the gap between two sections, there under the pointer. */
function AddSection() {
  return (
    <div
      className="absolute z-20 font-sans"
      style={{ top: `${SECOND + 0.1}em`, left: `${PAGE.x}em`, right: `${PAGE.x}em` }}
    >
      <During from={T.gap} to={T.add}>
        <div className="flex -translate-y-1/2 items-center">
          <span className="bg-brand h-[0.09em] flex-1" />
          <span className="border-brand text-brand flex h-[1.5em] items-center gap-[0.3em] rounded-full border bg-white px-[0.7em] whitespace-nowrap shadow-sm">
            <PlusIcon className="size-[0.7em]" />
            <span className="text-[0.62em] font-semibold">Add Section</span>
          </span>
          <span className="bg-brand h-[0.09em] flex-1" />
        </div>
      </During>
    </div>
  );
}

/** The section the student adds: its name, then a line at a time. */
function Awards() {
  return (
    <Act at={T.add + 0.1} length={0.3}>
      <Heading tighter>
        <Typed at={T.name} each={0.08}>
          Awards
        </Typed>
      </Heading>
      <TypedLine w={8.6} at={T.award} until={T.awardTwo} />
      <TypedLine w={6.8} at={T.awardTwo} until={T.typed} last />
    </Act>
  );
}

/** Experience: one job, the third of its bullets dragged to the top. */
function Experience() {
  const passed = [{ at: T.dropBullet, from: rows(-1), length: 0.25 }];
  return (
    <div className="relative">
      <Lifted from={T.liftSection} to={T.dropSection} />
      <div className="relative">
        <Handles from={T.hoverSection} to={T.dropSection + 0.4} h={HEAD * 1.3} />
        <Heading tighter>Experience</Heading>
        <LineRow left={5.6} right={3.6} strong h={TITLE} />
        <LineRow left={4.4} h={TITLE} />
        <div className="relative" style={{ paddingTop: `${ROW}em` }}>
          <Moves steps={passed}>
            <LineBullet w={10.6} h={ROW} />
            <LineBullet w={8.2} h={ROW} />
          </Moves>
          {/* Where the bullet was, and the line it will land on. */}
          <div className="absolute inset-x-0 opacity-40" style={{ top: `${ROW * 2}em` }}>
            <During from={T.liftBullet} to={T.dropBullet - 0.05}>
              <LineBullet w={6.4} h={ROW} />
            </During>
          </div>
          <div className="absolute top-0 right-0 left-[0.5em]">
            <DropLine from={T.liftBullet + 0.1} to={T.dropBullet} />
          </div>
          <Act
            shown
            at={T.liftBullet}
            length={T.dropBullet - T.liftBullet}
            from={rows(2)}
            className="absolute inset-x-0 top-0 z-10"
          >
            <Lifted from={T.liftBullet} to={T.dropBullet} />
            <Handles from={T.hoverBullet} to={T.dropBullet + 0.4} h={ROW} into={0.45} />
            <div className="relative">
              <LineBullet w={6.4} h={ROW} />
              {/* The brand's while it is the one to watch. */}
              <During from={T.hoverBullet} to={T.dropBullet + 0.5} className="absolute inset-0">
                <LineBullet w={6.4} h={ROW} tone="bg-brand" />
              </During>
            </div>
          </Act>
          <WordyLine />
        </div>
      </div>
    </div>
  );
}

/** The bullet the fit shortens. A few words run onto a second line; the ones
 *  it can do without turn amber and go, and the rest closes up on one line,
 *  which keeps a tint, so the panel's edit is easy to find on the page. */
function WordyLine() {
  const { start, dropped, rest, tail, space } = WORDY;
  const gone = dropped + space * 2;
  return (
    <div
      className="relative flex items-center gap-[0.45em] pl-[0.6em]"
      style={{ height: `${ROW}em` }}
    >
      <Act
        at={TRIM + 0.2}
        className="bg-warning-tint absolute -inset-y-[0.02em] left-[1.05em] rounded-[0.2em]"
        style={{ width: `${start + rest + tail + 0.52}em` }}
      />
      <span className="relative size-[0.26em] rounded-full bg-slate-400" />
      <div className="relative flex">
        <Line w={start} />
        <Act shown at={TRIM} length={0.45} from={`translateX(${gone}em)`}>
          <Line w={rest} />
        </Act>
        <Act shown at={TRIM} length={0.45} from={`translate(${-start - rest}em, ${ROW}em)`}>
          <Line w={tail} />
        </Act>
        <div className="absolute top-0" style={{ left: `${start + space}em` }}>
          <During from={T.wording + MARK} to={TRIM}>
            <Line w={dropped} tone={EDIT} />
          </During>
        </div>
        {/* Whole before it comes apart, and whole once it has closed up. */}
        <Act leave at={T.wording + MARK} length={0.2} className="absolute top-0 left-0">
          <Line w={start + gone + rest} />
        </Act>
        <Act at={TRIM + 0.4} length={0.1} className="absolute top-0 left-0">
          <Line w={start + rest + tail} />
        </Act>
      </div>
    </div>
  );
}

/** A line of a section as it is typed, the caret at its end. */
function TypedLine({
  w,
  at,
  until,
  last,
}: {
  w: number;
  at: number;
  until: number;
  /** The caret stays at its end until the fit. */
  last?: boolean;
}) {
  const grow = {
    shown: true,
    at,
    length: until - at - 0.05,
    from: `translateX(${-w}em)`,
    // Letter by letter, not one smooth slide.
    style: { animationTimingFunction: "steps(16, start)" },
  };
  return (
    <div className="flex items-center" style={{ height: `${TITLE}em` }}>
      <Act
        shown
        at={T.text + CHANGE}
        from="scale(1.05)"
        className="relative h-[0.38em] origin-left"
        style={{ width: `${w}em` }}
      >
        <div className="absolute inset-0 overflow-hidden rounded-full">
          {/* A little further off than the caret: nothing at the edge shows
              until the line is typed. */}
          <Act {...grow} from={`translateX(${-w - 0.3}em)`} className="h-full">
            <div className="bg-brand h-full rounded-full" />
          </Act>
        </div>
        <Act {...grow} className="absolute inset-0">
          <During from={at} to={last ? T.fit : until} className="absolute inset-y-0 left-full">
            <div className="bg-ink -mt-[0.12em] ml-[0.12em] h-[0.62em] w-[0.09em]" />
          </During>
        </Act>
      </Act>
    </div>
  );
}
