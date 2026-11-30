// Where a company's logo comes from, as the website finds it (frontend/src/lib/job-logo.ts, KAN-442): Brandfetch's
// icon by the employer's own website, then the logo the scraper found, then that website's own icon, then the
// initials tile. A domain is never guessed from a company name (scraper/docs/logos.md).

export const BRANDFETCH = "https://cdn.brandfetch.io/";
// Google's favicon service, as the scraper uses it: a 404 (so the next source) for a site with no icon.
export const FAVICON = "https://www.google.com/s2/favicons?domain=";

export type LogoFields = {
  company_domain?: string | null;
  logo_url?: string | null;
};

// `fallback/404` answers 404 for a company Brandfetch has no logo of, so the tile moves on to the next source; its
// default is a made-up lettermark. No Brandfetch without WorkIt's client id (a build with none). The site's icon
// comes last: Brandfetch has none of some small companies (atalanta.tech), and the scraper found no upload (KAN-871).
export function logoSources(job: LogoFields, client: string): string[] {
  const domain = job.company_domain
    ? encodeURIComponent(job.company_domain)
    : null;
  const brandfetch =
    domain && client
      ? `${BRANDFETCH}${domain}/fallback/404/icon?c=${encodeURIComponent(client)}`
      : null;
  const icon = domain ? `${FAVICON}${domain}&sz=128` : null;
  const sources = [brandfetch, job.logo_url, icon].filter(
    (url): url is string => Boolean(url),
  );
  return [...new Set(sources)];
}
