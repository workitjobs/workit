import { cn } from "@/lib/cn";

import { TYPE } from "../layout-parts";
import { DISTROS } from "./linux";

const LINK = "text-landing-brand-700 font-medium underline underline-offset-4";

/** A card for each distro: its numbered steps, each a command to paste or a
 *  link, then how it updates and how to remove it. One click selects a whole
 *  command (`select-all`); a long one wraps, so none hides its end. */
export function LinuxInstalls() {
  return (
    <div className="grid gap-4">
      {DISTROS.map(({ name, steps, updates, remove }) => (
        <div key={name} className="surface-card rounded-2xl p-6">
          <h3 className={cn(TYPE.item, "text-ink")}>{name}</h3>
          <ol className="text-ink-muted mt-3 list-decimal space-y-3 pl-5">
            {steps.map(({ text, command, link }) => (
              <li key={text}>
                {text}{" "}
                {link && (
                  <a href={link.href} className={LINK}>
                    {link.label}
                  </a>
                )}
                {command && <Command>{command}</Command>}
              </li>
            ))}
          </ol>
          <div className="border-border-subtle text-ink-meta mt-5 border-t pt-4 text-sm">
            <p>{updates} To remove the app:</p>
            <Command>{remove}</Command>
          </div>
        </div>
      ))}
    </div>
  );
}

function Command({ children }: { children: string }) {
  return (
    <code className="text-ink mt-1.5 block rounded-lg bg-slate-900/[0.06] px-3 py-2 text-sm break-words select-all">
      {children}
    </code>
  );
}
