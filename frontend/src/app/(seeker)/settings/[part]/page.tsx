import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { infoPart } from "../application-info/sections";

type Props = { params: Promise<{ part: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { part } = await params;
  return { title: infoPart(part)?.label ?? "Settings" };
}

/** /settings/<part>, one of Application Info's parts (2026-12-21,
 *  ../application-info/sections.ts): the address only, as each section's
 *  page. Settings is always a modal, drawn by ../layout.tsx on a hard load
 *  and ../../@modal/(.)settings on a soft navigation, with every part in it.
 *  Settings' own sections have folders of their own, which win over this
 *  one; anything else under /settings is a 404. */
export default async function Page({ params }: Props) {
  const { part } = await params;
  if (!infoPart(part)) notFound();
  return null;
}
