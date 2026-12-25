import type { Bank, BankEntry, CustomSection, EntryFields, Skill } from "@/lib/bank-actions";

/**
 * The mock Experiences page's bank (./page.tsx): a made-up student with every
 * section filled, to review the page's look without anyone's real data. Each
 * state a row can take is here once: a role that runs to Present (the green
 * badge), a degree still to come (Expected), past rows, a school with no
 * dates (its "No Dates" badge), a card with more rows than it shows (Work
 * Experience's four), a project's tools and link, a school's GPA,
 * coursework and honors, tiles for Awards and Certifications, three skill
 * groups, and both kinds of section a student names (Entries and Lines).
 * The student, the jobs and the projects are made up; the schools and
 * issuers are real names, as a student's would be. Entries are in the API's order:
 * section order, ongoing first, then newest.
 */

const BLANK: Omit<EntryFields, "section" | "title"> = {
  custom_section_id: null,
  organization: null,
  location: null,
  start_month: null,
  end_month: null,
  end_kind: null,
  degree: null,
  field_of_study: null,
  minors: [],
  concentration: null,
  gpa: null,
  gpa_scale: null,
  coursework: [],
  honors: null,
  link: null,
  tools: [],
  issuer: null,
  award_date: null,
};

function entry(
  id: string,
  fields: Partial<EntryFields> & Pick<EntryFields, "section" | "title">,
  bullets: string[] = [],
): BankEntry {
  return {
    ...BLANK,
    ...fields,
    id,
    bullets: bullets.map((text, position) => ({ id: `${id}-b${position}`, position, text })),
    resume_ids: [],
    copy_group: id,
  };
}

const VOLUNTEERING: CustomSection = {
  id: "mock-volunteering",
  name: "Volunteering",
  layout: "entries",
  resume_ids: [],
};
const LANGUAGES: CustomSection = {
  id: "mock-languages",
  name: "Languages",
  layout: "lines",
  resume_ids: [],
};

const ENTRIES: BankEntry[] = [
  entry("mock-edu-1", {
    section: "education",
    title: "University of Michigan",
    location: "Ann Arbor, MI",
    start_month: "2023-08",
    end_month: "2027-05",
    end_kind: "expected",
    degree: "B.S.E.",
    field_of_study: "Computer Science",
    gpa: 3.82,
    gpa_scale: 4,
    coursework: ["Data Structures", "Algorithms", "Operating Systems", "Machine Learning"],
    honors: "Dean's List, six semesters",
  }),
  entry("mock-edu-2", {
    section: "education",
    title: "Washtenaw Community College",
    location: "Ann Arbor, MI",
    degree: "A.S.",
    field_of_study: "Mathematics",
  }),

  entry(
    "mock-exp-1",
    {
      section: "experience",
      title: "Software Engineer Intern",
      organization: "Northwind Labs",
      location: "San Francisco, CA",
      start_month: "2026-06",
      end_kind: "present",
    },
    [
      "Built the billing page's invoice export in React and TypeScript, used by 4,000 teams in its first month.",
      "Cut the search endpoint's p95 latency from 840 ms to 210 ms by adding a Postgres index and caching hot queries in Redis.",
      "Wrote the team's first end-to-end tests in Playwright, which caught three regressions before release.",
    ],
  ),
  entry(
    "mock-exp-2",
    {
      section: "experience",
      title: "Data Analyst Intern",
      organization: "Brightline Health",
      location: "Boston, MA",
      start_month: "2025-06",
      end_month: "2025-08",
      end_kind: "month",
    },
    [
      "Analyzed 1.2 million appointment records in SQL and Python to find why patients missed follow-up visits.",
      "Built a Tableau dashboard that clinic managers now use weekly to plan reminder calls.",
    ],
  ),
  entry(
    "mock-exp-3",
    {
      section: "experience",
      title: "Teaching Assistant, Data Structures",
      organization: "University of Michigan",
      location: "Ann Arbor, MI",
      start_month: "2024-09",
      end_month: "2025-04",
      end_kind: "month",
    },
    [
      "Led two weekly lab sections of 30 students and held office hours for the course's 600 students.",
    ],
  ),
  entry(
    "mock-exp-4",
    {
      section: "experience",
      title: "Campus Tour Guide",
      organization: "University of Michigan",
      location: "Ann Arbor, MI",
      start_month: "2023-09",
      end_month: "2024-05",
      end_kind: "month",
    },
    ["Gave weekly campus tours to groups of up to 40 prospective students and their families."],
  ),

  entry(
    "mock-proj-1",
    {
      section: "projects",
      title: "Course Planner",
      start_month: "2025-01",
      end_month: "2025-04",
      end_kind: "month",
      tools: ["TypeScript", "Next.js", "PostgreSQL", "Tailwind CSS"],
      link: "github.com/alexrivera/course-planner",
    },
    [
      "Built a web app that plans a degree's remaining semesters from the course catalog and each course's prerequisites.",
      "Grew it to 1,500 students in one term, shared by the campus computing club.",
    ],
  ),
  entry(
    "mock-proj-2",
    {
      section: "projects",
      title: "Transit Delay Predictor",
      start_month: "2024-09",
      end_month: "2024-12",
      end_kind: "month",
      tools: ["Python", "scikit-learn", "pandas"],
    },
    [
      "Trained a gradient boosting model on two years of bus GPS data to predict arrival delays within two minutes.",
      "Presented the results to the city's transit office, which tested it on three routes.",
    ],
  ),
  entry(
    "mock-proj-3",
    {
      section: "projects",
      title: "Habit Tracker for iOS",
      tools: ["Swift", "SwiftUI"],
    },
    ["Published a habit tracker on the App Store with widgets and iCloud sync."],
  ),

  entry(
    "mock-lead-1",
    {
      section: "leadership",
      title: "President",
      organization: "Women in Computing",
      location: "Ann Arbor, MI",
      start_month: "2025-09",
      end_kind: "present",
    },
    [
      "Lead a board of eight and a club of 250 members, with weekly workshops and two career fairs a year.",
      "Started a mentoring program that pairs 60 first-year students with upper-year mentors.",
    ],
  ),
  entry(
    "mock-lead-2",
    {
      section: "leadership",
      title: "Sponsorship Lead",
      organization: "MHacks",
      start_month: "2024-01",
      end_month: "2025-02",
      end_kind: "month",
    },
    ["Raised $45,000 from 12 sponsors for a 1,000-person hackathon."],
  ),

  entry(
    "mock-award-1",
    { section: "awards", title: "Best Use of Data", issuer: "MHacks", award_date: "2024-10" },
    ["First place of 180 teams, for a live map of campus bus delays."],
  ),
  entry(
    "mock-award-2",
    {
      section: "awards",
      title: "Regents Merit Scholarship",
      issuer: "University of Michigan",
      award_date: "2023-08",
    },
    ["Awarded to the top 5% of each year's incoming class."],
  ),
  entry("mock-award-3", {
    section: "awards",
    title: "Dean's List",
    issuer: "University of Michigan",
    award_date: "2025-12",
  }),

  entry("mock-cert-1", {
    section: "certifications",
    title: "AWS Certified Cloud Practitioner",
    issuer: "Amazon Web Services",
    award_date: "2025-03",
  }),
  entry(
    "mock-cert-2",
    {
      section: "certifications",
      title: "Google Data Analytics Certificate",
      issuer: "Google",
      award_date: "2024-07",
    },
    ["Eight courses on SQL, R, spreadsheets and Tableau."],
  ),

  entry(
    "mock-vol-1",
    {
      section: "custom",
      custom_section_id: VOLUNTEERING.id,
      title: "Coding Mentor",
      organization: "Code the Future",
      start_month: "2024-02",
      end_kind: "present",
    },
    ["Teach a weekly Scratch and Python class to 15 middle school students."],
  ),
  entry(
    "mock-lang-1",
    { section: "custom", custom_section_id: LANGUAGES.id, title: LANGUAGES.name },
    ["English (native)", "Spanish (professional working)", "Mandarin (elementary)"],
  ),
];

const SKILLS: [string, string[]][] = [
  ["Languages", ["Python", "TypeScript", "JavaScript", "Java", "C++", "SQL", "Swift"]],
  [
    "Frameworks",
    ["React", "Next.js", "Node.js", "FastAPI", "scikit-learn", "pandas", "Tailwind CSS"],
  ],
  ["Tools", ["Git", "Docker", "PostgreSQL", "Redis", "AWS", "Tableau", "Playwright", "Figma"]],
];

export const FAKE_BANK: Bank = {
  entries: ENTRIES,
  skills: SKILLS.flatMap(([group, names]) =>
    names.map((name): Skill => ({ id: `mock-skill-${name}`, name, group, resume_ids: [] })),
  ),
  resumes: [],
  sections: [VOLUNTEERING, LANGUAGES],
};
