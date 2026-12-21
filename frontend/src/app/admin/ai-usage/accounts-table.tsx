"use client";

import { useState } from "react";

import { SortIcon } from "@/components/icons";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/shadcn/table";
import { Badge } from "@/components/ui/badge";
import { SegmentedToggle } from "@/components/ui/segmented-control";
import { TEXT } from "@/components/ui/text-roles";
import { type AccountUse, featureName, keyOf } from "@/lib/ai-usage";
import { cn } from "@/lib/cn";

import { AccountId } from "../account-id";
import { count } from "../format";
import { AI_USAGE_SECTIONS } from "../pages";
import { Panel } from "../panel";
import { bySort, type Sort } from "../sort-heads";
import { pageOf, TablePages } from "../table-pages";
import { AI_HELP, featureOf } from "./features";

const WHO = [
  { value: "all", label: "All" },
  { value: "students", label: "Students" },
  { value: "developers", label: "Developers" },
];

type SortKey = "account" | "calls" | "tokens" | "top";
type Row = {
  account: string;
  developer: boolean;
  calls: number;
  tokens: number;
  top: string;
  topKey: string;
};

const COLUMNS: { key: SortKey; label: string; numeric: boolean; width?: string }[] = [
  { key: "account", label: "Account", numeric: false },
  { key: "calls", label: "Calls", numeric: true, width: "w-32" },
  { key: "tokens", label: "Tokens", numeric: true, width: "w-36" },
  { key: "top", label: "Most Used", numeric: false, width: "w-60" },
];

/** The Tracker's header and cell type (applications/list.tsx). */
const TH = cn("px-4", TEXT.columnHeader);
const TD = cn("px-4 py-3", TEXT.tableCell);

/**
 * The period's heaviest accounts (KAN-439), on the website's own table
 * parts with the Tracker's sort buttons and pages (the user's ask,
 * 2026-12-09): All, Students or Developers, sorted by any column, 25 a
 * page. An account shows by its id alone (`AccountId`), never a name.
 */
export function AccountsTable({ rows }: { rows: AccountUse[] }) {
  const [who, setWho] = useState("all");
  const [sort, setSort] = useState<Sort<SortKey>>({ key: "tokens", down: true });
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(25);

  const shown: Row[] = rows
    .filter((r) => who === "all" || r.developer === (who === "developers"))
    .map((r) => ({
      account: r.account,
      developer: r.developer,
      calls: r.calls,
      tokens: r.input_tokens + r.output_tokens,
      top: featureName(r.top_feature),
      topKey: keyOf(r.top_feature),
    }))
    .toSorted(bySort(sort));
  const listed = pageOf(shown, page, size);

  return (
    <Panel
      section={AI_USAGE_SECTIONS.accounts}
      help={AI_HELP.accounts}
      bodyClassName="p-0"
      action={
        <SegmentedToggle
          label="Accounts to Show"
          options={WHO}
          value={who}
          onValueChange={(next) => {
            setWho(next);
            setPage(0);
          }}
          className="-my-1"
        />
      }
    >
      {/* A floor under the fixed columns, so a phone scrolls the table
          inside its card rather than crushing the Account column. */}
      <Table className="min-w-160 table-fixed">
        <colgroup>
          {COLUMNS.map((c) => (
            <col key={c.key} className={c.width} />
          ))}
        </colgroup>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            {COLUMNS.map((c) => {
              const sorted = sort.key === c.key;
              const direction = sorted ? (sort.down ? "desc" : "asc") : undefined;
              return (
                <TableHead
                  key={c.key}
                  aria-sort={sorted ? (sort.down ? "descending" : "ascending") : "none"}
                  className={cn(TH, c.numeric && "text-right")}
                >
                  <span
                    className={cn("inline-flex items-center gap-1.5", c.numeric && "justify-end")}
                  >
                    {/* The Tracker's sort button (applications/list.tsx,
                        HeadCell): the label, then the sort mark, brand once
                        the column takes the sort. */}
                    <button
                      type="button"
                      onClick={() => {
                        setSort({ key: c.key, down: sorted ? !sort.down : true });
                        setPage(0);
                      }}
                      className={cn(
                        "hover:text-ink focus-visible:ring-brand-ring inline-flex min-h-6 items-center gap-1 rounded-xs transition-colors duration-150 focus-visible:ring-2 focus-visible:outline-none",
                        sorted && "text-ink",
                      )}
                    >
                      {c.label}
                      <SortIcon
                        key={direction ?? "none"}
                        direction={direction}
                        className={cn(
                          "animate-pop size-3.5 shrink-0",
                          sorted ? "text-brand" : "text-ink-meta",
                        )}
                      />
                    </button>
                  </span>
                </TableHead>
              );
            })}
          </TableRow>
        </TableHeader>
        <TableBody>
          {listed.length === 0 && (
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={COLUMNS.length} className={cn(TD, "text-ink-muted")}>
                No account used AI in this period.
              </TableCell>
            </TableRow>
          )}
          {listed.map((r) => {
            const top = featureOf(r.topKey);
            return (
              <TableRow key={r.account} className="border-border-subtle">
                <TableCell className={TD}>
                  <span className="flex items-center gap-2.5">
                    <AccountId id={r.account} />
                    {r.developer && (
                      <Badge variant="tag" tone="inert">
                        Developer
                      </Badge>
                    )}
                  </span>
                </TableCell>
                <TableCell className={cn(TD, "text-right tabular-nums")}>
                  {count(r.calls)}
                </TableCell>
                <TableCell className={cn(TD, "text-right tabular-nums")}>
                  {count(r.tokens)}
                </TableCell>
                <TableCell className={TD}>
                  <span className="flex items-center gap-2">
                    <span className="inline-flex shrink-0" style={{ color: top.color }}>
                      <top.Icon className="size-4" />
                    </span>
                    {top.name}
                  </span>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
      <TablePages
        page={page}
        size={size}
        total={shown.length}
        onPage={setPage}
        onSize={(next) => {
          setSize(next);
          setPage(0);
        }}
      />
    </Panel>
  );
}
