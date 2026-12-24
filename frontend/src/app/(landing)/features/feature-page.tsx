import { CheckIcon } from "@phosphor-icons/react/ssr";
import Link from "next/link";

import { DESKTOP_DOWNLOAD_URL, DESKTOP_PAGE } from "@/lib/auto-apply-desktop";
import { cn } from "@/lib/cn";

import { ClosingCta } from "../closing-cta";
import { FaqList } from "../faq-list";
import {
  CONTAINER,
  HERO_PILL,
  PANEL,
  PANEL_INSET,
  SectionHeading,
  StudioBox,
  TYPE,
} from "../layout-parts";
import { EmailSignUpLink, SocialSignUpButton } from "../social-sign-up";
import { backdrop, deepDiveAnchor, featurePages, type Feature } from "./catalog";
import { featureContent } from "./content";
import { FeatureIcon } from "./feature-icon";
import { DeepDiveStage, FeatureMotion, FeatureStage } from "./feature-stage";
import type { FeatureSection } from "./types";

/**
 * The one template every feature page draws with, from its entry in
 * catalog.ts (name, icon, colour) and its own file in content/ (the copy
 * and visuals). Top to bottom: the hero and the feature's animation from
 * the home tour, the deep dives, the feature on WorkIt for Mac where the
 * page has one (`onMac`), How it works, the other feature pages, the FAQ
 * and a closing call to action. Every visual sits on the feature's
 * own ground, the tour's backdrop in its colour.
 */
export function FeaturePage({ feature }: { feature: Feature }) {
  const content = featureContent[feature.slug];
  const ground = backdrop(feature);
  const Animation = content.animation;
  const steps = content.howItWorks.steps;
  const onMac = content.onMac;
  const MacScene = onMac?.scene;

  return (
    <FeatureMotion>
      <main id="main" className="flex-1">
        <section className={PANEL_INSET}>
          <div className={cn(PANEL, "overflow-hidden")} style={{ background: ground }}>
            <div className={cn(CONTAINER, "pt-16 text-center sm:pt-20 lg:pt-24")}>
              <p className={cn(HERO_PILL, "py-1 pl-1")}>
                <FeatureIcon feature={feature} className="rounded-full" />
                {feature.name}
              </p>
              <h1 className={cn(TYPE.display, "text-ink mx-auto mt-6 max-w-4xl")}>
                {content.hero.title}
              </h1>
              <p className={cn(TYPE.lead, "text-ink-muted mx-auto mt-6 max-w-2xl")}>
                {content.hero.subtitle}
              </p>
              <SignUpButtons className="mt-8" />
            </div>

            <div className="mx-auto mt-10 max-w-5xl px-2 pb-2 sm:mt-14 sm:px-6 sm:pb-6">
              <div className="rounded-[1.5rem] bg-white/30 ring-1 ring-white/60 lg:rounded-[2rem]">
                <FeatureStage>
                  <Animation />
                </FeatureStage>
              </div>
            </div>
          </div>
        </section>

        <section className="py-20 sm:py-28">
          <div className={cn(CONTAINER, "grid gap-20 sm:gap-28")}>
            {content.sections.map((section, i) => (
              <DeepDive
                key={section.title}
                section={section}
                feature={feature}
                ground={ground}
                flip={i % 2 === 1}
              />
            ))}
          </div>
        </section>

        {onMac && MacScene && (
          <section className="pb-20 sm:pb-28">
            <div className={CONTAINER}>
              <SectionHeading title={onMac.title} subtitle={onMac.body} />
              <StudioBox
                ground={ground}
                className="mt-12 flex min-h-[22rem] items-center justify-center px-3 py-10 sm:mt-16 sm:min-h-[28rem] sm:px-8"
              >
                <MacScene />
              </StudioBox>
              {/* The Download page offers the app, or says it is coming
                  while there is no build (lib/auto-apply-desktop.ts). */}
              <p className="mt-8 text-center">
                <Link
                  href={DESKTOP_PAGE}
                  className="group text-ink inline-flex items-center gap-1.5 font-medium"
                >
                  {DESKTOP_DOWNLOAD_URL
                    ? "Download the WorkIt app"
                    : "The WorkIt app is coming soon"}
                  <span
                    aria-hidden="true"
                    className="transition-transform duration-200 group-hover:translate-x-0.5"
                  >
                    →
                  </span>
                </Link>
              </p>
            </div>
          </section>
        )}

        <section className={PANEL_INSET}>
          <div className={cn(PANEL, "bg-surface py-20 sm:py-28")}>
            <div className={CONTAINER}>
              <SectionHeading title={content.howItWorks.title} />
              <ol
                className={cn(
                  "mt-12 grid gap-3 sm:mt-16 sm:grid-cols-2",
                  steps.length === 4 ? "lg:grid-cols-4" : "lg:grid-cols-3",
                )}
              >
                {steps.map((step, i) => (
                  <li key={step.title} className="surface-card rounded-2xl p-6">
                    <span
                      aria-hidden="true"
                      className="flex size-8 items-center justify-center rounded-full text-sm font-semibold tabular-nums"
                      style={{ background: feature.onGlow.fill, color: feature.onGlow.ink }}
                    >
                      {i + 1}
                    </span>
                    <h3 className="text-ink mt-5 text-lg font-semibold">{step.title}</h3>
                    <p className="text-ink-meta mt-1.5 text-sm/6">{step.body}</p>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        <section className="py-20 sm:py-28">
          <div className={CONTAINER}>
            <SectionHeading title="One app for the whole search" />
            <ul className="mt-12 grid gap-3 sm:mt-16 md:grid-cols-3">
              {featurePages
                .filter((page) => page.slug !== feature.slug)
                .map((page) => (
                  <li key={page.slug}>
                    <Link
                      href={page.href}
                      className="group ease-glide surface-card flex h-full flex-col rounded-2xl p-6 transition-[translate] duration-200 hover:-translate-y-0.5 active:translate-y-0"
                    >
                      <FeatureIcon feature={page} size="md" />
                      <h3 className="text-ink mt-4 font-semibold">{page.name}</h3>
                      <p className="text-ink-meta mt-1 text-sm/6">
                        {featureContent[page.slug].line}
                      </p>
                      <span className="text-ink mt-auto inline-flex items-center gap-1.5 pt-5 text-sm font-medium">
                        Learn more
                        <span
                          aria-hidden="true"
                          className="transition-transform duration-200 group-hover:translate-x-0.5"
                        >
                          →
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
            </ul>
          </div>
        </section>

        <section className="pb-20 sm:pb-28">
          <div className={CONTAINER}>
            <SectionHeading title="Questions, answered" />
            <FaqList items={content.faqs} className="mt-12" />
          </div>
        </section>

        <ClosingCta title={content.cta.title} subtitle={content.cta.subtitle} background={ground} />
      </main>
    </FeatureMotion>
  );
}

/** A deep dive: the text on one side, the visual slot on the other. */
function DeepDive({
  section,
  feature,
  ground,
  flip,
}: {
  section: FeatureSection;
  feature: Feature;
  ground: string;
  flip: boolean;
}) {
  const Visual = section.visual;
  return (
    // Its anchor, which the home page's product rows link to.
    <div
      id={deepDiveAnchor(section.title)}
      className="grid items-center gap-8 lg:grid-cols-2 lg:gap-16"
    >
      <div className={cn(flip && "lg:order-last")}>
        <SectionHeading align="left" title={section.title} subtitle={section.body} />
        {section.points && (
          <ul className="mt-6 grid gap-3">
            {section.points.map((point) => (
              <li key={point} className="text-ink-muted flex gap-3">
                <span
                  aria-hidden="true"
                  className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full"
                  style={{ background: feature.onGlow.fill, color: feature.onGlow.ink }}
                >
                  <CheckIcon aria-hidden className="size-3" weight="bold" />
                </span>
                {point}
              </li>
            ))}
          </ul>
        )}
      </div>
      <DeepDiveStage background={ground}>
        <Visual />
      </DeepDiveStage>
    </div>
  );
}

/** The hero's sign-up pair, the same as the home page's. */
function SignUpButtons({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "flex flex-col flex-wrap items-center justify-center gap-3 sm:flex-row",
        className,
      )}
    >
      <SocialSignUpButton provider="google" />
      <SocialSignUpButton provider="linkedin_oidc" />
      <div className="w-full text-center sm:basis-full">
        <EmailSignUpLink />
      </div>
    </div>
  );
}
