/**
 * Rows on a dialog's white sheet (KAN-1138): no box around the list, no
 * rules between the rows. The row under the pointer takes the hover grey and
 * a picked one the brand's tint, each a rounded fill. The list stands 12px
 * outside the dialog's content on both sides (`-mx-3`) and each row pads
 * those 12px back, so a row's words line up with the title and its fill has
 * room around them.
 */

/** One row of a list. The list itself, or its scroll box, takes `-mx-3`. */
export const LIST_ROW =
  "rounded-card flex items-center gap-3 px-3 py-2.5 transition-colors duration-150";

/** The fill of a row a click picks: the pick's, else the pointer's. */
export const listRowFill = (picked: boolean) =>
  `cursor-pointer ${picked ? "bg-brand-tint" : "hover:bg-hover"}`;

/** A table's row the same way. The cells take the fill, not the row, so the
 *  first and the last can round its ends. */
export const tableRow = (picked: boolean) =>
  `border-0 hover:bg-transparent *:transition-colors *:duration-150 *:first:rounded-l-card *:first:pl-3 *:last:rounded-r-card *:last:pr-3 ${
    picked ? "*:bg-brand-tint" : "hover:*:bg-hover"
  }`;

/** A table's heading row, its cells on the same edges. */
export const TABLE_HEAD_ROW = "border-0 hover:bg-transparent *:first:pl-3 *:last:pr-3";

/** On the `ScrollEdges` around a table with pinned headings: the line that
 *  says rows have scrolled away sits under the headings, not over them. */
export const UNDER_HEADINGS = "before:top-10";
