import type { Metadata } from "next";

/** The production site's origin: the root layout's `metadataBase`, and the
 *  host the sitemap and robots.txt name (KAN-1112). */
export const SITE_URL = "https://workitjobs.ai";

/**
 * The card a link to WorkIt unfurls into, in iMessage, Slack, LinkedIn and the
 * like. A plain file in `public/`, not a generated `opengraph-image`: it is
 * served as a static asset, so a crawler gets it without the Worker or the
 * proxy, and it needs no image rendering on Cloudflare.
 */
export const SHARE_IMAGE = {
  url: "/og-image.jpg",
  width: 2400,
  height: 1260,
  alt: "WorkIt: Stop filling out applications by hand.",
};

/** Set on the root layout, and spread by any page that sets its own
 * `openGraph`: Next replaces the parent's object whole, so a page that sets
 * only a title there loses the image. */
export const SHARE_DEFAULTS = {
  type: "website" as const,
  siteName: "WorkIt",
  images: [SHARE_IMAGE],
};

/**
 * A public page's search and share metadata (KAN-1112): its title, its
 * description, its canonical address, and a share card that carries both
 * beside the image. Next replaces a parent's `openGraph` and `twitter`
 * whole, so the card spreads SHARE_DEFAULTS here. The card's title adds the
 * brand itself, since the title template only reaches `<title>`.
 */
export function publicPageMetadata({
  title,
  description,
  path,
}: {
  title: string;
  description: string;
  path: string;
}): Metadata {
  const shareTitle = `${title} · WorkIt`;
  return {
    title,
    description,
    alternates: { canonical: path },
    openGraph: { ...SHARE_DEFAULTS, url: path, title: shareTitle, description },
    twitter: {
      card: "summary_large_image",
      title: shareTitle,
      description,
      images: [SHARE_IMAGE],
    },
  };
}
