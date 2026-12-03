/**
 * `field-sizing: content` makes a text box grow with its text. Safari has it
 * only from 26.2, and a web view keeps the WebKit that came with the Mac
 * (WorkIt Auto Apply's window on macOS 14, 15 and 26.0 and 26.1), so there a
 * box that relies on the class alone stays as tall as its `rows` and, with
 * `overflow-hidden`, hides every line past the first. `GrowTextarea`
 * (`@/components/grow-textarea`) grows such a box by script, only where the
 * browser lacks the property.
 *
 * No imports: Node's test runner loads this file as it is
 * (`field-sizing.test.ts`).
 */

/** True where `field-sizing: content` does nothing. */
export function lacksFieldSizing(): boolean {
  return typeof CSS === "undefined" || !CSS.supports("field-sizing", "content");
}

/**
 * The height a box needs to show all its text. `scrollHeight` is the content
 * and its padding, never its borders; a `border-box` height has to add them
 * back, or the last line is cut by the border's width.
 */
export function grownHeight(scrollHeight: number, borders: number, borderBox: boolean): number {
  return scrollHeight + (borderBox && Number.isFinite(borders) ? borders : 0);
}
