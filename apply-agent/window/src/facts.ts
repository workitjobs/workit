// The profile as the Answers page draws it: which card, group and label each fact has, as the website's My Profile and
// Application Info name them. A fact no line here names still shows, on its section's card (Application Answers for a
// section no card owns), by its key in words.
import { words, type BankView, type Fact, type Pairs } from "./bank.ts";

export type Shown = { label: string; value: string; records?: Entry[] };
export type Entry = { name: string; line: string; dates: string; text: string };
export type CardKey = "contact" | "work-authorization" | "self-identification" | "application-answers" | "education" | "experience" | "files";
export type FactCard = { key: CardKey; groups: { title: string; facts: Shown[] }[] };

// A label, then the facts it shows ("section.key"), more than one joined with commas: an address is one line.
type Line = readonly [label: string, ...facts: string[]];
type Spec = { key: CardKey; owns: string[]; groups: { title: string; lines: Line[] }[] };

const CARDS: Spec[] = [
  {
    key: "contact",
    owns: ["identity", "links"],
    groups: [
      {
        title: "",
        lines: [
          ["First Name", "identity.legal_first_name"],
          ["Middle Name", "identity.legal_middle_name"],
          ["Last Name", "identity.legal_last_name"],
          ["Preferred First Name", "identity.preferred_first_name"],
          ["Preferred Last Name", "identity.preferred_last_name"],
          ["Email", "identity.email"],
          ["Phone", "identity.phone"],
          ["Location", "identity.current_location.city", "identity.current_location.state", "identity.current_location.country"],
          ["LinkedIn", "links.linkedin_url"],
          ["GitHub", "links.github_url"],
          ["Portfolio", "links.portfolio_url"],
          ["X (Twitter)", "links.x_twitter_url"],
          ["Google Scholar", "links.google_scholar_url"],
          ["Facebook", "links.facebook_url"],
          ["Showcase Project", "links.showcase_project_url"],
        ],
      },
    ],
  },
  {
    key: "work-authorization",
    owns: ["work_authorization"],
    groups: [
      {
        title: "",
        lines: [
          ["Authorized to Work in the U.S.", "work_authorization.authorized_to_work_us"],
          ["Needs Visa Sponsorship", "work_authorization.requires_sponsorship_now_or_future"],
          ["Citizenship and Visa Status", "work_authorization.citizenship"],
          ["Countries You Are a Citizen Of", "work_authorization.citizenship_countries"],
          ["Security Clearance", "work_authorization.security_clearance"],
          ["U.S. Person (ITAR/EAR)", "work_authorization.us_person_itar_ear"],
          ["On OPT or CPT", "work_authorization.on_opt_cpt"],
        ],
      },
    ],
  },
  {
    key: "self-identification",
    owns: ["voluntary_self_id"],
    groups: [
      {
        title: "",
        lines: [
          ["Gender", "voluntary_self_id.gender"],
          ["Pronouns", "identity.pronouns"],
          ["Hispanic or Latino", "voluntary_self_id.hispanic_or_latino"],
          ["Race/Ethnicity", "voluntary_self_id.race"],
          ["Veteran Status", "voluntary_self_id.veteran"],
          ["Disability", "voluntary_self_id.disability"],
          ["Sexual Orientation", "voluntary_self_id.sexual_orientation"],
          ["Transgender", "voluntary_self_id.transgender"],
          ["Communities", "voluntary_self_id.communities"],
        ],
      },
    ],
  },
  {
    key: "application-answers",
    owns: ["logistics", "screeners"],
    groups: [
      {
        title: "Availability",
        lines: [
          ["On Site, Five Days a Week", "logistics.onsite_5_days_ok"],
          ["Hybrid", "logistics.hybrid_ok"],
          ["Full Time, 40 Hours a Week", "logistics.can_work_full_time_40h"],
        ],
      },
      {
        title: "Start Window",
        lines: [
          ["Earliest Start", "logistics.earliest_start_date"],
          ["Latest End", "logistics.latest_end_date"],
          ["Terms You Can Work", "logistics.available_terms"],
        ],
      },
      {
        title: "Relocation",
        lines: [
          ["Willing to Relocate", "logistics.willing_to_relocate_for_summer"],
          ["Where You'd Like to Work, Best First", "logistics.location_preferences"],
          ["Where You'll Live During the Internship", "identity.summer_2027_location"],
        ],
      },
      {
        title: "Address",
        lines: [
          [
            "Home Address",
            "identity.home_address.line1",
            "identity.home_address.line2",
            "identity.home_address.city",
            "identity.home_address.state",
            "identity.home_address.zip",
            "identity.home_address.country",
          ],
        ],
      },
      {
        title: "More About You",
        lines: [
          ["Kinds of Work You Want", "experience_facts.role_interests"],
          ["Languages", "identity.languages"],
          ["18 or Older", "identity.age_18_or_over"],
        ],
      },
      {
        title: "Screener Facts",
        lines: [
          ["Relatives at a Company", "screeners.relatives_at"],
          ["Relative in Public Office", "screeners.relative_of_public_official"],
          ["Referrals", "logistics.referrals"],
          ["Government Work", "screeners.prior_us_government_employment"],
          ["Non-Compete", "screeners.non_compete_or_conflicting_agreements"],
          ["Pending Offers", "screeners.pending_offers"],
        ],
      },
    ],
  },
  {
    key: "education",
    owns: ["education"],
    groups: [
      {
        title: "",
        lines: [
          ["School", "education.school"],
          ["Major", "education.majors"],
          ["Minor", "education.minors"],
          ["Degree", "education.degree"],
          ["Degree Type", "education.degree_type"],
          ["Level Now", "education.degree_level_now"],
          ["Class Year", "education.class_year"],
          ["GPA", "education.gpa_cumulative"],
          ["GPA Scale", "education.gpa_scale"],
          ["Start", "education.start_date"],
          ["Expected Graduation", "education.expected_graduation"],
          ["Back to School After the Internship", "education.returning_to_school_after_internship"],
          ["Past Schools", "education.past_schools"],
        ],
      },
    ],
  },
  {
    key: "experience",
    owns: ["experience_facts"],
    groups: [
      {
        title: "",
        lines: [
          ["Current Company", "identity.current_company"],
          ["Internships So Far", "experience_facts.prior_internships_count"],
          ["Skills", "experience_facts.skills"],
          ["Work History", "experience_facts.employment_history"],
        ],
      },
    ],
  },
  {
    key: "files",
    owns: ["files"],
    groups: [
      {
        title: "",
        lines: [
          ["Resume", "files.resume_pdf"],
          ["Transcript", "files.unofficial_transcript_pdf"],
        ],
      },
    ],
  },
];
const FALLBACK: CardKey = "application-answers";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2028-05" as "May 2028" and "2027-05-24" as "May 24, 2027"; anything else as it is.
export function day(text: string): string {
  const [, year, month, date] = text.match(/^(\d{4})-(0[1-9]|1[0-2])(?:-(\d{2}))?$/) ?? [];
  if (!year) return text;
  return `${MONTHS[Number(month) - 1]} ${date ? `${Number(date)}, ` : ""}${year}`;
}

// A fact's value as the student reads it. A place they'd work in comes as each name a form may list it by ("Seattle,
// WA, Seattle"): its first.
function said(key: string, value: string): string {
  if (value === "decline") return "I Don't Wish to Answer";
  if (key !== "logistics.location_preferences") return day(value);
  return value
    .split("; ")
    .map((place) => {
      const parts = place.split(", ");
      return (parts.length > 1 && parts.at(-1) === parts[0] ? parts.slice(0, -1) : parts).join(", ");
    })
    .join("; ");
}

// One record of a list (a job, a past school, a language): its name, the rest on a line, its dates, its own text.
export function entry(pairs: Pairs): Entry {
  const left = new Map(pairs.filter(([, value]) => value));
  const take = (key: string) => {
    const value = left.get(key) ?? "";
    left.delete(key);
    return value;
  };
  const language = take("language");
  if (language) {
    const only = [take("spoken") === "No" && "written only", take("written") === "No" && "spoken only"].filter(Boolean);
    return { name: language, line: only.join(", "), dates: "", text: "" };
  }
  const start = day(take("start"));
  const end = day(take("end"));
  const text = take("description");
  const name = take("title") || take("school") || take("employer") || take("name");
  const known = [take("employer"), take("degree"), take("location")];
  const rest = [...left].map(([key, value]) => `${words(key)}: ${day(value)}`);
  return {
    name: name || rest.shift() || "",
    line: [...known, ...rest].filter(Boolean).join(" · "),
    dates: start ? `${start} – ${end || "Present"}` : end,
    text,
  };
}

// The profile's facts on their cards, empty ones and empty cards left out.
export function factCards(profile: BankView["profile"] = []): FactCard[] {
  const left = new Map<string, Fact>(profile.flatMap((s) => s.facts.filter(([, value]) => value).map((f): [string, Fact] => [s.section + (f[0] && `.${f[0]}`), f])));
  const shown = (label: string, keys: string[]): Shown[] => {
    const found = keys.flatMap((key) => {
      const fact = left.get(key);
      left.delete(key);
      return fact ? [{ value: said(key, fact[1]), records: fact[2] }] : [];
    });
    if (!found.length) return [];
    const records = found.flatMap((f) => f.records ?? []).map(entry);
    // Records with a name and little else (languages) read as one line.
    const brief = records.length > 0 && records.every((r) => !r.dates && !r.text);
    const value = brief ? records.map((r) => r.name + (r.line && ` (${r.line})`)) : found.map((f) => f.value);
    return [{ label, value: value.join(", "), ...(records.length > 0 && !brief && { records }) }];
  };
  const cards = CARDS.map(({ key, owns, groups }) => ({
    key,
    owns,
    groups: groups.map(({ title, lines }) => ({ title, facts: lines.flatMap(([label, ...keys]) => shown(label, keys)) })),
  }));
  for (const key of [...left.keys()]) {
    const section = key.split(".")[0];
    const card = cards.find((c) => c.owns.includes(section)) ?? cards.find((c) => c.key === FALLBACK)!;
    const titled = card.groups.some((g) => g.title);
    let group = card.groups.find((g) => g.title === (titled ? "More" : ""));
    if (!group) card.groups.push((group = { title: "More", facts: [] }));
    group.facts.push(...shown(words(key), [key]));
  }
  return cards.map(({ key, groups }) => ({ key, groups: groups.filter((g) => g.facts.length) })).filter((c) => c.groups.length);
}
