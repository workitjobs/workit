/**
 * Whether the Desktop App page is shown (`/auto-apply/desktop`, the
 * download page for WorkIt Auto Apply, the Mac app). Archived on
 * 2026-12-21 (the user's call): Auto Apply was the queue under three tabs,
 * and the user found the page cluttered. With Application Info moved into
 * Settings the same day, the queue stands alone under no tabs. The Mac app
 * is still offered on the public `/download` page (frontend/CLAUDE.md, "The
 * Mac app's offers wait for its build").
 *
 * Off, Auto Apply has no Desktop App tab (../auto-apply-tabs.tsx) and the
 * address goes to the queue (./page.tsx). The page and its scenes stay as
 * they are; set it to true to bring the tab and the page back at once.
 */
export const DESKTOP_APP_LIVE = false;
