import {
  ChatCircleTextIcon,
  ChatsIcon,
  ClockCounterClockwiseIcon,
  CoinsIcon,
  GaugeIcon,
  HandPalmIcon,
  ListMagnifyingGlassIcon,
  MagicWandIcon,
  QuestionIcon,
  UserIcon,
  UsersThreeIcon,
} from "@phosphor-icons/react/ssr";
import type { ComponentType } from "react";

import { SparkleIcon } from "@/components/icons";
import {
  type AiUsage,
  busiestPool,
  compact,
  featureName,
  NEAR,
  perFeature,
  periodTotals,
  poolShare,
  type Status,
  tokensByDay,
  usesByDay,
} from "@/lib/ai-usage";
import { cn } from "@/lib/cn";

import { DayColumns, type Series } from "../day-columns";
import { count } from "../format";
import { AI_USAGE_SECTIONS } from "../pages";
import { Panel, TD, TH } from "../panel";
import { Summary } from "../summary";

/**
 * The AI Usage page's cards (KAN-439), drawn as Resume Reading's are
 * (frontend/CLAUDE.md, Admin pages): the summary card first, then two
 * mirrored rows of a chart beside a card, then the accounts.
 *
 * Colour says a state, never a series alone: a pool's bar is grey with room,
 * amber from 80% and red when used up (no student can use the feature), and
 * the developers' tokens are grey, since they are by design (no cap).
 */

type Glyph = ComponentType<{
  size?: number;
  className?: string;
  weight?: "fill" | "regular";
  "aria-hidden"?: boolean;
}>;

/** One glyph per feature, so the lists scan by shape. */
const FEATURE_ICON: Record<string, Glyph> = {
  scout: ChatCircleTextIcon,
  intake: ChatsIcon,
  tailor: ListMagnifyingGlassIcon,
  parsing: SparkleIcon,
  assistant: MagicWandIcon,
};

const iconOf = (feature: string) => FEATURE_ICON[feature] ?? QuestionIcon;

/**
 * The page's summary card: its answer, then the busiest pool first, since
 * whether students can still use AI today is what the page is opened for.
 * A period with no use draws the line alone, as Resume Reading's does.
 */
export function Now({ status, usage }: { status: Status; usage: AiUsage }) {
  const totals = periodTotals(usage);
  const busiest = busiestPool(usage.features);
  const share = busiest ? poolShare(busiest) : 0;
  const atCap = usage.model_route.at_cap_today;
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
                label: "Busiest Pool Today",
                value: busiest ? `${Math.round(share * 100)}%` : "–",
                unit: busiest ? featureName(busiest.feature) : undefined,
                Icon: GaugeIcon,
                // A used-up pool is the page's one failure: no student can use the feature.
                danger: share >= 1,
              },
              { label: "Feature Uses", value: count(totals.uses), Icon: SparkleIcon },
              {
                label: "Mac App AI",
                value: compact(totals.studentTokens + totals.developerTokens),
                unit: "tokens",
                Icon: CoinsIcon,
              },
              {
                label: "At the Cap Today",
                value: count(atCap),
                unit: atCap === 1 ? "student" : "students",
                Icon: HandPalmIcon,
              },
            ]
      }
      facts={[
        { label: "Daily Pool", value: `${count(usage.daily_pool)} uses`, Icon: UsersThreeIcon },
        {
          label: "Mac App AI Cap",
          value: `${count(usage.model_route.cap)} tokens a student`,
          Icon: UserIcon,
        },
        {
          label: "Feature Uses Kept",
          value: `${usage.features_kept} days`,
          Icon: ClockCounterClockwiseIcon,
        },
      ]}
    />
  );
}

/** The feature cards' note: their days stop at the kept ones when the period is longer. */
const keptNote = (usage: AiUsage, cut: boolean) =>
  cut ? `Last ${usage.features_kept} days, in UTC` : undefined;

/** One series: the card's title names it, so the chart draws no key. */
const USES: readonly Series[] = [{ label: "Feature Uses", swatch: "bg-brand" }];

/** Every feature's uses per day (UTC), one column a day; its tip names each feature's share. */
export function UsesPerDay({
  usage,
  dates,
  cut,
  className,
}: {
  usage: AiUsage;
  /** The days shown, YYYY-MM-DD, oldest first: the period, cut to the kept days. */
  dates: string[];
  /** Whether the period is longer than the days the counts are kept. */
  cut: boolean;
  className?: string;
}) {
  const { totals, features } = usesByDay(usage.feature_days);
  const all = periodTotals(usage).uses;
  return (
    <DayColumns
      section={AI_USAGE_SECTIONS.usesPerDay}
      dates={dates}
      series={USES}
      values={totals}
      says={(_, date) =>
        (features.get(date) ?? [])
          .map((f) => `${featureName(f.feature)} (${count(f.uses)})`)
          .join(", ")
      }
      caption={`${count(all)} feature uses`}
      note={keptNote(usage, cut)}
      plotClassName="min-h-40"
      className={className}
    />
  );
}

/**
 * Each feature's pool today: a glyph, the feature, its uses of its pool and
 * a bar for the share, drawn as Resume Reading's reasons are. The bar is
 * the pool, not the largest row: a pool's room is what an admin reads it
 * for.
 */
export function Pools({ usage, className }: { usage: AiUsage; className?: string }) {
  return (
    <Panel section={AI_USAGE_SECTIONS.pools} className={className} bodyClassName="px-5 py-2">
      <ul>
        {usage.features.map((f) => {
          const Icon = iconOf(f.feature);
          const share = poolShare(f);
          const full = f.pool > 0 && share >= 1;
          return (
            <li key={f.feature} className="border-border-subtle border-b py-2.5 last:border-b-0">
              <div className="flex items-center gap-3">
                <Icon
                  size={18}
                  aria-hidden
                  // A class as well as `size`: the AI mark (SparkleIcon) takes no `size` and drew at 14px.
                  className={cn("size-[18px] shrink-0", full ? "text-danger" : "text-ink-meta")}
                />
                <p className="text-body text-ink min-w-0 flex-1 font-medium">
                  {featureName(f.feature)}
                </p>
                <p className="text-body text-ink-meta tabular-nums">
                  <span className="text-ink">{count(f.today)}</span> of {count(f.pool)}
                </p>
              </div>
              {/* Starts under the label: the glyph's 18px and the row's 12px gap. */}
              <span className="bg-well mt-1.5 ml-[30px] block h-1 overflow-hidden rounded-full">
                <span
                  className={cn(
                    "block h-full rounded-full",
                    full ? "bg-danger" : share >= NEAR ? "bg-warning-fill" : "bg-ink-subtle",
                  )}
                  style={{ width: `${Math.min(share, 1) * 100}%` }}
                />
              </span>
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}

/**
 * Each feature over the period: its uses, the most in one day (to hold
 * against its pool), and a student's cap. Today's pool is in Pools Today,
 * so it is not said again here.
 */
export function Features({
  usage,
  cut,
  className,
}: {
  usage: AiUsage;
  cut: boolean;
  className?: string;
}) {
  const by = perFeature(usage.feature_days);
  const head = cn(TH, "text-right font-normal whitespace-nowrap");
  const cell = cn(TD, "text-right tabular-nums");
  const note = keptNote(usage, cut);
  return (
    <Panel
      section={AI_USAGE_SECTIONS.features}
      className={className}
      bodyClassName="p-0"
      action={note && <span className="text-note text-ink-meta">{note}</span>}
    >
      <div className="overflow-x-auto">
        <table className="text-body w-full border-collapse text-left">
          <thead>
            <tr className="border-border-subtle border-b">
              <th className={cn(TH, "font-normal")}>Feature</th>
              <th className={head}>Uses</th>
              <th className={head}>Peak</th>
              <th className={head}>Cap</th>
            </tr>
          </thead>
          <tbody>
            {usage.features.map((f) => {
              const used = by.get(f.feature);
              return (
                <tr
                  key={f.feature}
                  className="border-border-subtle text-ink border-b last:border-b-0"
                >
                  <td className={cn(TD, "font-medium whitespace-nowrap")}>
                    {featureName(f.feature)}
                  </td>
                  <td className={cell}>{count(used?.uses ?? 0)}</td>
                  <td className={cell}>{used ? count(used.busiest.uses) : "–"}</td>
                  <td className={cell}>{count(f.cap)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-note text-ink-meta border-border-subtle border-t px-5 py-3">
        Peak is the most uses in one day. Cap is the uses one student may make a day.
      </p>
    </Panel>
  );
}

/** Students' tokens in brand under the developers' in grey: a developer has no cap, by design. */
const TOKENS: readonly Series[] = [
  { label: "Students", swatch: "bg-brand" },
  { label: "Developers", swatch: "bg-ink-subtle" },
];

/** WorkIt Auto Apply's Model route: tokens per day (UTC), the students' apart from the developers'. */
export function TokensPerDay({
  usage,
  dates,
  className,
}: {
  usage: AiUsage;
  dates: string[];
  className?: string;
}) {
  const { studentTokens, developerTokens } = periodTotals(usage);
  const calls = new Map(usage.model_route.days.map((d) => [d.day, d.calls]));
  return (
    <DayColumns
      section={AI_USAGE_SECTIONS.tokensPerDay}
      dates={dates}
      series={TOKENS}
      values={tokensByDay(usage.model_route.days)}
      says={([s, d], date) =>
        `${count(s)} tokens by students, ${count(d)} by developers, ${count(calls.get(date) ?? 0)} calls`
      }
      caption={`${count(studentTokens)} tokens by students and ${count(developerTokens)} by developers`}
      plotClassName="min-h-40"
      className={className}
    />
  );
}
