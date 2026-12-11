import { CoinsIcon, CurrencyDollarIcon, FileArrowUpIcon } from "@phosphor-icons/react/ssr";
import type { ComponentType } from "react";

import { SparkleIcon } from "@/components/icons";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/shadcn/table";
import { Badge } from "@/components/ui/badge";
import { TEXT } from "@/components/ui/text-roles";
import {
  type AiUsage,
  compact,
  featureRows,
  isLow,
  keyOf,
  type Limit,
  leftShare,
  limitOf,
  type ModelUse,
  providerName,
  type Status,
  totals,
} from "@/lib/ai-usage";
import { cn } from "@/lib/cn";
import { dollars } from "@/lib/resume-reading";

import { count, when } from "../format";
import { HelpTip } from "../help-tip";
import { AI_USAGE_SECTIONS } from "../pages";
import { Panel } from "../panel";
import { Summary } from "../summary";
import { AI_HELP, featureOf } from "./features";

/**
 * The AI Usage page's cards (KAN-439), the layout the user picked on
 * 2026-12-09 from a preview on made-up numbers: the summary card, then
 * (in ./view.tsx) the calls per day, the features, the models and the
 * accounts, each the page's width.
 *
 * The tables draw with the Tracker's header and cell type (applications/
 * list.tsx) on the site's own table parts, as the Accounts table does, and
 * scroll inside their card on a narrow screen (`min-w-280`) rather than
 * crush their columns. Only the cards and the summary's numbers have a
 * "?": a column's own name says what it holds (the user's call).
 */

const TH = cn("px-4", TEXT.columnHeader);
const TD = cn("px-4 py-3", TEXT.tableCell);
const NUMBER = cn(TD, "text-right tabular-nums");

/** A header cell, right-aligned for a number column. */
function Head({ label, numeric }: { label: string; numeric?: boolean }) {
  return <TableHead className={cn(TH, numeric && "text-right")}>{label}</TableHead>;
}

/** A feature's icon in its colour, the key to its bars in the chart. */
function Mark({ Icon, color }: { Icon: ComponentType<{ className?: string }>; color: string }) {
  return (
    <span className="inline-flex shrink-0" style={{ color }}>
      <Icon className="size-4" />
    </span>
  );
}

/** The page's summary card: its answer, then the period's calls, tokens and cost, and today's Resume Upload pool. */
export function Now({ status, usage }: { status: Status; usage: AiUsage }) {
  const sums = totals(usage);
  const { upload } = usage;
  return (
    <Summary
      id={AI_USAGE_SECTIONS.status.id}
      level={status.level}
      title={status.title}
      reason={status.reason}
      figures={
        status.level === "none"
          ? undefined
          : [
              {
                label: "AI Calls",
                value: count(sums.calls),
                Icon: SparkleIcon,
                help: AI_HELP.calls,
              },
              {
                label: "Tokens",
                value: compact(sums.tokens),
                Icon: CoinsIcon,
                help: AI_HELP.tokens,
              },
              {
                label: "Cost on a Paid Plan",
                value: sums.cost === null ? "–" : dollars(sums.cost),
                Icon: CurrencyDollarIcon,
                help: AI_HELP.cost,
              },
              {
                label: "Resume Upload Today",
                value: count(upload.today),
                unit: `of ${count(upload.pool)}`,
                Icon: FileArrowUpIcon,
                // A used-up pool is the page's one failure: no upload gets an AI reading.
                danger: upload.pool > 0 && upload.today >= upload.pool,
                help: AI_HELP.uploadToday,
              },
            ]
      }
    />
  );
}

/** Every feature over the period, the four a student can use always and any other the period called. */
export function Features({ usage }: { usage: AiUsage }) {
  return (
    <Panel section={AI_USAGE_SECTIONS.features} help={AI_HELP.features} bodyClassName="p-0">
      <Table className="min-w-280 table-fixed">
        <colgroup>
          <col />
          <col className="w-28" />
          <col className="w-28" />
          <col className="w-44" />
          <col className="w-64" />
          <col className="w-44" />
        </colgroup>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <Head label="Feature" />
            <Head label="Calls" numeric />
            <Head label="Tokens" numeric />
            <Head label="Cost on a Paid Plan" numeric />
            <Head label="Models" />
            <Head label="Limit" />
          </TableRow>
        </TableHeader>
        <TableBody>
          {featureRows(usage).map((row) => {
            const f = featureOf(row.key);
            return (
              <TableRow key={row.key} className="border-border-subtle">
                <TableCell className={TD}>
                  <span className="flex items-center gap-2.5">
                    <Mark Icon={f.Icon} color={f.color} />
                    <span className="font-semibold">{f.name}</span>
                    <HelpTip about={f.name} text={f.help} />
                    {f.note && (
                      <Badge variant="tag" tone="inert">
                        {f.note}
                      </Badge>
                    )}
                  </span>
                </TableCell>
                <TableCell className={NUMBER}>{count(row.calls)}</TableCell>
                <TableCell className={NUMBER}>
                  {compact(row.input_tokens + row.output_tokens)}
                </TableCell>
                <TableCell className={NUMBER}>
                  {row.cost === null ? "–" : dollars(row.cost)}
                </TableCell>
                <TableCell className={cn(TD, "[overflow-wrap:anywhere] whitespace-normal")}>
                  {row.models.length > 0 ? (
                    row.models.join(", ")
                  ) : (
                    <span className="text-ink-meta">–</span>
                  )}
                </TableCell>
                <TableCell className={TD}>{limitOf(row.key, usage)}</TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </Panel>
  );
}

/**
 * A model's limits now, one line each: what is left, and, for a limit by
 * the day, when it is full again. A minute's limit says no time: it is full
 * again within the minute. The number turns amber with a fifth or less of
 * a day's limit left and red at none, as the status does (`isLow`).
 */
function Limits({ limits }: { limits: Limit[] }) {
  if (limits.length === 0) return <span className="text-ink-meta">Not known</span>;
  const read = limits.find((l) => l.read_at)?.read_at;
  return (
    <div className="flex flex-col gap-1.5">
      {limits.map((l) => (
        <div key={`${l.unit}:${l.per}`}>
          <p>
            <span
              className={cn(
                "font-semibold tabular-nums",
                isLow(l) ? (leftShare(l) === 0 ? "text-danger" : "text-warning") : "text-ink",
              )}
            >
              {count(l.left)}
            </span>{" "}
            of {count(l.limit)} {l.unit}
            {l.per && ` a ${l.per}`}
          </p>
          {l.full_at && l.per !== "minute" && (
            <p className="text-note text-ink-meta">Full again {when(l.full_at)}</p>
          )}
        </div>
      ))}
      {read && <p className="text-note text-ink-meta">As of {when(read)}</p>}
    </div>
  );
}

/** Each model the period called: who serves it, what called it, and its limits now. */
export function Models({ usage }: { usage: AiUsage }) {
  return (
    <Panel section={AI_USAGE_SECTIONS.models} help={AI_HELP.models} bodyClassName="p-0">
      {usage.models.length === 0 ? (
        <p className="text-body text-ink-muted p-5">No model was called in this period.</p>
      ) : (
        <Table className="min-w-280 table-fixed">
          <colgroup>
            <col />
            <col className="w-60" />
            <col className="w-24" />
            <col className="w-24" />
            <col className="w-72" />
            <col className="w-36" />
          </colgroup>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <Head label="Model" />
              <Head label="Features" />
              <Head label="Calls" numeric />
              <Head label="Tokens" numeric />
              <Head label="Limits Now" />
              <Head label="Refused Today" numeric />
            </TableRow>
          </TableHeader>
          <TableBody>
            {usage.models.map((m) => (
              <ModelRow key={`${m.provider}:${m.model}`} model={m} />
            ))}
          </TableBody>
        </Table>
      )}
    </Panel>
  );
}

function ModelRow({ model: m }: { model: ModelUse }) {
  const top = cn(TD, "align-top");
  return (
    <TableRow className="border-border-subtle">
      <TableCell className={cn(top, "[overflow-wrap:anywhere] whitespace-normal")}>
        <p className="font-semibold">{m.model}</p>
        <p className="text-note text-ink-meta">{providerName(m.provider)}</p>
      </TableCell>
      <TableCell className={cn(top, "whitespace-normal")}>
        <ul className="flex flex-col gap-1">
          {m.features.map((feature) => {
            const f = featureOf(keyOf(feature));
            return (
              <li key={f.key} className="flex items-center gap-2">
                <Mark Icon={f.Icon} color={f.color} />
                {f.name}
              </li>
            );
          })}
        </ul>
      </TableCell>
      <TableCell className={cn(NUMBER, "align-top")}>{count(m.calls)}</TableCell>
      <TableCell className={cn(NUMBER, "align-top")}>
        {compact(m.input_tokens + m.output_tokens)}
      </TableCell>
      <TableCell className={cn(top, "whitespace-normal")}>
        <Limits limits={m.limits} />
      </TableCell>
      <TableCell className={cn(NUMBER, "align-top")}>
        <p className={cn(m.refused_today > 0 && "text-warning font-semibold")}>
          {count(m.refused_today)}
        </p>
        {m.refused_today > 0 && m.refused_at && (
          <p className="text-note text-ink-meta">Last {when(m.refused_at)}</p>
        )}
      </TableCell>
    </TableRow>
  );
}
