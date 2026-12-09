"use client";

import { useState } from "react";

import { SelectField } from "@/components/ui/select-field";
import type { AccountUse } from "@/lib/ai-usage";
import { cn } from "@/lib/cn";

import { AccountId } from "../account-id";
import { count } from "../format";
import { AI_USAGE_SECTIONS } from "../pages";
import { Panel, TD } from "../panel";
import { ExpandButton } from "../show-more";
import { bySort, type Sort, SortHeads } from "../sort-heads";

const ALL = "all";
const WHO = [
  { value: ALL, label: "All Accounts" },
  { value: "students", label: "Students" },
  { value: "developers", label: "Developers" },
];

const COLUMNS = [
  { key: "account", label: "Account", numeric: false },
  { key: "tokens", label: "Tokens", numeric: true },
  { key: "calls", label: "Calls", numeric: true },
  { key: "feature_uses", label: "Feature Uses", numeric: true },
] as const;
type SortKey = (typeof COLUMNS)[number]["key"];
type Row = AccountUse & { tokens: number };

/** The rows a closed table shows; the rest are behind See More. */
const FIRST = 25;

/**
 * The period's heaviest accounts (KAN-439), one line a row, sorted and
 * filtered as Recent Readings is: the account id (whole in its tip, copied
 * on a press), the Model route's tokens and calls, and the feature uses. A
 * developer's row says so in grey, since their use has no cap by design.
 * The API sends the 100 heaviest only, so a long list never loads whole.
 */
export function AccountsTable({
  rows,
  featuresNote,
}: {
  rows: AccountUse[];
  featuresNote?: string;
}) {
  const [who, setWho] = useState(ALL);
  const [sort, setSort] = useState<Sort<SortKey>>({ key: "tokens", down: true });
  const [open, setOpen] = useState(false);

  const shown: Row[] = rows
    .filter((r) => who === ALL || r.developer === (who === "developers"))
    .map((r) => ({ ...r, tokens: r.input_tokens + r.output_tokens }))
    .toSorted(bySort(sort));
  const listed = open ? shown : shown.slice(0, FIRST);
  const cell = cn(TD, "text-right tabular-nums");

  return (
    <Panel
      section={AI_USAGE_SECTIONS.accounts}
      bodyClassName="p-0"
      action={featuresNote && <span className="text-note text-ink-meta">{featuresNote}</span>}
    >
      <div className="border-border-subtle flex flex-wrap items-end gap-4 border-b px-5 py-4">
        <SelectField
          id="accounts-who"
          label="Accounts"
          value={who}
          onValueChange={setWho}
          options={WHO}
          className="w-52"
        />
        <p className="text-note text-ink-meta ml-auto pb-2" aria-live="polite">
          Showing {listed.length} of {rows.length} accounts
        </p>
      </div>
      {shown.length === 0 ? (
        <p className="text-body text-ink-muted p-5">
          {rows.length === 0
            ? "No account used AI in this period."
            : "No accounts match this filter."}
        </p>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="text-body w-full border-collapse text-left">
              {/* The numbers keep a fixed width at the right, so they read as one group: spread
                  over the whole card, four columns left 200px between each number. */}
              <colgroup>
                <col />
                <col className="w-36" />
                <col className="w-36" />
                <col className="w-36" />
              </colgroup>
              <thead>
                <tr className="border-border-subtle border-b whitespace-nowrap">
                  <SortHeads columns={COLUMNS} sort={sort} onSort={setSort} />
                </tr>
              </thead>
              <tbody>
                {listed.map((r) => (
                  <tr
                    key={r.account}
                    className="border-border-subtle text-ink border-b last:border-b-0"
                  >
                    <td className={cn(TD, "whitespace-nowrap")}>
                      <span className="flex items-center gap-3">
                        <AccountId id={r.account} />
                        {r.developer && <span className="text-ink-meta">Developer</span>}
                      </span>
                    </td>
                    <td className={cell}>{count(r.tokens)}</td>
                    <td className={cell}>{count(r.calls)}</td>
                    <td className={cell}>{count(r.feature_uses)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {shown.length > FIRST && (
            <div className="border-border-subtle border-t px-3 py-2">
              <ExpandButton
                open={open}
                onToggle={() => setOpen(!open)}
                closed={`See ${count(shown.length - FIRST)} More`}
                opened="See Fewer"
              />
            </div>
          )}
        </>
      )}
    </Panel>
  );
}
