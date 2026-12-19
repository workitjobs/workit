import "server-only";

import { GraduationCapIcon } from "@phosphor-icons/react/ssr";
import Link from "@/components/intent-link";

import { Skeleton } from "@/components/shadcn/skeleton";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { LoadFailed } from "@/components/ui/load-failed";
import { SectionHeading, SectionHeadingSkeleton } from "@/components/ui/section-heading";
import type { Bank } from "@/lib/bank-actions";
import type { Result } from "@/lib/applicant-call";
import { schoolYear } from "@/lib/school-year";

import { SECTION_CARD } from "./field-styles";

/**
 * What My Profile reads on the server (KAN-550), each streamed into the
 * client screen (./profile-screen.tsx) in its own <Suspense> from
 * ./page.tsx, so the identity card and Contact & Links never wait for them.
 * The experience bank is read once and shared by the school line and Top
 * Skills.
 *
 * Each says nothing it does not know: a failed read leaves the school line
 * out and says so in the card, never "No skills yet" for a student who has
 * some.
 */

/** How many skills Top Skills shows before "View All". */
const TOP_SKILLS = 12;

/**
 * The identity card's school row, an <li> in its facts list: the latest
 * education entry's school, its degree and field ("B.S., Computer
 * Science"), then the class year and graduation year worked out from its
 * end month (lib/school-year, the rule Application Answers' School Year
 * uses): "Junior · Class of 2027". A line with nothing to say is left out.
 * With no education entry, a link to add one on Experiences.
 */
export async function SchoolLine({ bank }: { bank: Promise<Result<Bank>> }) {
  const { data } = await bank;
  if (!data) return null;
  const schools = data.entries
    .filter((entry) => entry.section === "education")
    .sort((a, b) => (b.end_month ?? "").localeCompare(a.end_month ?? ""));
  const school = schools[0];
  if (!school) {
    return (
      <li>
        <Link
          href="/experiences#section-education"
          className="text-ink hover:text-brand focus-visible:ring-brand-ring flex items-center gap-2.5 rounded-xs underline-offset-2 hover:underline focus-visible:ring-2 focus-visible:outline-none"
        >
          <GraduationCapIcon aria-hidden className="size-4 shrink-0" />
          Add Your School
        </Link>
      </li>
    );
  }
  const year = schoolYear(schools, new Date(), {});
  const study = [school.degree, school.field_of_study].filter(Boolean).join(", ");
  const when = [
    year.classYear,
    year.graduation && year.classYear !== "Graduate" && `Class of ${year.graduation.slice(0, 4)}`,
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <li className="flex items-start gap-2.5">
      <GraduationCapIcon aria-hidden className="text-ink-meta mt-0.5 size-4 shrink-0" />
      <span className="min-w-0">
        <span className="text-ink block font-medium">{school.title}</span>
        {study && <span className="block">{study}</span>}
        {when && <span className="text-ink-meta block">{when}</span>}
      </span>
    </li>
  );
}

/** The school row while the bank loads: its glyph's place and two bars. */
export function SchoolLineSkeleton() {
  return (
    <li aria-hidden className="flex items-start gap-2.5">
      <Skeleton className="size-4 shrink-0" />
      <span className="flex flex-1 flex-col gap-1.5">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-4 w-28" />
      </span>
    </li>
  );
}

/**
 * Top Skills, under Contact & Links. Job Preferences stood beside it until
 * KAN-1104: what a student looks for is now their saved filters, kept on
 * the Jobs page where they are used.
 */
export async function ProfileExtras({ bank }: { bank: Promise<Result<Bank>> }) {
  const { data, error } = await bank;
  return (
    <TopSkills skills={data?.skills.map((skill) => skill.name) ?? null} failed={error != null} />
  );
}

/** Top Skills while it loads, at about its height. */
export function ProfileExtrasSkeleton() {
  return (
    <Card as="section" padding="none" aria-label="Top Skills" className={SECTION_CARD}>
      <SectionHeadingSkeleton />
      <div aria-hidden className="mt-4 flex flex-col gap-3">
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton key={i} className="h-4 w-3/4" />
        ))}
      </div>
    </Card>
  );
}

/**
 * Top Skills: the skills in the experience bank, the ones on the most
 * resumes first. Each upload keeps its own copy of a skill (ADR 0005), so
 * names are counted once, case aside, and a name on more uploads ranks
 * higher; ties keep the bank's order. View All opens Experiences' Skills
 * card, where they are edited.
 */
function TopSkills({ skills, failed }: { skills: string[] | null; failed: boolean }) {
  const counts = new Map<string, { name: string; count: number }>();
  for (const skill of skills ?? []) {
    const key = skill.trim().toLowerCase();
    if (!key) continue;
    const seen = counts.get(key);
    if (seen) seen.count += 1;
    else counts.set(key, { name: skill.trim(), count: 1 });
  }
  const ranked = [...counts.values()].sort((a, b) => b.count - a.count);
  const shown = ranked.slice(0, TOP_SKILLS);

  return (
    <Card as="section" padding="none" aria-labelledby="top-skills" className={SECTION_CARD}>
      <div className="flex items-baseline justify-between gap-4">
        <SectionHeading id="top-skills">Top Skills</SectionHeading>
        {ranked.length > 0 && (
          <ButtonLink
            href="/experiences#section-skills"
            variant="section"
            size="section"
            aria-label={`View All ${ranked.length} Skills in Experiences`}
          >
            View All
          </ButtonLink>
        )}
      </div>
      {failed ? (
        <LoadFailed compact title="Your Skills Aren't Loading Right Now" className="mt-4">
          We couldn&apos;t reach your experience bank. Try again in a few minutes.
        </LoadFailed>
      ) : shown.length > 0 ? (
        <ul className="mt-4 flex flex-wrap gap-2">
          {shown.map((skill) => (
            <li key={skill.name}>
              <Badge variant="tag" pill>
                {skill.name}
              </Badge>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-body text-ink-meta mt-4">
          No skills yet. Add them in Experiences, or upload a resume to fill them in.
        </p>
      )}
    </Card>
  );
}
