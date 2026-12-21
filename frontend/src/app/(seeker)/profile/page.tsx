"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/**
 * /profile, a forward only. My Profile went into Home on 2026-12-19: Home's
 * right rail shows the student's card, and Settings' Personal Details edits
 * the photo, the name, the headline and Contact & Links. The address stays
 * for old links and bookmarks, and goes to Home.
 *
 * The forward runs here, not in next.config.ts: extension versions before
 * KAN-550 open /profile#writing-samples, and a hash never reaches the
 * server, so only the page can send that one to Application Info's Writing
 * Samples. A full load there, since Writing Samples reads the hash once, as
 * it mounts.
 */
export default function ProfilePage() {
  const router = useRouter();
  useEffect(() => {
    if (window.location.hash === "#writing-samples") {
      window.location.replace("/auto-apply/info#writing-samples");
    } else {
      router.replace("/home");
    }
  }, [router]);
  return null;
}
