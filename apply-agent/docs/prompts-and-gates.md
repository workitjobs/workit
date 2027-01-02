# Prompts and gates

Reference for Apply, reached from `apply-agent/CLAUDE.md`. Paths are relative to `apply-agent/`. A change in this area updates this file in the same PR.

## Prompts and gates

- **Every prompt Apply's `ask` used is on WorkIt's server** (KAN-723,
  2026-11-14; W1's "Prompts on the server" in
  `../docs/desktop_application_auto_apply.md`): each call sends a kind and
  its data, and `../backend/app/apply_prompts/` builds the prompt. Change a
  prompt there. **The answering guides have one copy, the server's**
  (`answering/types/` there): the server lists slots and lengths in
  prompts with their front matter, and Apply classifies questions and
  checks plans with it, fetched from `GET /apply-app/types` into the data
  folder (`apply.answering`, 2026-11-15). The rules below still hold for the prompts on the server and for
  the ones Apply still sends to Claude (Claude fill, Rescue, Ask Claude).
- Every prompt names the applicant as `@NAME@` and their school as
  `@SCHOOL@`; `applicant.as_applicant` puts in the profile's own values.
  Say "they" for the applicant, or `@NAME@` where "they" already means the
  company or the sources. Never write a person's name, pronoun or project
  into a prompt or its examples.
- `as_applicant` also adds the profile's `identity.pronouns` (default
  they/them/theirs) to each system prompt. Without them, Claude guesses
  from the name, and a plan or a reason can call a they/them applicant
  "he". Wrap each Claude call that writes about the applicant with it.
  The note also says an answer is never in the third person: on its own
  it read as a request for one, and short questions, whose prompt
  (`DRAFTS`) had no first-person rule, came back as "@NAME@ is..."
  (KAN-1072). Every prompt that writes an answer says "I".
- A hosted model (`ask_model`, `docs/ask-model.md`) gets lean essay
  prompts: the plan lists only the asked Question types, the writer gets
  the rules' leads and each guide's Order and Rules (no quoted readers,
  Pairs or model letters), and one-off questions go in their own call. A
  new guide section that a lean prompt must keep joins
  `answering.LEAN_SECTIONS`. `claude -p` always gets the full prompts.
- A plan's quote holds when its words match the sources in order, whole:
  punctuation, hyphen kinds and small number words ("five" for "5") don't
  count (`essays._quotable`).
- The length gate (`gates.bounds`) reads a limit that the form states,
  also a hyphenated one ("500-word limit") and one with the unit first
  ("Word limit: 260", `gates.LIMIT`). Keep it in step with
  `essays.STATED`, which tells the writer that the form states a length.
- A word or character cap that the form states (`gates.caps`: each range's
  top, each limit in digits, the field's `maxLength`) always holds, also
  when `gates.bounds` reads another length first ("2-3 sentences" before
  "(max 260 words)"). An essay over a cap gets one shorter rewrite
  (`essays.SHORTER`). If it is still over the cap, the worker keeps it off
  the form and holds the Application (`gates.over_cap`). This applies to
  an essay that Lisul approved too. A form refuses a longer answer
  (MongoDB's 267-word letter, cap 260).
- An optional catch-all box ("Additional information", "Anything else
  you'd like us to know?", "Comments", "Other information": an
  `anything-else` question that the form does not require,
  `essays.catch_all`) is always left blank on purpose (Lisul, 2026-11-04,
  KAN-625). `_Planned.add` puts it in `_Planned.kept_blank`
  (`worker.CATCH_ALL_BLANK`) before any Claude call: Claude never drafts
  it, the Answer bank never answers it, and Needs you never asks it.
  Verifying notes it as blank on purpose and does not hold it, and it gets
  no "Claude wrote nothing" or High-stakes hold. A required catch-all box
  is still answered, briefly, as is every other optional question. Voleon's
  Ashby form showed why: KAN-601 let a new and relevant draft through to its
  "Additional information" box, and Lisul wanted nothing there.

- An essay that the editor's passes leave over the most that its length
  allows (`gates.length`: a stated sentence count, or its type's default
  when the form states none) also gets one shorter rewrite (`essays.CUT`)
  before the form is shown. If it is still over, it goes on the form, and
  its failed check holds the Application (Bedrock's 132 words of 120).
  An edit, this rewrite too, may hold a number that the draft or the
  sources hold, never one that neither holds (`writing._usable`). Each
  edit that wrote in the count the claim check gave was dropped before
  (Sierra, 2026-11-26), so both essays stayed at 157 and 145 words of 120.
- An essay that gives away how it was written (`essays.GIVEAWAY`: "my
  materials", "the posting says", "to be upfront") has those words in the
  flags of the editor's last pass, beside the gates' and the sameness
  checks', and is held if it still says them. Until KAN-774 (2026-12-21)
  it was drafted again whole, its draft, claim check and edits a second
  time (about 12,000 to 16,000 tokens), for words in one sentence that the
  editor never saw. WorkIt's `essays.write` keeps its `redraft` field for
  older app copies; Apply sends none.
- An essay is written from the Story bank as it is when the writing
  starts (`essays.answer`): the plan, the draft, the claim check and the
  editor read it then, and an edit saved while they run reaches the next
  form. Until KAN-774 (2026-12-15) a changed bank planned and wrote every
  essay again, up to twice (`BANK_EDITS`), after Lisul moved facts out of
  it during ENFOS's form (2026-11-26): each time a whole second essay
  pipeline against the student's daily Usage cap. A Student build reads
  the bank once a Start, with the profile (`student.profile_from_workit`).
- **The draft, the claim check and the editor read only what the plan
  picked** (`essays.picked`, KAN-774, option a): the Story bank sections
  that a plan's story or quote names, plus Education, Skills and the
  sections of Lisul's own typed facts (`essays.ALWAYS`), and the
  `<company>` lines that hold a quote or the plan's named fact, inside
  their `<source>`. The plan reads the whole bank, picks the facts, and
  the essay says only those, so the claim check judges it by the same
  facts. An essay whose plan quotes nothing (written from the closest
  facts) reads the whole bank, as before. The names and numbers gates
  read the same picked text; the truth check, which is code, still reads
  every source (`essays.own_facts`). A call that drafts one-off
  questions alone reads the profile only (`essays.profile_sources`).
- The names gate (`gates.traced`) checks each run of capitalized words
  against the essay's sources: the drafting prompt (Story bank, Stock
  answers, Company material with the Company brief, the posting) and the
  question. A run that joins names the sources hold passes (`gates.held`):
  "MongoDB Intelligent Workload Management" is the company and a brief
  name, and "Hitachi Rail's CTO" is two Story bank names. A one-word piece
  must be in the sources with its capital.
- The truth check (`apply/truth.py`, KAN-748) reads each written essay
  for claims that nothing Lisul gave holds (`essays.own_facts`: the
  profile, the Story bank, the Stock and core answers, and the Answer
  bank's answers in his own words, `source: lisul`: WorkIt's own-answer
  rule, so a reviewed draft of Claude's is no fact of his; and his answers
  to this form's Essay facts, `essays.TOLD`). It finds numbers,
  names (a single capitalized word inside a sentence, an acronym, and a
  sentence's first word that no source uses in lower case),
  a month or season outside his dates, and outcomes such as "adopted" or
  "went into use". The posting, the Company material and the question
  may also give a number or a name, never a date or an outcome. Its
  numbers are `Essay.unsupported` and the rest `Essay.claims`: each holds
  the Application with the claims named. Nothing is cut or rewritten,
  and judgment stays with the editor's claim check and the Pre-submit
  check. The file is WorkIt's `backend/app/auto_apply/truth.py`, byte for
  byte (`tests/test_truth.py` compares them): change the backend's file,
  then copy it here. An outcome counts as held only when a fact about the
  same project states that kind of effect (KAN-750): the project the
  sentence, or the nearest sentence before it, or the plan's story names,
  matched to a Story bank heading (a tool two projects share tells
  neither). One whose project it cannot tell is a claim. A Draft of a one-off question gets the same check (not the
  date part: the profile keeps dates as values) and needs Lisul when it
  finds a claim.
- The not-on-resume gate (`gates.on_resume`) reads the text of the
  profile's resume PDF. With no PDF, or one with no text, the gate passes
  every answer; `apply doctor` shows this as "Not-on-resume gate: off".

## What each stage costs

Every model call counts its usage under its stage (`apply.usage`): research,
plan, write, check, edit, review, fill, and the kind's own name for the rest
(`probe.typical`). Each stage keeps its calls, turns, input,
output, cache-read and cache-write tokens, and its calls per model. A
rehearsal's Record keeps them in `usage.json`, its summary line names the
four biggest stages after its tokens ("351,014 tokens (research 290k, edit
61k ×2)"), and each call's Trace line carries its own row. Measure a change
to a prompt, a cap or a model by these rows, before and after.

## Local planner comparison (KAN-1088)

The default is `essays.plan` v1. Set `APPLY_PLAN_VERSION=3` before starting
Apply, with a WorkIt API that has v3, to plan from the question's own
requests. Unset it to return to v1. Both ask and prompt routes use the same
kind registry. No stored bank format changes. Version 2 was a trial and
never merged.

Apply numbers the evidence for one request, and the planner cites line
numbers. The app restores the original lines before the existing quote,
missing-fact and company checks. The Markdown document title gets no number.
A valid ID proves text origin only. Review the meaning and the final essay,
including whether a writer inferred a habit or overstated a result.

V3 asks for the requests in the actual question and its full description.
The returned parts supply the plan's evidence requirements. Apply takes the
type from classification and leaves the writer's angle empty. The type still
guides the writer and existing policy checks. An uncited story is dropped.
The app keeps the parts no line backs in `Plan.missing`, separately from
`Plan.asks`, which controls whether to wait for the applicant. A partly
supported essay can still proceed under the existing closest-facts rule:
its writer gets those parts as `no_evidence` (`essays.write` 3, asked for
only with `essays.plan` 3) and is told to suggest no answer to them. An
opinion question sends none, since its answer is a pick among the closest
facts. Whether this lowers invented facts is not measured.
Whose line an ID is comes from the numbering, never from the model: its
`employer` flag only lets an employer's line count. The answer's shape is
defined once for the form, since Groq counts the schema as input. Its list
of parts has no `maxItems`: with it, Gemini refused the whole format ("too
many states for serving"), so a form too large for Groq had no model left
and failed (December 28). Apply keeps the first 20 parts itself.

Nothing points the model at a line. Hints matched by shared words were
tried and dropped: most questions name no topic, so they matched on "one"
or "two", and a blind comparison preferred the plans without them 19 to 4.

A bank of more than 8,000 characters is cut on WorkIt to the stories
nearest the questions (`story_ranking.shortlist`), only when every
question shares a word with a story. It keeps whole stories, about 70% of
their text, and the original IDs, and the schema takes only the lines
shown. That saves 12% of the request's input, and the blind comparison
found those plans as good as the whole bank's. The ranking reads only the
questions, so the whole bank goes when a student asks for an answer again
(`redo`) or the posting lists the prompts (`<asked_in_description>`). A
form's length limit and other instruction words are no topic: "Limit 200
characters" once matched a story about rate limits and cut the best one.

When the plan names a brief fact in `company_fact` but cites no line for
its one employer request, Apply backs that request with the fact's line
(`_fact_quoted`), as in v1. With two such requests it asks, since which
one the fact answers would be a guess.

Whether a line supports the request (managed or took part, certified or
trained) is the planner's judgment, by its instructions, and a cited line
can still fall short of its claim. Two checks were tried and dropped:

- **Word patterns** overruled more right citations than wrong ones.
- **A mark on each part**, whether its lines say what the request asks
  (`stated`), cost more than it caught (December 28, local Qwen). As a
  warning to the writer, it cut the misleading lines used with no warning
  from 8 to 3 of 27. But on 24 real questions the plans cited 42 lines, not
  63, 6 questions waited for the applicant, not 3, and the blind lead over
  v1 fell from 10 to 3 to 8 to 7. As a stop, 9 of the 24 would wait.
