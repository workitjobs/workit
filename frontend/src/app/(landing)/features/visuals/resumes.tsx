import {
  CheckIcon,
  GraduationCapIcon,
  PathIcon,
  PlusIcon,
  RocketLaunchIcon,
  UploadSimpleIcon,
} from "@phosphor-icons/react/ssr";
import type { ReactNode } from "react";

import { candidate } from "../../feature-data";
import { LineBullet, LineName, LineRow, PageSection, Sheet } from "./resume-page";
import { Act, Frame, Pointer, Scene, Typed } from "./scene";

/** The Resume Builder's pictures, with the tour's student and the Stripe
 *  posting every picture follows (feature-data.ts). The others are
 *  resume-editor.tsx, resume-tailor.tsx and resume-shelf.tsx. */

/** The import picture's two stories, in seconds: a resume is uploaded and
 *  fills Experiences, then Experiences is filled by hand and makes the
 *  resume. One thing moves at a time. */
const UPLOAD = { press: 0.6, open: 0.7, read: 1.1, part: 1.8, land: 2.2, done: 3.15 };
const SCRATCH = 4.3;
const BUILD = {
  list: SCRATCH + 0.15,
  press: SCRATCH + 0.85,
  type: SCRATCH + 0.95,
  rest: SCRATCH + 1.6,
  generate: SCRATCH + 2.65,
  part: SCRATCH + 2.8,
  write: SCRATCH + 3.2,
  done: SCRATCH + 4.2,
};

const ENTRIES = [
  { icon: GraduationCapIcon, title: "B.S. Computer Science", detail: "Northview University" },
  { icon: PathIcon, title: "Teaching Assistant", detail: "Data Structures" },
  { icon: PathIcon, title: "IT Support Intern", detail: "Campus Help Desk" },
  { icon: RocketLaunchIcon, title: "Budget Tracker", detail: "React, Node.js" },
];
const SKILLS = ["Python", "SQL", "React", "Git"];

/** The page's parts, one for each entry and one for the skills, so a part
 *  can be read, or written, on its own: its heading, then its lines, where
 *  a bullet is a width. */
const PARTS: { head?: string; title?: [number, number]; under?: number; bullets: number[] }[] = [
  { head: "Education", title: [6.4, 2.6], under: 7.2, bullets: [] },
  { head: "Experience", title: [5.6, 3.4], under: 4.4, bullets: [11.6, 9.2] },
  { title: [5, 3], under: 5.2, bullets: [10.4, 11.9] },
  { head: "Projects", title: [4.6, 3.2], bullets: [11.2, 8.4] },
  { head: "Technical Skills", bullets: [] },
];

/** The student's resume, each part drawn through `part`. */
function ResumePage({ part }: { part: (index: number, content: ReactNode) => ReactNode }) {
  return (
    <>
      <LineName name={candidate.name} />
      {PARTS.map(({ head, title, under, bullets }, i) =>
        part(
          i,
          <div className={head ? undefined : "pt-[0.3em]"}>
            {head && (
              <div className="mb-[0.2em]">
                <PageSection>{head}</PageSection>
              </div>
            )}
            {title && <LineRow left={title[0]} right={title[1]} strong />}
            {under && <LineRow left={under} />}
            {bullets.map((w) => (
              <LineBullet key={w} w={w} />
            ))}
            {!title && (
              <>
                <LineRow left={12.8} />
                <LineRow left={9.6} />
              </>
            )}
          </div>,
        ),
      )}
    </>
  );
}

/** The page's side of the picture: a letter page (8.5 by 11) whose em
 *  follows its width, so the whole page fits the column at every size. */
function PageSide({ children, over }: { children: ReactNode; over?: ReactNode }) {
  return (
    <div className="tool-page">
      <Sheet className="inset-0 overflow-hidden rounded-[0.3em] px-[1.3em] pt-[1.3em]">
        {children}
      </Sheet>
      {over}
    </div>
  );
}

/** Experiences, the list both stories share: four entries and the skills. */
function ExperienceList({
  typed,
  action,
  entry,
  skills,
}: {
  /** The first entry is typed in. */
  typed?: boolean;
  action?: ReactNode;
  entry: (index: number, row: ReactNode) => ReactNode;
  skills: (row: ReactNode) => ReactNode;
}) {
  return (
    // Its rows come from outside it, so nothing is cut at its edge.
    <Frame className="inset-0" inner="overflow-visible px-[0.85em] pt-[0.8em]">
      <div className="flex h-[1.9em] items-center justify-between">
        <span className="text-[0.95em] font-semibold">Experiences</span>
        {action}
      </div>
      {ENTRIES.map(({ icon: Icon, title, detail }, i) => (
        <div key={title} className="mt-[0.5em] h-[3.2em]">
          {entry(
            i,
            <div className="flex h-[3.2em] items-center gap-[0.7em] rounded-[0.7em] border border-slate-900/10 bg-white px-[0.7em]">
              <Icon className="text-advanced size-[1.15em] shrink-0" />
              <div>
                <p className="text-[0.78em] leading-[1.3] font-semibold whitespace-nowrap">
                  {typed && i === 0 ? <Typed at={BUILD.type}>{title}</Typed> : title}
                </p>
                <p className="text-ink-meta text-[0.66em] leading-[1.35] whitespace-nowrap">
                  {typed && i === 0 ? <Typed at={BUILD.type + 0.3}>{detail}</Typed> : detail}
                </p>
              </div>
            </div>,
          )}
        </div>
      ))}
      <div className="mt-[0.75em]">
        {skills(
          <div className="flex gap-[0.4em]">
            {SKILLS.map((skill) => (
              <span
                key={skill}
                className="bg-brand-tint text-brand-ink rounded-[0.5em] px-[0.6em] py-[0.22em]"
              >
                <span className="block text-[0.68em] font-medium">{skill}</span>
              </span>
            ))}
          </div>,
        )}
      </div>
    </Frame>
  );
}

/** What a story ends on, over the foot of the side it filled. */
function Done({ at, children }: { at: number; children: string }) {
  return (
    <div className="absolute inset-x-0 -bottom-[1em] flex justify-center text-[length:var(--u)]">
      <Act at={at} from="translateY(0.6em)">
        <p className="flex items-center gap-[0.45em] rounded-full bg-white px-[0.9em] py-[0.5em] shadow-[var(--pipe-lift)]">
          <span className="bg-positive grid size-[1.15em] place-items-center rounded-full text-white">
            <CheckIcon weight="bold" className="size-[0.65em]" />
          </span>
          <span className="text-[0.74em] font-medium whitespace-nowrap">{children}</span>
        </p>
      </Act>
    </div>
  );
}

/**
 * The two ways to start, one after the other (2026-12-24, the user:
 * "everything is thrown at you without showing a process", then "either
 * upload or make one from scratch that makes use of the experiences
 * panel"). First a resume is uploaded, opens alone, is read part by part,
 * and each part lands in Experiences. Then, with nothing, an entry is typed
 * into Experiences, the rest follow, and Generate Resume writes the page
 * from them. The page is always on the left and the list on the right, so
 * the second story is the first one backwards, and the last frame, the list
 * beside the page it made, says both. It showed the file, the page and the
 * list at once, the list over half of the page. The page is a letter page of
 * line pills (the user: not "super thin", and it need not be real text).
 */
export function ImportVisual() {
  return (
    <Scene>
      <div className="tool-split">
        <div className="relative grid w-[21em] grid-cols-2 rounded-full bg-white/35 p-[0.3em] shadow-[inset_0_0_0_1px_rgb(255_255_255/0.6)]">
          <Act
            shown
            at={SCRATCH}
            length={0.4}
            from="translateX(-100%)"
            className="absolute inset-y-[0.3em] left-1/2 w-[calc(50%-0.3em)] rounded-full bg-white shadow-[var(--mk-shadow-float)]"
          />
          {["From your resume", "From scratch"].map((way) => (
            <span key={way} className="relative py-[0.4em] text-center">
              <span className="text-[0.78em] font-semibold whitespace-nowrap">{way}</span>
            </span>
          ))}
        </div>
        <div className="tool-sides">
          <Act leave at={SCRATCH} length={0.25} className="absolute inset-0">
            <UploadStory />
          </Act>
          <ScratchStory />
        </div>
      </div>
    </Scene>
  );
}

function UploadStory() {
  return (
    <>
      <Act
        shown
        at={UPLOAD.part}
        length={0.5}
        from="translateX(var(--page-mid))"
        className="tool-left"
      >
        <Act at={UPLOAD.open} length={0.4} from="translateY(-2em)">
          <PageSide>
            <ResumePage
              part={(i, content) => (
                <div key={i} className="relative isolate">
                  {/* Marked as it is read, plain again as it leaves. */}
                  <Act
                    leave
                    at={UPLOAD.land + i * 0.17}
                    length={0.3}
                    className="absolute -inset-x-[0.4em] inset-y-0 -z-10"
                  >
                    <Act
                      shown
                      at={UPLOAD.read + i * 0.12}
                      length={0.3}
                      from="scaleX(0)"
                      className="bg-advanced/12 h-full origin-left rounded-[0.3em]"
                    />
                  </Act>
                  {content}
                </div>
              )}
            />
          </PageSide>
        </Act>
      </Act>
      <Act at={UPLOAD.part + 0.1} length={0.4} from="translateX(3em)" className="tool-right">
        <ExperienceList
          entry={(i, row) => (
            <Act at={UPLOAD.land + i * 0.17} length={0.45} from="translateX(var(--hop))">
              {row}
            </Act>
          )}
          skills={(row) => (
            <Act at={UPLOAD.land + 0.68} length={0.45} from="translateX(var(--hop))">
              {row}
            </Act>
          )}
        />
        <Done at={UPLOAD.done}>Added 4 entries and 4 skills</Done>
      </Act>
      <Act
        leave
        at={UPLOAD.press + 0.05}
        length={0.2}
        className="absolute inset-0 grid place-items-center"
      >
        <div className="relative flex items-center gap-[0.9em] rounded-[1.1em] bg-white px-[1.2em] py-[1.1em] shadow-[var(--pipe-lift)]">
          <span className="bg-brand-tint text-brand grid size-[2.6em] place-items-center rounded-[0.8em]">
            <UploadSimpleIcon className="size-[1.3em]" />
          </span>
          <div className="pr-[1.4em]">
            <p className="text-[0.95em] leading-[1.35] font-semibold whitespace-nowrap">
              Upload a Resume
            </p>
            <p className="text-ink-meta text-[0.74em] leading-[1.4] whitespace-nowrap">
              A PDF or Word file
            </p>
          </div>
          <div className="absolute right-[2.6em] bottom-[1.2em]">
            <Pointer
              leg={0.45}
              stops={[
                { x: 5, y: 6, at: 0 },
                { x: 0, y: 0, at: UPLOAD.press - 0.45, press: true, over: "hand" },
              ]}
            />
          </div>
        </div>
      </Act>
    </>
  );
}

function ScratchStory() {
  return (
    <>
      <Act
        shown
        at={BUILD.part}
        length={0.5}
        from="translateX(var(--list-mid))"
        className="tool-right"
      >
        <Act at={BUILD.list} length={0.35} from="translateY(1.5em)" className="h-full">
          <ExperienceList
            typed
            action={
              <span className="bg-brand flex h-[1.9em] items-center gap-[0.3em] rounded-[0.55em] px-[0.65em] text-white">
                <PlusIcon weight="bold" className="size-[0.7em]" />
                <span className="text-[0.7em] font-medium whitespace-nowrap">Add Experience</span>
              </span>
            }
            entry={(i, row) => (
              <Act
                at={i === 0 ? BUILD.press + 0.05 : BUILD.rest + i * 0.13}
                length={0.3}
                from="translateY(0.8em)"
                className="relative"
              >
                {row}
                {i === 0 && (
                  <Act
                    leave
                    at={BUILD.rest}
                    className="ring-brand absolute inset-0 rounded-[0.7em] ring-[0.12em] ring-inset"
                  />
                )}
              </Act>
            )}
            skills={(row) => (
              <Act at={BUILD.rest + 0.52} length={0.3} from="translateY(0.8em)">
                {row}
              </Act>
            )}
          />
          <Act
            leave
            at={BUILD.generate + 0.1}
            length={0.2}
            className="absolute inset-x-0 -bottom-[1.1em] flex justify-center"
          >
            <Act at={BUILD.rest + 0.7} length={0.3} from="translateY(0.8em)">
              <span className="bg-brand flex h-[2.4em] items-center rounded-[0.65em] px-[1.1em] text-white shadow-[var(--pipe-lift)]">
                <span className="text-[0.82em] font-medium whitespace-nowrap">Generate Resume</span>
              </span>
            </Act>
          </Act>
          <Act leave at={BUILD.generate + 0.15} length={0.25} className="absolute top-0 right-0">
            <ListPointer />
          </Act>
        </Act>
      </Act>
      <Act at={BUILD.part + 0.1} length={0.4} from="translateX(-3em)" className="tool-left">
        <PageSide over={<Done at={BUILD.done}>Resume #1 is ready to edit</Done>}>
          <ResumePage
            part={(i, content) => (
              <Act key={i} at={BUILD.write + i * 0.16} length={0.4} from="translateX(4em)">
                {content}
              </Act>
            )}
          />
        </PageSide>
      </Act>
    </>
  );
}

/** From Add Experience to Generate Resume, measured from the list's top
 *  right corner. */
function ListPointer() {
  return (
    <Pointer
      leg={0.45}
      stops={[
        { x: 1, y: 7, at: BUILD.list + 0.15 },
        { x: -4, y: 2.9, at: BUILD.press - 0.45, press: true, over: "hand", then: "arrow" },
        { x: -5.15, y: 23.25, at: BUILD.generate - 0.45, press: true, over: "hand", then: "arrow" },
      ]}
    />
  );
}
