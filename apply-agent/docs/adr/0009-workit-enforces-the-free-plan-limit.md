# WorkIt enforces the Free plan's 2 sends a day

A student's Plan lives on their WorkIt account (`plan`, Free unless set): Free sends at most 2 Applications a day through Apply, and Paid, a subscription, is held only to the Daily cap (25). WorkIt counts the sends and refuses to start a new Application past the limit, in the usage check each Application already asks for; the app shows the count. Every send Apply makes counts: Auto-submit, Approve and submit, and a Request. An Application that Didn't go through, and a form the student submits with the extension in their own Chrome, do not. The day resets at the student's local midnight, from the time zone the app sends. Decided 2026-11-30; billing is a separate ticket.

## Considered options

- **Enforce it in the app** (a `daily_cap` of 2 in the Student build). Rejected: the app runs on the student's Mac, so a local count is easy to reset or patch, and it would not hold across two Macs.
- **Count every fill, sent or not.** Rejected: a site that breaks a fill would spend a free student's day on nothing.
- **Fill past the limit and hold the forms.** Rejected: each fill costs model time WorkIt pays for, for forms that can't be sent until tomorrow.
- **Let Requests skip the limit**, as they skip the caps. Rejected: pasting links would make the limit meaningless.

## Consequences

- A free student's run needs WorkIt to start each Application.
- At 2 sent, Apply starts no new form that day; forms already open can still be sent when the student approves them.
- Moving the limit (another number, per-company limits, a trial) is a WorkIt change with no app release.
