import Link from "@/components/intent-link";

import { Card as SharedCard, type CardProps } from "../../shared-ui/card.tsx";

export type { CardAccent, CardPadding, CardProps, CardTone } from "../../shared-ui/card.tsx";

/**
 * The shared Card (KAN-944, ../../shared-ui/card.tsx, which WorkIt Auto Apply's
 * window draws too), with IntentLink (KAN-1015) as the link a card with `href` renders as:
 * the shared part takes what is Next's as a prop, never an import.
 */
export function Card(props: CardProps) {
  return <SharedCard linkAs={Link} {...props} />;
}
