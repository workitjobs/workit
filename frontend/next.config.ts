import type { NextConfig } from "next";

import { PRICING_LIVE } from "./src/app/(landing)/pricing/live";
import { ICON_WEIGHTS } from "./src/components/icon-weights";

const nextConfig: NextConfig = {
  // CI's frontend job sets this: its typecheck step has just checked the same
  // files, and the build's own check took 18 of its 40 s (KAN-1168). Every
  // other build, the deploy's too, still checks.
  typescript: { ignoreBuildErrors: process.env.TYPES_CHECKED === "true" },
  // Next 16.4 and later match routes strictly, and `next dev` then answered
  // 404 for every page outside (seeker) (/login, /signup, /pricing, /admin):
  // it counts (seeker)/@modal's catch-all against pages of other groups
  // (vercel/next.js#99830). Builds were not affected. Take this out once
  // that is fixed and /login opens in `next dev` without it.
  deprecated: { looseRouteMatching: true },
  // Phosphor's glyphs keep only the weights the app draws (KAN-801): each
  // shipped all six, in the browser's bundle and copied into every route's
  // server chunk that draws it, and the Worker's size is its cold start
  // (CLAUDE.md, Deployment). src/components/icon-weights.ts lists them.
  turbopack: {
    rules: {
      "*.es.js": {
        condition: { path: /@phosphor-icons\/react\/dist\/defs\// },
        loaders: [
          {
            loader: "./scripts/phosphor-weights-loader.cjs",
            options: { keep: ICON_WEIGHTS },
          },
        ],
      },
    },
  },
  // Resumes and profile photos are both capped at 5 MB (resumes.py,
  // services/avatar.py, src/lib/avatar-rules.ts); this must stay above that
  // plus multipart overhead, or Next rejects the upload before the action runs.
  experimental: {
    serverActions: { bodySizeLimit: "6mb" },
    // No `staleTimes`: a signed-in page is never drawn again from the
    // browser's copy (Next's `dynamic` 0). A 30 s copy was tried on
    // 2026-12-03 and taken out the same day: most saves (Experiences, the
    // profile, the queue) clear no page cache, so a return within 30 s drew
    // the page from before the save, and the next save there sent its old
    // fields back over the edit (frontend/CLAUDE.md, "No copy of a page").
  },
  // The Experiences page was /bank until KAN-440: old links and bookmarks land.
  async redirects() {
    return [
      { source: "/bank", destination: "/experiences", permanent: true },
      // The desktop app's page was a rail row of its own (KAN-835), then
      // Auto Apply's Desktop App tab (2026-11-23), and since 2026-12-21 the
      // marketing site's /download is its one download page (KAN-1126).
      // The tab's own redirect is not permanent, since a browser keeps a
      // permanent one and the call may be reversed; a browser that kept the
      // old row's permanent one to the tab follows this one on from there.
      { source: "/auto-apply-desktop", destination: "/download", permanent: true },
      { source: "/auto-apply/desktop", destination: "/download", permanent: false },
      // The redesigned home page was at /new beside the old one until it
      // became the home page (KAN-933, 2026-12-02); links to it were shared.
      { source: "/new", destination: "/", permanent: true },
      { source: "/new/download", destination: "/download", permanent: true },
      // Settings' Job Preferences section went when saved filters replaced
      // it on the Jobs page (KAN-1104, 2026-12-19).
      { source: "/settings/preferences", destination: "/jobs", permanent: true },
      // The Pricing page is hidden for now (KAN-1044, src/app/(landing)/
      // pricing/live.ts). Not permanent: a browser keeps a permanent
      // redirect, and would still skip the page once it is back.
      ...(PRICING_LIVE ? [] : [{ source: "/pricing", destination: "/", permanent: false }]),
    ];
  },
  // Company logos on the Jobs feed, as the scraper found them on each job board's
  // page. The hosts below must match scraper/workit_scraper/logos.py's PATTERN
  // hosts exactly. Object form, because a `*` in `new URL(...)` is not a
  // hostname wildcard.
  images: {
    // No optimizer on Cloudflare (KAN-294): the browser loads each logo from
    // its own host. OpenNext's Cloudflare Images binding bills per unique
    // transformation past 5,000 a month, which a feed of thousands of logos at
    // several widths would outrun, and logos are small already. While this is
    // true, next/image skips its loader, so it neither checks remotePatterns
    // nor applies the SVG settings below; both stay so turning the optimizer
    // back on is one line. Vercel keeps its optimizer until the KAN-296
    // cutover: VERCEL is set in every Vercel build and never in OpenNext's,
    // so there next/image still checks remotePatterns and resizes logos.
    unoptimized: !process.env.VERCEL,
    // Some Ashby boards serve their logo as SVG behind a `.png` URL (Snowflake,
    // Cerebras), which the optimizer otherwise refuses -- the card falls back
    // to initials. Next's documented safeguards: scripts in an SVG cannot run,
    // and opening one directly downloads it rather than rendering a page.
    dangerouslyAllowSVG: true,
    contentDispositionType: "attachment",
    contentSecurityPolicy: "default-src 'self'; script-src 'none'; sandbox;",
    remotePatterns: [
      // Favicons for companies whose board has no logo but names their website.
      { protocol: "https", hostname: "www.google.com", pathname: "/s2/favicons" },
      {
        protocol: "https",
        hostname: "*.cdn.greenhouse.io",
        pathname: "/external_greenhouse_job_boards/logos/**",
      },
      { protocol: "https", hostname: "app.ashbyhq.com", pathname: "/api/images/**" },
      { protocol: "https", hostname: "lever-client-logos.s3.amazonaws.com" },
      { protocol: "https", hostname: "lever-client-logos.s3.us-west-2.amazonaws.com" },
      { protocol: "https", hostname: "lever-client-logos.s3-us-west-2.amazonaws.com" },
      {
        protocol: "https",
        hostname: "workablehr.s3.amazonaws.com",
        pathname: "/uploads/account/logo/**",
      },
      // BambooHR serves logos from images7 and friends, pandabox and the company's
      // own subdomain, as application/octet-stream; the optimizer sniffs the bytes.
      { protocol: "https", hostname: "*.bamboohr.com" },
    ],
  },
};

export default nextConfig;
