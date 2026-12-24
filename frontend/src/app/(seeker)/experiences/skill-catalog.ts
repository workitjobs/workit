"use client";

import { useEffect, useState } from "react";

/**
 * WorkIt's skills list for the entry editor's Tools (KAN-894): the API's
 * `GET /skills/catalog` (`backend/data/skills.txt`) through
 * `app/api/skills`, which the browser keeps a day. Read once per page load
 * and shared by every form that opens; a failed read is no list, and the
 * next form reads again. With no list, Tools still takes every typed name:
 * the catalog only suggests.
 */

let read: Promise<string[]> | null = null;

function readCatalog(): Promise<string[]> {
  read ??= fetch("/api/skills")
    .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
    .then((body: { skills?: unknown }) =>
      Array.isArray(body.skills) ? body.skills.filter((s) => typeof s === "string") : [],
    )
    .catch(() => {
      read = null;
      return [];
    });
  return read;
}

/** The catalog's names, empty until they come (or when `on` is false: a
 *  form with no Tools field reads nothing). */
export function useSkillCatalog(on: boolean): string[] {
  const [skills, setSkills] = useState<string[]>([]);
  useEffect(() => {
    if (!on) return;
    let live = true;
    readCatalog().then((names) => live && setSkills(names));
    return () => {
      live = false;
    };
  }, [on]);
  return skills;
}
