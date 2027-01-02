import { problems } from "./data";
import { DraftLines } from "./draft-lines";
import { CONTAINER, SectionHeading } from "./layout-parts";
import { ProblemHub } from "./problem-hub";
import {
  BoardsScene,
  FormsScene,
  QuestionScene,
  RepliesScene,
  ResumesScene,
  TrackerScene,
} from "./problem-scenes";

/**
 * Applying as it is (KAN-923), right after the logo strip, so the page says
 * why before it says how: what a job seeker goes through day to day,
 * before WorkIt. A centred heading about the whole search ("Applying for
 * a job shouldn't feel like a full-time job") with its line, then the hub: six
 * problems in one list beside one large picture of the open one
 * (`ProblemHub`), in the drafting grid's frame like every section. It
 * stood on a grey band until 2026-12-24, three problems on each side of
 * the picture. The section's one figure with its source is
 * archived (`ProblemStat`, problem-stat.tsx; the user's call, 2026-11-21).
 *
 * The user's calls (2026-11-20): the whole job application process, not
 * one problem (the heading was "Many applications stop before a person
 * reads them"); no numbers in the heading, where "Forty tabs, nine forms,
 * and not one reply" confused them; any fact shown as a fact with its
 * source. Before
 * that it was a bento of three cards, which the user found ugly and
 * AI-made, then one wide frame of three clickable screens. The visuals are
 * in problem-scenes.tsx; copy, hedging and sources: `problems` in data.ts.
 */

/** Keyed, since they reach `ProblemHub` as a list. */
const SCENES = {
  boards: <BoardsScene key="boards" />,
  resumes: <ResumesScene key="resumes" />,
  forms: <FormsScene key="forms" />,
  question: <QuestionScene key="question" />,
  tracker: <TrackerScene key="tracker" />,
  replies: <RepliesScene key="replies" />,
};

export function Problems() {
  const { title, subtitle, items } = problems;
  return (
    <section aria-labelledby="problems-title" className="py-16 sm:py-24 lg:py-32">
      <div className={CONTAINER}>
        <div className="relative">
          <DraftLines gap="3rem" />
          <SectionHeading id="problems-title" title={title} subtitle={subtitle} />
          <div className="mt-10 lg:mt-12">
            <ProblemHub problems={items} scenes={items.map((item) => SCENES[item.scene])} />
          </div>
        </div>
      </div>
    </section>
  );
}
