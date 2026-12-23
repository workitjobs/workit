import type { Metadata } from "next";

/** The production site's origin: the root layout's `metadataBase`, and the
 *  host the sitemap and robots.txt name (KAN-1112). */
export const SITE_URL = "https://workitjobs.ai";

/**
 * The card a link to WorkIt unfurls into, in iMessage, Slack, LinkedIn and the
 * like. A plain file in `public/`, not a generated `opengraph-image`: it is
 * served as a static asset, so a crawler gets it without the Worker or the
 * proxy, and it needs no image rendering on Cloudflare.
 *
 * Raise `v` each time the picture is replaced: chat apps keep a picture by
 * its address, so under the old address they go on showing the old one.
 */
export const SHARE_IMAGE = {
  url: "/og-image.jpg?v=2",
  width: 2400,
  height: 1260,
  alt: "WorkIt: Your whole job search, in one place.",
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
 * brand itself, since the title template only reaches `<title>`. A title
 * that names WorkIt already ("Download WorkIt for Mac") takes no brand
 * after it, in the tab or on the card.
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
  const named = title.includes("WorkIt");
  const shareTitle = named ? title : `${title} · WorkIt`;
  return {
    title: named ? { absolute: title } : title,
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
