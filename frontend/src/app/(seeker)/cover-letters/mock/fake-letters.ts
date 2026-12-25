import type { ApplicationStage } from "@/lib/cover-letter-actions";

/**
 * The mock Cover Letters tab's letters (./page.tsx): the made-up student of
 * the mock Experiences page (../../experiences/mock/fake-bank.ts) and what
 * they sent, to review the design with no one's real data. Each state a
 * letter can take is here once: written for a job, or the student's upload;
 * sent with one application, with several, or with none yet. A stage shows on
 * neither page; the delete question reads it. The employers are real names, as
 * a student's would be; the postings and the letters are made up.
 *
 * `Letter` is the shape the design needs, not the API's: today's
 * `CoverLetter` (@/lib/cover-letter-actions) has no uploads and one job per
 * letter (docs/cover_letters.md, steps 2 and 3).
 */

/** Written for one job, or the student's own file: the Resumes tab's words.
 *  A letter the student pasted for a job is Tailored too: how its text came
 *  in is nothing to sort by, and WorkIt can't always tell (a letter WorkIt
 *  for Mac sent keeps only whether AI wrote it). */
export type LetterType = "tailored" | "uploaded";

/** An application a letter belongs to. */
export type LetterApplication = {
  id: string;
  role: string;
  company: string;
  domain: string;
  stage: ApplicationStage;
};

export type Letter = {
  id: string;
  type: LetterType;
  /** An upload's file name, or "<company> Cover Letter"; the student can
   *  change either. */
  name: string;
  /** An upload's file, for its type. */
  file: string | null;
  /** Null for a Word file, which no page here can show, and for a file
   *  picked on the page, which this mock cannot read. */
  text: string | null;
  modifiedAt: string;
  applications: LetterApplication[];
};

const job = (
  id: string,
  role: string,
  company: string,
  domain: string,
  stage: ApplicationStage,
): LetterApplication => ({ id, role, company, domain, stage });

const written = (modifiedAt: string, application: LetterApplication, text: string): Letter => ({
  id: `mock-letter-${application.id}`,
  type: "tailored",
  name: `${application.company} Cover Letter`,
  file: null,
  text,
  modifiedAt,
  applications: [application],
});

export const FAKE_LETTERS: Letter[] = [
  written(
    "2026-12-23T19:12:00Z",
    job("stripe", "Software Engineer, New Grad", "Stripe", "stripe.com", "needs_you"),
    `Dear Stripe team,

At Northwind Labs this summer I built the invoice export on our billing page. Within a month 4,000 teams were using it, and I learned how quickly people notice when a number on an invoice looks wrong. That is the kind of work I want to keep doing, and it is why I am applying for the new grad role.

The same summer I took our search endpoint from 840 ms to 210 ms at the 95th percentile. The fix was one Postgres index and a small Redis cache. Finding it took two weeks of reading query plans, and I wrote up what I found so the next person would not have to.

I also wrote the team's first end-to-end tests, which caught three regressions before they shipped. I like software that people can trust without thinking about it.

I graduate from the University of Michigan in May 2027 and would be glad to talk about the billing work in more detail.

Sincerely,
Alex Rivera`,
  ),
  {
    id: "mock-upload-general",
    type: "uploaded",
    name: "General Cover Letter.pdf",
    file: "General Cover Letter.pdf",
    text: `Dear Hiring Manager,

I am a computer science student at the University of Michigan, graduating in May 2027, and I am looking for a software engineering role where I can work close to the people who use what I build.

This summer at Northwind Labs I built an invoice export in React and TypeScript that 4,000 teams used in its first month. Before that, at Brightline Health, I studied 1.2 million appointment records to learn why patients missed follow-up visits, and clinic managers now plan their reminder calls from the dashboard I made.

Outside of work I lead Women in Computing, a club of 250 members, where I started a program that pairs first-year students with mentors.

I would welcome the chance to talk about how I could help your team.

Sincerely,
Alex Rivera`,
    modifiedAt: "2026-12-20T15:40:00Z",
    applications: [
      job("notion", "Software Engineer, Early Career", "Notion", "notion.so", "applied"),
      job("asana", "Software Engineer, New Grad", "Asana", "asana.com", "applied"),
      job("dropbox", "Software Engineer, New Grad", "Dropbox", "dropbox.com", "rejected"),
    ],
  },
  written(
    "2026-12-18T22:05:00Z",
    job("figma", "Software Engineer, Early Career", "Figma", "figma.com", "interviewing"),
    `Dear Figma team,

My course planner started as a drawing. I had sketched a grid of semesters on paper for a friend, and she asked for a copy, and then her roommate did. The web version I built in Next.js and TypeScript grew to 1,500 students in one term.

Most of what made it work was the interface. Moving one course can break the prerequisites of four others, so the page shows what will break before you let go of the card. I rebuilt that interaction five times with students from the campus computing club.

At Northwind Labs I worked on a different kind of page, an invoice export, with the same habit of watching people use it before calling it done.

I would love to work on tools that other people make things with.

Sincerely,
Alex Rivera`,
  ),
  written(
    "2026-12-15T14:30:00Z",
    job("datadog", "Software Engineer, Early Career", "Datadog", "datadoghq.com", "applied"),
    `Dear Datadog team,

I spent two weeks this summer chasing one slow endpoint. Search at Northwind Labs took 840 ms at the 95th percentile, and the average hid it. Once I could see the slow requests on their own, the cause was a missing Postgres index, and a small cache took care of the rest. It now runs at 210 ms.

That work changed how I write code. I add the measurement first, and I trust a graph of the slowest requests more than an average.

In my operating systems course I liked the same thing: finding out what a machine is really doing, not what I assumed it was doing.

I would be glad to bring that to your team when I graduate in May 2027.

Sincerely,
Alex Rivera`,
  ),
  written(
    "2026-12-11T18:20:00Z",
    job("duolingo", "Software Engineer, New Grad", "Duolingo", "duolingo.com", "offer"),
    `Dear Duolingo team,

For two semesters I ran lab sections for Data Structures, thirty students at a time. The students who did best were rarely the ones who understood fastest. They were the ones who came back the next week.

I built a habit tracker for iOS with that in mind. It has one screen, a widget and no lectures, because the hard part of a habit is the second week.

I would like to work on a product that has thought about this longer than I have. At Northwind Labs I learned to ship to thousands of people and to test what I ship, and I would bring both.

Sincerely,
Alex Rivera`,
  ),
  written(
    "2026-12-08T16:45:00Z",
    job("ramp", "Software Engineer, New Grad", "Ramp", "ramp.com", "applied"),
    `Dear Ramp team,

The invoice export I built at Northwind Labs looked like a small feature. Then the first support message came in, from a finance manager who had been copying those numbers by hand every month end. She had her Friday back.

I built it in React and TypeScript, and 4,000 teams used it in the first month. I also wrote the end-to-end tests around it, since an invoice that is nearly right is wrong.

I like work where saving someone an hour is the point, and I would be glad to do more of it at Ramp.

Sincerely,
Alex Rivera`,
  ),
  {
    id: "mock-upload-data",
    type: "uploaded",
    name: "Data Roles Cover Letter.docx",
    file: "Data Roles Cover Letter.docx",
    text: null,
    modifiedAt: "2026-12-05T20:10:00Z",
    applications: [],
  },
  written(
    "2026-12-02T13:15:00Z",
    job("spotify", "Data Scientist, New Grad", "Spotify", "spotify.com", "rejected"),
    `Dear Spotify team,

Two years of bus GPS data taught me that a prediction is only as good as the moment someone reads it. My model called arrival delays within two minutes, but riders at the stop needed to know whether to run. So I changed what it showed, not how it scored.

At Brightline Health I did the same with 1.2 million appointment records. The dashboard that clinic managers kept using was the one that answered their Monday morning question.

I would like to do that kind of work with listening data, and I would be glad to walk you through either project.

Sincerely,
Alex Rivera`,
  ),
];
