// First run's picture (KAN-934): one round glass chip floating in the frame's right half, its face the mark of the
// step the student is on, and under it which step of setup this is. Both looks are the marketing site's, copied
// (2026-11-23): the half is the home tour's backdrop in the brand's colours (`backdrop()` in
// frontend/src/app/(landing)/features/catalog.ts: two violet blobs and a white glow over the brand tint), and the chip
// is the site's one glass (`.glass-card` in landing.css), its backdrop blur frosting the blobs behind it. Change them
// with the site's. It is flat: a stacked-disc 3D coin drew a hard edge, a blur inside its 3D turn drew no face, and a
// painted gradient on a plain white half read as made up. No shadow on the ground: the label under it sat in it. It
// floats and tilts slowly, and pops in with the next mark when the step changes (`mark` keys it). Transform only; with
// reduced motion it rests. Decoration: the column says everything.
import type { CSSProperties, ReactNode } from "react";

import "./coin.css";

/** The chip's size in px. */
const SIZE = 156;

/** The home tour's backdrop for a brand-coloured stop: `backdrop({ tint: brand-tint, glow: brand })`. */
const blob = (amount: number) => `color-mix(in oklab, var(--color-brand) ${amount}%, transparent)`;
const BACKDROP = [
  `radial-gradient(55% 65% at 12% 18%, ${blob(38)}, transparent)`,
  `radial-gradient(50% 60% at 88% 85%, ${blob(30)}, transparent)`,
  "radial-gradient(40% 50% at 70% 10%, white, transparent)",
  "var(--color-brand-tint)",
].join(", ");

/** The site's `.glass-card`: a see-through white with a violet cast, blurring what is behind it, a bright top edge and a
 * soft violet rim. */
const GLASS: CSSProperties = {
  background: "linear-gradient(135deg, rgb(255 255 255 / 0.7), rgb(255 255 255 / 0.22) 65%), rgb(237 232 252 / 0.3)",
  backdropFilter: "blur(10px) saturate(1.8)",
  WebkitBackdropFilter: "blur(10px) saturate(1.8)",
  boxShadow: [
    "inset 0 1px 0 rgb(255 255 255 / 0.95)",
    "inset 0 0 0 1px rgb(255 255 255 / 0.55)",
    "0 0 0 1px rgb(76 39 163 / 0.12)",
    "0 14px 32px -14px rgb(40 20 90 / 0.45)",
  ].join(", "),
};

export function StageCoin({ mark, icon, step, of, name }: { mark: string; icon: ReactNode; step: number; of: number; name: string }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-[40px]" style={{ background: BACKDROP }}>
      <div className="relative" style={{ width: SIZE, height: SIZE }}>
        <div className="coin-float absolute inset-0">
          <div key={mark} className="coin-turn absolute inset-0 grid place-items-center rounded-full text-brand [&_svg]:size-[44%]" style={GLASS}>
            {icon}
          </div>
        </div>
      </div>
      <p className="text-center">
        <span className="block text-[13px] leading-[18px] font-medium tracking-[0.06em] text-ink-muted uppercase">
          Step {step} of {of}
        </span>
        <span className="mt-[4px] block text-[16px] leading-[24px] font-medium text-ink">{name}</span>
      </p>
    </div>
  );
}
