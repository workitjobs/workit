import Link from "@/components/intent-link";
import type { ComponentProps } from "react";

import { chipClasses, type ChipStyle } from "../../shared-ui/chip.tsx";

// The shared chip (KAN-944, ../../shared-ui/chip.tsx, which WorkIt Auto Apply's window draws too), and here its
// Next.js link: a shared part takes nothing of Next's (../../shared-ui/CLAUDE.md).
export * from "../../shared-ui/chip.tsx";

type ChipLinkProps = ChipStyle & Omit<ComponentProps<typeof Link>, "className">;

/** A chip that goes somewhere: a filter kept in the URL. A link cannot be
 *  aria-pressed, so a pressed one says it is on in words of its own (the
 *  Applications stage chips add a hidden ", filter on"). */
export function ChipLink({ variant, pressed, size, className, ...props }: ChipLinkProps) {
  return <Link className={chipClasses({ variant, pressed, size, className })} {...props} />;
}
