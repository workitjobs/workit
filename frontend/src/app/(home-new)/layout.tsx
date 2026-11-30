import { Google_Sans } from "next/font/google";

import { cn } from "@/lib/cn";

import { jakartaSans } from "../fonts";

import { Footer } from "./footer";
import { Header } from "./header";
import "./landing.css";
import { SmoothScroll } from "./smooth-scroll";

/** Only for the "Sign up with Google / LinkedIn" buttons: Google's branding
 *  guidelines require Google Sans Medium on the Google sign-in button. */
const googleSans = Google_Sans({
  variable: "--font-google-sans",
  weight: "500",
  subsets: ["latin"],
});

/**
 * The redesigned home page's shell, at /new only (KAN-933, 2026-11-30): the
 * redesign lives here beside the current marketing pages ((landing)/), which
 * stay as they are while the team keeps the old home page at /. Every file in
 * this group is the redesign's own copy, so neither page changes the other.
 * Its CSS is scoped to .home-new, never .landing, so the two pages' styles
 * never meet after a client-side move between them.
 * No app bar or sidebar; every page in the group shares the floating
 * header and the footer, and renders its own `<main id="main">`, the skip
 * link's target. `.landing` scopes landing.css. Its text is Inter, as the
 * app's; its headlines are Plus Jakarta Sans (../fonts.ts, landing.css).
 */
export default function LandingLayout({ children }: { children: React.ReactNode }) {
  return (
    <div
      className={cn(
        "home-new flex flex-1 flex-col overflow-x-clip",
        googleSans.variable,
        jakartaSans.variable,
      )}
    >
      <SmoothScroll />
      {/* The first Tab stop, as on the app's shell ((seeker)/layout.tsx):
          without it six header links came before the page (KAN-580). The
          padding is focus: too, since sr-only zeroes it. */}
      <a
        href="#main"
        className="bg-panel rounded-control text-label text-ink shadow-panel sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2"
      >
        Skip to Content
      </a>
      <Header />
      {children}
      <Footer />
    </div>
  );
}
