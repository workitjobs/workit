import {
  EnvelopeSimpleIcon,
  GithubLogoIcon,
  GraduationCapIcon,
  LockSimpleIcon,
  MapPinIcon,
  PencilSimpleIcon,
  PhoneIcon,
  WarningIcon,
  CaretDownIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType, CSSProperties, ReactNode } from "react";

import { cn } from "@/lib/cn";
import { phoneText } from "@/lib/profile-links";

import { FaviconLogo } from "../../favicon-logo";
import { autoApplyFeature, candidate, followedJob, matchingFeature } from "../../feature-data";
import "./auto-apply.css";
import { Act, Frame, LIFTED, Scene } from "./scene";

/** When each thing happens, in seconds: the first form a detail at a time,
 *  the next two quicker, since the reader knows by then what they see. A
 *  detail lifts as the one before it lands, so the eye is handed on and the
 *  picture never stops and starts. */
const T = {
  stripe: { name: 0.6, email: 1.5, phone: 2.4, school: 3.3 },
  toNike: 4.65,
  nike: { name: 5.15, city: 5.85, phone: 6.55 },
  toSpotify: 7.8,
  spotify: { name: 8.3, email: 9, phone: 9.7, github: 10.4 },
  ask: 11.85,
};
/** A detail lifts off the card, then flies. */
export const LIFT = 0.2;
export const FLY = 0.72;
export const land = (at: number) => at + LIFT + FLY;
/** The last name leaves first, since it stands in the first one's way. */
const NEXT = 0.12;
const SLIDE = 0.7;

/** A move of this picture's own (auto-apply.css): when, and for how long. */
export const when = (at: number, length: number, more?: Record<string, string | number>) =>
  ({ "--at": `${at}s`, "--for": `${length}s`, ...more }) as CSSProperties;

const fields = autoApplyFeature.sections.flatMap((section) => section.fields);
const detail = (id: string) => fields.find((field) => field.id === id)!.value;
const [first, last] = candidate.name.split(" ");
const spotify = matchingFeature.jobs.find((job) => job.company === "Spotify")!;

/** The student's details, as Home's profile card writes them. */
const MINE = {
  first,
  last,
  name: candidate.name,
  location: detail("location"),
  city: detail("location").split(",")[0],
  school: detail("school"),
  email: detail("email"),
  phone: phoneText(detail("phone")),
  github: detail("github"),
};

/** The profile card in its own em (`--p` of the canvas's): each row's middle,
 *  and where its words start. */
const CARD = { tall: 25.2, x: 2.6, font: 0.75, name: 6.75, nameFont: 1.12 };
const ROW = { location: 13.6, school: 15.8, email: 19.1, phone: 21.2, github: 23.3 };

/** The browser window on the canvas, and its page's top under the tabs and
 *  the address bar. */
const WINDOW = { top: 1.4, rim: 0.55, chrome: 4.6, pad: 1 };
const PAGE = WINDOW.top + WINDOW.rim + WINDOW.chrome;
/** A field's words: their size, and how far in from its edge. */
export const FIELD = { font: 0.78, in: 0.55, tall: 2 };
const u = (n: number) => `${n} * var(--u)`;
/** The width of a page's fields, and of each of two side by side. */
const FULL = `(var(--form-w) - ${u(2 * (WINDOW.rim + WINDOW.pad))})`;
const HALF = `((${FULL} - ${u(0.8)}) / 2)`;

/** Where each form puts its fields' middles, from the page's top. */
const STRIPE = { name: 6.1, email: 9.7, phone: 13.3, school: 16.9 };
const NIKE = { first: 6.6, last: 10.15, city: 13.7, phone: 17.25 };
const SPOTIFY = { name: 4.9, email: 7.55, phone: 10.2, github: 12.85, ask: 15.3 };
/** Lever sets its labels beside the fields. */
const BESIDE = 4.05;

/**
 * One profile, three companies' forms (2026-12-24). The student's card stands
 * still on the left. On the right a browser goes from one application to the
 * next, each laid out as its own hiring system lays one out (Greenhouse,
 * Workday, Lever), and the same few details light up on the card and fly into
 * new places every time. The last form also asks something the card does not
 * say: nothing lights, and WorkIt marks it for the student.
 *
 * It was one still, filled form, which showed no profile and no second
 * company, so "type it once" was nowhere in it.
 *
 * The card is Home's (home/rail.tsx). A filled field flashes gold and settles
 * to plain, since WorkIt colours nothing on a company's page and the question
 * is what the picture rests on. No pointer: the student does nothing here.
 */
export function FillVisual() {
  return (
    <Scene>
      <div className="apply-fill absolute inset-0">
        <Profile />
        <Frame className="top-[1.4em] bottom-[1.4em] left-(--form) w-(--form-w)">
          <Chrome />
          <Pages />
        </Frame>
        <Flights />
        <Ask />
      </div>
    </Scene>
  );
}

/** Home's profile card. */
function Profile() {
  return (
    <div
      className="absolute left-(--left)"
      style={{ top: `calc(50cqh - ${u(CARD.tall / 2)} * var(--p))` }}
    >
      <div
        className="relative rounded-[1.1em] bg-white shadow-(--pipe-lift)"
        style={{
          fontSize: "calc(1em * var(--p))",
          width: "calc(var(--card))",
          height: `${CARD.tall}em`,
        }}
      >
        <span className="bg-brand-tint text-brand absolute top-[1.2em] left-1/2 -ml-[2.1em] grid size-[4.2em] place-items-center rounded-full">
          <span className="text-[1.5em] font-semibold">
            {first[0]}
            {last[0]}
          </span>
        </span>
        {[T.stripe.name, T.nike.name, T.spotify.name].map((at) => (
          <Lit key={at} at={at} className="left-1/2 -ml-[4em] w-[8em]" y={CARD.name} />
        ))}
        <p
          className="absolute inset-x-0 flex h-[1.4em] items-center justify-center"
          style={{ top: `${CARD.name - 0.7}em` }}
        >
          <span className="font-semibold" style={{ fontSize: `${CARD.nameFont}em` }}>
            <Lent at={[T.stripe.name + NEXT, T.nike.name + NEXT, T.spotify.name]}>{first}</Lent>{" "}
            <Lent at={[T.stripe.name, T.nike.name, T.spotify.name]} length={1.3}>
              {last}
            </Lent>
          </span>
        </p>
        <span className="absolute inset-x-[1.1em] top-[8.6em] flex h-[2.1em] items-center justify-center gap-[0.4em] rounded-[0.6em] bg-white shadow-[inset_0_0_0_1px_rgb(15_23_42/0.14)]">
          <PencilSimpleIcon className="size-[0.95em]" />
          <span className="text-[0.76em] font-medium">Edit Profile</span>
        </span>
        <span className="bg-border-subtle absolute inset-x-[1.1em] top-[12em] h-px" />
        <Detail
          Icon={MapPinIcon}
          y={ROW.location}
          lit={[T.nike.city]}
          rest={MINE.location.slice(MINE.city.length)}
        >
          {MINE.city}
        </Detail>
        <Detail Icon={GraduationCapIcon} y={ROW.school} lit={[T.stripe.school]} strong>
          {MINE.school}
        </Detail>
        <p
          className="text-ink-muted absolute flex h-[1em] items-center whitespace-nowrap"
          style={{ left: `${CARD.x}em`, top: `${ROW.school + 0.8}em` }}
        >
          <span style={{ fontSize: `${CARD.font}em` }}>B.S., Computer Science</span>
        </p>
        <Detail
          Icon={EnvelopeSimpleIcon}
          y={ROW.email}
          lit={[T.stripe.email, T.spotify.email]}
          link
        >
          {MINE.email}
        </Detail>
        <Detail
          Icon={PhoneIcon}
          y={ROW.phone}
          lit={[T.stripe.phone, T.nike.phone, T.spotify.phone]}
          link
        >
          {MINE.phone}
        </Detail>
        <Detail Icon={GithubLogoIcon} y={ROW.github} lit={[T.spotify.github]} link>
          {MINE.github}
        </Detail>
      </div>
    </div>
  );
}

/** One line of the card; `lit` is each time a form takes it. */
function Detail({
  Icon,
  y,
  lit = [],
  strong,
  link,
  rest,
  children,
}: {
  Icon: ComponentType<{ className?: string }>;
  y: number;
  lit?: number[];
  strong?: boolean;
  link?: boolean;
  /** What of the line no form takes. */
  rest?: string;
  children: string;
}) {
  return (
    <>
      {lit.map((at) => (
        <Lit key={at} at={at} className="inset-x-[0.6em]" y={y} />
      ))}
      <p
        className="absolute right-[0.6em] left-[1.1em] flex h-[1.4em] items-center"
        style={{ top: `${y - 0.7}em` }}
      >
        <Icon className="text-ink-meta size-[1.05em] shrink-0" />
        <span
          className={cn(
            "ml-[0.45em] flex min-w-0 flex-1",
            strong ? "text-ink font-medium" : link ? "text-ink" : "text-ink-muted",
          )}
        >
          <span
            className={cn("truncate", link && UNDERLINE)}
            style={{ fontSize: `${CARD.font}em` }}
          >
            <Lent at={lit}>{children}</Lent>
            {rest}
          </span>
        </span>
      </p>
    </>
  );
}

const UNDERLINE = "underline decoration-1 underline-offset-[0.2em]";

/** Words of the card, gone from it for the moment each copy of them lifts
 *  off: with them still there, a line showed its words twice. */
export function Lent({
  at,
  length = 0.75,
  children,
}: {
  at: number[];
  length?: number;
  children: string;
}) {
  return at.reduce<ReactNode>(
    (inner, lift) => (
      <span key={lift} className="apply-lent" style={when(lift, length)}>
        {inner}
      </span>
    ),
    children,
  );
}

/** A soft wash on a line of the card as its words lift off. It goes as they
 *  do, so the eye follows the words. */
function Lit({ at, y, className }: { at: number; y: number; className: string }) {
  return (
    <Act
      leave
      at={at + LIFT + 0.1}
      length={0.5}
      className={cn("absolute h-[1.7em]", className)}
      style={{ top: `${y - 0.85}em` }}
    >
      <Act at={at - 0.05} length={0.25} className="bg-gold-tint h-full rounded-[0.5em]" />
    </Act>
  );
}

const TABS = [
  { company: followedJob.company, domain: followedJob.domain, url: autoApplyFeature.url },
  { company: "Nike", domain: "nike.com", url: "nike.wd1.myworkdayjobs.com/nke" },
  { company: "Spotify", domain: "spotify.com", url: "jobs.lever.co/spotify" },
];
const OPENS = [0, T.toNike + 0.2, T.toSpotify + 0.2];

/** The browser's tabs, the white one sliding to the next form, and its
 *  address bar. */
function Chrome() {
  return (
    <div className="absolute inset-x-0 top-0 h-[2.5em] bg-slate-200/80">
      <div className="absolute top-[0.45em] left-[0.4em] h-[2.05em] w-[calc(var(--tab)*3)]">
        <Steps by="calc(var(--tab) * -1)">
          <span className="absolute inset-y-0 right-0 w-(--tab) rounded-t-[0.6em] bg-white" />
        </Steps>
        <div className="absolute inset-0 flex">
          {TABS.map(({ company, domain }) => (
            <span key={company} className="flex w-(--tab) items-center gap-[0.35em] px-[0.6em]">
              <FaviconLogo
                domain={domain}
                className="-mx-[0.3em] size-[1.7em] bg-transparent shadow-none"
              />
              <span className="text-[0.72em] font-medium">{company}</span>
            </span>
          ))}
        </div>
      </div>
      <div className="absolute inset-x-0 top-[2.5em] h-[2.1em] bg-white">
        <span className="text-ink-meta absolute inset-x-[0.6em] top-[0.4em] flex h-[1.55em] items-center gap-[0.35em] rounded-full bg-slate-100 px-[0.7em]">
          <LockSimpleIcon weight="fill" className="size-[0.7em] shrink-0" />
          <span className="relative h-full flex-1">
            {TABS.map(({ url }, i) => {
              const words = (
                <span className="flex h-full items-center">
                  <span className="truncate text-[0.68em]">{url}</span>
                </span>
              );
              const come = (
                <Act shown={i === 0} at={OPENS[i]} length={0} className="h-full">
                  {words}
                </Act>
              );
              return i < TABS.length - 1 ? (
                <Act leave key={url} at={OPENS[i + 1]} length={0} className="absolute inset-0">
                  {come}
                </Act>
              ) : (
                <div key={url} className="absolute inset-0">
                  {come}
                </div>
              );
            })}
          </span>
        </span>
      </div>
    </div>
  );
}

/** What moves on to the next form twice, each time from `by` back. */
function Steps({ by, children }: { by: string; children: ReactNode }) {
  const from = `translateX(${by})`;
  return (
    <Act shown at={T.toNike} length={SLIDE} from={from} className="apply-glide absolute inset-0">
      <Act
        shown
        at={T.toSpotify}
        length={SLIDE}
        from={from}
        className="apply-glide absolute inset-0"
      >
        {children}
      </Act>
    </Act>
  );
}

/** The three forms on one strip, which goes on to the next: the last is the
 *  one in view when it is over. */
function Pages() {
  const page = "absolute inset-y-0 w-full bg-white";
  return (
    <div
      className="absolute inset-x-0 bottom-0 overflow-hidden"
      style={{ top: `${WINDOW.chrome}em` }}
    >
      <Steps by="100%">
        <div className={cn(page, "-left-[200%]")}>
          <JobHead
            domain={followedJob.domain}
            title={followedJob.title}
            line="Apply for this job"
          />
          <Labelled label="First Name" y={STRIPE.name} at={T.stripe.name + NEXT} wide={HALF}>
            {MINE.first}
          </Labelled>
          <Labelled label="Last Name" y={STRIPE.name} at={T.stripe.name} wide={HALF} second>
            {MINE.last}
          </Labelled>
          <Labelled label="Email" y={STRIPE.email} at={T.stripe.email}>
            {MINE.email}
          </Labelled>
          <Labelled label="Phone" y={STRIPE.phone} at={T.stripe.phone}>
            {MINE.phone}
          </Labelled>
          <Labelled label="School" y={STRIPE.school} at={T.stripe.school}>
            {MINE.school}
          </Labelled>
          <FormFoot className="bg-ink left-[1em] rounded-[0.45em]">Submit application</FormFoot>
        </div>
        <div className={cn(page, "-left-full")}>
          <Stepper />
          <Labelled label="First Name" y={NIKE.first} at={T.nike.name + NEXT}>
            {MINE.first}
          </Labelled>
          <Labelled label="Last Name" y={NIKE.last} at={T.nike.name}>
            {MINE.last}
          </Labelled>
          <Labelled label="City" y={NIKE.city} at={T.nike.city}>
            {MINE.city}
          </Labelled>
          <Labelled label="Phone Number" y={NIKE.phone} at={T.nike.phone}>
            {MINE.phone}
          </Labelled>
          <FormFoot className="bg-advanced right-[1em] rounded-full">Save and Continue</FormFoot>
        </div>
        <div className={cn(page, "left-0")}>
          <JobHead domain={spotify.domain} title={spotify.title} line="Submit your application" />
          <Beside label="Full name" y={SPOTIFY.name} at={T.spotify.name}>
            {MINE.name}
          </Beside>
          <Beside label="Email" y={SPOTIFY.email} at={T.spotify.email}>
            {MINE.email}
          </Beside>
          <Beside label="Phone" y={SPOTIFY.phone} at={T.spotify.phone}>
            {MINE.phone}
          </Beside>
          <Beside label="GitHub URL" y={SPOTIFY.github} at={T.spotify.github}>
            {MINE.github}
          </Beside>
          <div className="absolute inset-x-[1em]" style={{ top: `${SPOTIFY.ask + 0.95}em` }}>
            <Question />
          </div>
          <div className="apply-tall">
            <FormFoot className="bg-ink top-auto bottom-[1em] left-[1em] rounded-[0.45em]">
              Submit application
            </FormFoot>
          </div>
        </div>
      </Steps>
    </div>
  );
}

/** A form's job at its top, as Greenhouse and Lever print it. */
export function JobHead({ domain, title, line }: { domain: string; title: string; line: string }) {
  return (
    <div className="absolute inset-x-[1em] top-[0.7em] flex h-[2.3em] items-center gap-[0.6em]">
      <FaviconLogo domain={domain} className="size-[2.1em] rounded-[0.55em]" />
      <div className="min-w-0 flex-1 leading-[1.3]">
        <p className="flex">
          <span className="truncate text-[0.88em] font-semibold">{title}</span>
        </p>
        <p className="text-ink-meta flex">
          <span className="truncate text-[0.7em]">{line}</span>
        </p>
      </div>
    </div>
  );
}

/** Workday's steps over its page: the first of five. */
function Stepper() {
  return (
    <div className="absolute inset-x-[1em] top-[0.8em]">
      <div className="relative flex justify-between">
        <span className="absolute inset-x-0 top-1/2 -mt-px h-[2px] bg-slate-200" />
        {[0, 1, 2, 3, 4].map((step) => (
          <span
            key={step}
            className={cn(
              "relative size-[0.85em] rounded-full",
              step ? "bg-white shadow-[inset_0_0_0_0.14em_#cbd5e1]" : "bg-advanced",
            )}
          />
        ))}
      </div>
      <p className="mt-[0.6em] text-center leading-[1.4]">
        <span className="text-[0.98em] font-semibold">My Information</span>
      </p>
    </div>
  );
}

function FormFoot({ className, children }: { className: string; children: string }) {
  return (
    <span
      className={cn(
        "absolute top-[18.9em] flex h-[1.9em] items-center px-[1em] text-white",
        className,
      )}
    >
      <span className="text-[0.76em] font-semibold whitespace-nowrap">{children}</span>
    </span>
  );
}

export const Star = () => <span className="text-danger"> *</span>;
export const BOX =
  "relative block h-[2em] rounded-[0.4em] bg-white shadow-[inset_0_0_0_1px_rgb(15_23_42/0.2)]";

/** A field with its label over it; `second` is the right one of two. */
function Labelled({
  label,
  y,
  at,
  wide = FULL,
  second,
  children,
}: {
  label: string;
  y: number;
  at: number;
  wide?: string;
  second?: boolean;
  children: string;
}) {
  return (
    <div
      className="absolute"
      style={{
        top: `${y - 2.2}em`,
        left: `calc(${second ? `${u(0.8)} + ${HALF} + ` : ""}${u(WINDOW.pad)})`,
        width: `calc(${wide})`,
      }}
    >
      <p className="text-ink-muted flex h-[1.2em] items-start">
        <span className="text-[0.7em] leading-[1.3] font-medium">
          {label}
          <Star />
        </span>
      </p>
      <Filled at={at}>{children}</Filled>
    </div>
  );
}

/** A field with its label beside it. */
function Beside({
  label,
  y,
  at,
  children,
}: {
  label: string;
  y: number;
  at: number;
  children: string;
}) {
  return (
    <div
      className="absolute inset-x-[1em] flex items-center"
      style={{ top: `${y - FIELD.tall / 2}em` }}
    >
      <span className="text-ink-muted flex shrink-0" style={{ width: `${BESIDE}em` }}>
        <span className="text-[0.66em] font-medium whitespace-nowrap">{label}</span>
      </span>
      <Filled at={at}>{children}</Filled>
    </div>
  );
}

/** A field, and the words that drop into it. They come in larger than they
 *  will stand and spring to size; the box gives under them and a gold ring
 *  opens from it, once. */
export function Filled({ at, children }: { at: number; children: string }) {
  const landed = land(at);
  return (
    <span className="relative block h-[2em] min-w-0 flex-1">
      <span
        className="apply-halo absolute inset-0 rounded-[0.4em]"
        style={when(landed + 0.04, 0.6)}
      />
      <span className="apply-give absolute inset-0" style={when(landed, 0.5)}>
        <span className={cn(BOX, "h-full")} />
        <span
          className="apply-glow bg-gold-tint absolute inset-0 rounded-[0.4em] shadow-[inset_0_0_0_0.09em_color-mix(in_srgb,var(--color-gold)_75%,white)]"
          style={when(landed, 1)}
        />
      </span>
      <Act
        at={landed}
        length={0}
        className="absolute inset-0 flex items-center px-[0.55em] whitespace-nowrap"
      >
        <span
          className="apply-word truncate"
          style={{ fontSize: `${FIELD.font}em`, ...when(landed, 0.5) }}
        >
          {children}
        </span>
      </Act>
    </span>
  );
}

/** The question the profile has no answer to, and the list to pick one from.
 *  It is held to two lines, so its card is one height at every width. */
function Question({ asked }: { asked?: boolean }) {
  return (
    <>
      <p className="h-[2.3em] leading-[1.35]">
        <span className="block max-w-[17em] text-[0.84em] font-semibold text-balance">
          Which programming language do you want to interview in?
          <Star />
        </span>
      </p>
      <span
        className={cn(
          BOX,
          "mt-[0.45em]",
          asked && "shadow-[inset_0_0_0_0.13em_var(--color-warning-fill)]",
        )}
      >
        <span className="text-ink-meta absolute inset-0 flex items-center justify-between px-[0.55em]">
          <span className="text-[0.8em]">Select…</span>
          <CaretDownIcon className="size-[0.8em]" />
        </span>
      </span>
    </>
  );
}

/** WorkIt's mark on that question. Its card stands on the page's own, word on
 *  word, then lifts out over the window's edge: faded in as it rose, the
 *  question showed twice. */
const RISE = 0.45;
function Ask() {
  return (
    <Act
      at={T.ask}
      length={0}
      className="absolute"
      style={{
        left: `calc(var(--form) + ${u(WINDOW.rim + WINDOW.pad - 0.9)})`,
        top: `${PAGE + SPOTIFY.ask - RISE}em`,
        width: `calc(${FULL} + ${u(0.9 + WINDOW.pad + WINDOW.rim + 0.4)})`,
      }}
    >
      <Act shown at={T.ask + 0.05} length={0.5} from={`translateY(${RISE}em)`}>
        <div className={cn(LIFTED, "inset-x-0 px-[0.9em] pt-[0.95em] pb-[1em]")}>
          <Question asked />
          <Act
            at={T.ask + 0.25}
            length={0.35}
            from="scale(0.7)"
            className="apply-spring absolute -top-[1em] right-[1.1em]"
          >
            <span className="bg-warning-tint text-warning flex h-[1.8em] items-center gap-[0.35em] rounded-full px-[0.8em] shadow-[0_0_0_0.14em_white,0_0.5em_0.9em_-0.4em_rgb(138_90_0/0.5)]">
              <WarningIcon weight="fill" className="size-[0.9em]" />
              <span className="text-[0.78em] font-semibold whitespace-nowrap">Needs You</span>
            </span>
          </Act>
        </div>
      </Act>
    </Act>
  );
}

/** Every detail's way from the card into a field: to where its words will
 *  stand, from where the card has them. */
function Flights() {
  const row = `${u(CARD.x)} * var(--p)`;
  /** The name is centred, so its two words are measured from its middle. */
  const name = (em: number) => `var(--card) / 2 + ${u(em)} * var(--p)`;
  const whole = name(-3.415);
  const surname = name(-0.75);
  const page = u(WINDOW.rim + WINDOW.pad + FIELD.in);
  const second = `${page} + ${HALF} + ${u(0.8)}`;
  const beside = u(WINDOW.rim + WINDOW.pad + BESIDE + FIELD.in);
  const { stripe, nike, spotify: lever } = T;
  const flights: Flight[] = [
    { at: stripe.name, word: MINE.last, from: [surname, CARD.name], to: [second, STRIPE.name] },
    { at: stripe.name + NEXT, word: MINE.first, from: [whole, CARD.name], to: [page, STRIPE.name] },
    { at: stripe.email, word: MINE.email, from: [row, ROW.email], to: [page, STRIPE.email] },
    { at: stripe.phone, word: MINE.phone, from: [row, ROW.phone], to: [page, STRIPE.phone] },
    { at: stripe.school, word: MINE.school, from: [row, ROW.school], to: [page, STRIPE.school] },
    { at: nike.name, word: MINE.last, from: [surname, CARD.name], to: [page, NIKE.last] },
    { at: nike.name + NEXT, word: MINE.first, from: [whole, CARD.name], to: [page, NIKE.first] },
    { at: nike.city, word: MINE.city, from: [row, ROW.location], to: [page, NIKE.city] },
    { at: nike.phone, word: MINE.phone, from: [row, ROW.phone], to: [page, NIKE.phone] },
    { at: lever.name, word: MINE.name, from: [whole, CARD.name], to: [beside, SPOTIFY.name] },
    { at: lever.email, word: MINE.email, from: [row, ROW.email], to: [beside, SPOTIFY.email] },
    { at: lever.phone, word: MINE.phone, from: [row, ROW.phone], to: [beside, SPOTIFY.phone] },
    { at: lever.github, word: MINE.github, from: [row, ROW.github], to: [beside, SPOTIFY.github] },
  ];
  return flights.map((flight) => <Flying key={`${flight.at}${flight.word}`} {...flight} />);
}

type Place = [x: string, y: number];
type Flight = { at: number; word: string; from: Place; to: Place };

/**
 * The words themselves on their way, in no box (2026-12-24, the user: "I
 * don't like the dark yellow containers"). They stand at their landing place
 * and start from the card, at the card's size and weight. Across and up are
 * two moves with their own speeds, which is what bends the path: over the top
 * of the field, then down into it (auto-apply.css).
 */
function Flying({ at, word, from, to }: Flight) {
  const x = `var(--form) + ${to[0]}`;
  const y = PAGE + to[1];
  const [size, weight, lined] =
    from[1] === CARD.name
      ? [CARD.nameFont, 600]
      : from[1] === ROW.school
        ? [CARD.font, 500]
        : [CARD.font, 400, from[1] !== ROW.location];
  return (
    <div
      className="apply-fly absolute z-10"
      style={
        {
          left: `calc(${x})`,
          top: `${y - FIELD.tall / 2}em`,
          ...when(at, LIFT + FLY, {
            "--lift": `${LIFT}s`,
            "--fly": `${FLY}s`,
            "--dx": `calc(var(--left) + ${from[0]} - (${x}))`,
            "--dy": `calc(50cqh + ${u(from[1] - CARD.tall / 2)} * var(--p) - ${u(y)})`,
            "--size": `calc(var(--p) * ${size / FIELD.font})`,
            "--weight": weight,
            "--tone": from[1] === ROW.location ? "var(--color-ink-muted)" : "var(--color-ink)",
          }),
        } as CSSProperties
      }
    >
      <div className="apply-fly-y">
        <div className="apply-fly-x">
          <div className="apply-fly-lift flex h-[2em] items-center whitespace-nowrap">
            <span className="apply-fly-look relative" style={{ fontSize: `${FIELD.font}em` }}>
              {word}
              {lined && <span className="apply-fly-line bg-ink absolute inset-x-0 h-px" />}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
