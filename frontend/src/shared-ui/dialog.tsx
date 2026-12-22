"use client";

import * as React from "react";
import { Dialog as DialogPrimitive } from "@base-ui/react/dialog";

import { cn } from "./cn.ts";
import { Button } from "./button.tsx";
import { IconButton } from "./icon-button.tsx";
import { FOOT_ROOM, ScrollEdges, TO_FOOT } from "./scroll-edges.tsx";
import { XIcon } from "@phosphor-icons/react/ssr";

function Dialog({ ...props }: DialogPrimitive.Root.Props) {
  return <DialogPrimitive.Root data-slot="dialog" {...props} />;
}

function DialogTrigger({ ...props }: DialogPrimitive.Trigger.Props) {
  return <DialogPrimitive.Trigger data-slot="dialog-trigger" {...props} />;
}

function DialogPortal({ ...props }: DialogPrimitive.Portal.Props) {
  return <DialogPrimitive.Portal data-slot="dialog-portal" {...props} />;
}

function DialogClose({ ...props }: DialogPrimitive.Close.Props) {
  return <DialogPrimitive.Close data-slot="dialog-close" {...props} />;
}

function DialogOverlay({ className, ...props }: DialogPrimitive.Backdrop.Props) {
  return (
    <DialogPrimitive.Backdrop
      data-slot="dialog-overlay"
      className={cn(
        "data-open:animate-in data-open:fade-in-0 data-closed:animate-out data-closed:fade-out-0 bg-ink/32 fixed inset-0 isolate z-50 duration-100 supports-backdrop-filter:backdrop-blur-xs",
        className,
      )}
      {...props}
    />
  );
}

function DialogContent({
  className,
  children,
  showCloseButton = true,
  ...props
}: DialogPrimitive.Popup.Props & {
  showCloseButton?: boolean;
}) {
  return (
    <DialogPortal>
      <DialogOverlay />
      {/* WorkIt's: a column no taller than the window less 16px a side, so
          a `DialogBody` between the header and the footer scrolls and the
          buttons stay in view (KAN-820). shadcn's was a grid with no height
          cap, and six dialogs scrolled whole, their buttons with them. A
          dialog with no body scrolls whole, as before.
          ONE WHITE SHEET (KAN-1138): no rule under the header, no fill or
          rule on the footer. The shadow and the dim set it apart from the
          page, and one padding (`--dialog-pad`, base.css) puts the title
          and the close button in one place in every dialog. */}
      <DialogPrimitive.Popup
        data-slot="dialog-content"
        className={cn(
          "bg-popover text-popover-foreground data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95 rounded-shell shadow-dialog fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-2rem)] w-full max-w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 flex-col gap-5 overflow-y-auto p-(--dialog-pad) text-sm duration-100 outline-none sm:max-w-sm",
          className,
        )}
        {...props}
      >
        {children}
        {showCloseButton && (
          // WorkIt's own Close, as every panel's (ui/icon-button.tsx, `place`):
          // shadcn's ghost Button here was 28px and square-cornered. Its
          // cross ends on the content's right edge, level with the title.
          <DialogPrimitive.Close
            data-slot="dialog-close"
            render={
              <IconButton
                place="row"
                label="Close"
                tooltip={false}
                className="absolute top-[calc(var(--dialog-pad)-4px)] right-[calc(var(--dialog-pad)-8px)]"
              >
                <XIcon aria-hidden />
              </IconButton>
            }
          />
        )}
      </DialogPrimitive.Popup>
    </DialogPortal>
  );
}

/** `pr-8` is the close button's room, so no title runs under it. */
function DialogHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="dialog-header"
      className={cn("flex shrink-0 flex-col gap-2 pr-8", className)}
      {...props}
    />
  );
}

/**
 * WorkIt's (KAN-820): what sits between a dialog's header and its footer,
 * the one part that scrolls. It runs to the dialog's edges, so its
 * scrollbar sits at the edge, and keeps the scrollbar's room
 * (`dialog-scroller`, base.css): 8px of room and the rest of padding make
 * the `--dialog-pad` the header and the footer have, so the content lines
 * up with both. On a touch screen the bar overlays and takes no room, so
 * the padding is the full pad. 4px over and under it keep a field's focus
 * ring at its top or foot from being cut off. Its children never shrink: a
 * child with `overflow-hidden` has no minimum height in a flex column, and
 * it shrank and cut off its rows where the body should have scrolled.
 *
 * A hairline shows at its top or foot only while content runs past that
 * edge (`ScrollEdges`), and with no buttons under it, it runs to the
 * sheet's own foot (`TO_FOOT`). `flex-auto`, never `flex-1`: the dialog has no
 * height of its own, and WebKit gave a basis-0 body none (2026-12-01,
 * WorkIt Auto Apply's All Filters). `frameClassName` is for the frame
 * around the scroller: a list's own height cap.
 */
function DialogBody({
  className,
  frameClassName,
  ...props
}: React.ComponentProps<"div"> & { frameClassName?: string }) {
  return (
    <ScrollEdges className={cn("-mx-(--dialog-pad) -my-1 flex-auto", TO_FOOT, frameClassName)}>
      <div
        data-slot="dialog-scroller"
        className={cn(
          "flex min-h-0 flex-auto flex-col gap-4 overflow-y-auto overscroll-none px-(--dialog-pad) py-1 *:shrink-0 pointer-fine:pr-[calc(var(--dialog-pad)-8px)]",
          FOOT_ROOM,
          className,
        )}
        {...props}
      />
    </ScrollEdges>
  );
}

/** The buttons, on the sheet itself: shadcn's grey band with a rule over it
 *  cut the dialog in two (KAN-1138). */
function DialogFooter({
  className,
  showCloseButton = false,
  children,
  ...props
}: React.ComponentProps<"div"> & {
  showCloseButton?: boolean;
}) {
  return (
    <div
      data-slot="dialog-footer"
      className={cn(
        "flex shrink-0 flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-end",
        className,
      )}
      {...props}
    >
      {children}
      {showCloseButton && (
        <DialogPrimitive.Close render={<Button variant="secondary" />}>Close</DialogPrimitive.Close>
      )}
    </div>
  );
}

/** WorkIt's type: `text-title`, 20px at 600 (2026-11-17). It was
 *  `text-subtitle`, 16px, from KAN-820, and over onboarding's 40px question
 *  the user found a dialog's title too small to lead it; every dialog took
 *  the larger size, so they stay one size. shadcn's was 16px medium, a
 *  pairing nothing else uses. `leading-tight`, not 1: a long title wraps
 *  (`break-words` at some call sites), and at 20px lines set solid touched. */
function DialogTitle({ className, ...props }: DialogPrimitive.Title.Props) {
  return (
    <DialogPrimitive.Title
      data-slot="dialog-title"
      className={cn("font-heading text-title leading-tight", className)}
      {...props}
    />
  );
}

function DialogDescription({ className, ...props }: DialogPrimitive.Description.Props) {
  return (
    <DialogPrimitive.Description
      data-slot="dialog-description"
      className={cn(
        "text-muted-foreground *:[a]:hover:text-foreground text-sm *:[a]:underline *:[a]:underline-offset-3",
        className,
      )}
      {...props}
    />
  );
}

export {
  Dialog,
  DialogClose,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogOverlay,
  DialogPortal,
  DialogTitle,
  DialogTrigger,
};
