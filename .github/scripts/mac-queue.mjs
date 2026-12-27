// Asks which of the waiting Mac tests this Mac runs, before mac-runner.sh takes it online (KAN-1150): GitHub sends an
// online Mac every waiting job that fits it, so the ones not wanted are cancelled first. Uses your gh login.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { setTimeout as sleep } from "node:timers/promises";
import { pathToFileURL } from "node:url";

const REPO = "workitjobs/workit";
const has = (job, label) => job.labels.some((one) => one.toLowerCase() === label.toLowerCase());

// The runs with a job waiting that this Mac would be sent. `runs`: [{id, jobs}]; `mac`: this Mac's own label; `shared`:
// whether it takes other people's; `isShared(name)`: whether that Mac does. While another shared Mac runs a job, the
// "any shared Mac" jobs only wait for their turn there, so they are left alone.
export function waitingFor(runs, { mac, shared, isShared }) {
  const elsewhere = runs.some((run) =>
    run.jobs.some((job) => job.status === "in_progress" && has(job, "self-hosted")
      && job.runner_name && job.runner_name.toLowerCase() !== mac.toLowerCase() && isShared(job.runner_name)));
  const fits = (job) => has(job, mac)
    || (shared && !elsewhere && has(job, "apply-mac") && !job.labels.some((label) => label.startsWith("mac-")));
  return runs.filter((run) => run.jobs.some((job) => job.status === "queued" && fits(job)));
}

// The PR a run tests: the one at the run's own commit. Two PRs can share a branch's name, one after the other or from a
// fork, so a name is not enough. None once a newer push moved the PR on.
export const prOf = (run, prs) => prs.find((pr) => !pr.isCrossRepository && pr.headRefOid === run.sha);

// Something of the run waits and nothing of it runs on another Mac: safe to cancel. A job GitHub still shows on this Mac
// is a dead one, from a runner that was killed: `start` refuses while a runner lives here.
export const idle = (jobs, mac) => jobs.some((job) => job.status === "queued")
  && !jobs.some((job) => job.status === "in_progress" && job.runner_name?.toLowerCase() !== mac.toLowerCase());

// What to do with each answer. A run started again goes to the back of GitHub's queue, so with one of yours kept, the
// teammates' kept ones are, longest waiting first.
export function plan(answers) {
  const kept = answers.filter((one) => one.keep).sort((a, b) => a.since - b.since);
  const mine = kept.filter((one) => one.mine);
  const theirs = kept.filter((one) => !one.mine);
  return { cancel: answers.filter((one) => !one.keep), again: mine.length ? theirs : [], order: [...mine, ...theirs] };
}

// detached: Ctrl-C and a closed Terminal reach this script, not the `gh` under way.
const gh = (...args) => execFileSync("gh", args, { encoding: "utf8", stdio: ["ignore", "pipe", "inherit"], detached: true });
const api = (path) => JSON.parse(gh("api", `repos/${REPO}/${path}`));

const jobsOf = (id) => api(`actions/runs/${id}/jobs?per_page=100`).jobs;

function openRuns() {
  const runs = ["queued", "in_progress"].flatMap((status) =>
    api(`actions/workflows/mac-tests.yml/runs?status=${status}&per_page=100`).workflow_runs);
  return [...new Map(runs.map((run) => [run.id, run])).values()].map((run) => ({
    id: run.id, sha: run.head_sha, branch: run.head_branch, title: run.display_title, by: run.actor.login,
    url: run.html_url, since: new Date(run.run_started_at), jobs: jobsOf(run.id) }));
}

// Sets each one's `keep`. Only y or n: Enter alone asks again, so a slip cancels nothing. Ctrl-C leaves the queue as it was.
async function ask(waiting, before) {
  const rl = createInterface({ input: process.stdin, output: process.stdout });
  const stop = () => { console.log(`\nStopped. ${before ? "Nothing more" : "Nothing"} was cancelled, and this Mac is offline.`); process.exit(130); };
  rl.on("SIGINT", stop).on("close", stop);
  for (const one of waiting) {
    const at = one.at ? `, opened ${one.at.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}` : "";
    const question = `${one.name}  ${one.title}  by ${one.by}${one.mine ? " (you)" : ""}${at}  Run it? [y/n] `;
    let answer;
    do answer = (await new Promise((resolve) => rl.question(question, resolve))).trim().toLowerCase();
    while (answer !== "y" && answer !== "n");
    one.keep = answer === "y";
  }
  rl.off("close", stop).close();
}

async function cancel(one) {
  gh("run", "cancel", String(one.id), "-R", REPO);
  for (let i = 0; i < 90; i++) {
    try { if (api(`actions/runs/${one.id}`).status === "completed") return; } catch { /* asked again below */ }
    await sleep(2000);
  }
  throw new Error("GitHub has not cancelled it after 3 minutes");
}

// Cancels a kept run and starts it again, behind yours. Once cancelled it must start again, so that is tried a few times.
// Not once a newer push replaced it (`current`): the push has a run of its own, which the old one would cancel.
async function toTheBack(one, current) {
  await cancel(one);
  for (let left = 4; ; left--) {
    try { return current() && gh("run", "rerun", String(one.id), "--failed", "-R", REPO); }
    catch (error) { if (!left) throw error; await sleep(2000); }
  }
}

async function main() {
  // The name GitHub knows this Mac by, whichever account `gh` uses now. The file starts with a byte-order mark.
  const note = readFileSync(join(homedir(), ".workit-mac-runner", ".runner"), "utf8").replace(/^\uFEFF/, "");
  const mac = JSON.parse(note).agentName;
  const me = gh("api", "user", "-q", ".login").trim();
  const about = new Map(JSON.parse(gh("label", "list", "-R", REPO, "--limit", "1000", "--json", "name,description"))
    .map((label) => [label.name.toLowerCase(), label.description]));
  // As mac-place.mjs reads it: exactly this text is a shared Mac.
  const isShared = (name) => (about.get(name.toLowerCase()) ?? "").toLowerCase()
    === `run on ${name.slice("mac-".length)} mac`.toLowerCase();
  const prs = (branch) => JSON.parse(gh("pr", "list", "-R", REPO, "--head", branch, "--state", "all",
    "--json", "number,title,author,createdAt,headRefOid,isCrossRepository"));

  const asked = new Set();
  // Again until nothing new waits: a push during the questions starts a run no one was asked about.
  for (;;) {
    const waiting = waitingFor(openRuns(), { mac, shared: isShared(mac), isShared }).filter((run) => !asked.has(run.id))
      .map((run) => {
        const pr = prOf(run, prs(run.branch));
        const by = pr?.author.login ?? run.by;
        return { ...run, pr, by, mine: by === me, name: pr ? `#${pr.number}` : run.branch, title: pr?.title ?? run.title,
          at: pr && new Date(pr.createdAt) };
      }).sort((a, b) => b.mine - a.mine || a.since - b.since);
    if (!waiting.length) return asked.size || console.log("No tests are waiting for this Mac.");

    console.log(`\n${waiting.length} PR(s) are waiting for this Mac. A PR you answer n for is cancelled; Re-run jobs on it starts it again.\n`);
    await ask(waiting, asked.size > 0);
    // From here Ctrl-C, or a closed Terminal, stops between two PRs, never between a cancel and its restart.
    let stopped = false;
    const stop = () => { stopped = true; };
    for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) process.on(signal, stop);
    const { cancel: drop, again, order } = plan(waiting);
    for (const one of [...drop, ...again]) {
      await sleep(1); // lets a signal in: the calls to `gh` block
      if (stopped) break;
      // Another Mac can take a run, or a push replace it, while you answer.
      if (!idle(jobsOf(one.id), mac)) {
        if (!one.keep) console.log(`${one.name} was not cancelled: it runs on another Mac now, has ended, or a newer push replaced it.`);
        continue;
      }
      const current = () => Boolean(prOf(one, prs(one.branch)));
      if (one.keep && !current()) continue;
      try {
        await (one.keep ? toTheBack(one, current) : cancel(one));
        if (!one.keep) console.log(`${one.name} is cancelled.`);
      } catch (error) {
        throw new Error(`${error.message}\n${one.name}${one.keep ? ", which you kept, may be cancelled and not started again. Press Re-run jobs" : " may not be cancelled. Look"} on ${one.url}\nThis Mac stays offline.`);
      }
    }
    await sleep(1);
    for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) process.off(signal, stop);
    if (stopped) { console.log("\nStopped. This Mac is offline."); process.exit(130); }
    if (order.length) console.log(`To run, usually in this order: ${order.map((one) => one.name).join(", ")}.`);
    waiting.forEach((one) => asked.add(one.id));
  }
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  main().catch((error) => { console.error(error.message); process.exit(1); });
}
