---
name: test-review
description: Judge which existing tests to keep, group or cut, with proof for each. Use only when the user asks for it, on files, a folder or all tests, such as "use the test review skill on all backend folder tests" or "which of these tests are redundant?".
---

# Test review

Find the tests that the app does not need, and the ones that repeat slow setup.
Show the user the proof, then remove or group only what they approve.

A test stays when it checks **anticipated behaviour**: something the code is
meant to do. It goes **red** when that behaviour breaks.

## Verdicts

Judge each test in this order. The first match wins.

1. **Cut: it is made up.** It checks its own setup, not the app: a fake's reply,
   cached content, a library, or a hard-coded value that no rule asks for, such
   as a prompt's wording. Name the line that shows it.
2. **Cut: its subject is gone.** The code or feature was removed for good.
3. **Cut: it is a duplicate.** Another test checks the same behaviour and gets
   the same result, only with a different setup or input. An input that takes a different path in the code is a corner case, not
   a duplicate.
4. **Keep: it checks anticipated behaviour.** That is any of these:
   - a rule: a limit, a refusal, an order, a format, or an exact value that
     someone chose;
   - the logic flow of a feature: this input or action leads to that result;
   - a corner case that the code is meant to handle;
   - a past bug, sign-in, privacy, money, data loss or the submit guards.

   Look for the behaviour in the code, a `CLAUDE.md`, `docs/`, an ADR, or the
   test's commit (`git log -S`).
5. **Ask: any doubt,** such as whether the behaviour still fits the app.

Then look at each Keep again. Change it to **Group** only when it:

- **reads the same slow result as another test,** such as one PDF; or
- **runs the same check on another input.** Loop over the inputs, collect the
  failures by name, and make each name only its own: one input's failure must
  not make the next look wrong.

Carry over every assertion, and cache what can be reused. Tests of different
rules stay separate even when their setup is the same: together, the first
failure hides the rest and the test's name no longer says what broke.

## Steps

### 1. Set the scope

Take the scope from the user's words:

- **files or a feature:** those tests;
- **a folder,** such as "all backend folder tests": every test in it
  (`backend/tests/`), and none outside it;
- **"all tests", with no folder:** every test in the repo;
- **no scope:** ask for one.

Say the scope and its number of test files in one line, then start. Put tests of
the same or similar features in one batch. Start with the slowest.

### 2. Read and check

Run at most 4 batches at a time. Each batch gets two background agents, one after
the other. Both get the Verdicts section word for word, and both only read: they
edit nothing and run no tests.

- **Reader:** reads every test in the batch, with the code and docs behind it.
  Returns each test's name, line, verdict and the behaviour it checks, with proof
  (`file:line`) for each Cut, Group and Ask.
- **Checker:** gets only the reader's Cuts and Groups, and tries to prove each one
  wrong. A wrong or unclear one becomes Keep.

A batch is done when every test in it has a verdict and every Cut and Group is
checked.

### 3. Prove

Work in a scratch copy, with a time limit on every run. For each duplicate Cut
and each Group:

1. Run the test that stays. It must pass.
2. Break that behaviour once in the app code and run the test again. It must go
   red because of that break.

If either fails, or the run hangs, the verdict becomes Keep.

### 4. Report

Open the proof of each Cut yourself. Write out the results after every 4 batches,
then go on to the next 4. Name every test in full each time, as `file:line` and
test name, such as `test_sent_resumes.py:317`
`test_replacing_an_upload_freezes_the_old_files_sent_resumes`; for one case of a test, add its
case name. The user has not read the files, so a line number alone means nothing
to them. Keep it short:

- the number of tests to keep, cut and group;
- one table of the Cuts and Groups: test, reason, proof;
- questions, only where the user must decide: each Ask, and each Cut of a test
  for sign-in, privacy, money, data loss or the submit guards, even when proven.

After the last batch, ask the user which ones to apply. Change no test before
their yes. Then change only the approved ones and run the changed files.
