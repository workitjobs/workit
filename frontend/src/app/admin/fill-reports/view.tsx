import Link from "next/link";

import { buttonClasses } from "@/components/ui/button";
import { cn } from "@/lib/cn";
import { EyeIcon, StackIcon, TrayIcon, WrenchIcon } from "@phosphor-icons/react/ssr";

import {
  type FillReportGroup,
  type FillReportSummary,
  PAGE_SIZE,
  type ReportStatus,
  signatureOf,
  statusOf,
} from "@/lib/fill-reports";
import { systemName } from "@/lib/scrape-status";

import { count, when } from "../format";
import { REPORT_SECTIONS } from "../pages";
import { ADMIN_FRAME, Panel, TD, TH } from "../panel";
import { Summary } from "../summary";
import { ReportFilters } from "./filters";
import { StatusPill } from "./parts";

const LINK = "text-brand-ink font-medium underline-offset-2 hover:underline";

/**
 * Fill Reports drawn from one answer (KAN-1010), so a sample answer draws
 * the same page for a design review with no API. `groups` is null when
 * their read failed.
 *
 * Fix reports (KAN-369), the admins' list: the reports students sent from
 * the extension's panel, newest first, filtered by job system, status and
 * engine version, under their groups (KAN-478: one line per job system +
 * field kind + error, with a count; a group's link lists its reports).
 *
 * It is built from the admin pages' parts (KAN-879): the filters in the
 * title row, where every admin page keeps its controls, then Groups and
 * Reports as a `Panel` each, with a status as a pill (a word, not a
 * count). Each filter opens the address with its pick (`./filters.tsx`),
 * so a reload, Back and a shared link keep them. It was a bare heading, a
 * form and two unstyled tables, then a form in a card with a Filter
 * button until KAN-1010.
 *
 * It opens with its summary card (`../summary.tsx`), as every admin page
 * does: the reports waiting for triage, then the count of each status and
 * the groups, under the page's filters but its status. It opened with none
 * until KAN-1010, the one admin page that did. It draws no level: a new
 * report is work to do, not a failure or an alarm. `counts` is null when
 * one of its three reads failed, and the card then counts the list alone.
 */
export function ReportsView({
  data,
  groups: read,
  counts,
  params,
}: {
  data: { reports: FillReportSummary[]; total: number };
  groups: FillReportGroup[] | null;
  counts: Record<ReportStatus, number> | null;
  params: Record<string, string | string[] | undefined>;
}) {
  const system = typeof params.job_system === "string" ? params.job_system : "";
  const engine = typeof params.engine_version === "string" ? params.engine_version : "";
  const signature = signatureOf(params.signature);
  const chosen = statusOf(params.status);
  const page = Math.max(1, Number.parseInt(String(params.page ?? "1"), 10) || 1);
  const filtered = Boolean(system || engine || chosen || signature);
  const link = (changes: Record<string, string | null>) => {
    const query = new URLSearchParams();
    const next = {
      job_system: system || null,
      status: chosen,
      engine_version: engine || null,
      signature,
      page: null,
      ...changes,
    };
    for (const [key, value] of Object.entries(next)) if (value) query.set(key, value);
    return `/admin/fill-reports${query.size ? `?${query}` : ""}`;
  };
  const groups = read ?? [];
  /** Each filter's options: what the page's rows name, and the pick itself. */
  const options = (values: (string | null)[], picked: string) =>
    [...new Set([...values, picked].filter((v): v is string => Boolean(v)))].toSorted();
  const systems = options(
    [...groups.map((g) => g.job_system), ...data.reports.map((r) => r.job_system)],
    system,
  );
  const engines = options(
    groups.flatMap((g) => g.engine_versions),
    engine,
  );
  const older = page * PAGE_SIZE < data.total;

  return (
    <main className={cn("@container/main", ADMIN_FRAME)}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-heading text-ink">Fill Reports</h1>
        <div className="flex flex-wrap items-end gap-3 max-sm:w-full">
          <ReportFilters
            signature={signature ?? ""}
            system={system}
            status={chosen ?? ""}
            engine={engine}
            systems={systems}
            engines={engines}
          />
          {filtered && (
            <Link
              href="/admin/fill-reports"
              className={buttonClasses({ variant: "ghost", size: "sm", className: "mb-0.5" })}
            >
              Clear Filters
            </Link>
          )}
        </div>
      </div>

      <div className="mt-8 flex flex-col gap-8">
        {counts ? (
          <Summary
            id={REPORT_SECTIONS.summary.id}
            // The state in words, never the count again: the New cell holds it, and
            // "9 New Reports" over "New 9" said one fact twice.
            title={counts.new > 0 ? "Reports to Triage" : "Nothing to Triage"}
            reason={
              counts.new > 0
                ? "New reports wait for a first look."
                : "Every report has had a first look."
            }
            figures={[
              { label: "New", value: count(counts.new), Icon: TrayIcon },
              { label: "Triaged", value: count(counts.triaged), Icon: EyeIcon },
              { label: "Fixed", value: count(counts.fixed), Icon: WrenchIcon },
              { label: "Groups", value: read ? count(groups.length) : "–", Icon: StackIcon },
            ]}
          />
        ) : (
          <Summary
            id={REPORT_SECTIONS.summary.id}
            title={`${count(data.total)} ${data.total === 1 ? "Report" : "Reports"}`}
            reason="The counts by status couldn't be loaded."
          />
        )}

        {/* Each section has its id from ../pages.ts, the sidebar's link to it. Groups always
            draws, so that link has a target when no group matches. */}
        <Panel section={REPORT_SECTIONS.groups} bodyClassName="p-0">
          {groups.length === 0 ? (
            <p className="text-body text-ink-muted p-5">
              {!read
                ? "The groups couldn't be loaded. The reports below are not affected."
                : filtered
                  ? "No groups for these filters."
                  : "No reports yet. A group shows here when students report the same problem: one job system, field kind and error."}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="text-body w-full border-collapse text-left">
                <thead>
                  <tr className="border-border-subtle border-b">
                    <th className={cn(TH, "font-normal")}>Job System</th>
                    <th className={cn(TH, "font-normal")}>Field Kind</th>
                    <th className={cn(TH, "font-normal")}>Error</th>
                    <th className={cn(TH, "text-right font-normal")}>Reports</th>
                    <th className={cn(TH, "font-normal")}>Last Sent (UTC)</th>
                    <th className={cn(TH, "font-normal")}>Engine Versions</th>
                  </tr>
                </thead>
                <tbody>
                  {groups.map((g) => {
                    const picked = g.signature === signature;
                    return (
                      <tr
                        key={g.signature}
                        aria-current={picked ? "true" : undefined}
                        className={cn(
                          "border-border-subtle text-ink border-b align-top last:border-b-0",
                          picked && "bg-brand-tint",
                        )}
                      >
                        <td className={cn(TD, "font-medium")}>{systemName(g.job_system)}</td>
                        <td className={TD}>
                          {g.field_kind ?? <span className="text-ink-meta">No Field</span>}
                        </td>
                        <td className={TD}>
                          {/* Red text, never a pill (KAN-1010): every row's error is a failure, and
                              a pill on each made the column a stripe of alarms. */}
                          {g.error ? (
                            <span className="text-danger">{g.error}</span>
                          ) : (
                            <span className="text-ink-meta">Marked Only</span>
                          )}
                        </td>
                        <td className={cn(TD, "text-right tabular-nums")}>
                          <Link href={link({ signature: g.signature })} className={LINK}>
                            {count(g.count)}
                          </Link>
                        </td>
                        <td className={cn(TD, "whitespace-nowrap tabular-nums")}>
                          {when(g.last_at)}
                        </td>
                        <td className={cn(TD, "text-ink-muted")}>{g.engine_versions.join(", ")}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel
          section={REPORT_SECTIONS.reports}
          bodyClassName="p-0"
          action={
            <span className="text-note text-ink-meta">
              {count(data.total)} {data.total === 1 ? "report" : "reports"}
              {signature && (
                <>
                  {" "}
                  in {signature} ·{" "}
                  <Link href={link({ signature: null })} className={LINK}>
                    All Groups
                  </Link>
                </>
              )}
            </span>
          }
        >
          {data.reports.length === 0 ? (
            <p className="text-body text-ink-muted p-5">
              {filtered
                ? "No reports match these filters."
                : "No reports yet. A student sends one from the extension's panel after a fill goes wrong."}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="text-body w-full border-collapse text-left">
                <thead>
                  <tr className="border-border-subtle border-b">
                    <th className={cn(TH, "font-normal")}>Sent (UTC)</th>
                    <th className={cn(TH, "font-normal")}>Job System</th>
                    <th className={cn(TH, "font-normal")}>Status</th>
                    <th className={cn(TH, "font-normal")}>Opened By</th>
                    <th className={cn(TH, "font-normal")}>Marked Wrong</th>
                    <th className={cn(TH, "font-normal")}>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {data.reports.map((r) => (
                    <tr
                      key={r.id}
                      className="border-border-subtle text-ink border-b align-top last:border-b-0"
                    >
                      <td className={cn(TD, "whitespace-nowrap tabular-nums")}>
                        <Link href={`/admin/fill-reports/${r.id}`} className={LINK}>
                          {when(r.created_at)}
                        </Link>
                      </td>
                      <td className={TD}>
                        <Link href={link({ job_system: r.job_system })} className={LINK}>
                          {systemName(r.job_system)}
                        </Link>
                      </td>
                      <td className={TD}>
                        <StatusPill status={r.status} />
                      </td>
                      <td className={cn(TD, "text-ink-muted")}>{r.trigger ?? ""}</td>
                      <td className={TD}>{r.marked.join(", ")}</td>
                      <td className={cn(TD, "text-ink-muted max-w-md [overflow-wrap:anywhere]")}>
                        {r.note ?? ""}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {(page > 1 || older) && (
            <nav
              aria-label="Report Pages"
              className="border-border-subtle flex items-center justify-between gap-3 border-t px-5 py-3"
            >
              <span className="text-note text-ink-meta tabular-nums">Page {page}</span>
              <span className="flex gap-2">
                {page > 1 && (
                  <Link
                    href={link({ page: String(page - 1) })}
                    className={buttonClasses({ variant: "secondary", size: "sm" })}
                  >
                    Newer
                  </Link>
                )}
                {older && (
                  <Link
                    href={link({ page: String(page + 1) })}
                    className={buttonClasses({ variant: "secondary", size: "sm" })}
                  >
                    Older
                  </Link>
                )}
              </span>
            </nav>
          )}
        </Panel>
      </div>
    </main>
  );
}
