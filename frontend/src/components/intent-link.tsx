"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, type ComponentProps } from "react";

/**
 * The signed-in app's link: Next's <Link> that prefetches only once the
 * student shows intent (the pointer moves over it, the focus reaches it, or a
 * finger touches it), never because it scrolled into view.
 *
 * WHY NOT NEXT'S DEFAULT. On the live site an idle Applications or Home tab
 * kept re-prefetching every link in view, the sidebar's and each row's, about
 * 20 requests a second without end (measured 2026-12-02; Profile, Resumes and
 * Jobs stayed at 0). Each prefetch builds part of a dynamic page, and a job or
 * application page's build reads the API. On 2026-12-01 two such tabs sent
 * 134,217 requests in an hour, 42,108 of them API reads, and the database
 * (Nano) ran out of memory and stalled for 16 hours. A production build on a
 * laptop does not loop (`next start`, 0 in 5 s) and `next dev` never
 * prefetches, so only the live site shows it. A link that is not set to
 * prefetch never enters Next's queue of links in view, so it cannot loop.
 *
 * PREFETCHED ON INTENT, with router.prefetch (Next's default `auto` kind, the
 * same prefetch a link in view makes), which does not join that queue. A link
 * asks at most once in ASK_EVERY_MS; a repeat ask while Next's copy is fresh
 * sends nothing. A hover leads a click by about a quarter of a second, enough
 * for the target's loading.tsx; a touch fires before the tap's click.
 *
 * MOVEMENT, NOT MOUSEENTER (KAN-916). When a list redraws under a resting
 * pointer, the browser sends pointer events to each item that passes under
 * it, and four prefetches followed every filter change on 2026-11-18. Such an
 * event moves nothing (movementX and movementY are 0), so only a pointer the
 * student moves counts.
 *
 * An explicit `prefetch` is passed to Next as it is: `false` for a link that
 * only moves the current page's query, which never needs one.
 */
/** The shortest time between two prefetches of one link. */
const ASK_EVERY_MS = 30_000;

export default function IntentLink({
  href,
  prefetch,
  onPointerMove,
  onFocus,
  onTouchStart,
  ...props
}: ComponentProps<typeof Link>) {
  const router = useRouter();
  const askedAt = useRef(-Infinity);

  if (prefetch !== undefined) {
    return (
      <Link
        {...props}
        href={href}
        prefetch={prefetch}
        onPointerMove={onPointerMove}
        onFocus={onFocus}
        onTouchStart={onTouchStart}
      />
    );
  }

  const want = () => {
    const now = Date.now();
    if (typeof href !== "string" || now - askedAt.current < ASK_EVERY_MS) return;
    askedAt.current = now;
    router.prefetch(href);
  };

  return (
    <Link
      {...props}
      href={href}
      prefetch={false}
      onPointerMove={(event) => {
        if (event.movementX !== 0 || event.movementY !== 0) want();
        onPointerMove?.(event);
      }}
      onFocus={(event) => {
        want();
        onFocus?.(event);
      }}
      onTouchStart={(event) => {
        want();
        onTouchStart?.(event);
      }}
    />
  );
}
