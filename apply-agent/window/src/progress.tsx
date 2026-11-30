// The Apply tab: every form that waits on the student, then every one being filled, all live at once, then every job in
// the queue. Each job's title is its posting's link. A form's picture opens it large, to watch it filled or to fix it there, and, while it can still be
// stopped, it has its own Stop; a job in the queue its Remove.
import { StopCircleIcon, XIcon } from "@phosphor-icons/react";
import { useEffect, useState } from "react";

import type { App, Bridge, Queued } from "./bridge.ts";
import { useScreens } from "./live.tsx";
import { Button, cx, Logo, useNow } from "./ui.tsx";
import { AI_UP, fixes, inProgress, type Job, type Listed, LIVE_OPENING, MAYBE_SENT, NO_FORM_OPEN, type View } from "./view.ts";
import { said } from "./words.ts";

type Acts = { bridge: Bridge; look?: (job: Job) => void; open: (key: string) => void; fail: (message: string) => void };

// `add` opens where the student picks jobs, when the window can start any. `looking`: a form is open large over this.
// `warn`: forms are filled without AI (view.aiUp).
export function Progress({ v, app, add, looking, warn, ...acts }: Acts & { v: View; app: App; add?: () => void; looking: boolean; warn: boolean }) {
  const now = useNow();
  // The student's Auto Apply queue on WorkIt, read once as the page opens: null while it is read. The run's own jobs
  // come with each state, so a queued job that starts moves up by itself.
  const [queue, setQueue] = useState<Queued[] | Error | null>(app.queue ? null : []);
  useEffect(() => {
    let live = true;
    app.queue?.().then(
      (jobs) => live && setQueue(jobs),
      (e: Error) => live && setQueue(e),
    );
    return () => void (live = false);
  }, [app]);
  // Why the last run couldn't start or stopped: it ends with the window's page loaded again, here.
  const [ended, setEnded] = useState("");
  useEffect(() => void app.status?.().then((s) => setEnded(s.said && said(s.said)), () => {}), [app]);
  const { filling, needs, ready, queued } = inProgress(v, Array.isArray(queue) ? queue : [], now);
  const going = filling.length > 0 || needs.length > 0 || ready.length > 0;
  const screens = useScreens(app.frames, !looking && [...filling, ...needs, ...ready].some((j) => j.job));
  const tiles = (title: string, jobs: Listed[]) => (
    <ul aria-label={title} className="grid items-start gap-4" style={{ gridTemplateColumns: columns(Math.max(filling.length, needs.length, ready.length)) }}>
      {jobs.map((job) => (
        <Tile key={job.key} job={job} screen={job.job && screens[job.job.worker!]} {...acts} />
      ))}
    </ul>
  );
  const top = (
    <>
      <h1 className="text-heading">Apply</h1>
      {warn && (
        <p role="status" className="mt-4 rounded-card bg-warning-tint px-4 py-3 font-semibold text-warning-deep">
          {AI_UP}
        </p>
      )}
      {ended && !v.running && (
        <p role="alert" className="mt-4 rounded-card bg-warning-tint px-4 py-3 text-warning-deep">
          {ended}
        </p>
      )}
      {v.stopped.length > 0 && (
        <Button tone="link" className="mt-2 -ml-4 self-start" onClick={() => acts.open("")}>
          {v.stopped.length === 1 ? "1 application didn't go through. See why" : `${v.stopped.length} applications didn't go through. See why`}
        </Button>
      )}
    </>
  );
  if (!going && !queued.length && !v.stopped.length && Array.isArray(queue))
    return (
      <>
        {top}
        <p className="mt-2 text-ink-meta">
          This page shows applications you are applying to and your queue. Nothing has been added,{" "}
          {add ? (
            <button onClick={add} className="cursor-pointer font-semibold text-brand-ink underline-offset-2 hover:underline">
              go apply to some jobs
            </button>
          ) : (
            "go apply to some jobs"
          )}
          .
        </p>
      </>
    );
  return (
    <>
      {top}
      {needs.length > 0 && (
        <>
          <Heading title="Needs You" count={needs.length} />
          {tiles("Needs You", needs)}
        </>
      )}
      {ready.length > 0 && (
        <>
          <Heading title="Ready to Submit" count={ready.length} />
          {tiles("Ready to Submit", ready)}
        </>
      )}
      {filling.length > 0 && (
        <>
          <Heading title="Filling Now" count={filling.length} />
          {tiles("Filling Now", filling)}
        </>
      )}
      <Heading title="In the Queue" count={queued.length} />
      {queued.length > 0 ? (
        <ul aria-label="In the Queue" className="overflow-hidden rounded-card border border-border bg-panel">
          {queued.map((job) => (
            <Waiting key={job.key} job={job} {...acts} />
          ))}
        </ul>
      ) : (
        !(queue instanceof Error) && <p className="text-ink-meta">{queue === null ? "Reading your Auto Apply queue…" : "Your queue is empty."}</p>
      )}
      {queue instanceof Error && (
        <p role="alert" className="mt-2 text-ink-meta">
          We couldn't read your Auto Apply queue on WorkIt.
        </p>
      )}
      {add && !going && (
        <Button tone="primary" className="mt-8 self-start" onClick={add}>
          Choose jobs to apply to
        </Button>
      )}
    </>
  );
}

// Both sections' pictures are one size: the fuller section's fill its row, two to four across, fewer where the window is
// too narrow for that many (gap-4 is 1rem).
// Always four across, so a card is the same size however many share its section.
const columns = (_most: number) => {
  const across = 4;
  return `repeat(auto-fill, minmax(max(15rem, calc((100% - ${across - 1}rem) / ${across} - 1px)), 1fr))`;
};

const Heading = ({ title, count }: { title: string; count: number }) => <h2 className="mt-8 mb-2.5 text-subtitle">{count ? `${title} (${count})` : title}</h2>;

const nameOf = (job: Listed) => [job.company, job.role].filter(Boolean).join(", ");

// The company, then the job's title, which is its posting's link, opened in the student's own browser (pywebview opens a
// target=_blank there). A job with no title yet has its company for one.
function Title({ job }: { job: Listed }) {
  const title = job.role || job.company;
  return (
    <div className="min-w-0 flex-1">
      {job.role && <div className="truncate font-semibold">{job.company}</div>}
      <div className="truncate text-label">
        {job.link ? (
          <a href={job.link} target="_blank" rel="noreferrer noopener" title={`${title}: open the posting`} className="inline-block max-w-full truncate py-0.5 align-bottom text-brand-ink hover:underline">
            {title}
          </a>
        ) : (
          <span className="text-ink-meta">{title}</span>
        )}
      </div>
    </div>
  );
}

// Ending one job: asked, then under way. The row leaves by itself once Apply drops the job; a refusal (it was just
// submitted, say) brings its button back.
function useEnding(fail: Acts["fail"]) {
  const [step, setStep] = useState<"idle" | "asking" | "ending">("idle");
  const end = (act: Promise<void>) => (setStep("ending"), act.catch((e: Error) => (setStep("idle"), fail(e.message))));
  return { step, setStep, end };
}

// One form, live. Its picture is a button, never the form itself: a click on a small picture must not land on its Submit.
function Tile({ job, screen, bridge, look, open, fail }: Acts & { job: Listed; screen?: string }) {
  const { step, setStep, end } = useEnding(fail);
  const named = nameOf(job);
  const form = job.job;
  const yours = !!form && fixes(form);
  const act = form?.source.verified ? "Review" : "Fix here"; // checked, nothing left to fix: the student looks it over
  return (
    <li className={cx("flex flex-col overflow-hidden rounded-card border bg-panel", yours ? "border-brand" : "border-border")}>
      <button
        disabled={!look || !form}
        onClick={() => look!(form!)}
        aria-label={`${yours ? act : "Watch"}: ${named}`}
        className="group relative block aspect-16/10 w-full cursor-pointer overflow-hidden border-b border-border bg-surface disabled:cursor-default"
      >
        {screen ? (
          <img src={screen} alt="" draggable={false} className="size-full object-contain object-top" />
        ) : (
          <span className={cx("grid size-full place-items-center px-4 text-center text-ink-meta", form && "animate-pulse")}>{form ? LIVE_OPENING : NO_FORM_OPEN}</span>
        )}
        {form && look && (
          <span className={cx("absolute right-2 bottom-2 rounded-control px-3 py-1.5 text-label font-semibold shadow-lift", yours ? "bg-brand text-on-brand" : "bg-panel text-ink opacity-0 transition group-hover:opacity-100 group-focus-visible:opacity-100")}>
            {yours ? act : "Watch"}
          </span>
        )}
      </button>
      <div className="flex items-center gap-3 px-3 pt-2.5">
        <Logo company={job.company} src={job.source} size="sm" />
        <Title job={job} />
      </div>
      <div className="flex min-h-11 items-center justify-between gap-2 py-1 pr-1.5 pl-3">
        <span className="min-w-0 truncate text-detail text-ink-meta">{step === "ending" ? "Stopping…" : job.words}</span>
        {job.opens && (
          <Button size="sm" className="ml-auto" onClick={() => open(job.key)} aria-label={`${job.opens}: ${named}`}>
            {job.opens}
          </Button>
        )}
        {job.letGo && (
          <Button tone="quiet" size="sm" disabled={step !== "idle"} onClick={() => setStep("asking")} aria-label={`Stop applying: ${named}`}>
            <StopCircleIcon className="size-4" /> Stop
          </Button>
        )}
      </div>
      {step === "asking" && job.letGo && (
        <div role="group" aria-label={`Stop applying: ${named}`} className="border-t border-border px-3 py-3">
          <p className="text-ink-meta">{form?.source.maybe_sent ? MAYBE_SENT : `Stop applying to ${job.company}? Its form closes and nothing gets submitted.`}</p>
          <div className="mt-2 flex gap-2">
            <Button tone="primary" size="sm" onClick={() => end(bridge.letGo(job.letGo!))}>
              Stop applying
            </Button>
            <Button tone="quiet" size="sm" onClick={() => setStep("idle")}>
              Keep going
            </Button>
          </div>
        </div>
      )}
    </li>
  );
}

// One job in the queue. Remove asks nothing: nothing of it has started.
function Waiting({ job, bridge, fail }: Pick<Acts, "bridge" | "fail"> & { job: Listed }) {
  const { step, end } = useEnding(fail);
  return (
    <li className="flex items-center gap-3 border-b border-border px-4 py-2.5 last:border-0">
      <Logo company={job.company} src={job.source} size="md" />
      <Title job={job} />
      <span className="shrink-0 text-right text-detail text-ink-meta">{step === "ending" ? "Removing…" : job.words}</span>
      {job.remove && (
        <Button tone="quiet" size="sm" className="-mr-3" disabled={step !== "idle"} onClick={() => end(bridge.remove(job.remove!))} aria-label={`Remove: ${nameOf(job)}`}>
          <XIcon className="size-4" /> Remove
        </Button>
      )}
    </li>
  );
}
