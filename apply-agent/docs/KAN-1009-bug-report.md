# KAN-1009: Answering a "Needs You" Question Removes the Job From the Screen

## The Bug

When running `uv run apply app` on Windows and answering a "Needs You"
question (a field the form left blank for the user to fill), two things go
wrong:

1. The answer is never placed on the form. The console prints:
   ```
   Pylon | couldn't fill 'What is your current visa status?' in place
   (ClaudeError: WorkIt Auto Apply doesn't let a model drive the form: ...):
   type it on the page, or press Fill again.
   ```
2. Shortly after, the job's tile disappears from the Apply window, even
   though the Chrome browser with the form stays open.

This is **not** about AI usage running out.

## How the Trace Went

### Step 1 — Follow the error message

The "couldn't fill" message comes from `_fill_answer()` in `rehearsal.py`.
That function decides how to place the answer on the form based on a flag
called `build.STUDENT`.

### Step 2 — Check the flag

`build.STUDENT` is `False` in a Developer checkout. It becomes `True` only
in the compiled Student download. Running `uv run apply app` from a checkout
is a Developer checkout, so the flag is `False`.

### Step 3 — Trace the code path

When `build.STUDENT` is `False`, the function takes the Rescue path: it asks
Claude to find the field on the page and type the answer. But `uv run apply
app` has no Claude — it uses a stand-in called `NoClaude`, whose `drive()`
method always raises `AIModelError`.

The function catches the error, marks the fill as failed, prints the message,
and returns. The Fill engine (which can fill the field without any model) is
never tried.

### Step 4 — Trace the tile vanishing

After the fill fails, the hold loop keeps running. On each pass it makes
calls to Chrome through CDP (Chrome DevTools Protocol). On Windows, the CDP
connection can drop. When it does, the page appears "closed" to Playwright
even though the Chrome window is still visible. The hold loop exits, the
worker thread dies, the run ends, and the idle screen replaces the tile.

The tile vanishing is a separate issue from the fill error. They look
connected because the failed fill leaves the form stuck on "Needs You" until
the CDP drop happens.

## Root Cause

Two independent bugs:

| Bug | Cause |
|-----|-------|
| Fill always fails | `build.STUDENT` is `False` in a Developer checkout, so the code picks the Rescue path, which needs Claude. There is no Claude. The Fill engine path is skipped. |
| Tile vanishes | Windows CDP flakiness drops the connection to Chrome. The hold loop detects the page as gone and exits. |

## The Fix

### Fix 1 — Fall back to the Fill engine (in `_fill_answer()`)

When Rescue throws `AIModelError`, the function now catches it and falls back
to `_engine_fill()`. This way:

- A developer **with** Claude: Rescue works as before.
- A developer **without** Claude (`apply app`): falls back to the Fill
  engine, which needs no model.
- The Student build: uses the Fill engine directly (unchanged).

```python
# Before (line 1391):
else:
    rescue = Rescue(adapters.claude, ...)
    filled = rescue.field(...)  # always fails with NoClaude

# After:
else:
    try:
        rescue = Rescue(adapters.claude, ...)
        filled = rescue.field(...)
    except AIModelError:
        filled = _engine_fill(page, done, question, answer, own)
```

### Fix 2 — Always guard the fill (in `hold()`)

The hold loop wrapped the fill in a submit guard (`driving()`) only when
`build.STUDENT` was `True`. Since the fix above now runs the Fill engine in a
Developer checkout too, the guard must always be on — otherwise the engine's
field-fill actions could accidentally trigger a form submission through
JavaScript.

The other fills in the same loop (`redo`, `ask`) already use `driving()`
unconditionally, so this change is consistent.

```python
# Before (line 2375):
with driving() if build.STUDENT else nullcontext():
    fill(self._page, question, answer)

# After:
with driving():
    fill(self._page, question, answer)
```

## Why This Approach

- **Minimal change.** Two edits in one file. No new parameters, no new
  functions, no changes outside `rehearsal.py`.
- **No behavior change for existing paths.** The Student build still uses the
  Fill engine directly. A developer with Claude still uses Rescue. Only the
  NoClaude case gains the fallback.
- **The guard change is safe.** When Rescue works, the outer `driving()` guard
  rearms the submit guard before the fill and hands the page back after. Rescue
  arms its own guard inside, so the outer one is redundant but harmless. When
  the fill falls back to the engine, the outer guard is needed.

## Test Results

- 122 tests passed across the answering, fill, and guard test files.
- 0 new failures. The 3 failures seen are pre-existing (a Windows encoding
  issue, a TypeError in worker.py, and a Lever captcha assertion).
