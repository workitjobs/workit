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
  // The sources as one value, so a new array with the same logos is no
  // new visit.
  const logos = JSON.stringify(logo);
  useEffect(() => {
    rememberViewed({ id, title, company, logo: JSON.parse(logos), at: Date.now() });
  }, [id, title, company, logos]);
  return null;
}
