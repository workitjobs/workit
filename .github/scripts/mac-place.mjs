// Decides which Mac a PR's Mac tests run on, for mac-tests.yml. The rules are docs/developer_mac_runners.md,
// "Where a run goes". Writes runs_on (JSON for runs-on) and shown (the check's name) to $GITHUB_OUTPUT.
import { appendFileSync, readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const ANY = "run-on-any-mac";
const GITHUB = "run-on-github-mac";
const isPlace = (name) => name.startsWith("mac-") || name === ANY || name === GITHUB;
const same = (a, b) => a.toLowerCase() === b.toLowerCase(); // GitHub's logins and labels ignore case

// `added`: the label whose adding started this run, or null. `onPr`: the PR's labels now. `pusher`: whose code it is.
// `describe(label)`: that label's description in the repo's list, or null when the list has no such label.
export async function decide({ added, onPr, pusher, describe }) {
  const places = onPr.filter(isPlace);
  // run-on-github-mac is taken off the PR as it is used, so a re-run of its own run no longer finds it there.
  const chosen = added && (added === GITHUB || places.includes(added)) ? added : null;
  if (!chosen && places.length > 1) throw new Error(`This PR has ${places.join(" and ")}. Keep one of them.`);
  const label = chosen ?? places[0] ?? null;
  // At most one place label on a PR, and the paid one counts once.
  const remove = places.filter((name) => name !== label || name === GITHUB);

  const anyMac = { runsOn: ["self-hosted", "apply-mac"], shown: "any shared Mac", remove };
  if (label === GITHUB) return { runsOn: "macos-latest", shown: "GitHub Mac", remove };
  if (label === ANY) return anyMac;

  const own = `mac-${pusher}`;
  if (!label) {
    return (await describe(own)) === null ? anyMac : { runsOn: ["self-hosted", own], shown: own, remove };
  }
  if (same(label, own)) return { runsOn: ["self-hosted", label], shown: label, remove };
  // Someone else's Mac: only a shared one. Asking for apply-mac too holds even if the description is wrong.
  // Exactly the text mac-runner.sh gives a shared Mac's label, so any other text counts as not shared.
  if (!same((await describe(label)) ?? "", `Run on ${label.slice("mac-".length)} mac`)) {
    throw new Error(`${label} is not a shared Mac, so only its owner's pushes run there. Choose another label.`);
  }
  return { runsOn: ["self-hosted", label, "apply-mac"], shown: label, remove };
}

async function main() {
  const event = JSON.parse(readFileSync(process.env.GITHUB_EVENT_PATH, "utf8"));
  const repo = `${process.env.GITHUB_API_URL}/repos/${process.env.GITHUB_REPOSITORY}`;
  const pr = event.pull_request;
  const call = async (path, init = {}) => {
    const answer = await fetch(repo + path, { ...init, headers: { Authorization: `Bearer ${process.env.GH_TOKEN}` } });
    if (answer.ok || answer.status === 404) return answer;
    throw new Error(`GitHub answered ${answer.status} for ${path}`); // never guess a Mac
  };
  const now = await call(`/issues/${pr.number}/labels?per_page=100`);
  if (!now.ok) throw new Error("GitHub did not list this PR's labels");

  const { runsOn, shown, remove } = await decide({
    added: event.action === "labeled" ? event.label.name : null,
    onPr: (await now.json()).map((label) => label.name),
    // Only a push's actor is the pusher; whoever edits a label or reopens a PR is not. ponytail: the PR's author
    // stands in, so a teammate's push on that PR counts as the author's then.
    pusher: ["opened", "synchronize"].includes(event.action) ? process.env.GITHUB_ACTOR : pr.user.login,
    describe: async (label) => {
      const answer = await call(`/labels/${encodeURIComponent(label)}`);
      return answer.ok ? ((await answer.json()).description ?? "") : null;
    },
  });
  for (const label of remove) {
    await call(`/issues/${pr.number}/labels/${encodeURIComponent(label)}`, { method: "DELETE" });
  }
  console.log(`These tests run on: ${shown}`);
  // The PR too: a runner's terminal prints only the job's name, so this is how its owner sees whose tests run there.
  appendFileSync(process.env.GITHUB_OUTPUT,
    `runs_on=${JSON.stringify(runsOn)}\nshown=#${pr.number} by ${pr.user.login}, ${shown}\n`);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  main().catch((error) => {
    console.log(`::error::${error.message}`);
    process.exit(1);
  });
}
