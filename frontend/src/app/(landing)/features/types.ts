import type { ComponentType } from "react";

import type { FaqItem } from "../faq-list";

/**
 * One feature page's copy and visuals, in its own file under `content/`
 * (feature-page.tsx draws every page from one of these). The page's name,
 * icon and colour are its entry in catalog.ts.
 *
 * Every claim here is a claim about the product: keep it true to what the
 * app does today. Auto apply fills up to five applications at once and the
 * student clicks Submit on every one (autofiller_extension/CLAUDE.md), so
 * no page says WorkIt submits, sends or applies.
 */
export type FeatureContent = {
  /** One line under the name in the Features menu and on the other pages'
   *  related-feature cards. Short: the menu gives it about 30 characters
   *  a line, two lines at most. */
  line: string;
  /** The tab title (" · WorkIt" is added) and the search description. */
  meta: { title: string; description: string };
  hero: { title: string; subtitle: string };
  /** The animation shown large under the hero: a client component, drawn
   *  inside the home tour's `MotionConfig` and `Fit` at up to 520px wide.
   *  Import it from `../animations`, never the visual itself, or it loads
   *  on every marketing page. Required: a page never ships a placeholder
   *  panel (KAN-579). */
  animation: ComponentType;
  /** Three or four deep dives, text beside a visual, sides alternating. */
  sections: FeatureSection[];
  /** The feature in the desktop app, after the deep dives:
   *  a centred heading and line over a scene of the app's own window, and
   *  a link to the Download page. Only Auto Apply has one (KAN-1126). Its
   *  claims are the app's, so its words name the app. `scene` is a client
   *  component from `../animations`, as `animation` is. */
  onDesktop?: { title: string; body: string; scene: ComponentType };
  /** "How it works": three or four steps, in order. */
  howItWorks: { title: string; steps: { title: string; body: string }[] };
  faqs: FaqItem[];
  /** The closing call to action, above the sign-up buttons. */
  cta: { title: string; subtitle: string };
};

export type FeatureSection = {
  title: string;
  /** Its mark: the home page's product section draws it beside the title
   *  (product-accordion.tsx), as Calendly's rows carry an icon each. */
  icon: ComponentType<{ className?: string }>;
  body: string;
  /** Up to four short points, each with a tick. */
  points?: string[];
  /** Fills the visual slot: a still scene from `visuals/`, drawn at
   *  `VIGNETTE_W` × `VIGNETTE_H` and scaled to its panel. Required, as the
   *  animation is: no deep dive ships an empty tile. A server component;
   *  a client one would come from `../animations`, as `animation` does. */
  visual: ComponentType;
  /** The picture fills its box, plays and loops (visuals/scene.tsx), rather
   *  than a still scene `Fit` scales into the middle of it. */
  fills?: boolean;
  /** How long its row stays open on the home page, in ms, where the
   *  picture needs longer than the others (product-accordion.tsx). */
  turn?: number;
};
