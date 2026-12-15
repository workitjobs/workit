/** A page's search, word by word: every word the student typed must be in
 *  the text, in any order, ignoring case. "stripe intern" finds Stripe's
 *  "Software Engineer Intern". The Tracker, Auto Apply (the website's and
 *  WorkIt Auto Apply's queue) and Documents search this way.
 *
 *  It replaced the Company filter on those pages (2026-12-03, the user's
 *  call): the search already matched the company, and with every word
 *  checked it also finds a role at a company, which a search for the whole
 *  string ("stripe intern" in "Software Engineer Intern Stripe") missed. */

/** The search's words, lowercased. */
export function searchWords(query: string): string[] {
  return query.trim().toLowerCase().split(/\s+/).filter(Boolean);
}

/** Whether every word is in the text: "acme intern" finds "Intern at Acme". */
export function matches(text: string, words: string[]): boolean {
  const lower = text.toLowerCase();
  return words.every((word) => lower.includes(word));
}
