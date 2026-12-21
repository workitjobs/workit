import { notFound } from "next/navigation";

import { infoPart } from "../../../settings/application-info/sections";

/** /settings/<part> intercepted: the address only, as the full route's page
 *  (../../../settings/[part]/page.tsx); the modal draws the part
 *  (../layout.tsx). */
export default async function Page({ params }: { params: Promise<{ part: string }> }) {
  const { part } = await params;
  if (!infoPart(part)) notFound();
  return null;
}
