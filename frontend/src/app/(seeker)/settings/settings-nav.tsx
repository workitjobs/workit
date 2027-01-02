"use client";

import type { ComponentType } from "react";

import { LightningRoundedIcon } from "@/components/custom-icons";
import { BellIcon, IntegrationsIcon, LockIcon, UserIcon } from "@/components/icons";
import { SideNav } from "@/components/side-nav";

import { INFO_PARTS, type InfoPartKey } from "./application-info/sections";

/** Settings' own sections, in nav order, each drawn on its own
 *  (./sections.tsx). Each has its own address, /settings/<key>, which the
 *  modal keeps in the address bar. */
export const SECTIONS = [
  { key: "personal", label: "Personal Details", Icon: UserIcon },
  { key: "security", label: "Sign-In & Security", Icon: LockIcon },
  { key: "notifications", label: "Notifications", Icon: BellIcon },
  { key: "integrations", label: "Integrations", Icon: IntegrationsIcon },
  // KAN-1075: what WorkIt Auto Apply writes, with the sidebar's Auto Apply bolt.
  { key: "auto-apply", label: "Auto Apply", Icon: LightningRoundedIcon },
] as const satisfies readonly {
  key: string;
  label: string;
  Icon: ComponentType<{ className?: string }>;
}[];

export type SectionKey = (typeof SECTIONS)[number]["key"];

/** What the menu can open: a section of Settings' own, or a part of
 *  Application Info, which Settings draws in one block
 *  (./application-info/application-info.tsx). */
export type MenuKey = SectionKey | InfoPartKey;

/**
 * The menu, in order: Settings' own sections, then Application Info's parts
 * under its name (2026-12-21, ./application-info/sections.ts says why).
 * The group keeps the name students knew from Auto Apply's tab.
 */
export const MENU: readonly {
  key: MenuKey;
  label: string;
  Icon: ComponentType<{ className?: string }>;
  group?: string;
}[] = [
  ...SECTIONS,
  ...INFO_PARTS.map((part, i) => ({ ...part, group: i === 0 ? "Application Info" : undefined })),
];

export const isInfoPart = (key: MenuKey): key is InfoPartKey =>
  INFO_PARTS.some((part) => part.key === key);

/**
 * The modal's section nav: the shared side menu (components/side-nav.tsx),
 * a column beside the section from sm and a row that scrolls sideways
 * above it on a phone. Each item is a real link to its address (open it in
 * a new tab, copy it), but a plain click switches the section in place
 * (`onSelect`), with no navigation, so the other sections and their
 * unsaved edits stay as they were (../settings-modal.tsx).
 */
export function SettingsNav({
  active,
  onSelect,
}: {
  active: MenuKey;
  onSelect: (key: MenuKey) => void;
}) {
  return (
    <SideNav
      label="Settings"
      items={MENU.map(({ key, label, Icon, group }) => ({
        key,
        label,
        Icon,
        group,
        href: `/settings/${key}`,
      }))}
      active={active}
      onSelect={(key) => onSelect(key as MenuKey)}
    />
  );
}
