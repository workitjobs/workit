import { notFound } from "next/navigation";

/**
 * Every address no other page has is the 404 (app/not-found.tsx), drawn
 * between the marketing header and footer. Without this page the seeker
 * `@modal` slot's `[...catchAll]`, which matches every path, took them, and
 * the seeker layout sent a signed-out visitor to /login: /features and any
 * mistyped address opened the sign-in page (2026-12-24).
 *
 * It keeps the slot's folder name: Next allows one name for the same
 * dynamic segment. The slot's own page stays, since Settings needs it to
 * close on a link out and to open again with fresh data.
 */
export default function UnknownAddress() {
  notFound();
}
