import { notFound, redirect } from "next/navigation";

import {
  infoPart,
  MOVED_PARTS,
  partHref,
  type InfoPartKey,
} from "../../../settings/application-info/sections";

/**
 * An address of Application Info from when it was a tab of Auto Apply
 * (until 2026-12-21): it forwards to the part's Settings section
 * (../../../settings/application-info/sections.ts says why), and a card
 * that was a page of its own until 2026-11-24 (Transcript, Writing
 * Samples, Workday Sign-Up) to Files & Sign-Up. Old links and bookmarks
 * keep working; an unknown part is a 404.
 */
export default async function OldInfoPartPage({
  params,
}: {
  params: Promise<{ section: string }>;
}) {
  const { section } = await params;
  if (MOVED_PARTS[section]) redirect(MOVED_PARTS[section]);
  if (!infoPart(section)) notFound();
  redirect(partHref(section as InfoPartKey));
}
