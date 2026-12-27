// Asks which of the waiting Mac tests this Mac runs, before mac-runner.sh takes it online (KAN-1150): GitHub sends an
// online Mac every waiting job that fits it, so the ones not wanted are cancelled first. Uses your gh login.
import { execFileSync } from "node:child_process";
import { createInterface } from "node:readline";
import { setTimeout as sleep } from "node:timers/promises";
import { pathToFileURL } from "node:url";

const REPO = "workitjobs/workit";
const has = (job, label) => job.labels.some((one) => one.toLowerCase() === label.toLowerCase());

// The runs with a job waiting that this Mac would be sent. `runs`: [{id, jobs}]; `mac`: this Mac's own label; `shared`:
// whether it takes other people's. `isShared(name)`: whether that Mac is. While another shared Mac runs a job,
// the "any shared Mac" jobs only wait for their turn there, so they are left alone.
export function waitingFor(runs, { mac, shared, isShared }) {
  const elsewhere = runs.some((run) =>
    run.jobs.some((job) => job.status === "in_progress" && has(job, "self-hosted")
      && job.runner_name && job.runner_name.toLowerCase() !== mac.toLowerCase() && isShared(job.runner_name)));
  const fits = (job) => has(job, mac)
    || (shared && !elsewhere && has(job, "apply-mac") && !job.labels.some((label) => label.startsWith("mac-")));
  return runs.filter((run) => run.jobs.some((job) => job.status === "queued" && fits(job)));
}

// What to do with each answer. A run started again goes to the back of GitHub's queue, so with one of yours kept, the
// teammates' kept ones are, oldest first.
export function plan(answers) {
  const kept = answers.filter((one) => one.keep);
  const mine = kept.filter((one) => one.mine);
  const theirs = kept.filter((one) => !one.mine);
  return { cancel: answers.filter((one) => !one.keep), again: mine.length ? theirs : [], order: [...mine, ...theirs] };
}

const gh = (...args) => execFileSync("gh", args, { encoding: "utf8", stdio: ["ignore", "pipe", "inherit"] });
const api = (path) => JSON.parse(gh("api", `repos/${REPO}/${path}`));

function openRuns() {
  const runs = ["queued", "in_progress"].flatMap((status) =>
    api(`actions/workflows/mac-tests.yml/runs?status=${status}&per_page=100`).workflow_runs);
  return [...new Map(runs.map((run) => [run.id, run])).values()].map((run) => ({
    id: run.id, branch: run.head_branch, title: run.display_title, jobs: api(`actions/runs/${run.id}/jobs`).jobs }));
}

// Sets each one's `keep`. Only y or n: Enter alone asks again, so a slip cancels nothing. Ctrl-C leaves the queue as it was.
async function ask(waiting) {
  const rl = createInterface({ input: process.stdin, output: process.stdout });
  const stop = () => { console.log("\nStopped. Nothing was cancelled, and this Mac is offline."); process.exit(130); };
  rl.on("SIGINT", stop).on("close", stop);
  for (const one of waiting) {
    const at = one.at.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
    const question = `#${one.number}  ${one.title}  by ${one.by}${one.mine ? " (you)" : ""}, opened ${at}  Run it? [y/n] `;
    let answer;
    do answer = (await new Promise((resolve) => rl.question(question, resolve))).trim().toLowerCase();
    while (answer !== "y" && answer !== "n");
    one.keep = answer === "y";
  }
  rl.off("close", stop).close();
}

async function cancel(id) {
  gh("run", "cancel", String(id), "-R", REPO);
  for (let i = 0; i < 30; i++) {
    if (api(`actions/runs/${id}`).status === "completed") return;
    await sleep(2000);
  }
  throw new Error(`GitHub has not cancelled run ${id} after a minute. This Mac stays offline: try again.`);
}

async function main() {
  const me = gh("api", "user", "-q", ".login").trim();
  const mac = `mac-${me}`;
  const about = new Map(JSON.parse(gh("label", "list", "-R", REPO, "--limit", "1000", "--json", "name,description"))
    .map((label) => [label.name.toLowerCase(), label.description]));
  // As mac-place.mjs reads it: exactly this text is a shared Mac.
  const isShared = (name) => (about.get(name.toLowerCase()) ?? "").toLowerCase()
    === `run on ${name.slice("mac-".length)} mac`.toLowerCase();
  const look = () => waitingFor(openRuns(), { mac, shared: isShared(mac), isShared });

  const waiting = look().map((run) => {
    const [pr] = JSON.parse(gh("pr", "list", "-R", REPO, "--head", run.branch, "--state", "all", "--limit", "1",
      "--json", "number,title,author,createdAt"));
    return { id: run.id, number: pr?.number ?? run.branch, title: pr?.title ?? run.title,
      by: pr?.author.login ?? "unknown", at: new Date(pr?.createdAt ?? 0) };
  }).map((one) => ({ ...one, mine: one.by === me })).sort((a, b) => b.mine - a.mine || a.at - b.at);
  if (!waiting.length) return console.log("No tests are waiting for this Mac.");

  console.log(`${waiting.length} PR(s) are waiting for this Mac. A PR you answer n for is cancelled; Re-run jobs on it starts it again.\n`);
  await ask(waiting);
  const { cancel: drop, again, order } = plan(waiting);
  // Another Mac may have come online since the questions: a run it took is no longer ours to cancel.
  const still = new Set(look().map((run) => run.id));
  for (const one of [...drop, ...again].filter((one) => still.has(one.id))) {
    await cancel(one.id);
    if (again.includes(one)) gh("run", "rerun", String(one.id), "--failed", "-R", REPO);
  }
  const names = (list) => list.map((one) => `#${one.number}`).join(", ") || "none";
  console.log(`\nTo run, in this order: ${names(order)}. Cancelled: ${names(drop)}.`);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  main().catch((error) => { console.error(error.message); process.exit(1); });
}
