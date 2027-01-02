// Prints how much of the month's free GitHub Actions the organization has used (KAN-1169). mac-runner.sh start runs it
// behind its questions and prints the line after them. Only an owner may read billing: for anyone else it prints nothing.
import { execFile } from "node:child_process";
import { pathToFileURL } from "node:url";
import { promisify } from "node:util";

const ORG = "workitjobs";
const FREE = 12; // dollars a month, GitHub Free for organizations

// `items`: the month's usage; `isPrivate`: the names of the private repos, as a public one's use is free. ponytail: a
// repo made private mid-month counts whole that month, since GitHub's report does not say what was free.
export function usage(items, isPrivate) {
  const used = items.filter((item) => item.product === "actions" && isPrivate.includes(item.repositoryName))
    .reduce((sum, item) => sum + item.grossAmount, 0);
  const share = Math.round((used / FREE) * 100);
  const line = `GitHub Actions this month: $${used.toFixed(2)} of the free $${FREE} used (${share}%).`;
  return share < 50 ? line : `WARNING: ${line} At 100% GitHub stops CI, new Mac tests and deploys until next month.`;
}

const api = async (path) => {
  const { stdout } = await promisify(execFile)("gh", ["api", path], { timeout: 10_000, maxBuffer: 2 ** 26 });
  return JSON.parse(stdout);
};

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const now = new Date();
  const month = `year=${now.getUTCFullYear()}&month=${now.getUTCMonth() + 1}`;
  try {
    const [repos, { usageItems }] = await Promise.all([
      api(`orgs/${ORG}/repos?type=private&per_page=100`), api(`organizations/${ORG}/settings/billing/usage?${month}`)]);
    console.log(usage(usageItems, repos.map((repo) => repo.name)));
  } catch { /* not an owner, or offline: the Mac goes online all the same */ }
}
