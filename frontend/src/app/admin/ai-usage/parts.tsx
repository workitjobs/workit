import { CoinsIcon, CurrencyDollarIcon, FileArrowUpIcon } from "@phosphor-icons/react/ssr";
import type { CSSProperties, ReactNode } from "react";

import { CompanyLogo } from "@/components/company-logo";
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
  limitBy,
  limitOf,
  limitsReadAt,
  modelName,
  type ModelUse,
  paidCost,
  providerName,
  providerSite,
  type Status,
  totals,
} from "@/lib/ai-usage";
import { cn } from "@/lib/cn";
import { brandfetchLogo } from "@/lib/job-logo";

import { count, whenET } from "../format";
import { HoverNote } from "../help-tip";
import { AI_USAGE_SECTIONS } from "../pages";
import { Panel } from "../panel";
import { Summary } from "../summary";
import { AI_HELP, featureOf } from "./features";

/**
 * The AI Usage page's cards (KAN-439), the layout the user picked on
 * 2026-12-09 from a preview on made-up numbers: the summary card, then
 * (in ./view.tsx) the calls per day, the features, the models and the
 * accounts, each the page's width. Only the cards and the summary's
 * numbers have a "?": a column's own name says what it holds (the user's
 * call).
 *
 * The Features and Models tables are the look the user picked on
 * 2026-12-11 over cards, from two directions drawn in the page (the first
 * tables were "so much text, no icons"): each row leads with a tile (a
 * feature's icon on its own tint) or the provider's logo, a name over one
 * line, and bars of one width.
 */

// The two tables' layout (2026-12-11, the user's catches: "the column
// spacing between columns is horrible, especially on the first one", "the
// progress bars should always be the same width, some are way too long",
// then which columns to centre):
// - every column is as wide as its widest content, and the spare width is
//   shared equally between the columns (`justify-between`), so no one gap
//   grows alone. They are grids because a table gives spare width to its
//   columns, never to the gaps between them: the names' column took 290 to
//   353px of air, then a bar grew to 620px;
// - each row is a subgrid of the table, so it keeps its full-width border
//   and hover, and the roles keep the table's meaning for a screen reader,
//   which older WebKit drops from a table drawn as a grid (Safari 16.4, the
//   floor, has subgrid);
// - every bar is `BAR` wide in both tables at every window width, so two
//   bars compare by their fill alone;
// - every cell starts on the row's first line, 18px (`LINE`), so a row
//   reads across;
// - numbers are right-aligned, so their digits line up, and text is left;
//   only a column of icons alone is centred (Models' Features), so one to
//   three tiles read as one group under their header. A header much wider
//   than its values looks off-centre over them, so a column's name is
//   about as wide as its values ("Paid Cost", Resume Reading's name).
const SUB = "grid grid-cols-subgrid col-span-full";
const TH = cn("h-auto px-4 py-3", TEXT.columnHeader);
const TD = cn("px-4 py-3.5", TEXT.tableCell);
const NUMBER = cn(TD, "text-right tabular-nums");
const ROW = cn(SUB, "border-border-subtle");
const LINE = "leading-4.5";
const BAR = "w-32";
/** The widest compact number, "773.5K" at 12px, so a bar after it starts at one place in every row. */
const SLOT = "w-11";

/** A table whose columns hug their content, the spare width shared between them. */
function GridTable({
  columns,
  head,
  children,
}: {
  columns: number;
  head: ReactNode;
  children: ReactNode;
}) {
  return (
    <Table
      role="table"
      className="grid min-w-max justify-between"
      style={{ gridTemplateColumns: `repeat(${columns}, auto)` }}
    >
      <TableHeader role="rowgroup" className={SUB}>
        <TableRow role="row" className={cn(ROW, "hover:bg-transparent")}>
          {head}
        </TableRow>
      </TableHeader>
      <TableBody role="rowgroup" className={SUB}>
        {children}
      </TableBody>
    </Table>
  );
}

const Row = ({ children }: { children: ReactNode }) => (
  <TableRow role="row" className={ROW}>
    {children}
  </TableRow>
);

function Head({ children, align }: { children: ReactNode; align?: "right" | "center" }) {
  return (
    <TableHead
      role="columnheader"
      className={cn(TH, align === "right" && "text-right", align === "center" && "text-center")}
    >
      {children}
    </TableHead>
  );
}

const Cell = ({ children, numeric }: { children: ReactNode; numeric?: boolean }) => (
  <TableCell role="cell" className={numeric ? NUMBER : TD}>
    {children}
  </TableCell>
);

/** A value on the row's first line. */
const Line = ({ children }: { children: ReactNode }) => (
  <span className={cn("block", LINE)}>{children}</span>
);

/** A zero or a missing value, in the meta grey. */
const Faint = ({ children }: { children: ReactNode }) => (
  <span className="text-ink-meta">{children}</span>
);

/** A feature's colour as a tile: a faint fill and edge of it under its icon. The edge keeps a grey tile in sight on a row under the pointer, whose grey is the tile's. */
const tint = (color: string): CSSProperties => ({
  background: `color-mix(in oklab, ${color} 12%, white)`,
  boxShadow: `inset 0 0 0 1px color-mix(in oklab, ${color} 22%, transparent)`,
  color,
});

/** A feature's icon on a tile in its own tint: 32px leading a row, 26px in a row of them. */
function FeatureTile({ k, small }: { k: string; small?: boolean }) {
  const f = featureOf(k);
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-lg",
        small ? "size-6.5" : "size-8",
      )}
      style={tint(f.color)}
    >
      <f.Icon className={small ? "size-3.5" : "size-4"} />
    </span>
  );
}

/** A feature's tile, name and one line. Its tile says the feature in full on hover. */
function FeatureName({ k }: { k: string }) {
  const f = featureOf(k);
  return (
    <span className="flex items-start gap-3">
      <HoverNote title={f.name} text={f.help} label={`About ${f.name}`} className="rounded-lg">
        <FeatureTile k={k} />
      </HoverNote>
      <span>
        {/* Held to the row's 18px line: the 20px badge beside the name moved it down a pixel. */}
        <span className="flex h-4.5 items-center gap-2">
          <span className={TEXT.rowTitle}>{f.name}</span>
          {f.note && (
            <Badge variant="tag" tone="inert">
              {f.note}
            </Badge>
          )}
        </span>
        <span className={cn("block", TEXT.secondaryLine)}>{f.line}</span>
      </span>
    </span>
  );
}

/** A model's provider logo, its name as people say it (its id on hover) and who serves it. */
function ModelName({ m }: { m: ModelUse }) {
  const name = modelName(m.model);
  const title = <span className={cn("block", TEXT.rowTitle)}>{name}</span>;
  return (
    <span className="flex items-start gap-3">
      <CompanyLogo
        name={providerName(m.provider)}
        src={brandfetchLogo(providerSite(m.provider))}
        className="size-8 rounded-lg"
      />
      <span>
        {name === m.model ? (
          title
        ) : (
          <HoverNote title={name} text={m.model} className="rounded-sm">
            {title}
          </HoverNote>
        )}
        <span className={cn("block", TEXT.secondaryLine)}>{providerName(m.provider)}</span>
      </span>
    </span>
  );
}

/** The features that called a model, as tiles, each named on hover. */
function FeatureTiles({ m }: { m: ModelUse }) {
  return (
    // Pulled up and down 4px, so 26px tiles sit on the row's 18px line.
    <span className="-my-1 flex flex-wrap justify-center gap-1.5">
      {m.features.map((feature) => {
        const f = featureOf(keyOf(feature));
        return (
          <HoverNote key={f.key} title={f.name} text={f.line} label={f.name} className="rounded-lg">
            <FeatureTile k={f.key} small />
          </HoverNote>
        );
      })}
    </span>
  );
}

/** A bar of the one width: a share filled in a colour. */
function Bar({ share, color }: { share: number; color: string }) {
  return (
    <span className={cn("bg-well block h-1 shrink-0 overflow-hidden rounded-full", BAR)}>
      <span
        className="block h-full rounded-full"
        style={{ width: `${Math.max(share, 0.02) * 100}%`, background: color }}
      />
    </span>
  );
}

/** A number in its slot, then its bar, on the row's line. */
function NumberBar({ value, share, color }: { value: ReactNode; share: number; color: string }) {
  return (
    <span className={cn("flex items-center gap-3", LINE)}>
      <span className={cn("shrink-0 text-right tabular-nums", SLOT)}>{value}</span>
      <Bar share={share} color={color} />
    </span>
  );
}

/**
 * What is left of a model's limit: the number on the row's line, a bar of
 * what is left (green, amber at a fifth or less of a day's, red at none,
 * as the status reads it, `isLow`), and, for a limit by the day, when it is
 * full again. A minute's limit is full again within the minute.
 */
function LimitMeter({ l }: { l: Limit }) {
  const share = leftShare(l);
  const color = isLow(l)
    ? share === 0
      ? "var(--color-danger)"
      : "var(--color-warning)"
    : "var(--color-positive)";
  return (
    <span className="flex flex-col gap-1.5">
      <Line>
        <span className="font-semibold tabular-nums">{count(l.left)}</span>
        <span className="text-ink-meta"> of {compact(l.limit)} left</span>
      </Line>
      <Bar share={share} color={color} />
      {l.full_at && l.per !== "minute" && (
        <span className={TEXT.meta}>Full again {whenET(l.full_at)}</span>
      )}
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
                label: "Paid Cost",
                value: paidCost(sums.cost),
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
  const rows = featureRows(usage);
  const most = Math.max(...rows.map((r) => r.input_tokens + r.output_tokens), 1);
  return (
    <Panel section={AI_USAGE_SECTIONS.features} help={AI_HELP.features} bodyClassName="p-0">
      <GridTable
        columns={5}
        head={
          <>
            <Head>Feature</Head>
            <Head align="right">Calls</Head>
            {/* Over the numbers, not the numbers and their bars. */}
            <Head>
              <span className={cn("inline-block text-right", SLOT)}>Tokens</span>
            </Head>
            <Head align="right">Paid Cost</Head>
            <Head>Limit a Student</Head>
          </>
        }
      >
        {rows.map((row) => {
          const tokens = row.input_tokens + row.output_tokens;
          const limit = limitOf(row.key, usage);
          return (
            <Row key={row.key}>
              <Cell>
                <FeatureName k={row.key} />
              </Cell>
              <Cell numeric>
                <Line>{row.calls ? count(row.calls) : <Faint>0</Faint>}</Line>
              </Cell>
              <Cell>
                <NumberBar
                  value={tokens ? compact(tokens) : <Faint>0</Faint>}
                  share={tokens / most}
                  color={featureOf(row.key).color}
                />
              </Cell>
              <Cell numeric>
                <Line>{paidCost(row.cost)}</Line>
              </Cell>
              <Cell>
                <Line>{limit ?? <Faint>No limit</Faint>}</Line>
              </Cell>
            </Row>
          );
        })}
      </GridTable>
    </Panel>
  );
}

/** Each model the period called: who serves it, what called it, its limits now and its refusals today. */
export function Models({ usage }: { usage: AiUsage }) {
  const read = limitsReadAt(usage);
  return (
    <Panel
      section={AI_USAGE_SECTIONS.models}
      help={AI_HELP.models}
      bodyClassName="p-0"
      action={read && <span className={TEXT.meta}>Limits as of {whenET(read)}</span>}
    >
      {usage.models.length === 0 ? (
        <p className="text-body text-ink-muted p-5">No model was called in this period.</p>
      ) : (
        <GridTable
          columns={7}
          head={
            <>
              <Head>Model</Head>
              <Head align="center">Features</Head>
              <Head align="right">Calls</Head>
              <Head align="right">Tokens</Head>
              <Head>Requests a Day</Head>
              <Head>Tokens a Minute</Head>
              <Head align="right">Refused Today</Head>
            </>
          }
        >
          {usage.models.map((m) => (
            <ModelRow key={`${m.provider}:${m.model}`} m={m} />
          ))}
        </GridTable>
      )}
    </Panel>
  );
}

function ModelRow({ m }: { m: ModelUse }) {
  const day = limitBy(m, "requests", "day");
  const minute = limitBy(m, "tokens", "minute");
  return (
    <Row>
      <Cell>
        <ModelName m={m} />
      </Cell>
      <Cell>
        <FeatureTiles m={m} />
      </Cell>
      <Cell numeric>
        <Line>{count(m.calls)}</Line>
      </Cell>
      <Cell numeric>
        <Line>{compact(m.input_tokens + m.output_tokens)}</Line>
      </Cell>
      <Cell>
        {/* Gemini sends no limits: its day comes from the API's MODEL_LIMITS, or is not known. */}
        {day ? (
          <LimitMeter l={day} />
        ) : (
          <Line>
            <Faint>Not known</Faint>
          </Line>
        )}
      </Cell>
      <Cell>
        {minute ? (
          <LimitMeter l={minute} />
        ) : (
          <Line>
            <Faint>No limit sent</Faint>
          </Line>
        )}
      </Cell>
      <Cell numeric>
        {m.refused_today > 0 ? (
          <>
            <Line>
              <span className="text-warning font-semibold">{count(m.refused_today)}</span>
            </Line>
            {/* 16px down: the limits' line and bar above their "Full again", so the two times share a line. */}
            {m.refused_at && (
              <span className={cn("mt-4 block", TEXT.meta)}>Last {whenET(m.refused_at)}</span>
            )}
          </>
        ) : (
          <Line>
            <Faint>0</Faint>
          </Line>
        )}
      </Cell>
    </Row>
  );
}
