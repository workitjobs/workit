"use client";

import { DayChart } from "../day-chart";
import type { AdminSection } from "../pages";
import { featureOf } from "./features";

/**
 * AI Calls per Day: one stacked bar a day, a series per feature. A client
 * part of its own because the series carry their icons, which a server page
 * cannot hand to a client one as props: the page passes the features' keys
 * (`featureKeys`) and this file looks each one up.
 */
export function CallsChart({
  section,
  help,
  keys,
  dates,
  values,
  caption,
}: {
  section: AdminSection;
  help?: string;
  keys: string[];
  dates: string[];
  /** Each day's calls, in the order of `keys`. */
  values: Record<string, number[]>;
  caption: string;
}) {
  const series = keys.map((key) => {
    const { name, color, Icon } = featureOf(key);
    return { key, label: name, color, Icon };
  });
  return (
    <DayChart
      section={section}
      help={help}
      dates={dates}
      series={series}
      values={values}
      unit="calls"
      caption={caption}
    />
  );
}
