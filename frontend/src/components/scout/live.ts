/**
 * Scout's two off switches. Both are off, so **no AI chat reaches a student
 * today**: not Scout's job questions, not intake on Experiences, not the
 * resume editor's assistant. Their API routes stay, and nothing on the
 * website calls them. The AI Usage admin page (lib/ai-usage.ts, `REACHABLE`)
 * reads both, so a feature shows there only while a student can reach it.
 *
 * Their own module, not ./scout-buttons.tsx: server components read them,
 * and a value a server component imports from a "use client" file arrives
 * as a client reference, which is never false.
 */

/**
 * Whether Ask Scout works. Off (2026-11-02) while it does not: the panel's
 * hint to use it is hidden, and a job's Ask Scout button (a card's, a job
 * page's) is not drawn at all (2026-11-09). It stood faded in its place,
 * `soon` with a "Coming Soon" tooltip (KAN-569), and the user wanted it gone:
 * a dead button in every card's action row is one more thing to look past.
 * The resume editor's assistant (KAN-221) lives in Scout's panel and is off
 * with it, on the desktop (editor.tsx) and the phone (phone.tsx). Set it to
 * true to bring them all back at once.
 */
export const ASK_SCOUT_LIVE = false;

/**
 * Whether Fill With Scout is offered. Off (2026-11-07, KAN-732) until it
 * gets a new place in the app, which is still open: it sat at the top of
 * Experiences as the last way into Scout while the rest of Scout is off
 * (`ASK_SCOUT_LIVE` above, the bar's launcher in (seeker)/layout.tsx). The
 * landing site keeps describing Scout meanwhile, on purpose.
 *
 * Off, Experiences shows no Fill With Scout and takes no panel, so intake
 * has no way in ((seeker)/experiences/page.tsx, bank-screen.tsx and
 * loading.tsx), and the Jobs page's Import Your Resume imports the upload in
 * place instead of opening intake's import ((seeker)/jobs/bank-prompt.tsx).
 * Intake's code and the API's intake routes stay as they are. Set it to true
 * to bring all of it back at once.
 */
export const FILL_WITH_SCOUT_LIVE = false;
