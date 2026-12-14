"use client";

import { useEffect } from "react";

import { rememberViewed } from "../recently-viewed";

/** Records the job for Recently Viewed (../recently-viewed.ts) once its own
 *  page shows. Draws nothing. */
export function RememberViewed({
  id,
  title,
  company,
  logo,
}: {
  id: string;
  title: string;
  company: string;
  logo: (string | null)[];
}) {
  const logoKey = logo.join(" ");
  useEffect(() => {
    rememberViewed({ id, title, company, logo: logoKey.split(" "), at: Date.now() });
  }, [id, title, company, logoKey]);
  return null;
}
