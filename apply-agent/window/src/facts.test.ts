import assert from "node:assert/strict";
import { test } from "node:test";

import { day, entry, factCards } from "./facts.ts";

test("each fact is on its card under the website's label, and one no card names still shows", () => {
  // Fault: a fact Apply fills forms with that no line names (a section the student brought) never shows.
  const cards = factCards([
    { section: "identity", facts: [["email", "a@b.co"], ["home_address.line1", "1 Main St"], ["home_address.city", "Boston"], ["pronouns", "She/her"], ["legal_middle_name", ""], ["languages", "language: English", [[["language", "English"], ["spoken", "Yes"], ["written", "Yes"]], [["language", "Mandarin"], ["spoken", "Yes"], ["written", "No"]]]]] },
    { section: "voluntary_self_id", facts: [["race", "decline"]] },
    { section: "logistics", facts: [["location_preferences", "New York, NY, New York; Remote"], ["weeks_available", "12"]] },
    { section: "outreach", facts: [["willing_to_travel", "Yes"]] },
  ]);
  assert.deepEqual(
    cards.map((c) => [c.key, c.groups.map((g) => [g.title, g.facts.map((f) => `${f.label}: ${f.value}`)])]),
    [
      ["contact", [["", ["Email: a@b.co"]]]],
      ["self-identification", [["", ["Pronouns: She/her", "Race/Ethnicity: I Don't Wish to Answer"]]]],
      [
        "application-answers",
        [
          ["Relocation", ["Where You'd Like to Work, Best First: New York, NY; Remote"]],
          ["Address", ["Home Address: 1 Main St, Boston"]],
          ["More About You", ["Languages: English, Mandarin (spoken only)"]],
          ["More", ["Weeks available: 12", "Willing to travel: Yes"]],
        ],
      ],
    ],
  );
});

test("a job reads as its title, its place and its dates, and a date as a person writes it", () => {
  // Fault: a job shows as one run of "employer: Acme · title: Intern · start: 2026-06".
  assert.deepEqual(entry([["employer", "Acme"], ["title", "Intern"], ["start", "2026-06"], ["location", "Boston, MA"], ["description", "Built it.\nShipped it."]]), {
    name: "Intern",
    line: "Acme · Boston, MA",
    dates: "Jun 2026 – Present",
    text: "Built it.\nShipped it.",
  });
  assert.deepEqual([day("2027-05-24"), day("2028-05"), day("2027")], ["May 24, 2027", "May 2028", "2027"]);
});
