"use client";

import type { ComponentType } from "react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";

import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/shadcn/chart";
import { useIsMobile } from "@/components/shadcn/hooks/use-mobile";
import { compact } from "@/lib/ai-usage";
import { dayLabel } from "@/lib/scrape-status";

import { count } from "./format";
import type { AdminSection } from "./pages";
import { Panel } from "./panel";

/** One stacked series: its key, its name, its CSS colour and its mark. */
export type ChartSeries = {
  key: string;
  label: string;
  color: string;
  Icon?: ComponentType<{ className?: string }>;
};

const WEEKDAY = new Intl.DateTimeFormat("en-US", { weekday: "short", timeZone: "UTC" });
const LONG_DAY = new Intl.DateTimeFormat("en-US", {
  weekday: "short",
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});
const at = (date: string) => Date.parse(`${date}T00:00:00Z`);

/**
 * An admin card's count per day, stacked by series, on the site's own
 * chart: shadcn's `ChartContainer` over recharts, as the company
 * Applications chart draws (app/company/trend.tsx), with its axes, its
 * grid and its white tooltip card (KAN-439, 2026-12-09, the user's ask:
 * the HTML columns of `DayColumns` did not read as a real chart, and
 * their dark one-line tip was hard to read).
 *
 * The tooltip lists every series that day, its mark, name and count, under
 * the day and its total; the legend under the plot names each series by
 * its mark in its colour, so no colour stands alone. Day ticks thin to
 * about seven (four on a phone), as trend.tsx's do; the legend keeps the
 * series' own order (recharts sorts it A to Z unless told not to). No entry animation:
 * recharts grows bars from nothing, and a dashboard should read the moment
 * it paints. The chart is drawn for the eye (`accessibilityLayer` off, as in
 * trend.tsx); a screen reader gets the caption.
 */
export function DayChart({
  section,
  help,
  dates,
  series,
  values,
  unit,
  caption,
  note = "Days in UTC",
  className,
}: {
  section: AdminSection;
  help?: string;
  dates: string[];
  series: readonly ChartSeries[];
  /** Each day's counts, in the order of `series`. */
  values: Record<string, number[]>;
  /** The counted thing, plural, for the tooltip's total: "calls". */
  unit: string;
  caption: string;
  note?: string;
  className?: string;
}) {
  const ticks = useIsMobile() ? 4 : 7;
  const rows = dates.map((date) => ({
    date,
    ...Object.fromEntries(series.map((s, i) => [s.key, values[date]?.[i] ?? 0])),
  }));
  const config: ChartConfig = Object.fromEntries(
    series.map(({ key, label, color, Icon }) => [
      key,
      {
        label,
        color,
        // The legend and the tooltip draw a series' icon in place of its
        // colour dot; drawn in the series' colour, it is the key to the bars.
        icon: Icon
          ? () => (
              <span className="inline-flex shrink-0" style={{ color }}>
                <Icon className="size-3.5" />
              </span>
            )
          : undefined,
      },
    ]),
  );

  return (
    <Panel
      section={section}
      help={help}
      className={className}
      action={<span className="text-note text-ink-meta">{note}</span>}
    >
      <p className="sr-only">{caption}</p>
      <ChartContainer config={config} className="aspect-auto h-60 w-full">
        <BarChart
          accessibilityLayer={false}
          data={rows}
          margin={{ left: 0, right: 8, top: 8, bottom: 0 }}
          barCategoryGap={dates.length > 45 ? 1 : "18%"}
        >
          <CartesianGrid vertical={false} className="stroke-border-subtle" />
          <XAxis
            dataKey="date"
            tickLine={false}
            axisLine={false}
            tickMargin={10}
            minTickGap={16}
            interval={Math.max(0, Math.ceil(dates.length / ticks) - 1)}
            tickFormatter={(date: string) =>
              dates.length <= 7 ? WEEKDAY.format(at(date)) : dayLabel(date)
            }
          />
          <YAxis
            width={36}
            tickLine={false}
            axisLine={false}
            allowDecimals={false}
            tickCount={5}
            tickFormatter={(n: number) => compact(n)}
          />
          <ChartTooltip
            cursor={{ className: "fill-hover" }}
            content={
              <ChartTooltipContent
                // A gap between each name and its count: "Job Posting Keywords"
                // ran into its number.
                className="bg-panel border-border-subtle min-w-52 gap-2 px-3 py-2.5 [&_.justify-between]:gap-6"
                labelFormatter={(_, payload) => {
                  const day = payload?.[0]?.payload as Record<string, number> & { date: string };
                  const total = series.reduce((sum, s) => sum + (day?.[s.key] ?? 0), 0);
                  return (
                    <span className="flex items-baseline justify-between gap-4">
                      <span className="text-ink">{LONG_DAY.format(at(day.date))}</span>
                      <span className="text-ink-meta font-normal tabular-nums">
                        {count(total)} {unit}
                      </span>
                    </span>
                  );
                }}
              />
            }
          />
          <ChartLegend
            itemSorter={null}
            content={
              // Wraps whole names: on a phone the four squeezed into one row
              // and broke "Job Posting Keywords" over three lines.
              <ChartLegendContent className="text-ink-muted flex-wrap gap-x-5 gap-y-2 pt-4 [&>div]:whitespace-nowrap" />
            }
          />
          {series.map((s, i) => (
            <Bar
              key={s.key}
              dataKey={s.key}
              stackId="days"
              fill={`var(--color-${s.key})`}
              maxBarSize={28}
              radius={i === series.length - 1 ? [3, 3, 0, 0] : 0}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </ChartContainer>
    </Panel>
  );
}
