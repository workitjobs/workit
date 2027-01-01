---
name: write-tests
description: Decide which tests a change needs, then write them. Use before adding or changing any test, for a new feature, a bug fix, or a request for a feature's test suite.
---

# Write tests

The goal is a small set of useful tests that run fast, so that nobody has to cut
them later. Walk the feature's **workflow** and write a test only for a behaviour
that no test checks yet. Each test goes **red** when its own behaviour breaks.

Work as a QA engineer does: **grill** the feature with tests that try to break
it, and take the expected result from what the feature is meant to do, since the
code may be wrong. The bugs this finds are a bonus.

Keep every test that enforces the feature or found a real bug. Drop a case that
the real workflow can never reach, and go on to the next.

**Match the effort to the change.** Test the part of the feature that the change
touches, and aim for about 5 minutes. Walk the whole feature only when it is new
or the user asks for its whole test suite.

Read the folder's `CLAUDE.md` first for its fixtures and commands. Its stricter
test rules win over this skill.

## Steps

### 1. Walk the workflow

Follow the code from what starts the feature (a click, a request, a schedule) to
its last result (a reply, a saved row, a file), and number the steps. Mark the
steps that the change touches: only those get tests.

For each marked step, list:

- **The behaviour:** what goes in, and what must come out or be saved.
- **The corner cases:** as many as you can think of. These questions only start
  you off:
  - Input: is it empty, missing, at or past its limit, or malformed?
  - Person: are they signed out, or asking for another student's data?
  - State: is it already done, deleted, changed meanwhile, or run twice?
  - Failure: a model, a service or the database fails here. What must stay
    unsaved?
- **The effect on the system:**
  - Queries: does their number grow with the rows? Do they load more than the
    step uses?
  - Writes: do rows that belong together save together? Can two requests at once
    make a duplicate or lose a change?
  - Connections: is one held open during a slow call, such as a model's?
  - Other features: what else reads or deletes these rows?

Then cut the list with the verdicts in [`test-review`](../test-review/SKILL.md).
A corner case stays only when the code takes, or should take, a different path
for it. A system effect stays when this step can cause it.

Done when every marked step has its behaviour and an answer to each question.

### 2. Settle bugs and doubts

Do this whenever one appears, in any step:

- **A bug:** prove it with a short run. Show the user the input, the wrong result
  and your fix. After their yes, fix it, with a test that was red before the fix.
- **A doubt:** two features conflict, a comment or doc is out of date, or the
  right behaviour is unclear. Ask the user all the questions together, each with
  your suggested answer.

Tests of that behaviour wait for the answer. Go on with the rest.

### 3. Find what is already tested

Search the tests for each item by route, function and error message. If a test
would already go red, add nothing. If a test has the setup and checks the same
rule, extend it. Write a new test only for what is left.

### 4. Write simple, fast tests

- **One behaviour, one test,** named as its rule, such as
  `test_another_student_cannot_read_the_written_answers`. The same rule on many
  inputs or routes, such as "another student is refused" on six routes, is one
  test that names the one that failed. Different rules stay separate.
- **Start at the step under test.** Seed only the rows it needs, act once, and
  check the result in a few plain lines. One test may run the whole workflow, to
  check that the steps connect.
- **Run the real code.** Fake only what is outside the app: a model, a paid
  service, the network.
- **For a refusal,** check its reason and that nothing was saved: another rule
  may have refused first.
- **For database performance,** count the queries with a few rows and with more:
  the number stays the same. A time limit fails on a busy computer.
- **Use the cheapest level that reaches the rule:** a function, then a route,
  then a browser. Use the database only when the rule does.
- **Reuse what is slow.** Make a PDF, a parsed file or a compiled script once for
  every test that reads it. Use the folder's database fixture and its open
  connection, and seed with one commit.
- **Wait for an event,** never a fixed time.

Time the new tests (`--durations=10` in pytest). Done when no slow part is left
that can be shared or removed.

### 5. See each one go red

Break the behaviour in the app code, run its test, then undo that one edit by
hand, so that other uncommitted work stays. A test that was red before its code
existed has done this already. Fix or delete a test that stays green.

Done when every new or extended test went red for its own break, and all pass on
the restored code.

### 6. Report

Keep it short:

- **Tests:** each new or extended one as `file:line` and test name, what it
  checks in a few words, and their total run time.
- **Bugs:** what you found, and whether it is fixed.
- **Questions:** what the user must still decide.
