import "server-only";

import { GraduationCapIcon } from "@phosphor-icons/react/ssr";

import Link from "@/components/intent-link";
import { Skeleton } from "@/components/shadcn/skeleton";
import type { Result } from "@/lib/applicant-call";
import type { Bank } from "@/lib/bank-actions";
import { schoolYear } from "@/lib/school-year";

/**
 * The profile card's school row, an <li> in its facts list (./rail.tsx): the latest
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
