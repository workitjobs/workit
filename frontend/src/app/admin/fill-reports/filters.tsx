"use client";

import { useRouter } from "next/navigation";

import { SelectField } from "@/components/ui/select-field";
import { STATUSES } from "@/lib/fill-reports";
import { systemName } from "@/lib/scrape-status";

const ALL = "all";

/**
 * Fill Reports' filters (KAN-1010): three dropdowns in the title row that
 * open the page's address with the pick at once, as Fill Health's Engine
 * Version does. Each pick opens page 1 and keeps the group in view.
 *
 * They were a native GET form in a card of its own: two text boxes the
 * admin had to type a job system's id and an engine version into
 * ("greenhouse", "0.3.2"), a native select, and a Filter button, the one
 * page of the four that filtered differently. The options come from the
 * reports and groups the page holds, so every pick has rows behind it.
 */
export function ReportFilters({
  signature,
  system,
  status,
  engine,
  systems,
  engines,
}: {
  /** The group in view, or "": kept by every pick. */
  signature: string;
  system: string;
  status: string;
  engine: string;
  /** The job systems the page's reports and groups name. */
  systems: string[];
  /** The engine versions the page's groups name. */
  engines: string[];
}) {
  const router = useRouter();
  const go = (key: "job_system" | "status" | "engine_version") => (picked: string) => {
    const next = { job_system: system, status, engine_version: engine, signature, [key]: picked };
    const query = new URLSearchParams();
    for (const [k, v] of Object.entries(next)) if (v && v !== ALL) query.set(k, v);
    router.push(`/admin/fill-reports${query.size ? `?${query}` : ""}`);
  };
  return (
    <div className="flex flex-wrap items-end gap-3 max-sm:w-full max-sm:*:flex-1">
      <SelectField
        id="reports-system"
        label="Job System"
        value={system || ALL}
        onValueChange={go("job_system")}
        options={[
          { value: ALL, label: "All Job Systems" },
          ...systems.map((s) => ({ value: s, label: systemName(s) })),
        ]}
        className="sm:w-48"
      />
      <SelectField
        id="reports-status"
        label="Status"
        value={status || ALL}
        onValueChange={go("status")}
        options={[
          { value: ALL, label: "All Statuses" },
          ...STATUSES.map((s) => ({ value: s, label: s[0].toUpperCase() + s.slice(1) })),
        ]}
        className="sm:w-40"
      />
      <SelectField
        id="reports-engine"
        label="Engine Version"
        value={engine || ALL}
        onValueChange={go("engine_version")}
        options={[{ value: ALL, label: "All Versions" }, ...engines]}
        className="sm:w-44"
      />
    </div>
  );
}
