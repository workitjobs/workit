"use client";

import { CheckIcon } from "@phosphor-icons/react/ssr";
import { useRef } from "react";

import { EXTENSION_INSTALL_URL } from "@/lib/autofill-extension";
import { cn } from "@/lib/cn";

import { BUTTON_SHAPE, BUTTON_SIZES } from "../buttons";
import { AutoApplyAnimation } from "../features/animations";
import { FeatureMotion } from "../features/feature-stage";
import { Fit } from "../fit";
import { CONTAINER, PICTURE_FIRST, StudioBox, studioGround, TYPE } from "../layout-parts";
import { ChromeMark } from "./brand-marks";

/** Each true of the version the Chrome Web Store serves, not only of main:
 *  1.0.1 on 2026-12-24 (it fills several at once; the hiring systems are
 *  its manifest's). Never the count: "five" read as a limit (the user's
 *  call, features/content/auto-apply.ts). */
const POINTS = [
  "Fills several applications at once",
  "Greenhouse, Lever, Ashby, Workday and more",
  "Windows or Mac, with nothing else to install",
];

/**
 * The Download page's section for WorkIt's Chrome extension (the user's
 * ask, 2026-12-24): what it does, seen filling a form, and Add to Chrome,
 * which opens its Chrome Web Store page in a new tab. It took the place of
 * a grey band whose button went to sign-up: a plain box that sold nothing.
 * It needs no sign-up first, since a new install opens /extension-setup,
 * which starts with the account.
 *
 * The scene is the Auto Apply page's own, the extension at work in a
 * browser until the student clicks Submit, here on WorkIt's violet (gold
 * is that page's colour, never this one's) and with a saved answer in the
 * written question, since the extension drafts none. A client component for the
 * store's address, which a server page can't read from a client module.
 */
export function ExtensionSection({ id }: { id: string }) {
  const box = useRef<HTMLDivElement>(null);
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={CONTAINER}>
      <div
        className={cn(
          "border-border-subtle grid items-center gap-10 border-t py-16 sm:py-20 lg:py-32",
          PICTURE_FIRST,
        )}
      >
        <div className="lg:order-last">
          <h2 id={`${id}-title`} className={cn(TYPE.product, "text-ink")}>
            Auto Apply, right inside Chrome
          </h2>
          <p className={cn(TYPE.lead, "text-ink-muted mt-5")}>
            The WorkIt extension fills in each application on the company&apos;s own site. You check
            it and press Submit.
          </p>
          <ul className="mt-6 grid gap-3">
            {POINTS.map((point) => (
              <li key={point} className="text-ink-muted flex gap-3">
                <span
                  aria-hidden="true"
                  className="bg-brand mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full text-white"
                >
                  <CheckIcon className="size-3" weight="bold" />
                </span>
                {point}
              </li>
            ))}
          </ul>
          <a
            href={EXTENSION_INSTALL_URL}
            target="_blank"
            rel="noopener noreferrer"
            className={cn(
              "primary-btn mt-8 w-full max-w-72 sm:w-auto",
              BUTTON_SHAPE,
              BUTTON_SIZES.lg,
            )}
          >
            <ChromeMark className="size-5" />
            Add to Chrome
            <span className="sr-only"> (opens the Chrome Web Store in a new tab)</span>
          </a>
          <p className="text-ink-meta mt-3 text-sm">Free with your WorkIt account.</p>
        </div>
        <StudioBox
          ref={box}
          ground={studioGround({ glow: "var(--color-brand)" })}
          className="flex aspect-square items-center justify-center p-4 sm:aspect-[6/5] sm:p-6"
        >
          <FeatureMotion>
            <Fit box={box}>
              <AutoApplyAnimation accent="bg-brand" savedAnswer />
            </Fit>
          </FeatureMotion>
        </StudioBox>
      </div>
    </section>
  );
}
