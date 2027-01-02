import { cn } from "@/lib/cn";

/** A page's tabs as the app draws them (shared-ui/tabs.tsx): the small
 *  sliding switch, its first option open. */
export function SwitchTabs({ names }: { names: string[] }) {
  return (
    <div className="bg-ink/5 inset-ring-border-surface grid h-[2.1em] w-fit auto-cols-fr grid-flow-col rounded-full p-[0.13em] inset-ring">
      {names.map((name, i) => (
        <span
          key={name}
          className={cn(
            "flex items-center justify-center rounded-full px-[0.8em] whitespace-nowrap",
            i ? "text-ink-meta" : "bg-white shadow-[0_0.06em_0.3em_rgb(18_26_40/0.14)]",
          )}
        >
          <span className="text-[0.76em] font-medium">{name}</span>
        </span>
      ))}
    </div>
  );
}
