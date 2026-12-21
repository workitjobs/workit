"use client";

import { useState, useTransition } from "react";

import { Switch } from "@/components/shadcn/switch";
import { updateProfile } from "@/lib/profile-actions";

/** The profile's on/off settings, each one a switch in a Settings row. */
type SwitchField = "job_alerts_enabled" | "optional_cover_letters";

/**
 * A Settings row's switch that saves one of the profile's on/off fields
 * (PATCH .../profile): New Matches' `job_alerts_enabled` (KAN-298) and
 * Auto Apply's `optional_cover_letters` (KAN-1075). Optimistic: it flips
 * at once and rolls back only if the save fails. The row's title and line
 * name it, by their ids.
 */
export function ProfileSwitch({
  field,
  initialEnabled,
  labelledBy,
  describedBy,
}: {
  field: SwitchField;
  initialEnabled: boolean;
  labelledBy: string;
  describedBy: string;
}) {
  const [enabled, setEnabled] = useState(initialEnabled);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function toggle(next: boolean) {
    setEnabled(next);
    setError(null);
    startTransition(async () => {
      const { error } = await updateProfile({ [field]: next });
      if (error) {
        setEnabled(!next); // roll back
        setError(error);
      }
    });
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <Switch
        checked={enabled}
        disabled={pending}
        onCheckedChange={toggle}
        aria-labelledby={labelledBy}
        aria-describedby={describedBy}
      />
      {error && (
        <p role="alert" className="text-note text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
