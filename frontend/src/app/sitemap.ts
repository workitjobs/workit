import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/share-card";

import { featurePages } from "./(landing)/features/catalog";
import { PRICING_LIVE } from "./(landing)/pricing/live";

/**
 * /sitemap.xml (KAN-1112): the public marketing pages only, the ones that
 * render signed out and are meant for search. The coming-soon placeholders
 * (/blog, /help-center) are left out, since they ask not to be indexed
 * (`comingSoonMetadata`), and so is every page behind sign-in (robots.ts).
 * A feature page joins through `featurePages`, so a hidden one stays out,
 * and /pricing only while `PRICING_LIVE` (next.config.ts redirects it).
 */
export default function sitemap(): MetadataRoute.Sitemap {
  const paths = [
    "/",
    ...(PRICING_LIVE ? ["/pricing"] : []),
    ...featurePages.map((page) => `/features/${page.slug}`),
    "/download",
    "/docs/mcp",
    "/privacy",
    "/terms",
  ];
  return paths.map((path) => ({ url: `${SITE_URL}${path === "/" ? "" : path}` }));
}
