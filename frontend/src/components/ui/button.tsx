import Link from "@/components/intent-link";
import type { ComponentProps } from "react";

import { buttonClasses, type ButtonStyleProps } from "../../shared-ui/button.tsx";

// The shared Button (KAN-944, ../../shared-ui/button.tsx, which WorkIt Auto Apply's window draws too), and here
// its Next.js link: a shared part takes nothing of Next's (../../shared-ui/CLAUDE.md).
export * from "../../shared-ui/button.tsx";

type ButtonLinkProps = ButtonStyleProps & Omit<ComponentProps<typeof Link>, "className">;

/** A link that looks like a button. Navigation, so it stays an anchor. */
export function ButtonLink({ variant, size, segment, className, ...props }: ButtonLinkProps) {
  return <Link className={buttonClasses({ variant, size, segment, className })} {...props} />;
}
