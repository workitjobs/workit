/**
 * SearchPicker's rules for a list the student writes (KAN-894, its `typed`
 * mode in filter-controls.tsx, beside it): a project's tools, a school's
 * courses, and later a minor. Pure, so `components/pick-list.test.ts` runs
 * them under Node.
 *
 * In this mode a value is its own name, as the bank keeps it, in the order
 * picked and in the student's spelling: the options only suggest. Two names
 * are one when they match ignoring case and the spaces around them, so
 * "react" typed beside a picked "React" picks nothing new.
 */

export type Named = { value: string; label: string; nested?: boolean };

const fold = (name: string) => name.trim().toLowerCase();

/** Whether two names are one: case and surrounding spaces aside. */
export function sameName(a: string, b: string): boolean {
  return fold(a) === fold(b);
}

/** Whether `name` is one of `values`. */
export function hasName(values: readonly string[], name: string): boolean {
  return values.some((v) => sameName(v, name));
}

/** The options with every picked name no option has after them, so the
 *  list shows each pick ticked, a typed one too, and can untick it there. */
export function withPicked<O extends Named>(options: readonly O[], values: readonly string[]) {
  const names = options.map((o) => o.label);
  const extra: Named[] = [];
  for (const v of values) {
    if (hasName(names, v)) continue;
    names.push(v);
    extra.push({ value: v, label: v });
  }
  return [...options, ...extra];
}

/** The options a search shows: those whose name holds it, the name typed
 *  whole first, then names that start with it, then the rest, each group in
 *  the list's own order. "Go" leads with Go, not Django. */
export function ranked<O extends Named>(options: readonly O[], search: string): O[] {
  const needle = fold(search);
  if (!needle) return [...options];
  const rank = (o: O) => {
    const name = fold(o.label);
    return name === needle ? 0 : name.startsWith(needle) ? 1 : 2;
  };
  return options
    .filter((o) => fold(o.label).includes(needle))
    .map((o, i) => ({ o, i, r: rank(o) }))
    .sort((a, b) => a.r - b.r || a.i - b.i)
    .map(({ o }) => o);
}

/** The names a typed line adds ("Add “…”"): the line read by `split` (one
 *  name unless given), each trimmed, without names already picked or
 *  repeated. None when an option is the line itself, which the list offers
 *  instead, so a typed "python" picks the catalog's Python rather than a
 *  second spelling. */
export function namesToAdd(
  typed: string,
  values: readonly string[],
  options: readonly Named[],
  split: (text: string) => string[] = (text) => [text],
): string[] {
  const line = typed.trim();
  if (!line || options.some((o) => sameName(o.label, line))) return [];
  const names: string[] = [];
  for (const name of split(line).map((n) => n.trim())) {
    if (name && !hasName(values, name) && !hasName(names, name)) names.push(name);
  }
  return names;
}

/** What a line typed and not yet added stands for, saved with the rest
 *  (the entry editor's Save): the option it names, else the names it
 *  adds, without names already picked. So a name typed and never added is
 *  never dropped, as the comma box saved every word typed. */
export function pendingNames(
  typed: string,
  values: readonly string[],
  options: readonly Named[],
  split?: (text: string) => string[],
): string[] {
  const line = typed.trim();
  const exact = line ? options.find((o) => sameName(o.label, line)) : undefined;
  if (exact) return hasName(values, exact.value) ? [] : [exact.value];
  return namesToAdd(line, values, options, split);
}

/** The picks after a press on a name in the list: off when picked (every
 *  spelling of it), else added last. */
export function toggledName(values: readonly string[], name: string): string[] {
  return hasName(values, name) ? values.filter((v) => !sameName(v, name)) : [...values, name];
}

/** The add row's words: Add “Docker”, or Add “Docker”, “Redis” for a
 *  pasted list. */
export function addLabel(names: readonly string[]): string {
  return `Add ${names.map((n) => `“${n}”`).join(", ")}`;
}
