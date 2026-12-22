import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "./cn.ts";

/**
 * The one place button styling lives — for WorkIt's screens and for the
 * shadcn components in src/components/shadcn alike.
 *
 * FOUR LOOKS, THREE HEIGHTS (KAN-1138, the user's call, 2026-12-21). There
 * were ten looks and ten sizes for about 300 buttons, and four pairs of them
 * drew three in four: nobody could say which to use, so one job wore several
 * looks. "Clear All" was 12px violet in All Filters and "Clear" 13px grey
 * beside the filters; Skip was violet in one place and grey in another. Pick
 * the look by what the button does:
 *
 *   default      the one main action of a view or a dialog
 *   secondary    any other action: Cancel, Upload Resume, Back
 *   ghost        a small action on what is already shown: Clear All, Skip,
 *                View, Remove All. Grey text, never violet
 *   destructive  a delete, drawn by ConfirmButtons
 *
 * and pass a size only for the two exceptions:
 *
 *   sm      36px, every button, a dialog's and a form's too. The default
 *   field   42px, only on one line with a text field, whose height it is
 *   lg      48px, only on a page that stands alone (onboarding, not found)
 *
 * `inverse` is the toast's own, on its dark surface, and never a page's. A
 * fifth look or a fourth height is not added for one screen: the names left
 * out (`outline`, `section`, `positive`, `decline`, `link`, `default` as a
 * size) fail the type check, which is what keeps the set small.
 *
 * A dialog's and a form's buttons were 42px until then, to match their text
 * fields. The type is 13px at both heights, so 42px added only padding: All
 * Filters' "Show 3 Jobs" read as far more important than the page's own Add
 * Jobs, and stood over 36px chips in its own dialog.
 *
 * Every look at a height is one box: the filled looks carry a transparent
 * border, and so does `ghost`, so a text button lines up with a bordered one
 * beside it. A button is a rounded rectangle and a pill is a chip
 * (ui/chip.tsx), so the shape says whether a thing acts or is a choice.
 *
 * A call site never sets a button's height, padding, radius or type size: a
 * no-restricted-syntax rule in eslint.config.mjs (BOX_CLASS) refuses it. It
 * may set width, colour for a state and its place in a layout (w-full,
 * shrink-0, mt-4). The design kit's Buttons page shows each role.
 *
 * ICONS ARE SIZED HERE TOO. A glyph with no size class takes 16px, 14px in
 * the padding-free `inline` size. An unsized one drew at 24px and stretched
 * its button. A call site that sets its own `size-*` keeps it.
 *
 * EVERY BUTTON IS A 24PX TARGET, 44PX ON TOUCH (KAN-557): the base's
 * `hit-area` (globals.css) is an invisible ::after, so sm stays 36px to the
 * eye while a finger gets 44px. `relative` sits beside it as a class, so a
 * call site's `absolute` (a dialog's close X) still wins through cn().
 *
 * A DISABLED FILL IS GREY, NOT A FADED COLOUR (2026-11-03). The base fades
 * every disabled button to 50%, which suits the bordered and text-only ones,
 * but a 50% brand fill read as lavender, a picked state, so a disabled Save
 * looked chosen rather than off. The filled looks take DISABLED_FILL
 * instead: a see-through ink fill, which shows on white and on the grey
 * ground alike, with `ink-subtle` text, the colour docs/design.md gives
 * anything that cannot be used now.
 *
 * A LABEL NEVER WRAPS (`whitespace-nowrap`, KAN-572): a wrapped label made
 * the button taller than its size, as onboarding's "Skip Practice" grew from
 * 48 to 68px on a phone. A row that cannot fit its buttons wraps the row.
 *
 * Every focus ring is solid (see --color-brand-ring in globals.css), and the
 * filled looks hold theirs 2px off the fill with ring-offset-2: a solid ring
 * touching a fill of its own colour reads as a bigger button, not as focus.
 *
 * The names are shadcn's, so a component pasted from its docs composes: it
 * renders in WorkIt's look, and one that asks for `outline` or `link` fails
 * the type check and takes `secondary` or `ghost`. The `icon-*` sizes are for
 * those components and the resume editor's bars; a bare glyph in WorkIt's own
 * chrome is an <IconButton>.
 *
 * Base UI's ButtonPrimitive rather than a bare <button>: it is what shadcn's
 * components compose against, so `render={<Button />}` works, and it already
 * defaults type="button" — the HTML default is "submit", which silently posts
 * the enclosing form.
 */

/** A filled look's disabled look (above). */
const DISABLED_FILL = "disabled:bg-ink/8 disabled:text-ink-subtle disabled:opacity-100";

/**
 * Every button presses in: 98% on mouse-down, back on release, 150ms either
 * way, with its colours fading on the same clock rather than snapping. The
 * press is what makes a click feel received before anything it starts has
 * happened; see frontend/docs/motion.md.
 */
export const buttonVariants = cva(
  "hit-area relative inline-flex items-center justify-center font-medium whitespace-nowrap transition-[color,background-color,border-color,box-shadow,transform] duration-150 ease-out focus-visible:outline-none active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        /** Brand fill: the one main action of a view or a dialog. */
        default: cn(
          "bg-brand text-on-brand hover:bg-brand-hover active:bg-brand-active focus-visible:ring-brand-ring rounded-control border border-transparent focus-visible:ring-2 focus-visible:ring-offset-2",
          DISABLED_FILL,
        ),
        /** Bordered neutral: any other action.
         *  White, not --color-surface: on the sign-in card, which is
         *  --color-surface itself, Google and LinkedIn sank into the card
         *  (KAN-259). On a white page the two are all but the same. */
        secondary:
          "border-border-surface bg-panel text-ink hover:bg-hover focus-visible:ring-brand-ring rounded-control border focus-visible:ring-2",
        /** Text only, in muted ink, no chrome: a small action on what is
         *  already shown. Muted ink darkening to ink under the pointer, as
         *  ui/section-link.tsx is, so a section's one control weighs the same
         *  whether it acts here or goes somewhere. It was brand violet beside
         *  a grey twin (`section`) until KAN-1138; violet text is a link in a
         *  sentence (TextLink). */
        ghost:
          "text-ink-muted hover:text-ink focus-visible:ring-brand-ring rounded-xs border-transparent focus-visible:ring-2",
        /** Red fill: a delete, drawn by ConfirmButtons. --destructive aliases
         *  --color-danger, the Rejected chip's red (see globals.css), so the
         *  app has one red. */
        destructive: cn(
          "bg-destructive text-on-brand hover:bg-destructive/90 focus-visible:ring-destructive rounded-control border border-transparent focus-visible:ring-2 focus-visible:ring-offset-2",
          DISABLED_FILL,
        ),
        /** Bordered, light on the inverted surface: a toast's actions
         *  (ui/toast.tsx, KAN-217). The edge is on-inverse at 50%, about 5:1 on
         *  inverse; the hover a 12% wash of it. Never on a light page,
         *  where it is white on white. */
        inverse:
          "border-on-inverse/50 text-on-inverse hover:bg-on-inverse/12 focus-visible:ring-on-inverse rounded-control border bg-transparent focus-visible:ring-2",
      },
      size: {
        /** Padding-free, 13px with a 14px glyph: `ghost` in a heading line, a
         *  row or a sentence. The hit area reaches 6px past the text, so the
         *  target is a comfortable one without moving anything around it. The
         *  glyph rule takes the base's `:not([class*='size-'])` modifier, so
         *  cn() merges the two; as a bare `[&_svg]` it was a weaker selector
         *  than the base's 16px, which won (KAN-249). */
        inline: "text-label gap-1 [--hit-grow:6px] [&_svg:not([class*='size-'])]:size-3.5",
        /** 36px, every button: 8px over and under 18px label type, and the
         *  1px border. */
        sm: "text-label gap-2 border px-3 py-2",
        /** 42px, a text field's height, only on one line with one (a list's
         *  Add beside its field), so the two line up. */
        field: "text-label gap-2 border px-4 py-2.75",
        /** 48px, with 20px body type: a page that stands alone. */
        lg: "text-body gap-2 border px-5 py-3.25",
        /** Square glyph buttons (above). */
        "icon-xs": "size-6",
        "icon-sm": "size-7",
        icon: "size-8",
        "icon-lg": "size-9",
      },
      /** One part of a split button (2026-11-09, the Jobs page's combined
       *  Apply, ../../app/(seeker)/jobs/apply-split-button.tsx): `start`
       *  squares its right corners, `end`, the arrow, its left ones and
       *  sheds its left edge, so the two read as one control with a seam. */
      segment: {
        none: "",
        start: "rounded-r-none",
        end: "rounded-l-none border-l-0 px-2",
      },
    },
    compoundVariants: [
      {
        // A text button at a boxed size is a rounded rectangle like the
        // rest: its hover fill (a menu's preset rows) took rounded-xs, the
        // radius meant for a focus ring around inline text (KAN-251).
        variant: "ghost",
        size: ["sm", "field", "lg"],
        class: "rounded-control",
      },
      {
        // A glyph you can press is ink, brand under the pointer, as an
        // IconButton is (docs/design.md, "An icon's colour says its job"),
        // with a button's corner for one that fills (a picked calendar day).
        variant: "ghost",
        size: ["icon-xs", "icon-sm", "icon", "icon-lg"],
        class: "text-ink hover:text-brand rounded-control",
      },
    ],
    defaultVariants: { variant: "default", size: "sm", segment: "none" },
  },
);

export type ButtonVariant = NonNullable<VariantProps<typeof buttonVariants>["variant"]>;
export type ButtonSize = NonNullable<VariantProps<typeof buttonVariants>["size"]>;

export type ButtonStyleProps = StyleProps;

type StyleProps = {
  variant?: ButtonVariant;
  size?: ButtonSize;
  segment?: "none" | "start" | "end";
  className?: string;
};

/**
 * Exported for the rare element that must be styled as a button without being
 * one — a file input's label, say. Prefer <Button> or <ButtonLink>.
 */
export function buttonClasses({
  variant = "default",
  size,
  segment = "none",
  className,
}: StyleProps = {}) {
  // A text button's own size is the padding-free one; every other look is sm.
  const own = variant === "ghost" ? "inline" : "sm";
  return cn(buttonVariants({ variant, size: size ?? own, segment }), className);
}

type ButtonProps = StyleProps & Omit<ButtonPrimitive.Props, "className">;

export function Button({ variant, size, segment, className, ...props }: ButtonProps) {
  return (
    <ButtonPrimitive
      data-slot="button"
      className={buttonClasses({ variant, size, segment, className })}
      {...props}
    />
  );
}
