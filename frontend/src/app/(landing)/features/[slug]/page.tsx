import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { publicPageMetadata } from "@/lib/share-card";

import { FEATURES, featurePages, isFeatureSlug } from "../catalog";
import { featureContent } from "../content";
import { FeaturePage } from "../feature-page";

/**
 * The pages the site shows (`featurePages`) are built at build time; any other slug is a 404, from the
 * notFound() in the page below. Not `dynamicParams = false`: once these
 * pages are prerendered, that makes an unlisted slug match no route here,
 * and Next falls through to a catch-all. That was the seeker @modal slot's,
 * so a signed-out visitor to /features/typo landed on /login instead of the
 * 404; (landing)/[...catchAll] takes such addresses now (2026-12-24).
 */
export function generateStaticParams() {
  return featurePages.map(({ slug }) => ({ slug }));
}

export async function generateMetadata({
  params,
}: PageProps<"/features/[slug]">): Promise<Metadata> {
  const { slug } = await params;
  if (!isFeatureSlug(slug)) return {};
  const { meta } = featureContent[slug];
  return publicPageMetadata({ ...meta, path: `/features/${slug}` });
}

/** /features/<slug>: one feature page, drawn by FeaturePage from its
 *  content file (features/content/<slug>.ts). */
export default async function FeatureRoute({ params }: PageProps<"/features/[slug]">) {
  const { slug } = await params;
  if (!isFeatureSlug(slug)) notFound();
  return <FeaturePage feature={FEATURES[slug]} />;
}
