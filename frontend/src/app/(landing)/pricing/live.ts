/**
 * Whether the Pricing page is shown (KAN-1044). Hidden for now (the user's
 * call, 2026-12-08): WorkIt has no billing yet, so every account is on Free,
 * and the page sold plans nobody could buy (./data.ts, `PAID_PLANS_ON_SALE`).
 *
 * Off, it hides every way to the page: the header's Pricing link, in the bar
 * and the phone menu (../header.tsx), and the footer's (../data.ts,
 * `site.footer`); and /pricing goes to the home page (next.config.ts). The
 * page, its plans and its FAQ stay as they are. Set it to true to bring all
 * of it back at once.
 *
 * A module of its own with no imports, as the Inbox's `INBOX_LIVE` is:
 * next.config.ts reads it, and the config cannot load the page's components.
 */
export const PRICING_LIVE = false;
