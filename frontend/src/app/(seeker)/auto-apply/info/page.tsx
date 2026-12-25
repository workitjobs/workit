"use client";

import { useEffect } from "react";

import { hashHref } from "../../settings/application-info/sections";

/**
 * /auto-apply/info, Application Info's address while it was a tab of Auto
 * Apply (until 2026-12-21): it forwards to the Settings section an old
 * hash names, else the first part. The WorkIt Autofiller still opens
 * `/auto-apply/info#writing-samples`, and a hash never reaches the server,
 * so a server redirect would send that to the first part.
 *
 * A FULL LOAD, NOT THE ROUTER: a soft move opens Settings over this empty
 * page, and closing it went back here, which opened Settings again. A full
 * load opens it over Home, and closing goes there. Writing Samples also
 * reads the hash only as it mounts.
 */
export default function OldApplicationInfoPage() {
  useEffect(() => {
    window.location.replace(hashHref(window.location.hash));
  }, []);
  return null;
}
