import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/share-card";

/**
 * Paths search engines must not crawl (KAN-1112): the signed-in app, the
 * admin and company sides, sign-in and onboarding, the API routes and the
 * developer pages. Each needs a session or is a step in a flow, so a crawler
 * would only meet a redirect to /login. A new top-level app route joins this
 * list; a new marketing page needs nothing here, only a line in sitemap.ts.
 */
const PRIVATE_PATHS = [
  "/api/",
  "/admin",
  "/auth/",
  "/login",
  "/signup",
  "/onboarding",
  "/connect/",
  "/app-sign-in",
  "/app-session",
  "/go-home",
  "/company",
  "/coming-soon",
  "/design-kit",
  "/dev/",
  "/practice",
  "/uninstalled",
  "/home",
  "/jobs",
  "/applications",
  "/auto-apply",
  "/calendar",
  "/cover-letters",
  "/experiences",
  // Not a bare "/help": a rule matches by prefix, and it would block /help-center.
  "/help$",
  "/help/",
  "/inbox",
  "/profile",
  "/resumes",
  "/search",
  "/settings",
];

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: PRIVATE_PATHS },
    sitemap: `${SITE_URL}/sitemap.xml`,
  };
}
