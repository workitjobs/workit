"use client";

import { PhoneIcon } from "@phosphor-icons/react/ssr";
import { useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { MailIcon, PinIcon } from "@/components/icons";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/text-field";
import { useToast } from "@/components/ui/toast";
import { updateProfile, type ApplicantProfile } from "@/lib/profile-actions";
import { webLink } from "@/lib/profile-links";

import { GROUP_HEADING } from "../../field-styles";
import { GitHubGlyph, LinkedInGlyph, OtherLinkGlyph, WebsiteGlyph } from "../../link-glyphs";
import { useUnsavedChanges } from "../unsaved-changes";

/** The four link fields (KAN-262), in the order they list. Hiring systems ask
 *  for these by name, so the autofiller puts each in its own box; any other
 *  profile goes in Other Link. */
const LINKS = [
  {
    key: "linkedin_url",
    label: "LinkedIn",
    Icon: LinkedInGlyph,
    placeholder: "linkedin.com/in/your-name",
  },
  { key: "github_url", label: "GitHub", Icon: GitHubGlyph, placeholder: "github.com/your-name" },
  {
    key: "portfolio_url",
    label: "Portfolio or Website",
    Icon: WebsiteGlyph,
    placeholder: "your-name.com",
  },
  // No example text: any site named here read as the only kind it takes.
  { key: "other_url", label: "Other Link", Icon: OtherLinkGlyph, placeholder: undefined },
] as const;

const FIELDS = [
  "contact_email",
  "phone_number",
  "location",
  ...LINKS.map((link) => link.key),
] as const;
type Field = (typeof FIELDS)[number];
type Draft = Record<Field, string>;
type LinkKey = (typeof LINKS)[number]["key"];

const draftOf = (p: ApplicantProfile): Draft =>
  Object.fromEntries(FIELDS.map((key) => [key, p[key] ?? ""])) as Draft;

/** The value a field saves: trimmed, and empty as null, which clears it. */
const valueOf = (text: string) => text.trim() || null;

/**
 * Contact & Links: the contact email, the phone, where the student lives and
 * four links, the one place each is edited. My Profile edited them in place
 * until it was folded into Home (2026-12-19); Home's profile card shows them
 * and its Edit Profile opens this section. The resume header prints them, the
 * autofiller and WorkIt Auto Apply fill forms with them (GET
 * /applicants/{id}/profile), and Application Info's address falls back to the
 * location.
 *
 * The same form as Personal Details above it: every field always open, one
 * Save and Discard pinned to the foot of what scrolls, the unsaved-changes
 * guard. Save sends only what changed; an emptied field clears.
 *
 * TWO GROUPS, SIDE BY SIDE WHERE THEY FIT: Contact (the email, the phone,
 * the location) and Links (the four links), each a column under its name,
 * as Application Answers' groups are. In one grid of seven fields the
 * location shared a row with LinkedIn, a contact fact beside a link (the
 * user's catch, 2026-12-19).
 *
 * THE CONTACT EMAIL IS EMPTY UNTIL THE STUDENT SETS ONE: empty means
 * employers see the sign-in email, which the hint names. Use Sign-In Email
 * puts it back in one click, rather than retyping it, and the sign-in email
 * in the box saves as empty, so the hint can still say which it is.
 *
 * EXAMPLE TEXT ONLY WHERE IT CANNOT PASS FOR A SAVED VALUE (`you@example.com`,
 * "Your phone number", "City, State"): on My Profile a realistic one read as
 * already filled in. Other Link has none: any site named there read as the
 * only kind of link it takes.
 *
 * A LINK IS CHECKED ON SAVE as the API checks it (`webLink`), and saved with
 * "https://" in front when typed without one, so the box and the saved value
 * agree. A link that is not a web address is named under its box, with an
 * example, and Save waits.
 */
export function ContactLinks({ profile }: { profile: ApplicantProfile }) {
  const router = useRouter();
  const toast = useToast();

  const [saved, setSaved] = useState(profile);
  const [draft, setDraft] = useState<Draft>(() => draftOf(profile));
  const [badLinks, setBadLinks] = useState<ReadonlySet<LinkKey>>(new Set());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const signIn = profile.email.toLowerCase();
  const typedEmail = draft.contact_email.trim().toLowerCase();
  /** A field's saved value; the sign-in email as the contact email saves as
   *  empty, which means the same. */
  const saves = (key: Field, text: string) => {
    const value = valueOf(text);
    return key === "contact_email" && value?.toLowerCase() === signIn ? null : value;
  };

  const savedDraft = draftOf(saved);
  const changed = FIELDS.some((key) => saves(key, draft[key]) !== saves(key, savedDraft[key]));
  useUnsavedChanges(changed);

  function set(key: Field, value: string) {
    setDraft((d) => ({ ...d, [key]: value }));
    if (badLinks.has(key as LinkKey)) {
      setBadLinks((b) => new Set([...b].filter((k) => k !== key)));
    }
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!changed || saving) return;
    setError(null);

    const values: Record<Field, string | null> = Object.fromEntries(
      FIELDS.map((key) => [key, saves(key, draft[key])]),
    ) as Record<Field, string | null>;
    const bad = new Set<LinkKey>();
    for (const { key } of LINKS) {
      const link = webLink(draft[key]);
      if (link === "invalid") bad.add(key);
      else values[key] = link;
    }
    setBadLinks(bad);
    if (bad.size) {
      document.getElementById(`contact-${[...bad][0]}`)?.focus();
      return;
    }

    const fields = Object.fromEntries(
      FIELDS.filter((key) => values[key] !== (saved[key] || null)).map((key) => [key, values[key]]),
    );
    setSaving(true);
    try {
      const { profile: updated, error: saveError } = await updateProfile(fields);
      if (saveError || !updated) {
        setError(saveError ?? "Something went wrong. Please try again.");
        return;
      }
      setSaved(updated);
      setDraft(draftOf(updated));
      toast.show({ message: "Your contact details are saved." });
      router.refresh();
    } catch {
      setError("Could not reach the server.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save} className="flex flex-col gap-4">
      <p className="text-body text-ink-meta">
        How employers reach you. Your resumes print these, and Auto Apply fills them in.
      </p>
      <div className="grid grid-cols-1 gap-x-4 gap-y-6 @xl/main:grid-cols-2">
        <Group title="Contact">
          <div className="flex flex-col gap-1">
            <TextField
              id="contact-contact_email"
              label="Contact Email"
              labelIcon={MailIcon}
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={draft.contact_email}
              onChange={(event) => set("contact_email", event.target.value)}
              aria-describedby="contact-email-hint"
            />
            <p id="contact-email-hint" className="text-note text-ink-meta">
              {typedEmail === signIn
                ? "This is your sign-in email."
                : !typedEmail
                  ? `Employers see your sign-in email, ${profile.email}.`
                  : "The email employers see, instead of your sign-in email."}
            </p>
            {typedEmail && typedEmail !== signIn && (
              <Button
                type="button"
                variant="ghost"
                size="section"
                className="self-start"
                onClick={() => set("contact_email", profile.email)}
              >
                Use Sign-In Email
              </Button>
            )}
          </div>
          <TextField
            id="contact-phone_number"
            label="Phone"
            labelIcon={PhoneIcon}
            type="tel"
            autoComplete="tel"
            placeholder="Your phone number"
            value={draft.phone_number}
            onChange={(event) => set("phone_number", event.target.value)}
          />
          <div className="flex flex-col gap-1">
            <TextField
              id="contact-location"
              label="Location"
              labelIcon={PinIcon}
              autoComplete="address-level2"
              placeholder="City, State"
              maxLength={100}
              value={draft.location}
              onChange={(event) => set("location", event.target.value)}
              aria-describedby="contact-location-hint"
            />
            <p id="contact-location-hint" className="text-note text-ink-meta">
              Where you live, as forms ask it: city and state.
            </p>
          </div>
        </Group>
        <Group title="Links">
          {LINKS.map(({ key, label, Icon, placeholder }) => {
            const id = `contact-${key}`;
            const bad = badLinks.has(key);
            return (
              <div key={key} className="flex flex-col gap-1">
                <TextField
                  id={id}
                  label={label}
                  labelIcon={Icon}
                  type="text"
                  inputMode="url"
                  autoComplete="url"
                  placeholder={placeholder}
                  maxLength={500}
                  value={draft[key]}
                  onChange={(event) => set(key, event.target.value)}
                  aria-invalid={bad || undefined}
                  aria-describedby={bad ? `${id}-error` : undefined}
                />
                {bad && (
                  <p id={`${id}-error`} className="text-note text-danger">
                    {placeholder
                      ? `Enter a web address, such as ${placeholder}`
                      : "Enter a web address."}
                  </p>
                )}
              </div>
            );
          })}
        </Group>
      </div>

      {/* Pinned to the foot of what scrolls, as Personal Details' is. */}
      <div className="bg-panel border-border-subtle sticky bottom-0 z-10 flex flex-col gap-3 border-t py-4">
        {error && (
          <p role="alert" className="text-note text-danger">
            {error}
          </p>
        )}
        <div className="flex gap-3">
          <Button type="submit" disabled={!changed || saving}>
            {saving ? "Saving…" : "Save"}
          </Button>
          {changed && !saving && (
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setDraft(draftOf(saved));
                setBadLinks(new Set());
                setError(null);
              }}
            >
              Discard
            </Button>
          )}
        </div>
      </div>
    </form>
  );
}

/** A column of fields under its name, as Application Answers' groups are
 *  (../../auto-apply/info/application-answers.tsx). */
function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <h4 className={GROUP_HEADING}>{title}</h4>
      {children}
    </div>
  );
}
