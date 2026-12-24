import { PrimaryButton } from "./buttons";
import { site } from "./data";
import { SessionSwap } from "./session-swap";

/**
 * A hero's one call to action (KAN-1126, the user's pick, 2026-12-24): Get
 * started for free, to /signup, where Google, LinkedIn and email all wait;
 * or Open WorkIt for a signed-in student, as in the header (`SessionSwap`:
 * both are drawn, and landing.css shows one by <html data-signed-in>, so
 * the page stays prerendered). The home hero and every feature page's hero
 * draw it.
 *
 * It took the place of the Google and LinkedIn pair with its email link.
 * Beside the header's two buttons and, once the Mac app launched, a
 * Download for Mac, a visitor met four ways to sign up, all in one grey,
 * and none read as the main one. The pair still closes every one of these
 * pages (closing-cta.tsx).
 */
export function GetStartedButton() {
  return (
    <SessionSwap
      signedOut={
        <PrimaryButton href={site.primaryCta.href} size="lg">
          {site.primaryCta.label}
        </PrimaryButton>
      }
      signedIn={
        <PrimaryButton href="/go-home" prefetch={false} size="lg">
          Open WorkIt
        </PrimaryButton>
      }
    />
  );
}
