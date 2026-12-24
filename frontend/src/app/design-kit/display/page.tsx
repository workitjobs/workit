import { Avatar } from "@/components/avatar";
import { CompanyLogo } from "@/components/company-logo";
import { HeroArcs } from "@/components/hero-arcs";
import {
  AppliedIcon,
  AwardIcon,
  BellIcon,
  BookmarkIcon,
  BriefcaseIcon,
  CalendarIcon,
  GearIcon,
  InterviewIcon,
  MailIcon,
  MatchIcon,
  PinIcon,
  PlusIcon,
} from "@/components/icons";
import { JOB_POSTINGS } from "@/components/job-detail/data";
import { JobDetailHeader } from "@/components/job-detail/job-detail-header";
import { JobPostingCard, NOT_LISTED } from "@/components/job-posting-card";
import { MatchBadge } from "@/components/match-badge";
import { TailoredChip } from "@/components/tailored-chip";
import { SaveButton } from "@/components/save-button";
import { StatTile, StatTileSkeleton } from "@/components/stat-tile";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CompanyTile } from "@/components/ui/company-tile";
import { EmptyState } from "@/components/ui/empty-state";
import { Fact } from "@/components/ui/fact";
import { IconButton } from "@/components/ui/icon-button";
import { LoadFailed } from "@/components/ui/load-failed";
import { NoMatches } from "@/components/ui/no-matches";
import { Points, Section } from "@/components/ui/section";
import { SectionHeading } from "@/components/ui/section-heading";
import { TextLink } from "@/components/ui/text-link";

import { MatchRail } from "../../(seeker)/jobs/match-rail";
import { STAGE_COLOR, STAGE_LABEL, STAGE_ORDER } from "../../(seeker)/stage-colors";
import { StepsDialogSpecimen, ToastSpecimen } from "../interactive";
import { STAGE_TONE } from "../../company/applicants/data";
import { STATUS_TONE } from "../../company/jobs/data";
import { SECTIONS } from "../data";
import { Group, KitPage, Row } from "../specimen";

export const metadata = { title: SECTIONS.display.title };

/** An open, scored fixture, so the header shows its deadline and its rail. */
const SAMPLE_POSTING = JOB_POSTINGS.find(
  (posting) => posting.status === "Open" && posting.match != null,
);

export default function DisplayPage() {
  return (
    <KitPage {...SECTIONS.display}>
      {/* Rendered from the maps the screens read, so this cannot drift from
          what the app actually paints. Adding a stage there makes it appear
          here with no edit. The student's stages lead: the kit showed only the
          hidden company side's until 2026-12-21, whose Applied is grey. */}
      <Group
        title="Status Pills"
        note="A tone names a state's kind, not one label each. Two states share a tone only when they are the same kind of thing."
      >
        <Row
          name="Application Stages"
          role="The student's five: (seeker)/stage-colors.ts, STAGE_COLOR"
        >
          {STAGE_ORDER.map((stage) => (
            <Badge key={stage} tone={STAGE_COLOR[stage].tone}>
              {STAGE_LABEL[stage]}
            </Badge>
          ))}
        </Row>
        <Row
          name="Job Posting Statuses"
          role="Company side, hidden today: company/jobs/data.ts, STATUS_TONE"
        >
          {Object.entries(STATUS_TONE).map(([status, tone]) => (
            <Badge key={status} variant="status" tone={tone}>
              {status}
            </Badge>
          ))}
        </Row>
        <Row
          name="Applicant Stages"
          role="Company side, hidden today: company/applicants/data.ts, STAGE_TONE"
        >
          {Object.entries(STAGE_TONE).map(([stage, tone]) => (
            <Badge key={stage} variant="status" tone={tone}>
              {stage}
            </Badge>
          ))}
        </Row>
        <Row name='<Badge variant="tag">' role="Skill pill on a profile — a fact, not a state">
          <Badge variant="tag">TypeScript</Badge>
          <Badge variant="tag">React</Badge>
        </Row>
      </Group>

      <Group title="People and Companies">
        <Row name="<Avatar>" role="Initials without a photo, at the 28, 32 and 40px the app uses">
          <Avatar name="Alex Chen" className="text-meta size-7" />
          <Avatar name="Alex Chen" className="text-note size-8" />
          <Avatar name="Alex Chen" className="text-label size-10" />
        </Row>
        <Row name="<CompanyLogo>" role="A job board's logo, or the company's initials without one">
          <CompanyLogo name="Northwind" className="text-note rounded-control size-9" />
        </Row>
      </Group>

      <Group
        title="Stat Tiles"
        note="One tile for a number (KAN-828): its label, the figure with its unit, and a line under it that is always drawn, so a row keeps one height. `on` sets only the box, by what the tile stands on. Hover a linked cell: it takes the grey a list row does."
      >
        <Row
          name='<StatTile on="strip" href Icon badge>'
          role="Home's four numbers: cells of one card, each named by a badge in its stage's tone, the whole cell a link. Two by two here, four across on a wide Home"
        >
          {/* The card and its hairlines are Home's own (home/frame.tsx). */}
          <Card padding="none" elevated={false} className="w-full overflow-hidden">
            <div className="bg-border-subtle grid grid-cols-2 gap-px">
              <StatTile
                on="strip"
                href="/design-kit/display"
                label="Excellent Matches"
                Icon={MatchIcon}
                badge="positive"
                value={14}
                delta={{ value: 3, period: "last week", upIsGood: true }}
              />
              <StatTile
                on="strip"
                href="/design-kit/display"
                label={STAGE_LABEL.saved}
                Icon={BookmarkIcon}
                badge={STAGE_COLOR.saved.tone}
                value={6}
                note="Not applied to yet"
              />
              <StatTile
                on="strip"
                href="/design-kit/display"
                label={STAGE_LABEL.applied}
                Icon={AppliedIcon}
                badge={STAGE_COLOR.applied.tone}
                value={9}
                delta={{ value: 0, period: "last week", upIsGood: true }}
              />
              <StatTile
                on="strip"
                href="/design-kit/display"
                label={STAGE_LABEL.interviewing}
                Icon={InterviewIcon}
                badge={STAGE_COLOR.interviewing.tone}
                value={2}
                note="Right now"
              />
            </div>
          </Card>
        </Row>
        <Row
          name='<StatTile on="card">'
          role="Activity's Past Year dialog: a white box with a hairline, its dates in a pill"
        >
          <Card padding="md" className="grid w-full grid-cols-2 gap-3">
            <StatTile
              on="card"
              label="Past Year"
              value={42}
              unit="applications"
              note={
                <Badge variant="tag" pill>
                  Since Nov 2025
                </Badge>
              }
            />
            <StatTile
              on="card"
              label="Current Streak"
              value={0}
              unit="days"
              note={
                <Badge variant="tag" pill>
                  Apply today
                </Badge>
              }
            />
          </Card>
        </Row>
        <Row
          name='<StatTile on="tint">'
          role="An application's Open and Days Since: a white box on its tinted card"
        >
          <div className="bg-brand-tint border-brand/20 rounded-card grid w-full grid-cols-2 gap-3 border p-4">
            <StatTile on="tint" label="Posting" value="Open" note="Still taking applications" />
            <StatTile
              on="tint"
              label="Since You Applied"
              value={5}
              unit="days"
              note="Applied Nov 7"
            />
          </div>
        </Row>
        <Row name="<StatTileSkeleton>" role="Any tile while its number loads, in its own box">
          <div className="grid w-full grid-cols-2 gap-4">
            <StatTileSkeleton on="strip" />
            <StatTileSkeleton on="card" />
          </div>
        </Row>
      </Group>

      <Group
        title="Overview"
        note="The company Overview opens on plain tiles and one violet hero, so the numbers and the next step are the first places to look."
      >
        <Row name="<StatTile plain>" role="The company Overview's headline row">
          <div className="grid w-full max-w-md grid-cols-2 gap-6">
            <StatTile
              plain
              label="Applications"
              Icon={BriefcaseIcon}
              value={12}
              delta={{ value: 3, period: "last week", upIsGood: true }}
            />
            <StatTile plain label="Replies" Icon={MailIcon} value={4} note="Since Aug 4" />
          </div>
        </Row>
        <Row
          name="<StepsDialog>"
          role="A wait shown step by step as the API streams it: Tailor's run and Generate"
        >
          <StepsDialogSpecimen />
        </Row>
        <Row name="<HeroArcs>" role="The corner arcs on the company Overview's violet hero">
          <div className="from-brand to-brand-active text-on-brand rounded-shell relative h-28 w-full max-w-sm overflow-hidden bg-linear-to-br p-5">
            <HeroArcs />
            <p className="text-caption relative text-white/85 uppercase">Next Up</p>
          </div>
        </Row>
      </Group>

      <Group
        title="Job Postings"
        note="One card for the seeker's Jobs feed, its search results and the company composer's preview, laid out as a job's own header card: the employer and the posting's age, the title, the buttons with the way to apply first, then six named facts in two fixed rows (location, job type, salary; then workplace, level, start date or experience), each value one line, so every card is one height. On a card wider than about 1190px the facts stand in one row, the location and the salary given the most room, and the match tile turns into a row beside them, so a wide card is shorter, not emptier. Below 448px of facts a value wraps. What the board never said is a dash under its name, which a screen reader hears as “not listed”, and the match tile waits for scoring."
      >
        <Row name="<JobPostingCard>" role="A fixture role, every fact known, with its match rail">
          <div className="w-full">
            <JobPostingCard
              job={{
                company: "Northwind",
                title: "Software Engineer, New Grad",
                timing: "3 hours ago",
                location: "New York, NY",
                jobType: "Full-Time",
                salary: "$120K - $140K/yr",
                workStyle: "Hybrid",
                experienceLevel: "New Grad",
                minYearsExperience: null,
              }}
              rail={
                <MatchRail
                  score={86}
                  highlights={[
                    { text: "TypeScript and React", met: true },
                    { text: "New grad friendly", met: true },
                    { text: "Wants Go experience", met: false },
                  ]}
                  rowWhenWide
                  className="p-0"
                />
              }
              marks={<TailoredChip />}
              headerAction={<SaveButton title="Software Engineer, New Grad" quiet />}
              actions={<Button size="sm">Apply Now</Button>}
            />
          </div>
        </Row>
        <Row
          name="NOT_LISTED"
          role="A scraped role: what the board never stated is a dash under its name, and no score yet"
        >
          <div className="w-full">
            <JobPostingCard
              job={{
                company: "Contoso",
                title: "Frontend Engineer",
                timing: NOT_LISTED,
                location: "Seattle, WA",
                jobType: NOT_LISTED,
                salary: NOT_LISTED,
                workStyle: NOT_LISTED,
                experienceLevel: "Experienced",
                minYearsExperience: NOT_LISTED,
              }}
              rail={<MatchRail score={null} highlights={[]} rowWhenWide className="p-0" />}
            />
          </div>
        </Row>
        {SAMPLE_POSTING && (
          <Row
            name="<JobDetailHeader>"
            role="A job's own page, for seekers and companies alike: its facts, deadline and match rail"
          >
            <div className="w-full">
              <JobDetailHeader
                posting={SAMPLE_POSTING}
                titleAs="h3"
                tile={
                  <Avatar
                    name={SAMPLE_POSTING.companyName}
                    className="text-label rounded-control size-10"
                  />
                }
                showDeadline
                actions={
                  <>
                    <SaveButton title={SAMPLE_POSTING.title} />
                    <Button size="lg" className="ml-auto shrink-0 @xl:ml-0">
                      Apply Now
                    </Button>
                  </>
                }
                rail={
                  <MatchRail
                    score={SAMPLE_POSTING.match ?? null}
                    highlights={SAMPLE_POSTING.highlights ?? []}
                    standalone
                  />
                }
              />
            </div>
          </Row>
        )}
      </Group>

      <Group
        title="Toasts"
        note="A short message on the inverted surface (dark on the light app) in the window's bottom right corner. It rises in, stays 5 seconds, 8 with an action (paused while the pointer or focus is on it), and drops away; its cross closes it at once."
      >
        <Row
          name="useToast().show()"
          role="components/ui/toast.tsx: a message, and an optional action such as Undo, or two side by side (actions)"
        >
          <ToastSpecimen />
        </Row>
      </Group>

      <Group title="Empty and Long-Form">
        <Row name="<EmptyState>" role="A list with nothing in it: what happened, then one way on">
          <Card padding="none" className="w-full max-w-md">
            <EmptyState
              Icon={BriefcaseIcon}
              title="No Jobs Yet"
              action={<Button variant="secondary">Refresh</Button>}
            >
              New jobs show up here as soon as they&apos;re posted.
            </EmptyState>
          </Card>
        </Row>
        <Row
          name="<LoadFailed>"
          role="A read that failed: what did not load, then Try Again (ui/load-failed.tsx, KAN-819)"
        >
          <LoadFailed
            title="Your Applications Aren't Loading Right Now"
            className="w-full max-w-md"
          >
            We couldn&apos;t reach your applications. Try again in a few minutes.
          </LoadFailed>
        </Row>
        <Row
          name="<LoadFailed compact>"
          role="The same inside a card, a tile or a dialog that has its own heading"
        >
          <Card className="w-full max-w-md">
            <SectionHeading as="h3">Transcript</SectionHeading>
            <LoadFailed compact title="Your Transcript Isn't Loading Right Now" className="mt-3">
              We couldn&apos;t reach your file. Try again in a few minutes.
            </LoadFailed>
          </Card>
        </Row>
        <Row name="<NoMatches>" role="A picker's search or filters left no row (ui/no-matches.tsx)">
          <Card className="w-full max-w-md">
            <NoMatches>None of your resumes match these filters.</NoMatches>
          </Card>
        </Row>
        <Row name="<Section> and <Points>" role="A job's long-form copy, on its detail page">
          <div className="w-full">
            <Section title="What You'll Do">
              <Points
                marker
                items={[
                  "Build the screens seekers use to track applications",
                  "Pair with design on the components in this kit",
                ]}
              />
            </Section>
          </div>
        </Row>
      </Group>

      <Group title="Everything Else">
        <Row name="<CompanyTile>" role="Logo stand-in, three sizes and four tones">
          <CompanyTile Icon={BriefcaseIcon} size="sm" />
          <CompanyTile Icon={BriefcaseIcon} size="md" tone="positive" />
          <CompanyTile Icon={BriefcaseIcon} size="lg" tone="deep" />
          <CompanyTile Icon={BriefcaseIcon} size="md" tone="outline" />
        </Row>
        <Row name="<Fact>" role="Icon plus one truncating line of metadata">
          <Fact Icon={PinIcon}>Stony Brook, NY</Fact>
          <Fact Icon={CalendarIcon}>Posted 3 days ago</Fact>
          <Fact Icon={AwardIcon}>92% match</Fact>
        </Row>
        <Row
          name="<MatchBadge>"
          role="A match score as a pill in a table row, coloured by matchColor(): each band"
        >
          <MatchBadge score={94} />
          <MatchBadge score={84} />
          <MatchBadge score={70} />
          <MatchBadge score={42} />
        </Row>
        <Row
          name="<TailoredChip>"
          role="The student has a resume tailored to this job: a feed card, a tracker row (KAN-217)"
        >
          <TailoredChip />
        </Row>
        <Row
          name="<IconButton>"
          role="Bare glyph, bordered, brand disc, and soon (not built yet: faded, says so in its tooltip)"
        >
          <IconButton label="Notifications">
            <BellIcon className="size-4" />
          </IconButton>
          <IconButton label="Save job" variant="outline" className="size-9">
            <BookmarkIcon className="size-4" />
          </IconButton>
          <IconButton label="Edit avatar" variant="brand">
            <GearIcon className="size-3.5" />
          </IconButton>
          <IconButton label="Save job" variant="outline" className="size-9" soon>
            <BookmarkIcon className="size-4" />
          </IconButton>
        </Row>
        <Row name="<TextLink>" role="Brand link inside running text">
          <p className="text-body text-ink-muted">
            Read the <TextLink href="/design-kit">design kit</TextLink> first.
          </p>
        </Row>
        <Row name="<SectionHeading>" role="Card heading, with an optional action on its baseline">
          <div className="w-full max-w-sm">
            <SectionHeading
              as="h3"
              action={
                <Button variant="ghost">
                  <PlusIcon />
                  Add
                </Button>
              }
            >
              Work Experience
            </SectionHeading>
          </div>
        </Row>
        <Row
          name="<Card>"
          role="Five paddings, three status accents, selection, Home's tile tone, a link form"
        >
          <div className="flex flex-wrap items-start gap-3">
            <Card padding="sm" className="w-40">
              <p className="text-note text-ink-meta">Default</p>
            </Card>
            <Card padding="sm" accent="brand" className="w-40">
              <p className="text-note text-ink-meta">accent=&quot;brand&quot;</p>
            </Card>
            <Card padding="sm" accent="positive" className="w-40">
              <p className="text-note text-ink-meta">accent=&quot;positive&quot;</p>
            </Card>
            <Card padding="sm" selected className="w-40">
              <p className="text-note text-ink-meta">selected</p>
            </Card>
            <Card padding="sm" tone="tile" className="w-40">
              <p className="text-note text-ink-meta">tone=&quot;tile&quot;</p>
            </Card>
            <Card padding="sm" href="/design-kit" className="w-40">
              <p className="text-note text-ink-meta">href</p>
            </Card>
          </div>
        </Row>
      </Group>
    </KitPage>
  );
}
