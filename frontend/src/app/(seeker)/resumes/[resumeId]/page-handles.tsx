"use client";

import { DotsSixVerticalIcon } from "@phosphor-icons/react/ssr";
import {
  useCallback,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  type RefObject,
} from "react";

import { PlusIcon } from "@/components/icons";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuSeparator,
} from "@/components/shadcn/dropdown-menu";
import { Tip } from "@/components/ui/tip";
import type { RenderBox } from "@/lib/built-resume-actions";
import { cn } from "@/lib/cn";

import {
  bandOn,
  blockAt,
  dropAt,
  siblingsOf,
  type BlockKind,
  type OutlineBlock,
  type Spot,
} from "./page-outline";

/**
 * The page's own handles (KAN-920): hover a section heading, an entry or a
 * bullet, and a + and a drag handle show in the margin beside it, as the
 * Sections panel's rows have, so a student moves and adds things where they
 * read them. The panel copied Jobright's side list, and teammates found the
 * editor too like it; the page is now the outline, and the panel optional.
 *
 * The + means one thing where it shows: on a section heading it adds an
 * entry ("Add Job"), on a bullet a bullet. An entry's own rows (title,
 * organization, dates) take only the handle: a + there read as either, and
 * the user found it made no sense (2026-11-18). Each button is 24px, the
 * smallest target WCAG 2.2 allows.
 *
 * A drag is the pointer's own (not HTML drag and drop): the drop line is
 * drawn on the page, snapped to the dragged block's siblings only (a bullet
 * within its entry, an entry within its section, a section between
 * sections), and the drop goes to the editor, which shows the move at once.
 * Its arrow keys move it, as the panel's handles do.
 *
 * A click on the handle with no drag picks the block (the ring and the
 * breadcrumb's level) and opens its menu at the handle, as Notion's block
 * handle does (2026-11-19): Edit and Add, then Move Up and Move Down, then
 * Remove From Resume, whichever fit it (`actionsOf`), drawn as the app's
 * other ⋯ menus. A bar of icons at the block's right end came first: a
 * click there was a click far from the pointer, nothing on the handle said
 * a click did anything, and its icons needed tooltips to read. The handle
 * of the block whose menu is open, or the picked one, stays shown.
 */

export type PageOutline = {
  /** The blocks of the page on screen, read from its boxes. */
  blocksOf: (boxes: RenderBox[]) => OutlineBlock[];
  /** The block picked from its handle or the breadcrumb, outlined. */
  picked: { kind: BlockKind; id: string } | null;
  onPick: (block: OutlineBlock) => void;
  /** Puts the block at `to` among its siblings once it is taken out. */
  onMove: (block: OutlineBlock, to: number) => void;
  /** Adds a sibling after the block, and what it adds ("School",
   *  "Bullet"); null where nothing can be added. */
  addOf: (block: OutlineBlock) => { noun: string; add: (opener: HTMLElement) => void } | null;
  /** A block's actions, for its menu at the handle. */
  actionsOf: (block: OutlineBlock) => BlockAction[];
};

/** One item of a block's menu (KAN-920), in its group: what changes the
 *  block, where it sits, and taking it off the resume, which comes last
 *  and red. The item runs once the menu has closed, with the handle as
 *  the element a dialog it opens gives the focus back to. */
export type BlockAction = {
  key: string;
  text: string;
  group: "change" | "move" | "remove";
  icon: ReactNode;
  disabled?: boolean;
  onClick: (opener: HTMLElement) => void;
};

const GROUPS: BlockAction["group"][] = ["change", "move", "remove"];

/** On the picked block's tint, on its first page: a form about the block
 *  hangs from it (`SkillPopover`), since the handle follows the pointer. */
export const PICKED_BLOCK = "data-picked-block";

type Drag = {
  block: OutlineBlock;
  /** The pointer's start, to tell a press from a drag. */
  from: number;
  /** Where on the pages the press landed, and where the pointer is now. */
  pressed: Spot | null;
  spot: Spot | null;
  moved: boolean;
  drop: ReturnType<typeof dropAt> | null;
  /** The block as the page draws it, lifted under the pointer (`snapshot`). */
  ghost: Ghost | null;
};

/** A dragged block's picture, cut from its page's canvas, in PDF points:
 *  its edges and its height, and its top on the page when it was taken. */
type Ghost = { src: string; x0: number; x1: number; top: number; height: number };

/** Pixels a press may wander before it is a drag. */
const DRAG_AFTER = 4;
/** Pixels from the top or foot of what shows where a drag scrolls the page. */
const EDGE = 56;

function scrollerOf(element: HTMLElement | null): HTMLElement | null {
  for (let at = element?.parentElement; at; at = at.parentElement) {
    const { overflowY } = getComputedStyle(at);
    if ((overflowY === "auto" || overflowY === "scroll") && at.scrollHeight > at.clientHeight)
      return at;
  }
  return document.scrollingElement as HTMLElement | null;
}

/** The hover, the drag and the pointer's place on the pages, shared by every
 *  page's layer, since a drag can cross a page break. */
export function usePageOutline({
  outline,
  blocks,
  pages,
  sizes,
}: {
  outline: PageOutline | undefined;
  blocks: OutlineBlock[];
  /** Each page's frame, in order. */
  pages: RefObject<(HTMLDivElement | null)[]>;
  sizes: { width: number; height: number }[];
}) {
  const [hover, setHover] = useState<string | null>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const dragging = useRef<Drag | null>(null);
  /** The block whose menu is open, by its key, and its handle, where the
   *  menu hangs. One handle shows at a time, on whichever page. */
  const [menu, setMenu] = useState<string | null>(null);
  /** Whether it is open: false while it plays its close, still mounted, so
   *  the item picked can run once it has closed. */
  const [menuOpen, setMenuOpen] = useState(false);
  const handle = useRef<HTMLButtonElement>(null);

  /** The pointer as a spot on the pages: the page under it, else the
   *  nearest one. */
  const spotOf = useCallback(
    (clientY: number): Spot | null => {
      let best: Spot | null = null;
      let distance = Infinity;
      pages.current?.forEach((frame, i) => {
        if (!frame || !sizes[i]) return;
        const rect = frame.getBoundingClientRect();
        const off = clientY < rect.top ? rect.top - clientY : Math.max(0, clientY - rect.bottom);
        if (off >= distance) return;
        distance = off;
        const y = ((clientY - rect.top) / rect.height) * sizes[i].height;
        best = { page: i + 1, y: Math.min(Math.max(y, 0), sizes[i].height) };
      });
      return best;
    },
    [pages, sizes],
  );

  const hoverAt = (clientY: number) => {
    if (!outline || dragging.current) return;
    const spot = spotOf(clientY);
    const size = spot && sizes[spot.page - 1];
    const block = spot && size ? blockAt(blocks, spot, size.height) : null;
    setHover(block ? `${block.kind}:${block.id}` : null);
  };

  /** The block as its page draws it, for the picture a drag carries (as
   *  Notion's does): the source then fades in its place. None for a block
   *  over a page break. */
  const snapshot = (block: OutlineBlock): Ghost | null => {
    const i = block.start.page - 1;
    const size = sizes[i];
    const canvas = pages.current?.[i]?.querySelector("canvas");
    if (block.start.page !== block.end.page || !size || !canvas) return null;
    const scale = canvas.width / size.width;
    const [x0, x1, top] = [block.x0 - 6, block.x1 + 6, block.top - 3];
    const height = block.end.y + 3 - top;
    const out = document.createElement("canvas");
    out.width = Math.max(1, Math.round((x1 - x0) * scale));
    out.height = Math.max(1, Math.round(height * scale));
    out
      .getContext("2d")
      ?.drawImage(
        canvas,
        x0 * scale,
        top * scale,
        out.width,
        out.height,
        0,
        0,
        out.width,
        out.height,
      );
    return { src: out.toDataURL(), x0, x1, top, height };
  };

  const indexOf = (block: OutlineBlock) =>
    siblingsOf(blocks, block).findIndex((b) => b.id === block.id);

  const keyOf = (block: OutlineBlock) => `${block.kind}:${block.id}`;
  const openMenu = (block: OutlineBlock) => {
    if (!outline) return;
    outline.onPick(block);
    setMenu(keyOf(block));
    setMenuOpen(true);
  };

  const grip = (block: OutlineBlock) => ({
    ref: handle,
    "aria-haspopup": "menu" as const,
    "aria-expanded": menu === keyOf(block),
    // A keyboard's Enter or Space (a click with no pointer): the pointer's
    // own press opens it in onPointerUp
    onClick: (event: { detail: number }) => {
      if (event.detail === 0) openMenu(block);
    },
    onPointerDown: (event: PointerEvent<HTMLButtonElement>) => {
      if (event.button !== 0) return;
      event.preventDefault();
      event.currentTarget.setPointerCapture(event.pointerId);
      const pressed = spotOf(event.clientY);
      const next: Drag = {
        block,
        from: event.clientY,
        pressed,
        spot: pressed,
        moved: false,
        drop: null,
        ghost: null,
      };
      dragging.current = next;
      setDrag(next);
    },
    onPointerMove: (event: PointerEvent<HTMLButtonElement>) => {
      const now = dragging.current;
      if (!now) return;
      const moved = now.moved || Math.abs(event.clientY - now.from) > DRAG_AFTER;
      if (!moved) return;
      // Near the top or foot of what shows the page scrolls under the drag:
      // the desk's own scroll box (`DESK_SCROLL`), or the window
      const box = scrollerOf(event.currentTarget);
      const shown =
        box && box !== document.scrollingElement
          ? box.getBoundingClientRect()
          : { top: 0, bottom: window.innerHeight };
      const top = Math.max(0, shown.top);
      const foot = Math.min(window.innerHeight, shown.bottom);
      const edge = event.clientY < top + EDGE ? -12 : event.clientY > foot - EDGE ? 12 : 0;
      if (edge) box?.scrollBy({ top: edge });
      const spot = spotOf(event.clientY);
      const next = {
        ...now,
        moved,
        spot: spot ?? now.spot,
        ghost: now.ghost ?? snapshot(now.block),
        drop: spot ? dropAt(blocks, now.block, spot) : now.drop,
      };
      dragging.current = next;
      setDrag(next);
    },
    onPointerUp: () => {
      const now = dragging.current;
      dragging.current = null;
      setDrag(null);
      if (!now || !outline) return;
      if (!now.moved) return openMenu(block);
      if (now.drop && now.drop.to !== indexOf(block)) outline.onMove(block, now.drop.to);
    },
    onPointerCancel: () => {
      dragging.current = null;
      setDrag(null);
    },
    onKeyDown: (event: KeyboardEvent<HTMLButtonElement>) => {
      if (!outline) return;
      const by = event.key === "ArrowUp" ? -1 : event.key === "ArrowDown" ? 1 : 0;
      if (event.key === "Escape" && dragging.current) {
        dragging.current = null;
        setDrag(null);
        return;
      }
      if (!by) return;
      event.preventDefault();
      const to = indexOf(block) + by;
      if (to >= 0 && to < siblingsOf(blocks, block).length) outline.onMove(block, to);
    },
  });

  const picked = outline?.picked ? `${outline.picked.kind}:${outline.picked.id}` : null;
  return {
    /** The block whose handle shows: the dragged one while a drag runs, the
     *  one whose menu is open, the hovered one, else the picked one. */
    shown: drag ? keyOf(drag.block) : (menu ?? hover ?? picked),
    drag,
    menu,
    menuOpen,
    closeMenu: () => setMenuOpen(false),
    /** Once its close has played: the handle may hide again. */
    menuClosed: () => setMenu(null),
    handle,
    onPointerMove: (event: PointerEvent) => hoverAt(event.clientY),
    onPointerLeave: () => !dragging.current && setHover(null),
    grip,
  };
}

const pct = (value: number, of: number) => `${(value / of) * 100}%`;

/** One page's handles, drop line and outlines (`usePageOutline`). */
export function OutlineLayer({
  outline,
  blocks,
  page,
  size,
  state,
}: {
  outline: PageOutline;
  blocks: OutlineBlock[];
  page: number;
  size: { width: number; height: number };
  state: ReturnType<typeof usePageOutline>;
}) {
  const shown = blocks.find((b) => `${b.kind}:${b.id}` === state.shown);
  const picked = outline.picked
    ? blocks.find((b) => b.kind === outline.picked!.kind && b.id === outline.picked!.id)
    : undefined;
  const dragged = state.drag?.moved ? state.drag.block : undefined;
  const line = state.drag?.moved ? state.drag.drop?.line : undefined;
  // A block's mark, drawn over its ink: from its first line (a section's
  // capitals, `top`) to its last, 4 points out at the sides and 2 over and
  // under, rounded as Notion's selection is
  const ring = (block: OutlineBlock, className: string, mark = false) => {
    const band = bandOn(block, page, size.height);
    if (!band) return null;
    if (page === block.start.page) band.top = block.top;
    return (
      <div
        aria-hidden
        {...(mark && page === block.start.page && { [PICKED_BLOCK]: "" })}
        className={cn("pointer-events-none absolute rounded-xs", className)}
        style={{
          left: pct(block.x0 - 4, size.width),
          width: pct(block.x1 - block.x0 + 8, size.width),
          top: pct(band.top - 2, size.height),
          height: pct(band.bottom - band.top + 4, size.height),
        }}
      />
    );
  };
  const add = shown && !state.drag ? outline.addOf(shown) : null;
  const menuBlock = blocks.find((b) => `${b.kind}:${b.id}` === state.menu);
  return (
    <>
      {/* Picked: a soft tint that multiplies into the ink, so the text stays
          black under it, fading in, as Notion's selection; a 2px brand ring
          came first, and over Education it crossed the contact line */}
      {picked &&
        !dragged &&
        ring(
          picked,
          "bg-brand/12 mix-blend-multiply animate-in fade-in-0 duration-150 rounded-[3px]",
          true,
        )}
      {menuBlock && menuBlock.start.page === page && (
        <BlockMenu
          block={menuBlock}
          actions={outline.actionsOf(menuBlock)}
          anchor={state.handle}
          open={state.menuOpen}
          onClose={state.closeMenu}
          onClosed={state.menuClosed}
        />
      )}
      {/* Dragged: the source fades in its place while its picture rides
          the pointer */}
      {dragged && ring(dragged, "bg-panel/70")}
      {state.drag?.moved &&
        state.drag.ghost &&
        state.drag.spot?.page === page &&
        state.drag.pressed && (
          <div
            aria-hidden
            className="shadow-lift pointer-events-none absolute z-30 rounded-[3px] bg-white bg-size-[100%_100%] opacity-95 ring-1 ring-black/5"
            style={{
              backgroundImage: `url(${state.drag.ghost.src})`,
              left: pct(state.drag.ghost.x0, size.width),
              width: pct(state.drag.ghost.x1 - state.drag.ghost.x0, size.width),
              top: pct(
                state.drag.spot.y - (state.drag.pressed.y - state.drag.ghost.top),
                size.height,
              ),
              height: pct(state.drag.ghost.height, size.height),
            }}
          />
        )}
      {line && line.page === page && (
        <div
          aria-hidden
          className="bg-brand pointer-events-none absolute z-20 h-[3px] -translate-y-1/2 rounded-full"
          style={{
            left: pct(line.x0 - 4, size.width),
            width: pct(line.x1 - line.x0 + 8, size.width),
            top: pct(line.y - 1, size.height),
          }}
        />
      )}
      {shown && shown.start.page === page && (
        <div
          data-keeps-selection
          className="absolute z-20 flex -translate-x-full -translate-y-[5px] items-center"
          style={{ left: pct(shown.x0 - 3, size.width), top: pct(shown.anchor, size.height) }}
        >
          {add && (
            <Tip label={`Add ${add.noun}`}>
              <button
                type="button"
                aria-label={`Add ${add.noun} ${shown.kind === "section" ? "to" : "after"} ${shown.label}`}
                onClick={(event) => add.add(event.currentTarget)}
                className="text-ink-meta hover:text-ink hover:bg-ink/5 focus-visible:ring-brand-ring flex size-6 items-center justify-center rounded-xs focus-visible:ring-2 focus-visible:outline-none"
              >
                <PlusIcon className="size-3.5" />
              </button>
            </Tip>
          )}
          <button
            type="button"
            aria-label={`${shown.label}: move, or open its menu`}
            {...state.grip(shown)}
            className="text-ink-meta hover:text-ink hover:bg-ink/5 focus-visible:ring-brand-ring flex size-6 cursor-grab touch-none items-center justify-center rounded-xs focus-visible:ring-2 focus-visible:outline-none active:cursor-grabbing"
          >
            <DotsSixVerticalIcon aria-hidden weight="bold" className="size-4" />
          </button>
        </div>
      )}
    </>
  );
}

/** A block's menu, hung from its handle (KAN-920): its buttons and the
 *  rules between their groups, nothing else. A heading with the block's
 *  name and the moves' ⌥↑ and ⌥↓ were drawn in it first, and the user
 *  found the menu off with more in it than its buttons (2026-11-19). The
 *  item picked runs
 *  once the menu has closed, so the focus the menu hands back to the
 *  handle lands before a dialog the item opens takes it. */
function BlockMenu({
  block,
  actions,
  anchor,
  open,
  onClose,
  onClosed,
}: {
  block: OutlineBlock;
  actions: BlockAction[];
  anchor: RefObject<HTMLButtonElement | null>;
  open: boolean;
  onClose: () => void;
  onClosed: () => void;
}) {
  const then = useRef<BlockAction | null>(null);
  const groups = GROUPS.map((group) => actions.filter((a) => a.group === group)).filter(
    (items) => items.length > 0,
  );
  return (
    <DropdownMenu
      open={open}
      onOpenChange={(next) => !next && onClose()}
      onOpenChangeComplete={(next) => {
        if (next) return;
        const action = then.current;
        const opener = anchor.current;
        then.current = null;
        onClosed();
        // A tick later: the menu hands the focus back to the handle once it
        // has closed, and a new bullet's line that took it first lost it
        // there and went, as an empty line does on a blur
        if (action && opener) setTimeout(() => action.onClick(opener));
      }}
    >
      <DropdownMenuContent
        // A press in it is not a press away from the picked block: the
        // document's (KEEPS_SELECTION) or the page's, which React's press
        // reaches through the portal (`data-block-menu`)
        data-keeps-selection
        data-block-menu
        anchor={anchor}
        align="start"
        className="w-56"
        aria-label={`${block.label}: actions`}
        finalFocus={anchor}
      >
        {groups.map((items, i) => (
          <DropdownMenuGroup key={items[0].group}>
            {/* None over the red Remove: its colour marks it (docs/design.md, "Menus") */}
            {i > 0 && items[0].group !== "remove" && <DropdownMenuSeparator />}
            {items.map((action) => (
              <DropdownMenuItem
                key={action.key}
                variant={action.group === "remove" ? "destructive" : "default"}
                disabled={action.disabled}
                onClick={() => {
                  then.current = action;
                }}
              >
                {action.icon}
                {action.text}
              </DropdownMenuItem>
            ))}
          </DropdownMenuGroup>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
