import Image from "next/image";

/**
 * The platforms' own marks, as the Download page draws them on its
 * buttons, its Get started cards and its comparison (KAN-1126, the user's
 * ask, 2026-12-21: Phosphor's Apple glyph did not look like Apple's logo,
 * and Chrome's should be Chrome's real one). Each is decorative: the words
 * beside it name the platform.
 */

/** Apple's logo, in the colour of the text it sits beside (white on the
 *  violet Download for Mac). The path is Simple Icons' `apple` (CC0;
 *  simple-icons/simple-icons, icons/apple.svg), drawn from Apple's own
 *  mark. Apple's trademark guidelines allow its logo only under a licence
 *  from Apple, which WorkIt does not hold: a team call, since download
 *  pages commonly show it. */
export function AppleMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden className={className}>
      <path d="M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701" />
    </svg>
  );
}

/** Windows' logo, four squares in the colour of the text beside it, drawn
 *  here (KAN-1154). Microsoft's trademark rules cover it as Apple's cover
 *  Apple's: the same team call. */
export function WindowsMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden className={className}>
      <path d="M2 2h9.5v9.5H2zM12.5 2H22v9.5h-9.5zM2 12.5h9.5V22H2zM12.5 12.5H22V22h-9.5z" />
    </svg>
  );
}

/** Chrome's logo in colour: Google's own file, unchanged
 *  (public/download/chrome-logo.svg, google.com/chrome's
 *  static/images/chrome-logo-m100.svg, fetched 2026-12-21). An image, not
 *  inline SVG: the page draws it up to six times, and inline copies would
 *  share its gradients' ids, so a copy hidden at one width (the
 *  comparison's heads below sm) took the colour from every copy after it.
 *  Google's brand rules ask that the logo stay as Google made it: no
 *  recolouring, no change of shape. */
export function ChromeMark({ className }: { className?: string }) {
  return (
    <Image
      src="/download/chrome-logo.svg"
      alt=""
      width={63}
      height={63}
      unoptimized
      className={className}
    />
  );
}
