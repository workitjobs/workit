/**
 * The side gutter every seeker page takes, and the top bar with it, so the
 * two line up: one copy in ../../shared-ui/gutter.ts, which WorkIt Auto
 * Apply's window reads too. Its own module because a layout file may only
 * export what Next.js expects of one.
 */
export {
  PAGE_BLEED as SEEKER_BLEED,
  PAGE_GUTTER as SEEKER_GUTTER,
} from "../../shared-ui/gutter.ts";
