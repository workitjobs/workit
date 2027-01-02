# Screens

How each screen behaves and why: the Jobs page and its filters, the job
posting page and card, the seeker Home, Applications, the Calendar, My
Profile (resumes, photo), Resumes & Experiences, Scout's panel, applicant
onboarding, and the company screens. Read the section for a screen before
changing it.

## Jobs page, /search and filters

**/jobs is one list with a Sort dropdown in its filter row (KAN-288, KAN-519).** Best Match
(`?sort=match`), the default, is the jobs the filters keep, scored against the
seeker's experience bank and best first (`GET /jobs/recommended/{id}`, which
takes the same filters as `GET /jobs`), with the match rail showing each score
and its highlights. With an empty bank it shows the newest first under the
same filters, below the bank prompt, and so does a company account, which the
API refuses (403). Newest (`?sort=newest`) is the plain feed. Each option keeps
the filters as they stand. Until KAN-288 these were two views, Recommended and
All Jobs, behind a switcher (KAN-231); they drew the same filter row and cards,
so students read them as one page. An old `?view=all` link opens Newest and
`?view=recommended` opens Best Match (`readSort` in jobs/page.tsx). **The
default saved filter applies on a fresh visit only** (KAN-1104): a bare /jobs
visit draws Best Match with it in the same response, where the row shows them
checked, then writes that exact address into the address bar in place (a
shallow replace, `jobs/canonical-url.tsx`; KAN-368). From then on the URL is
the truth, so Clear All clears rather than bringing the saved ones back.
**Saved Filters is the filter row's menu after Sort** (KAN-1104,
2026-12-19, `jobs/saved-filters.tsx`). Its trigger names the saved filter
whose picks the row shows, or says Saved Filters. The menu lists the
student's saved filters (up to five, the default marked), then Update “X”
when the row has changed since X was picked, Save as New (a dialog asks the
name; off at five, or with nothing picked that a saved filter keeps), and
Rename, Make Default and Delete for the one in use. Picking one sets the
row's filters to it and keeps Date Posted and Auto Apply Supported, which
are never saved. Each write shows a toast and the menu's list at once.
With none saved the menu says what saving does. Below 29.75rem of the row
the trigger is its icon alone, and each facet after Sort shows 12.5rem
later than before, so on most laptops Job Type sits in All Filters. It
replaced Settings' Job Preferences and My Profile's card of it.
**A filtered list with no jobs offers Clear Filters** (KAN-823), as Up
Next's and Documents' empty states do: "No Jobs Match These Filters" said
"clear them all" with no button. It lands where the row's Clear does,
`sortHref(sort, NO_FILTERS)`, replacing the address in the feed's
transition (`ClearFeedFilters` in jobs/filters.tsx). A
`redirect()` here made the sidebar's Jobs link pay two round trips with a
blank panel between; do not bring it back. Load More pages whichever order drew the list (`FeedList`'s
`source`).

**A saved or applied job is not on the Jobs page** (KAN-217): it is on the
Tracker. The API leaves out every tracked stage (`GET /jobs`,
`/search`'s and Best Match's reads), and the browser drops a job the moment
the seeker saves it, marks it applied or tailors for it (`jobs/feed-stages.ts`,
in the feed, /search, the fallback snapshot and the rail). A job auto apply
holds (Queued, Needs You, Skipped) stays. Save's toast, "Saved to your
Tracker.", has View (the application's page) and Undo, which
puts the card back where it was; an unsave on the tracker brings the job back
on the next visit. A card for a job the seeker tailored for carries a
Tailored chip beside its age; since Tailor saves the job, only one auto apply
holds shows it.

**Job Type and Experience Level never overlap (KAN-284).** Job Type says
what kind of job it is (Internship, Full-Time, Part-Time, Contract);
Experience Level how much experience it asks for (Entry Level / New Grad,
Experienced). Experience used to offer Student, which meant exactly the
internships, so Student with Full-Time matched no job; with Job Type in All
Filters only, a fresh visit on those saved picks opened on "No Roles
Match These Filters" and the seeker never saw the pick that caused it. Every
internship counts as entry level (the API's `filter_levels`), so Internship
with Entry Level / New Grad shows the internships. A saved filter or link
that still says `?experience=student` reads as Internship
(`withLegacyStudent` in jobs/filter-query.ts): beside other job types it
joins them, alone it becomes them, and with no job type and another level it
adds nothing. Experienced holds no job until the scraper keeps such roles;
then it splits into Junior, Mid and Senior.

/jobs and /search filter on the server by the query (/search's ?q= is read by
the API's role resolver: roles, a typo corrected, then text and company):
?location= (repeated ISO
codes, US or US-CA), ?work_style=, ?role=, ?experience=, ?job_type= (repeated),
?posted_within= (days), ?min_pay= and ?max_pay= with ?pay_per= (hour or year),
?start_term= (seasons), ?visa= and ?auto_apply=true, GET /jobs' own names. jobs/filter-query.ts
reads and writes them for the pages and the row alike, dropping any value the
API would refuse, so a stale link narrows by what was valid instead of erroring.

An empty experience bank gets a card above the /jobs feed, "Add Your
Experiences" or, with an upload, "Import Your Resume"
(`jobs/bank-prompt.tsx`, stories 22 and 102): with an uploaded resume,
"Import Your Resume" runs Import Again at once (one click; it writes into
the bank, ADR 0003): in place, then Experiences opens on that resume, while
Fill With Scout is off (`jobs/import-resume-button.tsx`, KAN-732), else by
opening `/experiences?import=1`, intake's import. An upload imports
itself, so the card shows only for an upload the parser read nothing in or
one from before KAN-240. With none, Upload a Resume (to `/resumes`) and Add What You Did. It streams in its own Suspense
boundary and shows nothing when the bank has entries or fails to load. The
feed under it is the newest first, not a bank match, since Best Match
needs the bank; this card is Best Match's empty state.

The heading and filter row stay at the top while the list scrolls under them
(jobs/feed-header.tsx, on /jobs and /search alike), so the filters are in reach
from anywhere in a long list. Below md only the filter row stays (the heading
scrolls away; all three took about a third of a phone's page). A hairline fades
in under it once the list is scrolling beneath. Its white spans the page's side
gutters (SEEKER_BLEED in gutter.ts); as wide as the cards only, their shadow
showed beside it as two thin vertical lines while they scrolled under.

jobs/filters.tsx draws the row (KAN-170); every facet filters, and Industry is
gone (no data). **It is built from the filter parts every page table shares**
(KAN-823), so it looks and acts as the Tracker's row does: Workplace and Job
Type are `FieldFacet` (components/field-facet.tsx), a menu of check rows;
Role is the Tracker's `SearchFacet` (applications/field-filters.tsx); and
Location's two-panel popover opens from the same button (`facetClasses`,
`FacetLabel`) over the same check rows (ui/check-row.tsx). Until then the row
drew its own copy of the button, Workplace and Job Type were Selects, and
Location's rows were drawn by hand, so each list looked a little different. As the row narrows its facets step out one at a time, least used
first, Visa is never in the row (All Filters only, asked for 2026-10-10), and
All Filters stays at every width, a 36px icon button named by its tooltip
(KAN-519); never stretch it across the row. **It counts the facets with a
pick** (KAN-569): a brand badge at its corner and its name, "All Filters, 3
on" (`facetsOn` in filter-query.ts, Salary one facet). Below about 1000px of
row the facets that stepped out showed their picks nowhere, and only Clear
Filters' X said anything was on. The row
holds four facets: Location, Role, Workplace and Job Type. Date Posted left it
for All Filters on 2026-11-02, for the room. Job Type took Experience's place (KAN-284), since it is
where Internship is picked, and Experience Level is in All Filters only. **A facet says what it holds** (2026-12-15, after Glassdoor's filters; `facetText` in shared-ui/field-facet.tsx): its field's name with nothing picked, the pick's own name with one ("California"), and how many with more ("2 Roles"), in medium ink, at most 192px (which holds "Software Engineer"; a longer pick is cut short with its names in the tooltip). Until then a facet was at least 144px, its label never changed and the brand tint was the one sign of a pick, so a row of three tinted buttons said something was picked but not what. Every page's facets share this (the Tracker, Auto Apply, the Calendar, Resumes, the Company tables). While any filter is on, Clear Filters sits just before All Filters
(KAN-252, asked for 2026-10-17), an outlined X at its height with "Clear
filters" in its tooltip, and turns every filter off, keeping ?sort and ?q; a
cleared /jobs with no ?sort lands on ?sort=match, since the bare URL would
bring the default saved filter back. As the words "Clear Filters" it took
a facet's room at every width and wrapped the row on a phone. The
widths at which the facets step in leave room for it whether or not it shows,
so a pick never pushes a facet out of the row (filters.tsx lists them). Role
(KAN-155: the `job_roles` list, slugs like software_engineer, a job tagged with
each role its title names, so it counts under each) sits second, after Location,
as the facet a seeker narrows by first; no pick shows every role. Its options
are not in the code: the row and the panel read their names from GET
/jobs/facets' `role` (only roles with a job, in the database's order), and the
row's Role waits on them behind a disabled button as Location waits on its
places. filter-query.ts checks a ?role= by shape only, like a place, so an old
KAN-172 link's "data_ai/ml" is dropped, not sent.

All Filters opens one panel (jobs/all-filters.tsx) on the frame every page's
panel shares (components/all-filters-dialog.tsx, KAN-823: `AllFiltersDialog`,
`AllFiltersBody`, `FilterSection`; the shared dialog's own header, body and
foot since KAN-1138, its sections set apart by space), and while the places and roles load it
shows `AllFiltersSkeleton`, its sections as bars, where it said "Loading the
filters…". It holds every facet's options in
view as chips, or a search picker for the long lists, and no facet popups inside
it (they landed left or right of their button by the room). Its last section,
Auto Apply (the Zap glyph a job's Auto Apply button wears), has one chip,
Auto Apply Supported: on, the feed shows only the job postings auto apply can
fill, the ones with an Auto Apply button (every hiring system the Fill engine fills, `?auto_apply=true`,
counted by GET /jobs/facets' `auto_apply`); off, every job posting. Like Visa,
it is in All Filters only (asked for 2026-10-17). Its picks are a
draft until "Show N Jobs", which counts the draft as it changes (GET /jobs/count
via jobs/actions.ts). Applying a filter dims the feed at once (jobs/feed-
transition.tsx: the row and the feed share one transition), since the narrowed
page is a round trip plus the API's half second away; the row's places and
facet lists (GET /jobs/facets) are fetched once per visit and cached five minutes (COUNTS_TTL in
jobs/listings.ts), not refetched per change. Each facet button wears the glyph
the job card draws for its fact (Date Posted a clock, since the card's calendar
is the start date; Role, which the card doesn't print, a person in a suit and
tie, drawn for it since no icon set has one, KAN-252), and inside a popup only
Workplace's options carry glyphs, the card's own three, as their chips do in
the panel, where Experience Level's do too (levelIcon: steps, a
check badge; KAN-252, asked for 2026-10-17). Options are medium weight (the
check row's); at body weight they read thin beside the row. A facet's popup is as
wide as its longest option, never narrower than its button and never wider than
the screen (the shared lists' width, KAN-252): a list the button's width
wrapped Role's options onto up to four lines and cut off Infrastructure
Engineer's checkbox. Salary is a range, "$ 30 /hr – $ 50 /hr", either end open,
with presets (hourly when only internships are picked, yearly when none are, `payUnits`) that fill the
minimum; a posting matches when its own range overlaps it, compared as yearly
figures in USD.

Location, Role and Start Date in the panel are one picker (SearchPicker in
components/filter-controls.tsx, shared with onboarding and, in its `typed` mode,
with the entry editor's Coursework and Tools, KAN-894, Experiences below; that
mode changes nothing here: no add row, and a pick keeps the search; Role's
specialties indented under their category, as a
country's states are, and named whole, "Mechanical Engineering", since a search
lists them alone): a search field whose checklist opens only from the field and
floats over the panel like a dropdown (it never pushes the sections down; it
opens upward, and no taller than the room, when the panel's scroll area has less
room below than above, as at Start Date), a keyboard combobox (Up, Down, Enter,
Escape closing only the list), picks shown below as pills with a cross, and
nothing pre-picked. Clear All remounts the pickers so typed text clears too. The
row's Role is a checklist dropdown with a search field at its top (KAN-252,
asked for 2026-10-17: forty-odd roles were too many to scroll), Workplace's rows
under the panel picker's field. It is the Tracker's `SearchFacet` (KAN-823),
a Base UI Combobox, not a Select, since a Select whose rows come and go
undoes an untick (below); `labelOf` gives it the roles' names for their
slugs, and the search matches the names. A pick keeps the typed
search, as the panel's picker does, and each open starts empty. A picked state narrows its country, in the panel as in the row. Start
Date offers seasons (Summer 2027), grouped by the API from the terms postings
use; Visa offers Sponsors Visas alone (Hide Jobs That Rule Me Out went in
KAN-275, as two visa filters read as one). No option shows
a job count, in the row or the panel (removed 2026-10-17, KAN-252, as clutter);
the panel's Show N Jobs is the one count. GET /jobs/facets still sends them.
Location, fed by GET /jobs/locations, is a Popover of two
panels, not a Select or a `FieldFacet`: countries left, the ticked country's
states right, each row the shared check row as a checkbox button (its box
answers to `data-checked`, as a menu row's does). A
country alone is all of it, with states ticked just those (ticksFrom/placesFrom
there). Don't move it back into a Select with rows that come and go: a multiple
Select whose item list shrinks (Base UI 1.7) re-applies the value from before
the press, which undid the untick.

/search narrows the live /jobs feed to roles whose title or company contains ?q,
and draws them with jobs/listing-card.tsx, the feed's own card, skeleton and
error state, so a role looks the same on both pages. The API matches ?q (GET
/jobs?q=), across every job; it used to happen in the page, inside the 50 the
feed had sent. Both pages draw the first 50 (PAGE_SIZE in jobs/filter-query.ts)
and a Load More button under them (jobs/feed-list.tsx, KAN-171; a button, not
page numbers, as the team chose) that adds the next 50 with the same filters
through jobs/actions.ts. A fetch asks for one past the page, so the button shows
only when there is more. Loaded pages are kept for a return (jobs/feed-pages.ts:
60 minutes, one list, its own query only), so Back finds the list as long as it
was; a fresh arrival at the list's page (a sidebar link, a reload) drops them
and starts at the first 50.

Clearing the search field on /search with its cross (or Escape) ends the
search: the page goes back to /jobs as the seeker last saw it, filters, Load
More pages and scroll place and all (KAN-228, asked for 2026-10-13). A search
from the Jobs page's field sends only ?q, so the filters set on /jobs before it come
from RememberFeed's own copy of /jobs's address, not from /search's. Deleting
the text by typing does not leave: the field's cross is told apart by its
input event having no inputType (search/query-field.tsx), so backspacing to
type a new search stays on the results.

**Recently Viewed opens under the empty search field** (KAN-1070,
2026-12-15): a click or focus in the field, while it is empty, opens a list
of the last five jobs the student opened, newest first, each a 32px logo
over two lines, the title, then "Company · 2h ago" (search/recent-jobs.tsx).
The list is the field's combobox, as SuggestField's is: focus stays in the
field, Up and Down pick a job, Enter opens it (with none picked, Enter
searches as before), Escape, typing or a click away closes it, and a click
on a row opens the job. The field lets go of focus as the job opens, or the
arrow keys and Space moved its caret and not the job's page. The list is
the field's width, as every dropdown in the app is: a wider one ran 64px
past the field over the Role filter and shared no edge with anything. With
no recent jobs nothing opens. **Only a job the student chose counts**: a
job's own address records it (jobs/[jobId]/remember-viewed.tsx), never the
list's first job, which the split view opens by itself, and the job open
beside the field is left out of the list. The jobs are kept in this browser
(localStorage, jobs/recently-viewed.ts) with no request to the API, so
another browser starts empty. **Two lines, not one** (the user's pick of
two looks shown in the page): many jobs share a title ("Software Engineering
Intern" at two companies), so the company and the logo tell rows apart; on
one line a phone cut most titles and two rows read the same. The line under
the title has no "Viewed": the heading says it. It replaced the Search
toolkit column (closed draft PR 857, KAN-1070's first design), whose Add a
Job, Saved Searches and Recently Viewed stood beside the list and took the
eye and the split view's room from the jobs.

**A search's own filters show as chips** (KAN-308). The API reads some of a
search's words as filters: "remote" is the Remote work style, "intern" the
internships, "new grad" Entry Level / New Grad, "summer 2027" or "2027" a
start term (`docs/search.md`). They narrow the results as the row does, but
the row never showed them, so "remote" with Hybrid ticked found nothing and
nothing on the page said why. Above the results, "Your search also filters
by" lists each as a pressed chip in the row's words (search/search-facts.tsx,
GET /jobs/search-facts). Its cross is a link to the same search without the
words that set it, the row's filters kept; when those words were the whole
search, it goes to /jobs under the same filters. Chips, not ticks in the
row: a fact also matches a title that says it ("Remote", "Summer 2027"), a
little more than the row's filter does. They arrive with the results, not
with the heading, so they never push a list already on screen.

Every seeker page goes back to where it was scrolled on a return: the browser's
Back or Forward, or a job page's "Back" (restoreScrollOn). (seeker)/scroll-memory.tsx
keeps each address's position, since the shell scrolls its <main> and not the
window, so the browser can't; a page reached any other way starts at the top.

**The Card View is archived** (2026-12-21, `CARD_VIEW_LIVE` in
`jobs/view.ts`): the Jobs page and /search show the Split view alone, with
no switch, and a `cards` cookie opens Split. The paragraph below describes
both views as they draw when the Card View is shown.

**The Jobs page has two views, Cards and Split** (KAN-519): an icon switch at the
heading's right end (`jobs/view-switch.tsx`), named by its tooltips, kept in the
`workit-jobs-view` cookie
(`jobs/view.ts`), so the server draws the chosen view with no flash of the
other. Cards stays the default. It is a layout choice, so it stays with the
browser after sign-out. The new view is in no URL: `?view=` is taken by old links
(`readSort`). **A switch changes the view at once, in the browser** (KAN-916,
`jobs/view-store.ts`): both views draw from the list already on screen, and
the cookie is written with no request, so the list is not read or scored
again. A switch to Split from Cards the server drew reads only the open job.
A filter and a sort both replace the address, so Back leaves the Jobs page
for the page before it.

Best Match and Newest sit in the filter row as Sort (`SortMenu`), first in the
row, with Clear Filters and All Filters at the right end: between those two it
read as one of them. The Sort By pills beside the view switch read as one kind
of choice, and in words the two switches looked alike. Sort stays at every width,
so each facet steps out one width sooner on the Jobs page, and on a phone Sort
takes Location's place, which All Filters still holds. /search has one order, so
its row has no Sort, in either view.

Split shows the heading and filters over the compact list and the open job,
each pane scrolling on its own, after Handshake. **It is the job page's frame,
not a second list**: `jobs/layout.tsx` draws the header and the rail
(`JobsRailFrame`) on /jobs and on a job's page, and /jobs draws only the list's
first job, handing the list to the rail (`jobs/remember-shown-list.tsx`). A click
opens that job's own page, so one job is one job read: the list stays mounted,
scrolled where it was, and Best Match is not scored again. Drawn on /jobs with
`?job=`, each click would have re-run the page's scoring. A job's page can be
shared and reloaded as it always could, and beside a job the header reads the
order and filters from the shown list, since the URL has none; a filter pick
there goes to /jobs with that list's order (`list` on `JobFilters`), which opens
the new list's first job. Back hides from `@4xl/main`, where the list is on
screen. Below `@4xl/main` the switch draws a list: the rail is the page, its rows in
one white card (KAN-558; they sat on the grey ground with only a hairline until
then), and a job opens alone with Back.

**A compact card is a list item with one text edge** (2026-11-09,
`jobs/compact-job-card.tsx`): the logo has its column alone, and every line
of text starts beside it: the title (two lines at most), the company, one
grey line of place, work style and job type, then a footer of the pay, with
the age ("7d ago") in plain grey in the row's right corner, where the user
found it easiest to find. **The pay is a neutral tag** (`<Badge
variant="tag">`, 2026-12-13, the user's pick of four drawn on the list): as
plain 13px ink it matched the company line and read as a stray footer. Green
was one of the four and turned down: a fact about the job takes no colour,
and green is an Excellent match and the Offer stage. Save sits
alone in the top right of the text. The
score is a small tile down the card's right side (`MatchScoreTile`,
`jobs/match-rail.tsx`), the large card's tile in small: a 48px ring over its
band on `bg-well`, no reasons, which the open job shows beside the list.
**The tile names the band alone, "Excellent"** (`matchBand`, 2026-12-13):
"Excellent Match" is 92px at 12px semibold and ran 2px past each side of
the 88px tile; the ring says it is a match, and the screen reader's label
keeps the whole tier. A 112px tile kept the full name but took 20px from
the title, which is short of room at 1280px.
Several places read as a count ("3 locations"), the whole list in the
tooltip, so a long list never pushes the work style and type off the line.
Each line is one line, cut short with a tooltip; the pay gives way before
the age does. **The tile runs its card's whole height, and the card takes its own**
(2026-12-14, the user's call): the tile's foot always sits level with the age.
The foot row is always the pay tag's height, so a card without pay is no
shorter, and cards and tiles come in two heights, by the title's lines (122 and
144px cards, 94 and 116px tiles at a 517px card), where pay made four. Two
other ways were tried the same day and turned down: every card held at the
tallest's height (on a list of mostly one-line titles each card grew 22px, most
of it empty), and a tile of one size at the card's top (its foot met the age on
a one-line card and stopped 22px above it on a two-line one). A title cut at
one line was turned down too: what sets near-identical roles apart
("(Dublin)", "Spring/Summer 2027") sits at the end. **Under 26rem of card the score is its ring alone** (KAN-917,
`MatchScoreRing`), under Save, with the company and place stopping beside it,
and the title may take three lines: at a 1180px window the list sits at its
320px floor, and beside the tile and Save a title had about 64px ("Business
Develop…"); it has about 150px now. A phone's list follows the same rule, since
the card measures itself (`@container/card`). It replaced a layout whose place and type ran under the logo
(a second left edge), whose buttons and match stacked at no line's height,
whose job type took a row alone, and whose age was a green pill that
outshouted the match.

**The job list has no scrollbar** (`[scrollbar-width:none]` in `jobs-rail.tsx`): a
scrollbar always takes room, and that 8px left the open job's card short of the
column's edge. The wheel and trackpad still scroll it. **The job pane's
scrollbar stands in the page's margin** (`scrollbar-outside` in globals.css,
2026-12-15): it is 8px wide with a mouse or trackpad, so the pane reaches 8px
past the frame and its cards end on the filter row's edge. Once the white panel
round the split view went, the bar sat inside the frame and the cards stopped
8px short of everything above them.

**The split view fills the width beside the rail** (KAN-1069, 2026-12-14;
it was at most 86rem wide and centred from 2026-11-09), so its edges are the
top bar's title and account. The list takes what the job's 768px pane leaves,
320px to 544px (`clamp(20rem, 100% - 48rem, 34rem)` in `jobs-rail.tsx`), 24px
from it, and the pane the rest: the job's cards fill it, and only the
description's text stops at 736px, about 90 characters a line
(`description.tsx`), where the whole job stopped until the split view filled
the width. **From `@4xl/main` it stands on the page's ground, with no frame
round it** (the draft of 2026-12-15, after Glassdoor's): the list is rows
under hairlines, the open one a white card edged as every card is, and the
job is its own stack of cards (`JobPanel`, below). The list's heading and the
job's action bar are both 60px with no rule, so they read as one row, and the
list's first row starts level with the job's header card. That band is
empty at rest in the pane; once the job scrolls, it shows the job's name and
its two buttons (the bar's `condensed`, below). On /jobs the job's
title is an h2 under the bar's "Jobs" h1 (KAN-560: both were h1); on the job's
own address the bar is a plain line and the title is the h1. The header above
it has no rule: a full-width line under the filters read as cutting the page
in two. **Why no frame**: from 2026-11-02 the list and the job sat in one
white panel, rounded at the top and running off the window's foot (after
Simplify's), with a rule under the heading and the bar across it and the
list's edge under it; from 2026-11-03 each row in it was an edged card, 8px
apart, the open one edged in brand over its tint (the user picked those cards
over flat rows on 2026-12-14). With the job's sections each a card, the panel
boxed the boxes: every card sat in a second frame whose edge did what the
cards' edges already did. With the panel gone, edged rows beside the job's
cards made every part of the page a box, so the rows went flat, and the open
row is the one card in the list, the same white card as the job it opens.

**/search has the same choice, Cards or Split, under the same names**
(KAN-917). Its split view is the same frame: `search/layout.tsx` draws
`JobsRailFrame`, and /search draws only the first result beside the list,
handing the list, the count of every match and the fact chips to the frame
(`RememberShownList`). The frame then draws the search's own header: the field
holding the words, the count, the switch, the filters with no Sort, and "Your
search also filters by" under them. A click opens the result beside the list,
and the header stays the search's, read from the shown list since the job's
address has no `?q`; a filter pick there goes to /search, and the field's cross
ends the search, as on /search. Searching from the Jobs page's split view, and
clearing the search, keep the frame: the same width, panel and header place,
and the sidebar's Jobs row stays lit (`also: ["/search"]`). /search is outside
the jobs layout, so the first result opened mounts that layout's frame in its
place; it draws the same, and the rail takes back its scroll (`railScroll`).
Below `@4xl/main` it is the list alone and a result opens as its own page with
Back, as on /jobs. The switch is instant here too (KAN-916): the page reads the
results once and draws both views from them (`jobs/list-views.tsx`). Until KAN-917 the split view on /search was a list alone
named "List View" (KAN-519's choice: the open job was to be its own page): half
a 1440px window stood empty, and opening a result dropped the list.

**Still open:** on a fresh visit with saved filters the frame reads the bare
address, so the filter row shows them only once `CanonicalUrl` has written it
(about 0.4 s). A job marked applied stays in the rail until the list is drawn
again.

## Job posting page and card

**A live role opens at `/jobs/[jobId]`** (KAN-73): a click anywhere on its
card goes there (a hidden layer over the card; the title is the real link a
keyboard and a screen reader reach, and the card's buttons sit above the
layer). Under the pointer its edge tints, its shadow rises and its title
turns brand, but it does not lift: a card just under the sticky heading and
filters lifted into them and was cut off. The id is
the row's UUID, and `getJobListing` reads `GET /jobs/{id}`, whose 404 (closed, a company's own, no such job) is the page's not-found.
The page is capped at `max-w-dashboard`, as every seeker page is
(2026-10-27); 1024px had left its facts and checklist cramped (KAN-279).
**In the split view, a rail of jobs sits on its left** (KAN-297, after
Cooper's job board; since 2026-11-09 only there: a job opened from the
Cards view or Home is its page alone, with Back). The rail holds the
roles the seeker last saw on /jobs or /search, in that list's order, the open
one marked. Each is a compact card (`jobs/compact-job-card.tsx`, KAN-519, after
Handshake's and then Simplify's lists): a 44px logo, a title of up to three lines,
the company, place and work style, then pay, job type and age, with Not Interested
and Save as bare glyphs at the top right and the match under them, as the team
asked on 2026-11-02. Rows stand under hairlines, and the open job is a white
card (above, "The split view fills the width"). A fact the posting does not state closes up, and long lines
wrap rather than cut off. The card replaced the feed card's six-fact grid, asked
for on 2026-10-22. Not Interested is the large card's button, "Coming Soon" as
that one is (`soon`, KAN-569), until something stores the choice. Tailor, Auto Apply, Ask Scout and Apply Now
sit on the open job.
The rail lives in `jobs/layout.tsx`
(`jobs/jobs-rail.tsx`), above the job's segment, so it stays mounted and
scrolled where it was while the seeker opens one job after another; Tailor
draws no rail. `FeedList` writes the list as it shows it
(`jobs/shown-list.ts`, sessionStorage `workit:shown-list`) with its own
query, order and application stages, and the rail's Load More continues it with
the same actions, keeping what it loads with the feed's pages so Back finds the
list as long as it was. A list over 60 minutes old is fetched again (on /jobs,
which fetches nothing, it stays shown), and a job opened
with no list (a shared link) shows the newest roles. **A job's Save buttons
follow each other**: a click writes the job's stage into the shown list, and
`SaveJobButton` reads it, since a job can show two at once. The rail shows from
`@4xl/main`; below that the page is as it was. It is 20rem to 26rem wide
(`clamp(20rem,30cqw,26rem)`: 355px at a 1280px window) and the job takes the
rest. It scrolls on its own, held to the
page's height by the shell's 64px bar (4rem); change that with the bar's
height.
It is the mock's `JobDetailHeader` with the card's own facts
(`listingFacts` in `listing-card.tsx`) and the employer's 40px logo and
16px name, then one
"About the Role": `[jobId]/description.tsx` reads the plain-text description's
own shape (Title Case lines as subheadings, the short lines under one as a
list), and a description the scraper cut at 8,000 characters (it ends " …")
says so and links to the whole posting. **The posting is a stack of cards
16px apart** (`JobPanel` in `[jobId]/job-view.tsx`, `JobCard` in
`[jobId]/job-card.tsx`; the draft of 2026-12-15, after Glassdoor's): the
header's card with the tabs at its foot, then a card each for the notes, Key
Requirements and each of the description's sections (each fixed section's
heading starts a card; an employer's own subheadings stay inside theirs), all
at the header's whole width. The gaps say where a section ends, so the eye
can drop to the one it wants. From 2026-11-10 it was one white panel, after
Jobright's, its parts under rules across it. Before that they were two cards
under the header that stopped where its rail started (`JOB_BODY`, 17.25rem
short), so an empty column ran down the right; the page is the Cards view's old 944px, as the card it was opened
from (736px of content, `max-w-job`, the day before). With no Overview
heading, the text before the first section goes under Overview; with no
such text, Overview is left out: its "It may be in the text above" line
stood first on the page with no text above it. It stopped at
46ch of 14px text from KAN-569 while the blocks above it ran the page's
whole width, and read as cut short. Its paragraphs and list items are
ink, the headings' colour, not body copy's lighter ink-muted: a posting is
long reading, and the grey was hard to read (2026-10-17). Each of KAN-229's
fixed section headings (Overview, Responsibilities, Requirements, Preferred
Qualifications, Pay, Details) draws an icon beside it in grey (`ink-meta`,
`SECTION_ICONS`; Pay reuses the salary fact's coin): the glyph only
informs, and brand purple, which it was until KAN-821, means on or
selected. Section titles are 20px with a 24px icon, as Jobright's
(2026-11-10): at 16px over the 16px body they read as body text, which the
user found too small. They are 600, every section heading's weight, not
bold (KAN-821), as are Key Requirements and the Company tab's title. "About the Role" above them is for screen readers
only when there is a description: the Overview
tab names it, and at 16px it would rank under its own sections. An
employer's subheading is 16px semibold. List bullets are ink, like
the text. **A sectioned description always shows Overview, Responsibilities,
Requirements and Pay** (`withCoreSections`, KAN-229 fix 5); Preferred
Qualifications and Details only when the posting has them. A missing core
section says why, as far as WorkIt can tell: pay the hiring system sent as a
field shows as the card's pay "(from <company>'s listing, not the posting's
text)"; a description cut at 8,000 characters says the section may be further
down; anything else says it isn't under its own heading and may be in the text
above, since a heading the scraper doesn't know ("Role Purpose") leaves its
text in the section before it. All
three link to the full posting. It never says a posting lacks something, since
the text may hold it in a paragraph the scraper could not place. A fixed
heading always reads as a heading, even straight before an employer's own
("Requirements" then "Required Qualifications"), which the two-in-a-row rule
read as list items. In such a
description, any other heading the employer wrote is a smaller subheading with
no icon; a description stored before KAN-229 draws its headings as before.
**Benefits, How to Apply and About the Company come last, folded**
(`EXTRA_SECTIONS`, 2026-10-18): one "More from the posting" row, bordered like a
card, names the ones the posting has and opens on a click (a `<details>`, so the
keyboard and a screen reader work without code); inside, each has its own
purple icon (a gift, a paper plane, a building, not On-Site's). The job's own
sections stay first and open, since they are what a student reads first, and
matching never reads the folded ones. Only the job's headings make a
description sectioned, so an old one with its own "Benefits" line draws as
before.
**Pick a Resume is hidden for now** (2026-10-21, on the user's ask): Apply
Now is a plain link that opens the employer's posting in a new tab, and for
a signed-in applicant who has not marked the job the same click opens
"Did You Apply?" (below) behind it, its resume list starting on the one
Pick a Resume would have picked (tailored, else the default). Yes, I
Applied stays off, over the list's skeleton (`ResumeListsSkeleton`, the
three dialogs' one, KAN-561), until that list is in:
before it, the pick is only a guess. **Upload Resume**, in the list's row
beside the search and the Type filter (KAN-406), reads the file the
student sent and shows its reading for them to check before anything is
saved (KAN-895; Resumes, "Every upload is checked first"): here the
review is a step of the dialog, its body swapped for the review's head,
cards and foot, never a dialog over it. Save Resume saves the file with
the reading they checked (`uploadResume`'s `reading`): the new resume is
picked once the list reloads, under Uploaded, with the search and the
filter cleared so nothing hides it, and a duplicate, caught before any
reading, picks the one it matched, saying "Duplicate Resume found:
<name>". **At the 5-upload limit** (`lib/resume-limits.ts`, the API's own)
a file waits under the row while the student picks an upload to replace,
and the line above the choices says first that the upload's entries and
skills in Experiences, with any edits made to them, give way to what they
check and save from the new file (ADR 0005). Replace It reads the file
(`previewResume` with `replacing`), the review says the same over its
Save Resume, and Save Resume runs Import Updated Resume (`replaceResume`
with the reading) on that row: the old file's sent resumes keep a frozen
copy, so past applications lose nothing. A cancelled review leaves the
file waiting. Yes, I Applied stays off while an upload runs or a file
waits. The hidden
steps stay in `jobs/apply-button.tsx`, commented out, with how to bring
them back. What follows describes them as they were.
Apply Now (`jobs/apply-button.tsx`,
KAN-220) opened "Pick a Resume": the student's base resumes, the one tailored
to this posting and the uploaded resumes, with the tailored one, else the
default, picked first. Apply keeps a sent resume linked to the posting, then
shows Open in Resumes and Open the Posting (links in new tabs, so no popup
blocker stops them and the dialog stays to ask "Did You Apply?"). **The
dialog downloads nothing** (KAN-267): a student gets resume files on
Resumes & Experiences only, so Open in Resumes goes to a built resume's
editor (its Download) or, for an upload, the Resumes view. It had a
Download Resume button until then. Apply Without a Resume leaves for the employer's posting at once.
**Every Apply Now opens this dialog** (KAN-290): the page's, the feed card's
on /jobs and /search. WorkIt cannot
see the employer's site, so the dialog is its one chance to learn which
resume went and whether the student applied; a card's Apply Now once linked
straight to the employer and recorded neither. A card's button has no
new-tab glyph, since it opens the dialog and the dialog's links carry it.
Once a resume is sent, the page reads "You sent <name> on <date>" under
the header (`[jobId]/sent-note.tsx`, story 98), the last sent resume
linked to this posting, its day in the viewer's zone. Only the job's own
page refreshes on a send (`showsSent`): on a card a refresh reran the whole
feed, Best Match scoring and all, to redraw nothing.
A job's Key Requirements list is read with the page's other reads
(`loadJobView`) and handed to the card, not fetched by the card after them
(KAN-368); it still answers an empty list on any failure, so the page draws
without the card.
The page has a `loading.tsx` that draws the cards: the header's with its
buttons and the match tile, the tabs on their rule, then Key Requirements'
and the description's first section's,
as bars at the height of what replaces them; Tailor has its own, so this one never stands in for
it.
**The job's buttons sit in its header card, under the title** (2026-12-15,
`JobDetailHeader`'s `buttons`, `data-job-buttons`): the way to apply first
(Auto Apply with its menu, or Apply Now where auto apply cannot fill the
form), then Tailor My Resume, so the eye and the Tab key meet the main
action first. From 2026-10-17 they sat in the bar over the card, Tailor
first, on the page's ground; in the split view they read as the page's
controls, not the job's, since nothing tied them to the card under them
(the user's catch). **The bar shows them again once they scroll away**
(`[jobId]/action-bar.tsx`, `condensed`, KAN-246's bar): pinned at the top
from md, it holds Back, and once the card's buttons have gone under it,
the job's logo, title and company with the same two buttons
(`JobBarSummary`, Tailor then the apply button at the bar's right end, as
a toolbar's main action sits). An observer on the card's row switches it,
not a scroll height; hidden, the bar's copy is `inert`, so Tab and a
screen reader meet one set at a time. It slides up 4px and fades in over
200ms, still with reduced motion. So a student can apply or tailor from
anywhere in a long posting without the buttons standing apart from the
job at rest. Ask Scout, Not Interested and Save are bare glyphs at the top
right of the job's header card (`JobCardActions`, after Simplify); they end
the company line at every width (on a phone they took a row of their own
under the title until 2026-11-10). Not Interested shows on the job's own
page only, and is "Coming Soon", as on the compact card. **Below md the
apply button runs across the card and Tailor fills the row under it**
(KAN-569's order), and the bar shows Back alone and scrolls away: a phone
has no room to hold the buttons at the top.
An Already Applied? link sat here for a day (KAN-519, after Simplify) and was
taken out for the room it took in the bar. So "Did You Apply?" comes only through
Apply Now. An Applied button here once marked jobs on a misclick, with no undo
(KAN-242).
**The job's tabs are Overview and Company** (`[jobId]/job-tabs.tsx`), in `?tab=`,
moved in place. **They sit under the header
card, on the page's ground, on a rule of their own** (`TabLinks ruled`,
`JobPanel`'s `tabs`, 2026-12-15), 24px under the card and 16px over the
first card they switch: a tab row heads the content it changes, and the
header card stays the same on both tabs. The rule parts the header from
that content; Documents' tabs, at a page's top, have none (2026-12-25).
They were in the bar beside Back until KAN-1029, where they read as one
row with it, then on the panel's rule under the header, then for a day
inside the header card at its foot, where they read as the card's own
controls (the user's catch). Overview is the notes, Key
Requirements and About the Role. Company (`[jobId]/company-tab.tsx`, `GET
/jobs/{id}/company`) is the employer's website and the shared company brief's
checked facts by category, each with its source, after the posting's own
About the Company section under "From the Job Posting" (`companyFromPosting`
in `[jobId]/description.tsx`, 2026-11-10): it sat folded at the foot of the
Overview, a tab away from where a student looks for the company, and the
Overview now leaves it out. The application's page has the same tab
(`JobViewCompany`); a closed posting's shows the website and the posting's
words alone, since that route answers 404 for it. A brief exists only once a
student's Claude has researched the company, so most jobs show the website
and the posting's words, or "WorkIt has no notes on … yet" when the posting
has none. Its title is drawn as the Overview's sections' are (20px at 600
beside the grey building glyph), since the cards stand one under another. Each fact's Source link is underlined,
since its brand colour against the ink text was the only cue (KAN-569). A "…" menu of Copy Link and an inert Report sat
after Save until KAN-519, when the team removed it.
The header card holds who is hiring, the title (`text-heading`, as every
sub-page's h1; `text-display` until 2026-11-10, which is for numbers), the
buttons and the facts under their rule, with the match tile beside all of
them, the feed card's grey tile
stretched to the header's height (a bordered white box beside the facts
alone until 2026-11-10, which left a hole under them); its logo never
shrinks. The Company tab's pane is a card under the header's, as the Overview's
sections are. **Each fact is named** (`components/job-detail/job-facts.tsx`,
2026-12-15): Location, Job Type, Salary, Workplace, Level and Start Date
(Experience for a full-time job), each name in the profile's fact grey
(`FACT_LABEL`, 12px) with its glyph before it at 14px in the same grey,
over its value at 14px (`FACT_VALUE`), the value flush with the glyph's
edge; an unstated fact is a faint dash (`Missing`). Two rows of three equal
columns, two columns under 448px. Before, each fact was a bare value beside
a 16px glyph, and a student had to guess what "Student" or "Summer 2027"
was; for a day the names stood with no glyphs, and the user missed them,
since the feed card draws the same glyphs and they let the eye find a fact
by shape. **Equal columns, not columns as wide as their facts** (2026-12-13
until now): a name over each value makes the facts a grid, and a grid's
columns must line up from job to job. The facts have more room now that the
buttons sit above them, and "San Francisco, CA" fits one line at 1512px.
Ask Scout, an icon beside Save (KAN-519), asks about the role; it is not
drawn while `ASK_SCOUT_LIVE` is off (2026-11-09; it stood faded as "Coming
Soon" until then), and Not Interested is not drawn while
`NOT_INTERESTED_LIVE` is off, for the same reason. Save (KAN-261) keeps the job posting on the
Tracker as Saved and takes it off the Jobs page (KAN-217), on the card and the page alike (`jobs/save-job-button.tsx`,
over the drawing-only `components/save-button.tsx`): the bookmark fills at
once and empties again, with a toast, if the API refuses, and a second
click takes it back out. A save that works says so: "Saved to your
Tracker." with View and Undo. It reads its first state from the same stage the
Auto Apply button gets, so it costs no fetch of its own. A job posting
already queued or applied stays as it is, and a toast says where it is.
Saving never queues a job: Start Auto Apply's batches skip saved jobs, and
only the job's own Auto Apply button queues one. The
Cards view card has the header's buttons in the header's order
(2026-12-16): the way to apply (the Auto Apply split button, or Apply Now)
then Tailor My Resume, under the title, with Save and "⋯" at the card's top
right. Under 448px of card (`@max-md`) the apply button takes a row across
the card and Tailor one under it; until 2026-12-16 the card's buttons sat
at its foot with Tailor first. Tailor My Resume is the
page's button on the card too (KAN-241): it opens `/jobs/[jobId]/tailor`
and reads "Tailored Resume" once the student has one for that job
posting. /jobs and /search read the built resumes once beside the first
page (`getTailoredJobIds`) and hand each card its answer, as for Auto
Apply; signed out, every card reads Tailor My Resume. Auto Apply shows only on a job posting the
API marks `auto_apply` (its hiring system is one auto apply fills:
every hiring system the Fill engine fills, `backend/app/auto_apply/hosts.py`); every other job
posting has no Auto Apply at all. It sits between Ask Scout and Apply
Now on the page and the card alike (`auto-apply/auto-apply-button.tsx`):
A secondary button with the sidebar's Zap glyph. A click queues
the job posting through the API (`POST /applicants/{id}/applications`, the
server action `queueJob`), and the button turns to the stage it answers
(Queued; or Skipped, Needs You, Applied for a job that already had an
application). Queued is a toggle (`aria-pressed`): a second click is Remove
From Queue, the action's one name (its hover, and the combined Apply
button's menu row): it takes the job out of the queue (`DELETE
.../applications/{job_id}`, `dequeueJob`) and the button reads Auto Apply
again. The other stages are off: they record what happened, so the button
never undoes them. A new queueing raises a toast
(`components/ui/toast.tsx`), "<title> from <company> is queued for Auto
Apply.", with Undo, which takes the job out again (`dequeueJob`) and turns
the button back to Auto Apply. A removal raises "<title> from <company> is
removed from the queue.", as Up Next's Remove does, with Undo, which queues
it again at the queue's end and turns the button back to Queued (KAN-818;
it left no toast and no Undo until then). A failed Undo says so in a toast
and leaves the button as it was.
A click that leaves the job queued then runs Start Auto Apply's pipeline
without the matching: it starts batch apply, or tops up the batch running
(`openNextApplication`, KAN-370): the extension opens the queued jobs in
background tabs in this window, at most five filling at once, and sorts
each filled tab into its "Ready" or "Needs you" tab group. The student
stays on this page. It runs after the click settles, so the
button never waits on a page load; only a failure shows, as a line above
the button (no extension stays silent). A job open in a batch tab reads
**Working in Browser** (the AppWindow glyph) on every card that shows it,
read once per page from the extension (`useBrowserJobs` in
`src/lib/autofill-extension.ts`, asked again whenever the tab gets focus).
It goes back to Queued only when the extension says the tab is closed,
never on a failed answer: coming back from the run's tab once reset it;
a click switches to its tab (`showRunTab(jobId)`, tooltip "Go to the tab"), and the job
leaves the queue from Live Activity only. Its first state comes from
the server: the job's page reads its one application (`GET
.../applications/{job_id}`), and /jobs and /search read every application
once beside the first page (`getApplicationStages`) and hand the stages to
each card, Load More's too. A stale one is harmless: a click answers the real
stage. Back returns to the list the seeker came from: the feed, filters and all, or
the Auto Apply page (`RememberFeed` on /jobs, /search and /auto-apply keeps
the last one visited in sessionStorage), or the Resumes page when a
tailored resume's posting link opened it, or Home when a Top
Matches row opened it (`rememberReturnTo`, KAN-268 and KAN-342, set on the
click rather than the visit, so a job opened from elsewhere after a look at
/resumes or Home does not go Back there). When the seeker came straight from
that list (`cameFrom`, (seeker)/scroll-memory.tsx), Back goes back in history
as the browser's Back does: the router redraws the list it kept at once.
Following the link instead is a fresh visit, which fetches the feed again and,
in Best Match, scores every job again, so the list sat on its skeleton
(2026-10-19). It says only "Back", whatever the
list: the server cannot read sessionStorage, so a label naming the list
would change a moment after the page loads.
**Marking a job applied** (KAN-232) is a question, not a button (KAN-242).
When a signed-in applicant leaves for the employer's posting from Apply Now's
dialog, by Open the Posting or Apply Without a Resume, the dialog stays open
behind the new tab and asks "Did You Apply?". **Its top row names the pick
and downloads it** (KAN-217): "Attach <resume> on the employer's form." with
Download (a built resume as its PDF, an upload as its file;
`jobs/resume-download.ts`), since Apply Now opens the form with no resume
step while Pick a Resume is hidden. It follows the pick. **It shows the resume they
applied with** (KAN-267): the resume list (below), whose row holds
**Upload Resume** (above), then a full-width **No Resume** button, not
a section: pressed (the brand fill, `aria-pressed`), it is the pick and
every radio above clears; a radio pick unpresses it. The dialog is wide
(`sm:max-w-3xl`, not the default `sm:max-w-sm`) and scrolls inside itself
on a short window.
**The resume list** (`ResumeLists` in `jobs/resume-picker.tsx`, KAN-360,
KAN-406) is the one picker in all four resume dialogs: this one, Tailor's
Pick a Resume to Tailor, Auto Apply's Choose a Resume and the Experiences
view's Choose a Resume to Show (KAN-361, which builds its rows from the
bank's resumes, with no posting). It is flat, as the Resumes page's table
is (`components/resume-list.tsx`, 2026-11-10): one row with a search by
name and by the posting a resume was tailored for, the **Type** filter
and, in Did You Apply? and Tailor, **Upload Resume** (as two even halves
under the search below a 36rem row; no Sort or Generate Resume, which a
dialog does not need), then one list in one scroll five cards high. Each
card is the Resumes page's box with a radio: the name, one line
("Uploaded Oct 21", "Last edited Oct 21 · For Backend Intern at Initech",
"Made Oct 21 · For This Job"), the type's badge as the Resumes table draws
it (in a 7rem column, so the badges line up; its icon alone on a phone),
and the Primary badge beside the primary's name, as the Resumes table has
it (`PrimaryBadge`; a bare purple star at the card's end until KAN-825);
Tailor's Preview eye shows on hover or focus, and
always on a touch screen. The list puts the resume tailored to this
posting first, then the primary, then the newest. It drew Uploaded,
Generated and Tailored groups under pill headings, each card with a PDF
mark, until the Resumes page went flat with a badge per resume (KAN-766)
and the picker read as another app. A click anywhere on a card picks it,
and the arrow keys move the pick across the list (one radio group); the
search only filters, so the pick survives it. Names
wrap, never truncate: two resumes tailored for one company differ only at
the end of their names. A table came before it (KAN-360): a Generated or
Uploaded switch, then Type, Tailored For and Last Edited columns. Once the
Resumes page took the grouped list (KAN-404) the two read as different
apps, and the columns said what a card's one line says. Two lists side by
side came before the table, and the user found them ugly once a student
had a few tailored resumes. Did You Apply? and Tailor each had an upload
section under the list ("Sent a Different Resume?", "Tailor a Different
Resume?"), a dropzone that took more room than the list, until KAN-406
moved Upload Resume into the row as the Resumes page has it. It lists the resumes Pick a
Resume lists plus No Resume, starting on the one picked at Apply, or No
Resume after Apply Without a Resume. The student can change it, since they
may have attached another file on the employer's page. Yes, I Applied keeps
a resume other than the one sent as a sent resume for this posting first
(`applyWithResume`), then calls `markApplied` (`jobs/actions.ts`) with
that sent resume's id, or null for No Resume: the application names it
(`job_applications.sent_resume_id`), and the tracker shows it. Not Yet
closes it. A job already marked is
never asked about again, and anyone else's dialog just closes. The page then
reads "You applied on Oct 17, 2026" under the header (`AppliedNote`), the
viewer's own day after hydration. An Applied button in the header did this
before, and one misclick took a job off the feed with no undo. The job then
leaves that applicant's feed, /search and count, because `listings.ts` sends
their token with those reads (`viewerToken`) and the API filters on it. There
is no undo yet.
The cards ask the same way, but only an applicant account (`isApplicant` in
`jobs/listings.ts`, the account the shell already read): a company account
can open /jobs and /search too, and its dialog just closes. A card marked
applied leaves its list at once, in the browser (`FeedList`, KAN-290
review), with focus on the next role's title: a refresh redraws only the
server's first page, so a job from a Load More page stayed listed. The kept
Load More offset drops by one with it, as the API's later pages move up one,
so the next Load More skips nothing.
A live card's location is the import's `location_label` where it has one
("San Francisco, CA" for "SF": the resolver's city, backend
models/CLAUDE.md), else the board's text tidied (`placesOf` and
`formatPlaces` in `(seeker)/jobs/format.ts`, KAN-171): a state after a city
becomes its code, a trailing US is dropped ("Philadelphia, Pennsylvania,
United States" reads "Philadelphia, PA"). Several places read "Austin, TX +3
more", with all of them on the job posting's page. The tidying never
guesses: a city with no state, or one abroad, prints as written, and a
remote place keeps its country. No city is filtered on, as the team decided
(2026-10-09): the label is display text only.
A live card is laid out as the job's header card (2026-12-16, the header
notes above): who is hiring, the title, the buttons, then the header's six
named facts (`JobFacts`) in two fixed rows of three, Location, Job Type,
Salary; then Workplace, Level, and Start Date or Experience, so each fact
sits in the same column on every card (KAN-157). Every `job_postings` fact
the posting does not state (the scraper fills job type, salary and years
when it does, plus job type Full-Time for a silent new-grad role, a measured
rule in `scraper/CLAUDE.md`) is passed as `NOT_LISTED` from
`components/job-posting-card.tsx` and draws the header's faint dash under
its name (`Missing`); a screen reader hears "Not listed". The slots printed
"Not listed" in italic once, and over half the feed's cards had at least
one; then they were empty, which read as a gap until the facts had names.
Under 448px of facts they take two columns. The title is one line, trailing
off with an ellipsis (a wrapped title made its card taller than the rest),
two on a phone's card, where no card stands beside it (one cut every title
to "Software Engine…", 2026-11-10), and from three columns of facts each
fact is one line, cut at its column's edge (`JobFacts oneLine`), so every
card in the list is one height; in two columns a fact wraps. On a card wider
than about 1190px the six facts stand in one row and the match tile is a
320px row beside them (2026-12-16, when the Cards view came to fill the
page's width; `frontend/CLAUDE.md`, "The Cards view fills the page's
column").
Below 576px of card the match tile is a row, the 48px ring beside the tier
and the reasons: the 88px ring stacked over them made a phone's card about
650px tall. A title is whole on hover; a fact isn't, on a card that opens
its job posting's page, since the card's click layer sits over the facts
(the job posting's page shows every fact whole). An internship shows when it
starts in place of years: "Summer 2027" under Start Date, and any other role
"2+ years" under Experience (`startTerm`, `formatMinYears`; they read "Start
in Summer 2027" and "2+ yrs exp" beside a bare glyph until 2026-12-16). **An internship's job type is "Internship" and its level
"Student"**, whatever hours its posting states, as Jobright shows it (decided
2026-10-10: "Full-Time Internship" beside "Part-Time Internship" read as two
kinds of internship). Since KAN-233 the data says so too: `job_type` holds
`internship` and `experience_level` `student`, so the card prints the
columns as they are and the Job Type filter is a plain match. Any other role's
job type is how it is set up (Full-Time, Part-Time, Contract). Scraped pay
always arrives as a min/max range, and `formatSalary` prints one whose ends
meet as a single amount. The match rail is its placeholder
(`score={null}`: an empty ring and "Score Coming Soon") until matching
exists. Null still means a fact the posting has none of: its slot is empty
too, with nothing for a screen reader. A live fetch in a page calls
`await connection()` so `next build` does not prerender it with no API running.

## Seeker Home

/home is the seeker's home: sign-in lands there.

**Home holds the student too, since 2026-12-19** (KAN-1107, when My
Profile went: both felt half made, so the user had them merged, after two
dashboards they picked). Where a note further down disagrees, this holds:

- **Two columns from `@5xl/main`** (`home/frame.tsx`): the search on the
  left (the range switch, the four numbers, Top Matches) and a 21rem rail
  on the right (`home/rail.tsx`): the student's card (the photo, the name,
  the headline and Edit Profile, which opens Settings' Personal Details,
  then the location, the school, the contact email, the phone and the
  links), and Activity under it. The rail's cards are Application Info's
  section cards (`SECTION_CARD`, `(seeker)/field-styles.ts`). Below
  `@5xl/main` the rail follows the search, its two cards side by side
  from `@3xl/main`.
- **Home fits the screen from `@5xl/main`**: the columns run to the
  page's foot (`--fill-height`, `home/fill-height.tsx`, never under
  32rem), so the page does not scroll; Top Matches' cards scroll inside
  their section, all twelve, and the rail inside itself when it is taller
  than the screen. The user's ask: the whole page scrolled to reach the
  next match, and the numbers and the rail left with it. Below
  `@5xl/main` the page scrolls as one and Top Matches shows three cards
  (`SHOWN`) over View All. **Still open:** at 1485 × 812 the rail is about
  70px taller than the screen and scrolls; narrow widths were not checked
  on the merged page.
- **The four numbers are one strip**: cells of one flat card with
  hairlines between them (`StatTile on="strip"`), two by two below
  `@4xl/main`, each named by a status badge in its stage's tone
  (`STAT_BADGE`: Excellent Matches green, Saved grey, Applied violet,
  Interviewing amber). The four tiles with tinted glyph chips (KAN-423,
  below) read as AI-made, and a grey name told the four apart no better.
- **Top Matches are the Jobs page's own cards** (`ListingCard`,
  `home/top-matches-list.tsx`): Save and the more menu, Auto Apply in the
  brand's violet, Tailor My Resume, the six facts and the match tile with
  its reasons, as the Jobs page's Cards view draws them. The rows below
  (KAN-1030) were half a table and half a feed of cards, a look found
  nowhere else on the site.
- **Activity is the rail's second card** (`home/activity-rail.tsx`): the
  last 13 weeks as a grid of days, with the two streaks; Past Year opens
  the whole year in a dialog (`Streak framed={false}`), with its 3D view
  and its numbers. It was a full-width card under Top Matches.

**Its title is the greeting** in the top bar ("Good Evening, Alex", by the
student's clock; `(seeker)/greeting.tsx`). Below sm it is "Hi, Alex", with
the full line as its `title` (KAN-570): in a phone's bar the full line cut
the name off.

**Next Up, Up Next and Waiting are archived for now** (KAN-261), and the
header's Find Jobs button is gone (the sidebar's Jobs row and the Good
Matches tile lead there). The tracker stores no dated events yet, so Next Up and
Up Next only said "nothing scheduled", and Waiting's buckets were a fixture.
Activity is a card in the right rail (above).
The archived tiles' code stays (`next-up-hero.tsx`, `up-next.tsx`,
`getUpNext`, `waiting.tsx`, `WAITING`); a note in `home/page.tsx` says
how to bring them back. The notes below still describe them.

**Top Matches sits under the numbers** (KAN-342, `home/top-matches.tsx`):
the seeker's twelve best-scoring open jobs, best first, from the Best Match
scores (`getMatches` in `home/data.ts`, `GET /jobs/recommended/{id}/home`),
with no score floor. A new seeker's thin experience bank can score every job a Weak
Match, and their best weak ones are still where to start; the Excellent Matches
number above counts only 80 and up. **Each row is the compact card's
content in a row** (KAN-1030, 2026-12-06, `home/top-matches-list.tsx`): a well with
the logo, the title, then the company in ink with the compact card's facts
in grey (where, "3 locations" for several; on-site, hybrid or remote; the
job type; the pay, each only where the posting states it) and when it was
posted ("Illumio · Sunnyvale, CA · On-Site · Internship · $37/hr · 13 days
ago"; the facts truncate first, and below `@xl/main` they take a line of
their own, since one 280px line showed "Sunnyvale, C…"). Before, a row
showed only the company and the age, so two "Software Engineering Intern"
rows read alike. **The match is the rows' ring pill with its tier beside
it** ("81% Excellent Match", `MatchBadge`; `docs/design.md`, One score
display per context): the pill alone said "90%" where the Jobs page says
"Excellent Match". Below `@md/main` the pill stands alone, as the compact
card's ring does on a narrow card: with the tier, a phone's row of match,
Save and the split button ran 95px past the row. From `@4xl/main` the
match is a column of its own against Save, so the scores line up down the
list (KAN-423); below it, it leads the buttons' row. **The whole row opens
the job**: the title is the link and its `after` layer covers the row (the
compact card's way), and the row darkens to `hover` under the pointer; only
the 18px title opened it, in a 64px box that looked clickable everywhere.
Save (`SaveJobButton quiet`) and Apply sit above that layer. **Apply is the
secondary look in these rows** (`ApplySplitButton quiet`, `ApplyButton
variant="secondary"`): five brand-filled split buttons down the list made a
wall of violet with no one place to look, so the titles lead; the job card
keeps its filled Apply. Apply is the card's own (KAN-828): the Auto Apply
split button on a job auto apply can fill, Apply Now on any other. Tailor My
Resume sat between them and was taken out at the user's ask: the list is
for choosing what to apply to. The title's link (`top-match-link.tsx`)
makes the job page's Back return to the Home. **No picking mode**
(KAN-1030, 2026-12-06): an Auto Apply button in the heading turned the list into
checkboxes and queued the picks ("Add N to Queue"). It shared its name with
every row's Auto Apply, which queues that one job, and it swapped the list
for the best matches auto apply can fill without saying so; with auto
apply filling about nine in ten scraped jobs (KAN-1028), each row's button
is one click a job. The API's `auto_apply` list, which fed it, is unused.
The rows lay the seeker's stage changes since `drawnAt` over their own
(`jobs/feed-stages.ts`, as the feed does), so a row queued or saved keeps
that stage when the list draws again. **View All**, a text link at the
heading's right (`SectionLink`, as every Home section's way onward;
`TOP_MATCHES_LINK` in `home/top-matches-frame.ts`), opens Best Match on the
Jobs page; it read "See More Matches", one word from the strip's "See
More". **The list never scrolls inside the tile** (KAN-828): it shows five
rows at every width (`SHOWN`), and **the strip across the tile's foot is
one button**, edge to edge and 44px tall with the well's grey on hover,
reading "Show 7 More" and then "Show Less" ("Show" opens in place, "View"
goes elsewhere). Only its words were the button (77 by 18px of a 1280px
strip). From `@4xl/main` the list scrolled at `h-scroll-box`, and with the
pointer over it the mouse wheel moved the list and not the page; a box that
scrolls inside a scrolling page traps the swipe too. Below `@xl/main` Save
and Apply take their own full-width line, Apply growing to fill it, since
beside the text they squeezed the title to two words a line. The Jobs
page's own cards were tried here first and were too tall for a glance:
three filled the screen. With an empty bank it asks for the bank. It
streams in its own `<Suspense>` with a skeleton in the same frame, so the
numbers never wait on scoring, and the page starts its reads first, before
its other awaits, or the scoring call runs one whole call late (KAN-368). **Home makes one
scoring call** (KAN-425): Top Matches and the Strong
Matches dates come from `GET /jobs/recommended/{id}/home`, one pass the API
keeps until the bank, the job postings or the applied jobs change, so a
return to Home is served from it in well under a second. It was three
`GET /jobs/recommended` calls and the tracker's scored read at once, each
a full scan of the job postings' vectors, and took 13 to 23 s on
2026-10-28. The tracker read here is `getTrackerUnscored`: Home shows no
application's score. The page awaits
only the account: the headline numbers (the Excellent Matches count is a full
scoring pass), Top Matches and Activity each stream over a skeleton of their
shape, and `home/loading.tsx` draws the same frame (`HomeFrame`),
so a prefetched click shows it at once and the page replaces it in place. It replaced New Matches, the newest postings in posting order in
the same scrolling frame, which went when Excellent Matches replaced New Roles
and came back ordered by fit at the user's ask. The notes below that name
New Matches describe the archived three-column layout.

**The seeker Home is a bento of tiles** (KAN-173), modelled on a
reference the user picked: white tiles with no outline, set apart by a
soft violet-tinted `--shadow-tile` alone, `rounded-shell`, `p-5`, 16px
apart: `<Card tone="tile" padding="lg">` (KAN-558). An outline on every tile read as a grid
of grey boxes, and a lavender ground under them read as muted beside the
shell's white panels; keep both off. Headings are `SectionHeading`, at
600 as every card title (KAN-558), figures medium weight, figures in
`--text-figure` (36px), and actions are the app's rectangular buttons (they
were pills, `shape="pill"`, until KAN-251 made every pill a chip). It
is capped at `max-w-dashboard` (1440px), as every seeker page now is, 24px
under the bar with 24px between its groups (`py-6`, `gap-6` in
`home/frame.tsx`; 20px, 20px and 16px until KAN-821, so Home sat higher
than the pages beside it in the sidebar). Every card titles itself with
`SectionHeader` (`home/section-header.tsx`).
From `@4xl/main` (896px, not `@5xl`'s 1024: a 13-inch laptop at 100% zoom
gives the page about 1010px and fell back to two columns of oversized
tiles) the four numbers run across the top in a grid of their own
(each tinted with its own colour: KAN-423, below), and the tiles under them sit in
thirds. Left to right is apply, then manage: New Matches two thirds wide
beside Next Up (a white reminder tile, its title in violet over one filled
button) over Up Next, then Activity two thirds wide beside Waiting (three
columns, one per verdict: on track, follow up, likely closed, each labelled
under it, so no legend; it was a half-ring gauge, whose round-capped parts
left grey slivers between them and past its ends, then four columns, whose
two green ones side by side read as a mistake). Not four columns all the way down: that left Next
Up, Up Next and Waiting 184px wide on a 13-inch laptop, Up Next cut off
every row, and New Matches showed three jobs. `PLACE` in `page.tsx`
positions the tiles; from `@3xl/main` they pair up two by two through
`grid-flow-dense`; stacked, the numbers come first, then Next Up.
Activity's canvas is capped in height (`MAX_H2`/`MAX_H3` in
`streak-canvas.ts`) so its row stays short.
Draw a new Home section as a flat card (`elevated={false}`, as the numbers' strip) or, in the rail, with `SECTION_CARD`, never a one-off box: `tone="tile"` is the bento's look, gone from Home since KAN-1107.
Dates and times sit in pills (`<Badge variant="tag" pill>`): Next Up's,
which links to the Calendar, Up Next's and New Matches' posted time; as 12px
meta grey in Plus Jakarta Sans they read too faint. A pill sits in its text's
column, under the title beside a tile or disc, never under the tile itself. New Matches' Apply is a
filled primary sm button, and opens Apply Now's dialog (KAN-290). A KPI tile centres its label on its 36px ring (the ring
hides below 10.5rem of tile), keeps that header row 36px tall, pushes its
figure to the foot, and gives the line under it a fixed `h-5`, hiding "vs
last week" where it would wrap, so every figure in a row sits on one line.
A scroll area inside a tile puts
its edge on the tile's edge: New Matches reaches into the tile's right
padding (`-mr-5`) and pads its rows back in (`pr-5`), so the bar runs down
the tile's side instead of beside the Apply buttons. There is no
pipeline section: its
funnel only restated the headline numbers. Everything the page shows is
live (KAN-342); the one fixture left in `(seeker)/home/data.ts` is the
archived Waiting tile's buckets. Next Up and Up Next take the tracker's
upcoming events (`getUpNext`). The tracker stores
no dated events yet, so Next Up reads "You're All Caught Up" with Browse
Jobs, and Up Next "Nothing else scheduled." Next
Up's View Details button opens that application's own page (its old
`?app=` link redirects there) and its date that week on
the Calendar; an Up Next row opens its day in the Calendar's Agenda, and View
All the Agenda; Waiting's Follow Up opens the Applications list filtered to
Applied. That is a placeholder: it helps nobody contact anyone, and KAN-174
(still open) plans the real flow, a list of only what has waited two weeks,
a Scout-drafted note, a recruiter search, then marking an application
followed up or closed once the tracker has a backend. The headline numbers are Excellent Matches, Saved, Applied and Interviewing
(`getHeadline` in `home/data.ts`), all live (KAN-342). **The Tracker's
tiles are named for its stages**, the Status filter each one opens: Applied
was "Applications", the same word as the page it opened, and Interviewing
was "Interviews". **The order is the search, left to right**: find, save,
apply, hear back, as the Applications Tracker's stages and the landing page's route run,
so the left half is what is left to do and the right half how it is going
(in the 2 x 2 grid on a phone too). Interviewing sits last as the outcome, not as a gap in the middle. The order
was Applications, New Roles, Interviews, Saved, which read out of sequence.
**Each tile is tinted with its own colour, its glyph white in a solid disc
of that colour** (KAN-423, `STAT_TONE` in `home/headline.tsx`). The user
picked the colours: Excellent Matches green, Saved grey, Applied violet,
Interviewing yellow. The grounds are the tints each colour already has
(`--color-positive-tint`, and the stages' tints from `stage-colors.ts`,
the board's panels); the ink-meta note holds 4.7:1 or better on each, the
green or red change 4.5:1 or better. The discs: Excellent Matches
`--color-positive-ink` (5.35:1 under the white glyph), Saved and Applied
their stage fills, Interviewing `--color-warning-deep` (Tailwind's
yellow-700, 4.92:1), more yellow than the stage's own orange-leaning
amber. Strong
Matches' green is Offer's stage hue, a known overlap. Excellent Matches was
the one filled tile, in violet, until then, and Applied before it: violet
is Applied's stage colour, so the loud tile and the Applied badges said
two things in one colour. Tried and turned down on the way: the match
ramp's magenta, a burnt amber, every tile filled with its solid colour,
and plain white tiles with only the discs coloured. Applied
counts the tracker's applications sent in the range, against the same
length of days before it. Excellent Matches counts the job postings from the
range that score Excellent Match (80) or better for this seeker (it was Good
Matches, counting from 65, until the user renamed it; the threshold moved
with the name, so a 70% job never sits under a label its own Good Match
badge contradicts), from the Best
Match scores (`getMatches`' `strongPosted`: the dates of the postings from
the longest range scoring 80 or more, counted per range in `data.ts`). It
shows no change, since a score fades with a posting's age and last week's
postings would always count fewer; with an empty experience bank it says
"Add your experience first" and opens the bank. It replaced New Roles, a
count of every posting in the feed, which said nothing about the seeker and
drew a red change whenever employers posted less. Interviewing counts the
applications in that stage now, "Right now", the same in every range
(KAN-413: the stage menu or an interview added on the application's page
sets it); it was a dash, "Not tracked yet", until the API stored the
stage. Saved counts the seeker's live saved jobs (KAN-261)
and ignores the range. Applied and Saved show a dash when the tracker
can't be read. **Every tile links**: a click anywhere on a tile opens the
page that lists what it counts (the Applications Tracker filtered to applied,
interviewing or saved; the Jobs page in Best Match order, filtered to the
week or 30 days posted). The lists take no date window, so the Applied
list can hold more than its number. Under the pointer a tile lifts 2px onto
`--shadow-lift` and its glyph slides out of its disc as an arrow slides in, so it reads as clickable; a press
settles it, and reduced motion keeps only the colour. A lift alone, which
only two linked tiles once had, was too slight to say so. A keyboard focus
rings the tile. Its range is `?range=`, moved in place: the
headline (`home/headline.tsx`) is handed every range's figures and reads
`?range=` itself (`useRange` in `range-switch.tsx`), so a new range counts
its numbers with the switch's thumb instead of after the server draws the
page again. The streak always shows the full year regardless of range.

**A filled day opens its applications** (KAN-423,
`home/day-applications.tsx`): a click, a tap or Enter on a day with any
applications opens a dialog headed with the day, a table of what was sent
that day, earliest first (the company tile over the role and company, the
time it went in on the viewer's clock, its stage's badge now), and View All
Applications. A row opens that application's page. The day is the viewer's
own (`localDay`), the day the streak counted it on, so `getAppliedApplications`
in `data.ts` hands the streak each sent application, not just its instant.
An empty day opens nothing; a tap on it pins its count as before. **Both
views draw every day as a rounded square** (KAN-423, `streak-canvas.ts`,
`RING`): the outline is built on the ground in world units and projected,
so the 3D skyline stands as rounded pillars, each side shaded by where it
faces. The 3D view used to round the box's top in screen space by a radius
that shrank to almost nothing as it rose, so the skyline was square boxes
beside the heat map's rounded tiles.

**Activity is a daily streak** (`(seeker)/home/streak.tsx`), no longer
a weekly pace chart: the past year of applications per day as a heat map that
folds into a 3D skyline, adapted from 21st.dev's Contribution Skyline. Its
heading is Activity; its files and tokens say streak. It opens on the 2D heat
map, and its four numbers (Past Year, Busiest Day, the two streaks) show only
there, each the app's one stat tile on `card` (`components/stat-tile.tsx`,
KAN-828: a grey well, the label in 14px medium ink and the figure in
`--text-figure`, as Home's numbers) with its dates in a tag pill, as
Home draws every date; as open text in ink-muted under each figure
they read as loose lines (KAN-342). A number with nothing to date says so in
its pill ("None yet", "Apply today"), so the four keep one shape. Label,
figure and pill each take a line of their own: with the pill on the
label's line, "Apply today" wrapped under "Current Streak" alone and that
well stood taller than the other three. **The section is one height in both views** (KAN-342): the 3D
skyline takes the room the heat map and its numbers share, growing over the
numbers as they fade (`--streak-h2` and the room in `streak-canvas.ts`).
With a 3D height of its own the section swelled and shrank through each
switch, since the canvas and the folding numbers ran on different curves,
and in 3D it ran past the fold. The page scrolls: at 1280 × 720 the numbers
and the top of Top Matches show above the fold, and Activity follows it. Before Top Matches came back the whole page fit with no scroll. They show only
there: the 3D skyline stands alone, with no numbers under it or in its corners. `streak-model.ts`
is its pure maths (grid, levels, stats, camera), `streak-canvas.ts` the
canvas engine (no React: the section mounts it once and it re-reads a ref
every frame), `streak.tsx` the section. It stays beside Home rather
than in `components/ui` until a second route wants it. The canvas reads its
colours off the section at mount: `--color-streak-1..4`, a violet ramp
validated as ordinal in `globals.css`, and `--color-border-subtle` for an
empty day, so a token edit restyles it. The current streak runs to the
viewer's today (yesterday while today is open), so `today` comes from
`useSyncExternalStore`: UTC on the server, the browser's own after hydration.
It ignores `?range=`, since a streak is every day. It is live (KAN-342):
`getAppliedApplications()` in `data.ts` hands it each sent application's
`appliedOn` instant, and the streak counts each on its UTC day until
hydration, then on the viewer's own (`localDay`), by the same
`useSyncExternalStore` swap as `today`. A failed tracker read draws no
year: the card shows the failed read (`StreakFailed`, `LoadFailed` with Try
Again, KAN-819), never an empty year that reads as no applications.

## Applications (the Applications Tracker)

**The list's rows are picked, as Documents' and Up Next's are**
(2026-11-11, `applications/pick.tsx`): a select box starts each Job cell
and Select All the Job heading; a picked row takes the brand tint, its
frozen Job cell too. While any shown row is picked, the selection bar
(`components/selection-bar.tsx`) lies over the filter row, whose own
controls hide: "N selected", **Status** (a menu of Applied, Interviewing,
Offer and Rejected, as each row's stage menu; a saved job among the picks
asks first, since it cannot go back to Saved; the toast's Undo moves each
back to its own stage), then **Remove** as a trash glyph while every pick
is a saved job (it unsaves them; the API keeps an application). Escape or
Select All clears the pick. The pick is shared through
`TrackerPickProvider` around the filter bar and the list, which are
siblings on the page. The grid (Cards) has no boxes.

**Its name on screen is Application Tracker** (KAN-1113, 2026-12-19, at
Xiang's ask, the feature's name on the marketing site; it was Tracker from
2026-11-05): in the panel, the bar's title, the browser tab, and "Back to
Application Tracker" on an application's page
when the tracker opened it (its Back names the page that did, KAN-363). It
was "Applications", the word the Home also used for a count, so the page
and the number read as one thing; then "Tracker" in the sidebar with
"Application Tracker" as its heading; then "Applications Tracker"
everywhere (KAN-342) but on the rail, which kept "Tracker" for its 72px
tile. Two names for one page read as inconsistent, so the user chose the
short one for every place, as with Resumes and Profile, until KAN-1113
made the long one the name everywhere: it wraps to two lines on the rail's
tile. The URL, the folder
and the code keep `applications`: moving the folder would collide with
every open branch that edits the page. Say "the Tracker" in copy; a stage
is one of Saved, Applied, Interviewing, Offer and Rejected (`GLOSSARY.md`).

/applications is the tracker: a list (the default) and a grid over
`applications/data.ts`, every choice in the URL; a row or card opens the
application's own page, `/applications/[jobId]`. `(seeker)/tracker.ts` is the tracker's shape
and date logic; `local-time.tsx` prints its dates in the viewer's own zone and
links them to the Calendar.

**Emails live on their own page, the Inbox** (KAN-413, below). This page
keeps one line above the filters while any email needs review ("3 emails
need a look", Open Inbox, to `/inbox`), counted from `GET
.../events?status=proposed` (`getUpdatesOnce`). An email table sat here
first and read as a second copy of the list, so it went (the Inbox
section says what else was cut).

**The tracker is live, with no fixture** (KAN-261). `applications/tracked.ts`
reads the seeker's applications from the API (`GET
/applicants/{id}/applications?stage=saved&stage=applied&stage=interviewing&stage=offer&stage=rejected&scored=true`,
the list Live Activity reads too), written by a job's Save button, a Tailor run (saved,
KAN-217), its Applied button
or auto apply, and the events on them (`GET /applicants/{id}/events`,
KAN-413), joined by job id; `getTracker` in `data.ts` caches it per
request. A stage past applied comes from the stage menu or an event on the
application's page (below); nothing on this list moves a card. A card is its job posting: its id is the
posting's, its tile the company's own logo (`application-tile.tsx`; initials
without one), and its panel links to the posting while it is open ("Posting
Closed" after). The page has three empty
states: the API failed, nothing tracked yet (Find Jobs), and filters that
hide everything (Clear Filters). The mock cards and their stand-in company
glyphs were removed with the fixture. A job the student has a tailored resume
for wears a Tailored chip (`components/tailored-chip.tsx`, KAN-217) beside its
company in the table and under its location on a Card View card, from the built resumes read
beside the applications (`getTailoredJobIds`; Home's unscored read skips it).

**The list is the primary view and the board is archived** (KAN-256).
A bare `/applications` shows the table, the switcher offers List View then
Card View (their URL values stay `list` and `grid`),
and an old `?view=board` link opens the list. `applications/board.tsx`
stays, unused. To bring the board back: add `"board"` to `VIEWS` in
`applications/query.ts`, its option in `view-switcher.tsx`, its pane in
`page.tsx` (the comment there has it) and its `board:<stages>` key in
`view-panes.tsx`. In the list, Match outlasts Applied as the page narrows,
since the score is what a seeker scans for.

**Card View is a list of wide cards, one a row** (2026-11-05, after
Simplify's tracker; `applications/cards.tsx`). It replaced a grid of small
cards, two to four a row, which the user found harder to scan. A card has
the company tile, the role (the card's link), the company, where the job is
and how it is worked; the stages as a line of steps (Saved, Applied,
Interviewing, then Offer or Rejected, each with the day it was reached,
`applications/stage-steps.tsx`); the match score, right after the role;
View Resume where a resume was sent; and the stage menu. Simplify's heart has no WorkIt counterpart.
Its controls are List View's (KAN-821): View is a text button and the
stage menu the compact pill in the stage's tint, where a bordered View and
a 42px field made the card heavier than the row for the same actions. The
cards sit 16px apart, as cards in a group do on every page.
By the card's own width: one row from 1152px, with the steps and controls
in fixed columns so the steps line up from card to card; from 576px the
role and controls share a line with the steps under them; narrower, it
stacks.

**The stage changes from the Tracker itself**: Status in the table and the
card's menu are the application page's stage menu (`StageMenu`), which
reads "Saved" for a saved job, writes at once with an Undo toast, and asks
first for a saved job. A click in the table's Status cell, or a pick in its
popup, never opens the application.

**The view switch uses the app's shared views** (`components/views.tsx`,
2026-11-11): List View (bullets) for the table and Card View (rows) for the
cards, the names and glyphs the Jobs page and Documents use for the same
layouts. It said Table View with a table glyph from 2026-11-05, when the
user found a bulleted glyph wrong for a table; the user then chose one name
per layout across the app, and a table of rows is a list.

**The list is a table that scrolls sideways** (KAN-256), as a Notion table
does, rather than dropping columns as the page narrows. In the order job
trackers read: what and who (Role, with its company), where it stands (Status, Date
Applied), how good it is (Match), the job's facts (Job Type, as the Jobs
page names it, though the code and `?track=` keep the older name Track;
Location; Workplace; Salary, the Jobs page's names for them since KAN-827,
where they were Work Model and Pay Range), and what was sent (Resume). Source (the hiring system the posting is on,
named from its apply link in `applications/tracked.ts`, "Company Site" for
any other host) and Notes / Next Step left the table on 2026-11-05 as more
than a row needs: Source shows on the application's page ("Posted on
Ashby", under the stage) and stays a filter; Notes stored nothing.
Posting (Open or Closed) went too, for space and because "Closed" beside
a job already applied to read as the application being closed.

**A saved job whose posting closed is the only row that says so**
(`applications/closed-saved.tsx`, 2026-11-05): its logo turns grey and its
stage menu becomes a muted "Posting closed" and a trash button, in the
table's Status cell and on its card. The role and company keep their full
contrast (only the logo greys, WCAG 1.4.3), and the words, not the grey,
carry the meaning: the button's name is "Remove <role> at <company>,
posting closed". Remove asks first, since a closed job can't be saved
again, so there is no Undo. An applied job's row never mentions its posting
closing: nothing changes for the student, and the application's page says
it in its status cards.
**Job is one column holding the company too** (named Role until
2026-11-10: a posting is a "job" on every screen): the company's logo, then
the role (bold, the row's link, cut with the whole title on hover) over the
company's name in meta grey, with **Tailored** as a brand word and glyph
after it (a pill until 2026-11-10, 8px taller than the line, so a row with
one stood taller than a row without). **The other cells are plain text**
(2026-11-10): no glyph per cell (a calendar, a briefcase, a pin, a
building, a coin on every row, though the heading names the column), a
faint dash for what a job does not have (its word for a screen reader:
"Not applied yet", "Not listed", "Not scored", "Not sent", which filled
about a fifth of the cells), and "+N more" on a posting in several places,
which lists them (`PlacesValue`). **Status is a pill** in the stage's
tint, 28px tall (`StageMenu`'s `compact`), the same menu; it was a 42px
bordered field on every row, taller than the page's own buttons, and the
table read as a form. A closed posting's cell is a Posting Closed pill of
the same shape in solid ink beside its trash (grey read as Saved, red as
Rejected; no stage is black). Match and Resume are centred columns. Resume's View is a text button.
The columns are narrower to match (1420px together, from 1672), and **a
fade at the card's right edge** shows while the table runs on past it
(`useMoreToRight`): a 1440px window's table ran 400px past its card and
cut "Pay Ran…" with no sign it scrolled. KAN-256 split them into two frozen columns,
Company then Role; together they took about 500px, so few other columns
showed, and KAN-282 stacked them again. The company is still its own field
for the filters and the sort. **Job stays frozen** at the left
while the rest scrolls under it (a sticky cell painting the row's
background and its hover tint; the edge is a shadow, since a collapsed
table's borders don't move with a sticky cell), at every width. **Below
672px of page it is 208px** (its kept width overridden), with the title
on two lines, so a phone's table shows most of Status beside it: at its
320px it was about a phone's whole table, so it scrolled with the rest
there until 2026-11-10, and the phone's table showed the job alone with
Status cut in half at its edge. A sticky
cell traps a stretched link, so **the row opens the application on a click
anywhere** (`components/clickable-row.tsx`, Live Activity's rows too), leaving clicks on links and
buttons alone and opening a new tab on Cmd or Ctrl; the role is still the
real link a keyboard reaches. Sorted by Date Applied unless `?sort=` names
another column (below). Notes / Next Step is a placeholder ("No notes yet")
until the API stores notes. Status is any of the five stages; Rejected is
red (`--color-danger`), last in the Status filter. Resume is the sent resume the application names
(`sent_resume`, KAN-267): the one picked on "Did You Apply?", or the one
auto apply attached; "Not sent" when the student said No Resume, applied
before KAN-267 with nothing sent, or deleted that sent resume. **With one, the cell is View Resume** (KAN-267,
`applications/view-resume.tsx`): an sm button naming the resume, the cell's
whole width, that opens it in a dialog over the list, 92% of the window's
width and height (80% looked squished) (it follows a resize), the PDF filling it. A click anywhere in
that cell around the button is a near miss and opens nothing (it is
prevented, which `ClickableRow` leaves alone), and a click inside the
dialog stops there. The dialog shows the PDF in a frame: a built resume's
snapshot rendered again, or an uploaded file through a link signed to
open, not download (asked for again on each open, since it lasts 5
minutes). A rebuilt upload (its upload replaced or deleted since) says so,
with Show Original Text for the file's own words. A Word file cannot be
shown in a browser, so it points to Resumes & Experiences instead.
Nothing downloads here. A Card View card with a sent resume carries the same
button above its footer, on a strip that sits over the card's stretched
link, so the strip's gap is no misclick either. Location and Salary print as the Jobs page's card does
(`jobs/format.ts`). The cells are drawn as the job cards draw their facts
(`ui/fact.tsx`): a grey glyph, then the value in ink, and a missing value
in meta grey; Status, Match and Posting are pills (Posting `positive` Open
or `inert` Closed). Posting says Open or Closed and nothing more, because
scraped postings state no closing date: `job_postings.closes_at` is only
set when a posting disappears, and the API does not send it. The page has
no width cap and takes back the room a collapsed sidebar frees
(`docs/design.md`, The two shells), so the table shows as many columns as
the window allows before the scroll.

**The list can be arranged like a Notion table** (KAN-282). It is a
TanStack Table v9 (`applications/list.tsx`; `company/table.tsx` says why v8
examples do not apply), a client component over the rows the server
filtered.

- **The filter row, laid out as the Jobs page's** (`applications/field-filters.tsx`,
  `filter-bar.tsx`; a plain dropdown is `components/field-facet.tsx`, which
  Auto Apply's and Documents' filters share): the toolbar every page table
  has (`frontend/docs/design.md`, "Every page table has one toolbar").
  Under the search, a row with **Sort first** (KAN-827, `SortMenu`, as
  on the Jobs page and every page table: Date Applied, Best Match,
  Status, Highest Salary, Company (A to Z), the headings' own orders in
  the same `?sort=`), then a dropdown for Status
  and one per field (Job Type, Workplace), each the Jobs
  page facet's look (glyph, its pick's name or how many, chevron) over
  checkbox rows. Status lists the four stages, each with its
  stage's glyph in its colour; the fields list every value the tracked
  applications hold. **No Company filter** (2026-12-03, the user's call): the search
  matches the company, word by word (`shared-ui/search-words.ts`), so
  "stripe intern" finds Stripe's intern roles, and an old `?company=`
  link becomes that search (`parseQuery`). The dropdowns step out one
  at a time from the right as the row narrows (Status from 488px of row,
  Job Type 640, Workplace 792: Sort holds the first place,
  up to 180px with Company (A to Z)); at
  the right end, Clear (a text button with a cross, shown while anything
  is picked or searched; it hands focus to All Filters), All Filters, and
  Table Settings in List View. A phone's row is Sort, All Filters and
  Table Settings. Source left the filters on 2026-11-10: students do not need it.
  Status was a row of stage chips with counts (KAN-256), and an earlier
  draft had one Filter button with every field in its menu; both became
  dropdowns after the Jobs page on the user's ask (2026-10-19). The
  chips' counts went with them, as the Jobs page's options carry none.
- **All Filters** is a panel with every field, in the frame every page
  table's panel shares (`components/all-filters-dialog.tsx`): Status
  (with the stages' glyphs, each in its colour), then Job Type and Workplace as
  option chips. Its picks are a draft until "Show 3 Applications", which
  counts the draft in the browser (the page hands the bar what each
  tracked application is filtered on); closing it drops the draft.
- **Picks**: in one field, any of them; across fields, all. Each is a
  repeated URL parameter (`?track=`, `?work=`),
  not a comma list, since a value can hold a comma. A pick
  replaces the URL (ten ticks are not ten steps of Back) and shows at once
  while the server filters, as the Jobs page's facets do.
- **Sort**: five headings sort, each one way, the way it is read: Role by
  its company A to Z, then by role, so a company's roles sit together
  (`?sort=company`; the heading's tooltip says so), Status furthest along first, Date Applied latest first, Match
  best first, Salary best first (the top of the range as a yearly
  figure, `payPerYear` in `applications/tracked.ts`, so hourly and yearly
  pay compare). A missing value goes last either way. A heading moves
  `?sort=` in place (shallow routing): the table sorts the rows it holds,
  with no round trip. The filter row's Sort moves the same `?sort=`, and
  Card View sorts its cards by it too (`sortApplications` in
  `applications/query.ts`, which the table's own sort shares its values
  with), so a switch of layout keeps the order; until KAN-827 the cards
  kept the server's order whatever the headings said.
- **Columns** move as Notion's do (2026-11-11): a movable heading fills
  grey under the pointer with a grab cursor, and a drag anywhere in it
  moves the column **along the heading row only**: a raised copy of the
  heading slides left and right on the row, held between the table's
  edges, however the pointer moves up and down (the user's call: the
  browser's own drag image went anywhere on the page). It lands beside the
  heading under the pointer, marked by a brand bar; Escape cancels it, the
  table scrolls near its side edge, and a finger scrolls rather than
  drags. A keyboard moves it with Alt+Left and Alt+Right from its sort button or resize
  handle. Table Settings had Move Left and Move Right arrows per column
  (KAN-577, WCAG 2.5.7's way without a drag) until the user dropped them
  that day, once the heading showed it drags: a pointer that cannot drag
  now has no way to reorder, a known gap. Drag a heading's right edge to
  resize it (a 24px handle with a 2px line), double-click the edge to
  reset it, or focus the edge and use the arrow keys; hide and show
  columns from **Table Settings** (Columns until 2026-11-10), at the filter
  row's right end, which shows only in List View and also has Reset
  Columns. **One rule under the headings**: the heading row draws no
  border of its own, only its cells' (`STICKY_HEAD`, `STICKY_TH`, and
  `STICKY_TH_FROZEN` for the frozen Job heading in `components/fill-page.ts`);
  both drew a 2px grey bar under every heading but Job until 2026-11-11. A sort heading's button is 24px high. Role cannot move or hide. Each column has a fixed width
  (a fixed table layout) and cuts what does not fit, with the whole value
  on hover; an empty last column takes the card's spare width, so a resize
  never stretches the others. A drag needs a mouse: a phone keeps the
  order it has.
- **Group By** (2026-11-10, Table Settings' first group,
  `components/table-settings.tsx`): Status (the default), Job Type, Work
  Model or None, as Auto Apply's Up Next groups its queue. Each group is
  the shared heading row (`components/table-group.tsx`: a fold, the
  stage's glyph in its colour, the name and the count), its rows in the
  table's sort. By Status the groups are the stages in the board's order,
  then **Posting Closed**: the saved jobs whose postings closed, as
  one row until Review (`ClosedPostingsRow`, `docs/design.md`), whose
  Remove All asks first (`RemoveClosedButton`), since a closed job cannot
  be saved again. By a field, its values
  A to Z, then Not Listed. Reset Columns leaves the grouping.
- **Closed postings' notice** (`ClosedNotice` in
  `applications/closed-saved.tsx`): while saved jobs' postings have closed
  and no Posting Closed group gathers them (Card View, or the list
  grouped another way), the shared amber notice (`ui/notice.tsx`, as Auto
  Apply's questions waiting) over the list says how many, with the row's
  own actions: Review (`?closed=1`, those alone; Show All undoes it) and
  Remove All. It was a
  white card with a black pill of its own until 2026-11-11, a second look
  for the same job; the user asked for the one notice.
- **The layout is this browser's** (`applications/column-layout.ts`): order,
  hidden columns, widths and the grouping, in localStorage under a `lib/local-drafts.ts`
  key, so Sign Out clears it. The server draws the default and the stored
  layout swaps in after hydration. It is not in the URL, since a shared
  link should carry the view, not the sender's column widths; keeping it
  per account needs an API change. A layout stored under column ids that
  are gone (the old Company column) drops them on reading.
- A resize press cancels the browser's default, and no move starts during
  a resize: shrinking a column slid the next heading under the pointer,
  Chrome began dragging that heading, the mouse-up never reached the
  resize, and the column kept following the pointer.

**Application dates are real dates.** Saved and applied dates are the
instants the API stored (`getNow`, `cache()`d, is what the pages compare
against). The shape is `(seeker)/tracker.ts`: an ISO instant for something
at a time, a bare ISO date for something due on a day. `<LocalDate>` reads a
bare date in UTC in the browser too, since on a local clock it is the day
before in the Americas. The server decides
what is upcoming against `getNow()` (a day-only entry stays upcoming until
its day has ended in UTC-12) but never which day an instant falls on: it
prints the UTC date, and `<When>` in `(seeker)/local-time.tsx` swaps in the
viewer's own "Tomorrow, 2:00 PM" after hydration.

**The Applications page keeps every choice in its URL** (`applications/query.ts`):
`?view=`, `?stage=` (a comma list), `?q=`, the filter fields and
the list's `?sort=`. An old `?app=` link (the side panel's) redirects to
the application's own page. The server does the filtering, so the search
is a GET form and a pick in a dropdown or in All Filters a URL replace,
and Home can link to a filtered list or one application. The
list's column layout is the one choice kept in the browser instead
(above). The layout is the exception in how it
moves, not in where it lives: the page renders all three layouts, each
building its links for itself, `applications/view-panes.tsx` shows the one
the URL names, and the switcher moves `?view=` in place. Anything else that
builds a link from the layout (the filter bar, Clear Filters, the list's
sort headings) reads it in the browser through `useApplicationsQuery`,
since a layout switch never asks the server to draw them again. A card is
one link: its role, stretched over it; a row opens on a click anywhere
(above).

**An application has its own page, `/applications/[jobId]`** (KAN-256),
which replaced the side panel: the panel had room for a timeline but not
for the job. **It was redrawn from scratch in KAN-1162** (2026-12-25): the
old Your Application tab said the stage four times, the applied day three
times and "no resume" twice, all at one weight on a card tinted edge to
edge, so nothing led. The page answers one question per card now, in the
order a student asks them, and **each fact shows once**.

**It is the job's own page, with the application beside it** (the user's
call, 2026-12-25, after two other layouts the same day). The large column is
the job page's header card and tabs, drawn by the job page's own parts
(`jobs/[jobId]/job-view.tsx`), so the two cannot drift apart, and What You
Sent is a third tab. The small column is what the application adds: the
status card, the timeline and the company's other jobs. A student who knows
one page knows the other. Before that, the page had a header of its own on
the bare page (KAN-1162), and for a few hours three columns with everything
at once, which was too much to take in.

**The header** (`[jobId]/application-header.tsx`) is `JobViewHeader` in the
job card. A saved job with an open posting keeps the job page's buttons, the
bar's copy of them on scroll, and Save and ⋯. Any other application has no
use for them, and has View Posting, the company's own posting in a new tab.
A closed one has neither and says "Closed" with its day where an open one
says when it was posted (`timing`). A posting that can't be read is drawn
from the tracker's row (`trackedPosting`). The page fills the width
(`[jobId]/page-width.ts`), as Home and the tracker's list do: capped at
1280px it left 400px bare on a 1920px window. Back goes to the page that
opened it, else the tracker (`JobActionBar`'s `back` slot;
`(seeker)/back-link.tsx`).

**Two columns, never three** (`[jobId]/page-width.ts`): the small one is
21rem from 1024px of page and 27rem from 1504px. Its cards stand 16px apart,
all white and one width, so their edges line up. Under 1024px the page is one
column: the header, the status card, the tabs and the open view, then the
timeline and the other jobs. **Beside a view taller than the screen the small
column stays in view** (`FOLLOW`; a long description, `isLong`, a lone
resume's page or ten answers): it scrolls to its own foot, then holds there.

**The tabs** (`[jobId]/views.tsx`): **Overview**, **Company** and, once the
student applied, **What You Sent**. They are tabs (`TabLinks`), drawn as the
switch, as the three are different content (`design.md`, "Tabs or a
switcher"). They move in place (`useShallowParams`), and every view stays
mounted, the closed ones `hidden`, or the resume was drawn again on each
return. **What You Sent opens first once something was sent**, and Overview
when the application names no resume and kept no answers, since that view is
then one question (76 of 329 named no resume on 2026-12-25). The view that
leads has no query; the others are `?tab=overview`, `?tab=company` and
`?tab=sent`. The Emails tab (`?tab=emails`, KAN-413, `[jobId]/emails-tab.tsx`)
joins them when the Inbox returns (`INBOX_LIVE`). The job's buttons take
their stage and applied date from the tracker row, and the browser tab's
title comes from the posting's own read.

- **The application** (`[jobId]/your-application.tsx`):
  - **The status card** (`[jobId]/status-card.tsx`) has the **stage menu**
    at its heading (`StageMenu`'s `compact`, in
    `[jobId]/tracker-controls.tsx`), drawn as the Tracker's rows draw it. The
    menu's list is as wide as its longest stage, never the pill's width:
    under "Applied" it read "Intervie…" (the user's catch, 2026-12-25). A
    pick says so in a toast ("Moved to Offer.") whose Undo puts the stage
    before it back (KAN-577, `[jobId]/undo.ts`); a saved job's pick asks
    first in a dialog instead, since the API never moves a job back to
    Saved.
  - **Its headline** (facts and words in `[jobId]/steps.ts`, tested) says
    what is
    next: the next event and the days to it, else the days since the last
    thing that happened; a saved job counts to its Apply By day, else its
    closing day. An offer leads until something is ahead of it, and a
    rejection always does. Beside it a 64px square holds the day, the count
    or, with neither, the stage's glyph. **What it offers changes with the
    stage**: a saved job, I Already Applied (Apply and Tailor are in the
    header); an event with
    a link, Join Meeting; an offer, Add a Deadline (Create Event on
    Follow-Up, titled Answer the Offer); a rejection, Find Jobs; a saved job
    whose posting closed, Remove From Tracker, which asks first.
    An event stays the headline until it ends (an hour on, with no end), so
    Join Meeting is there when the student is late.
  - **A reply is one click away** (`[jobId]/reply-buttons.tsx`): at the foot
    of the status card of an applied or interviewing application, Interview,
    Assessment, Offer and Rejection each open Create Event with that type
    picked, and today for an offer or a rejection. WorkIt reads no email, so
    the page is right only if adding a reply is easy.
  - **One timeline, down the page** (`[jobId]/application-timeline.tsx`,
    `stepsOf` in `[jobId]/steps.ts`): Upcoming, soonest first, as empty
    rings; then So Far, latest first, as filled dots, down to Applied and
    Saved. **Each step's day stands under it**: at the row's right end it
    was 700px from the words it dates (2026-12-25). Each event has its day in the viewer's zone, its link, its
    note and a Delete (the stage stays; its toast's Undo adds the same event
    back, KAN-577). The event the headline shows is its title and day alone
    here. **The latest step never contradicts the stage**: when no dated
    step says the stage (it was picked in the menu, or moved back), the
    stage leads So Far as "Current stage", with no day, since WorkIt stores
    none. An offer or a rejection dated today has arrived; any other event
    dated today is still ahead. Create Event is at the heading's end.
    Editing an event is not built: delete it and add it again. **What one
    action wrote is one step** (KAN-317): Apply saves, sends the resume and
    applies within a second, in no fixed order, so a resume sent within two
    minutes of applying is no step of its own, and a save within five
    seconds of applying is left out (a two-minute window once hid a save
    made a minute before applying); a tie sorts Saved, Sent, Applied.
  - **What You Sent** (`[jobId]/what-you-sent.tsx`) is **two cards,
    Documents, then Questions and Answers** (the user's call, 2026-12-25).
    In one card the resume stood under the answers and a cover letter among
    them, two hundred words long, so neither was easy to find.
    - **Documents**: each is a small picture of its page, what it is, and
      View (`[jobId]/sent-document.tsx`), side by side where there is room.
      A press on the picture opens it as View does; a keyboard and a screen
      reader meet View alone. Every **sent resume** linked to the posting is
      here (`[jobId]/sent-resume-row.tsx`: its whole name, "Sent with your
      application" on the one the application names, else its day, Rebuilt
      for a rebuilt upload, and the snapshot's dialog; no download, KAN-267).
      It is the copy that was sent, never the resume as it is today
      (`GET /api/resume-preview?sent=<id>`). A Word file has its type in
      place of a picture. **A resume that is all that was sent shows its
      first page whole**, up to 46rem wide (`alone`): most applications have
      only that, and the small one left the tab a blank screen.
    - **The cover letter** (`[jobId]/sent-letter.tsx`) comes from
      `GET /applicants/{id}/cover-letters`, by its job. The API decides which
      question asks for a letter; the page never guesses from its words.
      WorkIt keeps a letter as text, so its page is drawn here and opens
      read-only with Copy and the letter page's own Download
      (`useLetterDownload`, `cover-letters/letter-title.tsx`). One that WorkIt for Mac sent says "Sent with your
      application"; one only saved for the form says "Written for this
      application", since the student may have changed it. **A letter the
      student attached as their own file is kept by its name alone**, so it
      stays an answer in the questions, and so does every letter when that
      read fails. A saved job's letter is a draft, and does not show.
    - **With no resume named it asks which one the student sent**
      (`[jobId]/choose-resume.tsx`), where it said "No resume sent yet"
      under an Applied badge: the list and the two writes of "Did You
      Apply?", which keep a later stage and the first applied day. WorkIt
      keeps the resume as it is today, and the dialog says so. **A copy kept
      after the application went out is a later pick, never a send**
      (`sentWith` in `[jobId]/steps.ts`): it shows only while the
      application names it, and is no timeline step. Its day read "Sent a
      Resume" above the day the student applied, and Change left the
      replaced pick on the page. Change beside View opens the list again,
      but not where WorkIt for Mac filled the form: what it attached is a
      fact.
    - **Questions and Answers** (`[jobId]/sent-answers.tsx`, W11,
      `GET .../applications/{job_id}/sent`): every question the form asked,
      each with its answer right under it, and nothing behind a button; the
      short ones were in a See All dialog. **What the student wrote comes
      first, one to a row**; the rest follow in the form's order, two to a
      row where there is room (`questionsOf` in `[jobId]/written.ts`, tested;
      twelve words or more is written). Of the 20 applications with answers
      on 2026-12-25 the median had 18, most of them a name, an email or a
      Yes, and one to a row they took three screens. A multi-select's options
      are joined by "; ", and Written by AI stands under one AI wrote. Only
      WorkIt for Mac keeps answers, at the student's Submit: an application
      sent another way has none, and the page says nothing of them. Only a
      404 is "none kept"; any other failed read is `LoadFailed compact`.
  - **Overview** (`[jobId]/job-details.tsx`) and **Company**
    (`JobViewCompany`) are the job page's own.
  - **More Jobs at the company** (`[jobId]/more-jobs.tsx`, 2026-12-25): its
    three newest other open jobs as the Jobs page's cards
    (`CompactJobCard`), with their scores and Save, in one card, and See All,
    the search for the company, past three. It leaves out the jobs on the
    student's tracker, as the Jobs page does. It is read after the page and
    is absent when there are none: 74% of the applications on 2026-12-25 had
    at least one.

  **What KAN-1162 replaced**: KAN-286's two fact cards (Posting, Since You
  Applied) and the day counts before them; KAN-824's tinted panel
  and its elevated What You Sent (its shared header card came back the same
  day); the timeline left to right (`Timeline`'s `horizontal`) and KAN-413's Interviews & Dates under it,
  which drew the same events twice. **What it kept**: no suggested follow-up
  day, as any fixed number of days is a guess; no applicant count, since no
  hiring system WorkIt reads publishes one; no dashed empty boxes, which
  read as places to drop a file, and no ruled square cells, which read as a
  spreadsheet. **Not built**: notes, contacts
  and the day each stage began, which need the API to store them (the user
  put notes off to a later change, 2026-12-25).
- **The posting's text**, open or closed (`[jobId]/job-details.tsx`): the Key
  Requirements card and About the Role, drawn by the job page's own
  `JobViewBody` with `tracked`, which leaves out its sent and applied notes:
  What You Sent holds those. Its cards fill their column and the text in them
  stops at 46rem, about 90 characters a line, as in the Jobs page's split
  view (`data-measure`). **A closed
  posting keeps its description** (`job-details.tsx`, KAN-1163), under one
  quiet line that says when it closed and that this is the last version
  WorkIt read: with the company's page gone, it is the student's only copy
  to prepare for an interview from. Its Key Requirements come with that same
  read (`requirements`), since the Jobs page's own answers 404 for it.
  Nothing in it links to the posting, and
  its places read "Listed in", not "Open in". It said the description was
  "no longer on WorkIt" until 2026-12-25, which was never true. With no
  description to show, a card under About the Role says why: none saved, a job the student
  added by its link, or a read that failed (the last two read as "This
  posting has closed" too).

The application comes from `getTracker`, so its score, resume and stage
match its row. A job the seeker has not saved or applied to is not found. A
closed posting has no job page (`GET /jobs/{id}` answers 404), so the header
says it closed and has no View Posting, and the description comes from the
application's own read
(`GET /applicants/{id}/applications/{job_id}`). The cards round elapsed time, as "8 days ago" does: cut,
an application sent 47 hours ago read as waiting 1 day.

## Inbox (`/inbox`)

**Archived (KAN-428).** Hidden behind `INBOX_LIVE` (`inbox/live.ts`) until
WorkIt has a source of emails: no sidebar row, no Emails tab, no Tracker
notice and no Gmail row in Settings, and `/inbox` redirects to
`/applications`. Everything below is the Inbox as it stands, for the day
the switch goes back on.

KAN-413, `../../docs/email_tracker.md`. Every email about the student's
applications, a sidebar row after Applications Tracker (Tray glyph, no
count badge), laid out as a mailbox: one filter dropdown over a list
beside a reading pane (`inbox/inbox.tsx`). The filter and the open email
are the URL (`?status=interview,offer`, `?email=<id>`), moved in place by `ShallowLink`, so a click never asks the
server and an application's Emails tab can link to one email. Below md
the list and the email take turns, with Back to Inbox.

- **The filter** (KAN-427) is one of the Applications Tracker's dropdowns
  (`components/field-facet.tsx`), Status: what the email says of its
  application (Interviews, Assessments, Offers, Rejections, Application
  Received, Updates), each option in its pill's glyph and colour as the
  Tracker's Status options wear their stage's (`emailKindGlyph` in
  `applications/email-kinds.tsx`: a stage's glyph where the kind has one,
  a clipboard for an assessment, grey for the two that change nothing),
  with a cross to clear it. It was six chips (KAN-413),
  which grew with every kind, then two dropdowns, Kind and a review Status
  (Needs Review, On Your Tracker, Set Aside). The review one went with the
  cards' Needs Review badge as noise, and the kinds took the name Status:
  an interview or an offer is where the application stands. The Tracker's
  "emails need a look" line links the plain Inbox.
- **The toolbar** (`inbox/toolbar.tsx`, KAN-427) is Gmail's, over the
  list: a select box (a click picks every shown email, or unpicks while
  any is picked; a dash while some are) beside a menu that picks All,
  None, Read or Unread. While nothing is picked: Refresh
  (the page's read again) and More, with Mark All as Read. While some are:
  "N selected", Add to Tracker and Set Aside (the banner's Confirm and Cancel on the
  picked emails that need review; Add to Tracker skips one with no job and
  says how many it left), and one read toggle, Mark as Read while any
  picked is unread, else Mark as Unread. The right end counts the shown
  emails ("3 of 6"). A row's box sits beside its link, never inside it. A
  pick lasts while its email is shown; an action clears the picks. Below
  md the toolbar hides while an email is open.
- **Read state** (`application_events.read_at`, KAN-427) is Gmail's:
  opening an email reads it, Mark as Read and Unread set it for the picks
  (`PUT .../emails/read`), and accepting or setting one aside reads it
  too. The Inbox draws a mark at once and the write follows; a refused
  mark is put back with a toast, and a failed read-on-open says nothing
  (it only stays unread).

The page is exactly the screen under the bar (`h-[calc(100svh-4rem)]`, the
job rail's height, KAN-427). The heading and the filters stay in
place; the frame under them takes the rest, the toolbar's row then one that may
shrink (`grid-rows-[auto_minmax(0,1fr)]`), and the list and the open email each scroll
inside their own column (`overflow-y-auto overscroll-none`), so
scrolling one never moves the other. The frame's floor, `min-h-80`, lets a
very short window scroll the page instead of leaving a sliver of list.
Below md the one column shown scrolls the same way, and Back to Inbox sits
at the top of the email's column.

- **The read:** `GET .../emails` (`getEmails`, every status, newest first
  by when it was read) and the tracker's own read for each job's logo,
  role and stage. A failed read of either is an error state, never an
  empty inbox: without the jobs every email read as Unknown Sender and
  Not Linked. An application's Emails tab says its read failed the same
  way, never "no emails yet".
- **A row** (`inbox/email-row.tsx`, shared with the Emails tab): the
  sender's logo and name (the job's company; Unknown Sender unmatched),
  the received time (the time today, else the day), the subject, one
  line of the text past its greeting, the kind's pill (its glyph and name,
  the glyph its Status option wears, KAN-427). An email that matched no
  job shows an empty dashed circle with a broken link in the logo's spot
  (`SenderAvatar`, shared with the reading pane's sender line; "Not linked
  to an application" to a screen reader and on hover), not a Not Linked
  badge, which was a second pill on the row (KAN-427). One whose job the
  list does not hold (a queued one) is linked, and keeps the envelope.
  Read and unread are Gmail's (KAN-427, `rowFill`): unread is white with
  the sender, subject and date in bold, read is grey (`bg-app`) in
  regular weight with a quieter subject, and the open or picked email is
  lavender, the open one with a brand bar at its left edge. The pointer
  raises a row with `--shadow-row` (side hairlines and a short drop), not
  a fill, which would barely show on grey. An email that waits
  (`proposed`) has no mark in the list: its status banner says so when it
  is opened. A brand dot on the sender's logo meant needs review until
  KAN-427, and read as a mark on the company rather than the email; a
  Needs Review badge after it was noise beside the kind's pill.
- **The reading pane** (`inbox/reading-pane.tsx`), as Gmail lays out an
  open message: the subject and its kind's pill, with View Application and
  Add to Calendar (Google Calendar's own new-event page, filled in) as
  secondary buttons at the right, each a glyph and its word (View
  Application the Tracker's ListChecks, Add to Calendar's CalendarPlus). Both were round icons until KAN-427: the
  arrow out of a box said "another site" for a page in WorkIt, and the
  calendar glyph said nothing until hovered. No date sits beside the pill (KAN-427):
  it repeated the received time on most emails. Then, only while it needs
  review, the status banner (`Decision`, KAN-427): a head naming the
  change (Update Application Status, Add to Application Timeline, Link
  This Email to an Application, Add This Email to Your Tracker), the
  application's logo, role and company, and a before and after, its stage
  now → the stage the email moves it to in each stage's pill, or "Stage
  stays", with Cancel and Confirm; an interview or a due date adds a line
  with its date ("Adds the interview, Nov 4, 2:00 PM, to its timeline").
  An email that matched no job shows Choose Application in the
  application's place: a modal with a view of the Applications Tracker
  (`applications/pick-application.tsx`, shared with Create Event: a search over role and company, and the
  list's rows, logo over role and company, the stage's pill and the
  applied day, latest first), where a row's click picks it and closes the
  modal. The banner then shows the pick with Change, and its before and
  after; nothing is saved until Confirm. It was a dropdown of "Company ·
  Role" lines, which hid where each application stood; one matched to a job the
  Inbox does not list (a queued one) only asks to add it, since a picker
  would not hold that job. It replaced a one-line question ("Move Intern
  to Rejected?"), which said neither where the application stood nor
  which company it was. Then the sender's line (logo, name, "to me",
  "Tue, Oct 27, 9:42 AM (8 hours ago)", a reply arrow to Gmail) and the
  text. Cancel dismisses it from the tracker; the email stays here. An
  email's event has no Delete on the application's timeline, and the API refuses
  its delete: every email stays here as a record.
- **Most emails ask nothing:** the API files an email that changes no
  stage onto its job when it arrives (`needs_review`, `file_email`).
- **Pills:** Interview amber, Offer green, Rejection red, Assessment the
  "advanced" tone, Application Received and Update grey
  (`applications/email-kinds.tsx`).
- **What the critique cut** (2026-10-27), so it does not come back: a
  sidebar badge; an email table on the Applications Tracker (cards with
  Move to Interviewing, Not Right and Wrong Job? under two tabs, then a
  table with Accept and dismiss on every row, then three columns opening
  a side panel); that panel's row of worded buttons; violet pills for
  emails that change nothing; an Emails section stacked on Your
  Application.

## Auto Apply

/auto-apply (KAN-223) is where the seeker will apply in bulk. Its sidebar row
sits between Jobs and Applications, in the order the work goes, and its title
is in the top bar, with the queue's line at the top of the page while it holds
a job. KAN-285 redrew it:
the run button moved into the header, and both lists became tables in the
Applications list's frame (one white card, 12px grey headings, rules between
rows), Live Activity with a Status filter and sorting kept in the URL.
Filtered to Applied alone, it opens on Date Applied, latest first, as the
Tracker's Applied does (`defaultSortFor`); any other view opens on the
queue's order.
KAN-359 put jobs first: Up Next, Ready to Queue and History, below.

**In WorkIt Auto Apply's window the queue is the app's** (D36,
`auto-apply/app-queue.tsx`): this page reads nothing, and the app draws its
own queue over it once the page tells it where it is. The website draws
no tabs over it since 2026-12-21; the window's own queue keeps its own
Application Info tab, which opens `/auto-apply/info` and so reaches
Settings through the forward (Application Info, below).
`frontend/CLAUDE.md` has the mode's rules.

**The header holds no button** (asked for 2026-10-29, `auto-apply/
(queue)/page.tsx`): the app's page headers keep their top right for a
view switcher, not a primary action. Start Auto Apply sat there until then.
It queued a batch of the seeker's 10 best matches (`POST
.../auto-apply/batches`, the server action `startBatch`, now gone), then
started batch apply on the whole queue, and its Pause and Resume only moved
a state of its own. Jobs now join the queue from their own Auto Apply
button or Up Next's Add Jobs, and open from Up Next: the student picks rows
and presses Auto Apply, which starts batch apply (KAN-370) on those jobs
(`openNextApplication` with their ids, the message `run/open`), and its
toast says so, or why not (`auto-apply/opened-note.ts`, shared with the job
card). Tabs already open stay as they are, and the student is never taken
to a tab. The API's batch route stays, for the MCP server's `start_batch`.

**Add to Claude** (KAN-383) is a secondary button with the sparkle, the AI
mark, in the setup strip while the student's Claude isn't connected
(KAN-424; it sat in the header beside Start, for good, until then). It
opens Claude's Add Custom
Connector dialog in a new tab with WorkIt's name and connector address
(`<api>/mcp`) filled in, so the student checks and confirms and never pastes
a URL (`src/lib/claude-connector.ts`, Anthropic's documented link). Claude
then signs in to WorkIt through the consent page (`/connect/claude`), and
the student's own Claude writes the batch's essay answers
(`backend/CLAUDE.md`, "The connector"). Once Anthropic lists WorkIt in its
connector directory, `CLAUDE_CONNECTOR_LINK` points the button at the
listing instead.

**Written Answers** (`/auto-apply/answers`, KAN-385) is batch apply
without Claude, for the forms the WorkIt Chrome extension fills: a quiet
line under Back says so, with the extension's puzzle-piece glyph
(2026-11-27), since WorkIt Auto Apply keeps its answers on each
application's page instead. Application Info's Written Answers card (in
the Answer Bank part) always links here. The extension fills every factual field itself and leaves
the written questions (why this company, a project you're proud of) to the
student's own Claude through the connector. A student without Claude
answers them here: every question the batch's open tabs need written and
have no answer for (`GET .../written-questions`), one white card per job
posting, oldest application first, each question with a box for their own
draft or text pasted from any AI (`auto-apply/answers/answer-box.tsx`).
The page stops at `max-w-dashboard` as every seeker page does, and the
questions and answers inside each card keep the 68ch measure (KAN-568: at
`max-w-app` its left edge sat 184px right of its siblings' at 1440); its
skeleton is the same width, and its cards sit 16px apart (KAN-821: the
skeleton stayed at `max-w-app` and the frame jumped wider on load).
**Check and Save** sends it through the connector's own save, so WorkIt's
checks run on it as on Claude's (machine-made words, numbers the student's
experience and the posting don't hold, another employer's name, the form's
own limit...). A failing answer shows each reason in the warning amber
under its box and is not saved, so it never reaches the form; a passing one
says Saved, and the open tab fills it within about ten seconds and moves to
Ready once nothing else needs the student. The count under a box is the
form's own limit, amber past it. **Check and Save is secondary until its
box has text** (KAN-568), and the fact box's Save to My Experience too: a
card holds several questions, and a brand button under each put five on
one screen. The list is read once as the page loads;
a saved answer stays, marked Saved, until the next visit. Nothing left
reads "Nothing Left to Write". **No screen links to it yet** (KAN-566
adds the way in): only its address and the bar's title reach it. A row's
"2 Questions to Write" status opens that job's tab, not this page, and
the setup strip has no Or Write Them Yourself, so a student without Claude
cannot find it. A card over Up Next, "N Written Questions Waiting", linked
here until KAN-424; it counted the questions without saying whose. **Write with Claude** (`auto-apply/write-with-claude.tsx`,
reads "Nothing Left to Write". **The Auto Apply page links to it** from
Up Next's heading, "Write 3 Questions" before Add Jobs while any row's
questions wait (`auto-apply/up-next.tsx`, KAN-566), queued rows counted
too. A row's chip ("2 Questions to Write") goes to the job's tab, as
every status does, not here. A card over Up Next, "N Written Questions
Waiting", linked here until KAN-424 (it counted the questions without
saying whose); then the setup strip's Or Write Them Yourself did, until
the strip came to show only the extension, which left no link here until
KAN-566. Its lasting way in was the setup row's Written Answers cell
(KAN-822), then a tab, until 2026-11-23, when the user took the tab out:
**the questions notice is its one way in**, so a student with no question
waiting cannot reach their saved answers or delete one. That gap is open
on purpose until the saved answers get a place on the queue. **Write with Claude** (`auto-apply/write-with-claude.tsx`,
beside Written Answers' heading while a question waits) is a
secondary button with the sparkle: it opens a new claude.ai chat in a new
tab with "Write my WorkIt answers" in its box, not sent, and copies the
same text, with "Press Enter in Claude (or paste)" under it in meta type.
The link holds only that fixed text (`src/lib/claude-connector.ts`).
**Your Answers**, below, lists every written question already answered
(`GET .../written-answers`, KAN-369), one white card per job posting at any
stage, newest application first: the question, the answer as sent and,
when the student's Claude named one, its **Named fact**, the company brief
fact the answer uses, linked to the page that states it, so the student can
read up on it before an interview. Every answer has a muted **Remove**
under it (KAN-369, KAN-818): the student's own (a Looks right or Save for
next time in a batch tab), one saved here with Check and Save, and their
Claude's; not own limits reuse, not removal. It takes the answer off the
list at once and says "Your answer is removed. Later forms won't fill it."
in a toast with Undo, as Writing Samples and the Transcript do. The
`DELETE .../applications/{job_id}/answers?name=&own_only=false` goes only
when the toast closes without Undo, then the list refreshes; a question an
open tab still asks shows above again, unanswered. A failed delete shows
the answer again and says why in a toast. It said Delete and asked first
on that line until KAN-818. The list is left out when nothing is answered or it doesn't load.

**New** (KAN-369): an answer the student typed into a batch tab's form is
saved as they type, and the tab's panel says "Saved N new answers" with
**Review**, which opens this page. Each of the student's own answers saved
since their last visit wears a brand status Badge, New, beside its question.
The last visit is the `answers_seen` cookie, the newest save time the page
showed (`auto-apply/answers/new-answers.ts`, written by `seen-now.tsx` once
the page shows), so the marks clear on the next visit; a student who never
opened the page sees every own answer New.

**Jobs lead the page** (KAN-359): the heading, with no button since
2026-10-29, and under the title the queue in a line ("2 ready to apply
· 1 needs you", each part only when it counts something); then **Up
Next**, alone: **Auto Apply has no tabs and no banner since 2026-12-21**
(the user's call, the page had too much on it). It opened
with a "Resume List" table of every resume until KAN-359, then a line
naming the default resume, which the user removed: each queued job now
shows and changes its own resume. Manage Resumes and Add to Claude sat
beside Start until KAN-424, three bordered buttons of one weight for a
page with one action.

- **The tabs are gone** (`auto-apply/layout.tsx`, `auto-apply-tabs.tsx`):
  from 2026-11-23 to 2026-12-21 they were Queue, Application Info and
  Desktop App, Documents' tabs, over the section's pages. Application Info
  moved into Settings (Application Info, below) and Desktop App's page went
  for `/download` (KAN-1126, below), so a row of one tab said nothing and
  `AutoApplyTabs` draws none until a second page comes back, and then with
  no rule under them, as Documents'. **Written
  Answers is not a tab**: it was the third, with a count of the questions
  waiting, for a few hours, and the user took it out, since the queue is
  where each job is managed and a row's status and the questions notice
  already lead there. It is a page under the queue: its own bar title,
  Back to Auto Apply, and no tabs. On a phone the row may scroll sideways.
  **They replaced the setup row** (`setup-strip.tsx`, 2026-11-10 to
  2026-11-23): one card of three cells over the queue, Chrome Extension,
  Application Info and Written Answers. The three cells looked alike but
  were a status, a form and a work list, so students read them as three
  required steps; the one required step, Add to Chrome, was the smallest
  text on the page; and an added extension kept a dead tile for good.
  Before the row there were three pieces in three styles around the queue
  (a banner while the extension was missing, Up Next's Write N Questions
  link, an Application Info card under the queue). **No count of steps**:
  it was "Set Up Auto Apply, 1 of 3 done" with a Configure dialog until
  2026-10-29, and students read all three as required; only the extension
  is.

- **The ask for the extension** (`auto-apply/extension-dialog.tsx`,
  2026-12-21): a dialog, "Add the WorkIt Extension", when a student
  presses Auto Apply and no extension answers (`run/open` says
  `not_installed`), with **Not Now** and **Add to Chrome**, which opens
  the extension's Chrome Web Store page in a new tab
  (`EXTENSION_INSTALL_URL` in `lib/autofill-extension.ts`:
  `NEXT_PUBLIC_EXTENSION_INSTALL_URL`, else the Store page for the
  extension's id, which is public). A job's own Auto Apply (its card, its
  page, the Jobs page's Apply) and Add Jobs queue the job anyway and ask
  once a tab; Up Next's Auto Apply asks every time, in place of its toast.
  The seeker layout draws the one dialog. It replaced the extension
  notice, the amber notice over the queue while the extension was missing
  (2026-11-23), which the user found cluttered the page; a student who
  never presses Auto Apply is never asked. Onboarding's extension step still waits for
  the variable (`CAN_INSTALL`), so it skips itself while it is unset. A
  row with no resume says Choose Resume in its Resume cell, and a row's
  Questions to Write status opens its tab, where the student's Claude
  writes them; Written Answers' heading offers **Connect Claude**
  (Claude's Add Custom Connector dialog, wearing Claude's spark, never
  `SparkleIcon`) while the student's Claude has no WorkIt connector (GET
  `.../connector`). Disconnecting stays in Settings.

- **Up Next** (`auto-apply/up-next.tsx`, its table `auto-apply/queue-table.tsx`;
  redesigned 2026-10-29): every queued job in one table, **grouped by whether
  WorkIt has started it**, each group under a quiet heading row (its name
  in ink and its count, on the table's white; a grey band with the name in
  a pill until 2026-11-10, as loud as the rows) that folds it. A line beside
  the count, and a line under each status restating its chip ("Filling the
  form"), were cut as noise (2026-10-29). The
  heading's button stays at the left while the table scrolls sideways.
  - **In Progress**: every started job not yet sent. Open in a batch tab,
    the status is the tab's own, read live from the extension
    (`useBrowserTabs`, which asks `run/status` every 4 seconds while the
    page shows): Filling (with a spinning ring, as Tailor's run loader),
    Ready to Submit, Needs Your Input (with a tooltip: Auto Apply stopped at
    a field it can't fill; the extension does not say which, so the label
    cannot name it; "Needs You" until 2026-11-10), Fill Failed, Submitted. With its tab closed
    before WorkIt saw its submit, it is **Tab Closed, Not Submitted**
    (amber; KAN-512): the extension's `run/status` lists it in `closed`
    (`useClosedTabs`), its stage stays as its fill left it (never applied),
    and a click opens it again. Without that list (another browser, an
    older extension) a closed one with stage needs_you is Needs You.
    "Tab Closed" was cut on 2026-10-29 as a browser detail beside a Reopen
    link; it came back on 2026-11-01 as the one status, since a Ready
    job whose tab closed otherwise fell back into Queued with no sign it
    had started.
  - **Queued**: waiting, in the order the extension takes it; no status. A
    place ("#1 in Queue") was tried and cut: five fill at once, so it read
    as one at a time.
  - **Posting Closed** (2026-11-10): a job whose posting closed, which can
    never go out, with no status (the group says it), as one row until
    **Review** (`ClosedPostingsRow`, as the Tracker's), whose **Remove All**
    has Undo, as Remove does. It sat in Queued with a
    red Posting Closed status and read as waiting its turn.
  **Up Next's toolbar** (`auto-apply/queue-filters.tsx`, 2026-11-10): the
  toolbar every page table has, in the Tracker's two rows (2026-11-11).
  **No "Up Next" heading**: the Tracker and Documents open on their
  toolbar, so the heading went and its name stays for a screen reader.
  Row one is the search over job and company with **Add Jobs** at its
  right, filled as the page's main action (as Generate Resume is on
  Documents; it was bordered beside the heading). While rows are picked,
  the selection bar (`components/selection-bar.tsx`, as Documents'
  resumes) lies over row two: "N selected", Auto Apply, then Remove From
  Queue as a trash glyph; Escape or Select All clears the pick. Until
  2026-11-11 "N selected", Remove and Auto Apply took Add Jobs' place.
  Row two is **Sort** first (KAN-827: Queue Order, the default and the
  order the extension takes the jobs; Best Match; Company (A to Z); the
  page's own, as the filters are, and kept by Clear), sorting the rows
  under each heading for the table alone, so Auto Apply still opens the
  picked jobs in the queue's order; then **Status** (In Progress, Queued, Posting Closed) and
  **Match** (Excellent to Weak, each the score ring filled to its band's
  middle, then Not Scored's empty ring), with no Company, as the Tracker
  (the search matches the company, word by word), then Clear, All Filters (the shared
  panel) and **Table Settings** with Group By: Status (the default, the
  groups above), Match, or None (a preference of this browser,
  `auto-apply/queue-layout.ts`). The dropdowns step out from the right at
  the Tracker's widths (Status from 488px of row, Match 640).
  The notices sit under the filters and over the table, as the Tracker's
  closed notice does. Auto Apply has no view switch yet, the one page table
  without one: its second view is still open. The filtering is the
  page's own, with nothing sent and nothing in the URL, since Up Next holds
  every queued job; a pick counts only while its row shows, so Remove and
  Auto Apply never act on a hidden job. Filters that hide every row show
  No Matching Jobs with Clear Filters. Under another Group By a row's
  Status cell names what a Status heading would: **Queued** (grey) and
  **Posting Closed** (in ink, as the Tracker's black pill), and the closed
  jobs get the Tracker's closed notice (shared `ui/notice.tsx`: Review
  sets the Status filter to Posting Closed, and Remove All has Undo).
  Each group heading is the shared row (`components/table-group.tsx`).
  Up Next's heading and Add Jobs shared one centred line until the
  heading went (2026-11-11), with no counts beside the heading (each group's heading counts its own; "3 in progress ·
  2 closed" sat off the heading's baseline and said it twice). Group
  headings are centred on their band. **Questions to write show as a
  notice over the queue** (`QuestionsNotice`, in the shared
  `ui/notice.tsx` since 2026-11-11), only while any job has
  them: "5 questions to write for 3 jobs before they go out" and **Write
  Answers** (a bordered button: it starts the writing). Resume and Match
  are centred columns (the table rule, `design.md`); a row with no resume
  has **Choose Resume** as a text button with a plus, as View is (a dashed
  pill until 2026-11-10).
  The first version had three groups the same day (In Your Tabs, Waiting,
  Unfinished, then In Progress, Queued, Incomplete): a started job whose
  tab closed sat in a group of its own at the bottom, apart from the same
  kind of job open in a tab, and jumped groups whenever its tab closed or
  reopened. A job now moves once, Queued to In Progress, then leaves when
  it is sent. Up Next's line beside its heading counts the two groups in
  the browser ("3 in progress · 2 queued", `QueueSummary`), since only the
  extension knows which jobs are open in a tab. It stood alone above the
  setup strip, under the page title, until 2026-11-10, and read as a stray
  line. **The status is one item, in its
  colour, never a second line**, and a button where there is somewhere to
  go (`Status` in `queue-table.tsx`), most urgent first: Posting Closed
  (red, no click), "N Questions to Write" (amber, while any wait; Filling
  outranks it), the tab's state, and Needs You for a started job whose
  tab closed. A queued job shows no status under Group By Status: its
  questions show once it starts (they were shown on queued rows too, and the user wanted
  Queued plain; they can still be written ahead on Written Answers). A
  click goes where the job is finished: its tab, opened again (it fills
  again; the API hands a picked needs_you job out too) if it was closed. The same day it went through a pill badge per row, a
  state with an action link after it ("Tab Closed · Reopen") and the
  questions' link on a second line, which the user found layers of
  cluttered text: "Tab Closed" said a browser detail, and Reopen and the
  questions' link went to the same place. A Next Step column of its own
  came before that and said again what the status said. A missing resume
  is not a status: it is an empty Choose Resume slot (grey, dashed, a
  plus) in the Resume cell, not amber, since a job with no resume still
  fills. Until 2026-10-29 one chip mixed Couldn't Finish, No Resume and
  Questions to Write, and the rows that needed the student came first in
  one ungrouped table. A tab that closes or sends its application
  refreshes the route, since the stage may have moved and only the server
  reads it.
  Columns: Role (with its select box), Status, Resume, Match, Date Added
  and ⋯. No sorting, since the order is the run's. The table is 960px
  and scrolls sideways rather than squeezing the role. **The ⋯ column
  stays at the right edge at every width** (KAN-567), with an edge shadow
  while columns are hidden past it, so Remove, which only the menu has,
  is always in reach and the shadow says the table scrolls. Below 768px
  of page (`@3xl/main`) Match and Date Added fold into the Role cell's
  second line, after the company, Role takes their width (456px) and
  stops being frozen, since frozen at that width it covered most of the
  card. On a phone (below `@xl/main`, 576px) the table is 752px, so Role
  stays 248px and ends before ⋯. The title wraps rather than cutting
  off: cut, it read whole only in a tooltip, which touch and keyboard
  never get. Until then at 1024px Date Added and ⋯ were cut off with no
  cue, at 768px Match too, and at 375px only Role and half of Status
  showed. **Only a
  row that opens something takes a hover tint**, the whole row, and a row
  whose ⋯ menu is open tints whole (`data-popup-open`): its frozen Role
  cell, which follows the row's hover group, once tinted alone.
- **The ⋯ menu is the same three items on every row**:
  Change Resume, I Already Applied and Remove From Queue. Going to a tab
  is the status's, so it is not in the menu. **I Already Applied opens
  Did You Apply?** (KAN-818), as a job's ⋯ does, and both menus draw the
  menu's own rows with ink glyphs. **Remove works on every row**:
  a tab open on it closes first (`run/close`); a queued job leaves the
  queue with Undo in its toast; a started one with its tab closed, which the queue's
  DELETE refuses, is skipped (`skipJob`), with no Undo. Remove was offered
  on queued rows only until 2026-10-29, so a Couldn't Finish row's menu
  had no way out. **An item does only its own action** (KAN-566): the
  menu sits in a portal, React still passed its click up to the row, and
  the row opened the job posting on Change Resume, I Already Applied and
  Remove From Queue too. `ClickableRow` now leaves alone a click from
  outside the row and one on a menu item (`lib/row-click.ts`, tested).
- **Picked rows**: each Role cell has a select box and Role's heading
  Select All, which, as the Inbox's, picks every row or unpicks them while
  any is picked. While any row is picked, Up Next's heading shows the
  count, Remove and Auto Apply (opens the picked jobs with no tab open: queued, or Tab Closed
  jobs first; a batch started from them opens nothing else), in place of
  Add Jobs. A Stop (close a filling job's tab, so it waits again) and a
  Clear were there too and went the same day: Stop's square read as one
  more select box and Remove already closes the tab, and Select All
  clears a pick.
- **The Resume cell says View** (2026-11-10), a secondary `sm` Button with
  an eye, as the Tracker's Resume column does: it opens the resume in
  Tailor's preview dialog, titled with its name. It showed the resume's
  name in a bordered pill with a pencil ("Resume #6 ✎" on every row), and
  the names blended together. **Change Resume is in the row's ⋯ menu**: it opens the row's resume picker (`auto-apply/resume-dialog.tsx`), the
  Apply dialog's own resume list (`jobs/resume-picker.tsx`, Job posting
  page), opened on the row's resume. It links nowhere else: Tailor for
  This Job and Build a New Resume links under it went (KAN-360), since
  the job and Manage Resumes reach both. Use This Resume calls `chooseResume`
  (`PUT .../applications/{job_id}/resume`), which the API keeps as a sent
  resume the application names; the run's resume step then sends that
  resume, from its current content. The cell shows that pick
  (`sent_resume`), else the run's rule, `pick_resume`, worked out in
  `auto-apply/(queue)/page.tsx` (`ruleFor`): the built resume tailored to that job
  posting, else the default, else none. Keep `ruleFor` in step with
  `pick_resume`. **Still open: the extension does not ask the API which
  resume to attach**: it attaches the default resume itself
  (`resolveResumeFile`, `autofiller_extension/src/background/api.js`), so
  a pick reaches the form only once the extension calls `POST
  .../applications/{job_id}/resume` for the job it fills.
- **Add Jobs**, at Up Next's right, opens the seeker's saved jobs in a
  dialog (`auto-apply/add-jobs-dialog.tsx`). **The one place a seeker
  queues several jobs at once**: the Jobs page and Home keep one
  click per job, and the Applications Tracker is the record. A row's
  checkbox, or a click on the row but its title, picks it; Select All, shown
  from two such jobs up (KAN-1138: over one job it was a second box for the
  same pick), picks every job auto apply can fill, and beside it, when some
  can't be, "Auto Apply can fill 3 of your 5 saved jobs". One it can't fill (its hiring system is
  not in `backend/app/auto_apply/hosts.py`) can't be picked and is dimmed,
  and says why on a line of its own
  in `ink-meta`, outside the dimmed block (KAN-568: dimmed with it, the
  reason fell to about 2.9:1). No line names the hiring systems (KAN-826):
  "It fills Greenhouse jobs only, for now" stayed after the API's list
  grew. Each row's second line is the company and
  the place ("Stripe · New York, NY"), so two saved jobs with one title at
  one company read apart. "Add N to Queue" queues each pick
  through `queueJob` in the list's order, asks the extension to open the
  oldest queued job, toasts how many went in, and redraws the page. There
  is no "auto apply all saved jobs": the seeker picks each one. It was a
  Ready to Queue section under Up Next, which the user found redundant
  beside the saved jobs, and before that the Tracker's Saved view.
- **History is archived for now** (its code kept, `auto-apply/live-activity.tsx`
  and the table's "history" variant): an applied job is on the
  Applications Tracker already, so the table only repeated it, and a
  skipped one needs nothing. **Needs-you jobs moved into Up Next**
  (Couldn't Finish, "Finish it on the job's page"): they wait on the
  seeker, and the Tracker doesn't list them. `auto-apply/(queue)/page.tsx` says how
  to bring History back.

**Up Next is live: the seeker's applications from the API**
(`auto-apply/applications.ts`, `GET /applicants/{id}/applications`, with
`scored=true` for the Match column, as the Applications page reads it). By
default in queue order: the oldest queued first, the job the extension
opens next, and a newly queued one at the bottom (asked for 2026-10-17).
The API answers newest first and the page reverses it, so the API's order
stays as other callers know it. Each stored stage is a row (`activityOf` in
`auto-apply/activity-list.tsx`): queued Queued, needs_you Couldn't Finish,
skipped Skipped, applied Applied. A queued job open in one of the
extension's batch tabs reads Working in Browser instead (`auto-apply/live-activity.tsx`, the
one client step over the server's rows), in flight.

- **The table**: Role (the company's logo, then the role, bold, over the
  company; frozen at the left from 672px of page up, as on Applications),
  Status, Match (the Applications page's `MatchBadge`, a faint dash without
  one, "Not scored" for a screen reader only: the words in every row were
  noise), Date Added (when it was queued or marked applied), Date Applied
  ("Not yet" until then), and a narrow Actions column at the right end,
  its heading for a screen reader only: it holds one icon button with its
  own tooltip, and the word would not fit its 64px.
  Each status badge leads with its own glyph, so a status reads by shape
  as well as colour (2026-10-20): a clock for Queued, a window for Working
  in Browser, the AI sparkle for Tailoring Resume, a pen for Autofilling,
  an eye for Needs Review, a warning for Couldn't Finish, the Applied
  stage's paper plane, a skip for Skipped. The Status column is 192px, the
  longest badge's width with its glyph and ringing dot.
  Every column is left-aligned, heading and cell, as the Tracker's are
  (2026-11-10; every column but Role was centred from 2026-10-20, and on a
  wide window each value floated far from its job). Under 864px of table it scrolls sideways rather than
  squeezing the role. A line under
  the status badge shows only where it says more than the badge: Couldn't
  Finish's "Finish it on the job's page", Working in Browser's "Open in a
  background tab", and "Job posting closed". A row in flight has a dot that
  rings out three times beside its badge. The rows fade in down the table
  and glide when the sort or the filter moves them (`components/reflow.tsx`).
  The body is not a live region: a sort or a filter redraws every row, and
  `aria-live` made a screen reader read them all aloud.
- **A row opens its job posting on a click anywhere** while the posting is
  open (`components/clickable-row.tsx`, the Applications list's), leaving
  clicks on links and buttons alone; the role is the real link. A closed
  one links nowhere.
- **Each row's actions are one ⋯ menu** (KAN-424, `auto-apply/row-menu.tsx`),
  in the narrow Actions column, worded: **Go to Its Tab** (the row open in
  a batch tab, `showRunTab`), **I Already Applied** (every row not applied
  or skipped: an application the student sent that the extension's submit
  detection missed. It opens Did You Apply? (`ApplyDialog`), as a job's ⋯
  does, which asks which resume went; Yes marks the job applied with it
  (`POST /jobs/{id}/applied`) and the refresh drops the row. It marked the
  job at once, with no resume and no Undo, until KAN-818) and
  **Remove From Queue** (a queued row only, last and in the danger colour:
  it takes the job out of the queue and refreshes; the toast "<role> from
  <company> is removed from the queue." has Undo, which queues it again,
  at the bottom, since the queue orders by when a job was queued). A
  failure of any of them is a toast. Until KAN-424 these were bare icon
  buttons side by side, a briefcase for "I submitted this" and a cross for
  Remove: no one could read them at 16px, the cross looked like a chevron,
  and the destructive one sat one slip from the other. A row takes one
  action at a time (a ref set on the click): `disabled={pending}` lands a
  render late, so a fast double click once sent two removals and showed
  the removal toast twice.
- **The Status filter**: over the table, a Status dropdown, the
  Applications page's (`components/field-facet.tsx`), its options the five
  groups, each with its glyph in its badges' colour, as the Applications
  Status options lead with their stage's glyph: Queued (a clock), In
  Progress (Auto Apply's bolt), Needs You (a warning), Applied (the
  paper plane), Skipped (a skip).
  Any of the picks shows. While a status is picked, Clear Filters is an
  outlined cross beside it, handing focus to the dropdown; a filter that
  hides every row shows "No Jobs With That Status" with Clear Filters,
  which hands focus to the dropdown too, as the button leaves with the
  empty state. A
  row of counts by status sat above the table until the user asked for it
  to go (2026-10-20).
- **Sort**: five headings sort, each one way, the way it is read: Role by
  its company A to Z, then by role; Status what needs the seeker first
  (Needs You, In Progress, Queued, Applied, Skipped); Match best first;
  Date Added oldest first, the queue order and the default; Date Applied
  latest first. A missing value goes last. Each heading's tooltip says its
  order, and the sort in force says so in aria-sort and a brand chevron.
- **Both are in the URL** (`auto-apply/query.ts`): `?status=` (a comma
  list of the groups) and `?sort=`, so a reload, Back and a shared link
  land on the same view. The page holds every row, so both move the URL in
  place (shallow routing) and the table filters and sorts itself; a status
  pick replaces the entry, so ten ticks are not ten steps of Back, and a
  sort heading adds one.

Each status takes a badge tone by its kind (`ui/badge.tsx`): Queued and
Skipped inert grey; Working in Browser, Tailoring Resume and Autofilling
`advanced` blue, grouped under In Progress; Needs Review and Couldn't
Finish warning amber, as both wait on the seeker; Applied the Applied
stage's violet, so it reads the same as on the Applications page. None yet
is an empty state pointing at Start and the jobs' Auto Apply; a failed read
says so, never a fixture. Tailoring Resume, Autofilling and Needs Review
are the runner's live states, kept for when the extension reports them;
the statuses are `job_applications.stage` and the routes are in
`backend/app/routers/auto_apply.py`.

## The desktop app on the website (KAN-835, KAN-922, KAN-1126)

**One download page, `/download`, and no Desktop App tab** (KAN-1126,
the user's call, 2026-12-21). From 2026-11-23 Auto Apply had a third tab,
Desktop App at `/auto-apply/desktop` (before that the rail's Auto Apply
Desktop row at `/auto-apply-desktop`, KAN-835), that offered the Mac app
to a signed-in student. With the marketing site's `/download` and the
Auto Apply feature page, that made three places that sold the app, and
the tab and `/download` each sold the app and Auto Apply at once, which
the user found confusing. So the tab and its page are deleted, and
`next.config.ts` sends both old addresses to `/download`; Application
Info moved into Settings the same day, so Auto Apply draws no tabs
(`auto-apply/auto-apply-tabs.tsx`). The jobs
are now split: **`/download` sells the app, the Auto Apply feature page
explains the feature.** In WorkIt Auto Apply's window (D36) the tab was
already gone.

**The marketing site offers the desktop app, never the Chrome extension,
as the download** (the user's call, 2026-12-24). `/download` had Add to
Chrome beside Download for Mac, and a card for "WorkIt for Chrome", which
read as a third version of WorkIt. It is not one: the app needs an
extension of its own as well, and WorkIt would rather a student use the
app. So the page's buttons are the app's, for Mac and for Windows, and the
Auto Apply feature page starts with Get the desktop app, where it said Add
WorkIt to Chrome from the Chrome Web Store. **The extension has a section
of its own under the table** (`ExtensionSection`, `/download#browser`, the
user's ask the same day), so the hero stays the app's: "Auto Apply, right
inside Chrome", three points, the Auto Apply page's filling-form scene on
WorkIt's violet (its caption's disc takes the page's colour, `accent`, and
its written question shows "Your saved answer", `savedAnswer`: only the
desktop app drafts one with WorkIt's AI), and **Add to Chrome**, which opens the Chrome Web Store page
(`EXTENSION_INSTALL_URL`) in a new tab. The quiet link under the hero's
buttons ("Or use WorkIt in your browser") jumps to it. It was first a grey
band, "On Windows, or prefer your browser?", with a button to sign-up: the
user found it ugly, and it sold nothing. The store needs no sign-up first,
since a new install opens `/extension-setup`, which starts with the
account. **Its points must hold for the version the store serves**, not for
main: on 2026-12-24 the store had 1.0.1 and main 1.0.12, since every
automatic publish had failed.

**The app is WorkIt itself**: its sidebar holds the website's
own sections (Home, Jobs, the Application Tracker, Experiences,
Documents) as well as Auto Apply (`apply-agent/docs/apply-window.md`,
"The window's frame is the website's own"), so it is the WorkIt app for
Mac, with Auto Apply built in. **The app is named WorkIt** (KAN-1126,
the same day; D19, revised): its bundle, window and menu bar say WorkIt,
and the website's pages about it (the sign-in page, Application Info,
Settings, Privacy, Terms) say the WorkIt app, for Mac and Windows (KAN-1154). It was WorkIt Auto Apply;
its identifiers keep that name (the root `GLOSSARY.md`, WorkIt for Mac). "Your whole search, in one window" claims only what the sidebar
shows; whether each of those pages works in a student's build is W14's
(D36), not shipped yet.

**`/download` is laid out as Claude's download page** (claude.com/download,
the user's ask; `app/(landing)/download/page.tsx`). On the white page,
under the app's Dock icon, a centred hero names the download ("Download
WorkIt"), says in one line what the app is and that nothing is sent until
the student approves it, and gives a button for each system, then the
browser link, then one quiet line on the price and the Macs it needs.
Under it stands the app's real window on Auto Apply's Queue, in a
`StudioBox` on WorkIt's violet. **A system with no build has a grey button
that says "Windows coming soon", with no link** (`DownloadButton` with a
null `href`), so nothing offers a file that does not exist, the layout does not
move at a launch, and the one violet button is the one a student can
press. Both systems have a build since 2026-12-25 (`WINDOWS_DOWNLOAD_URL`),
and the line under the buttons names what each needs (Windows 11). Then one
section as Claude sets them: a hairline above, the heading and its line on
the left and the table on the right from lg. **Pick your version went**
(2026-12-24): a card for each way to fill the queue, which without
Chrome's was the hero's two buttons again.
**Auto Apply does more on desktop** is a product's feature table: a real
`<table>` with a column each for the desktop app and the browser and a row
for each step the app takes off the student, named as a feature. The app's
cell is a tick (the Pricing page's violet disc); the browser's says in a
few words how the student does that step there ("You press Submit", "A tab
for each form", "One at a time"). The extension's section right under it
sells the browser version, so the table reads as a step up, never as the
only way. It links to the feature page (See how Auto Apply works).
The FAQ and the sign-up close the page. **The FAQ answers for both
versions** (the user's copy review, 2026-12-24: it spoke for the app alone,
under a section that sells the extension): a Desktop app line and a Browser
line wherever they differ. **Its first answer leaves out the app's
Auto-submit switch until a build that has it is published**: the switch
merged on 2026-12-23, after the build at the download address, and the
sentence to add then is kept beside `WHO_SUBMITS`
(`lib/auto-apply-desktop.ts`). With the switch in view, the page says "you
decide what gets sent" and the Auto Apply page "nothing is sent until you
say so"; the Terms page says that the app submits "only after you approve
it in the app", which changes with the same build. **The sign-up is the home page's own get started**
(`getStarted` in data.ts, on WorkIt's violet blend at 22%, the user's
call, 2026-12-21): the page closed on Auto Apply's gold, which said the
page was Auto Apply's. A page that is not one feature's never wears that
feature's colour. It is marketing copy, so it is in sentence case. The
rules it set:
- **The table shows only why the desktop app is better** (the user's
  asks, 2026-12-21: "a table with proper columns like a product
  comparison, with checkmarks", then "purely show why WorkIt for Mac is
  better"). So no row is ticked for both. **The browser's cell says how,
  never a dash**: a dash reads as a missing feature, the few words as the
  work the app saves. Each cell is a claim tied to its source in
  `COMPARE`'s comment. **No row says the app is faster**: nothing measures
  the two against each other, and the site sells quality, never volume, so
  no row gives a count of forms at once either. When either way changes
  (the extension gains a submit, the app's Workers move out of view),
  change its row. **Read both apps' code before writing a row, never an
  older row or note** (the user's catch, 2026-12-24): two of the four were
  wrong. "Fill in missing answers from the app" is no difference, since
  the extension's panel asks for them too; and "One tab at a time" was
  false, since the extension fills five tabs at once, more than the app's
  two to four. Two real differences stay off the table: the app keeps a
  waiting form's session open, which no job site has proved live yet
  (`apply-agent/docs/research/session-timeouts.md`), and its AI drafts,
  next.
- **Each fact is said once on the page** (the user's copy review,
  2026-12-21). The hero says what the app is, what it costs and what it
  needs; the table, why the app is better; the FAQ, only what those leave
  open.
- **The FAQ says that the app needs an extension** (2026-12-24). It said
  "Just Google Chrome", and the app's first run then asked for one: its
  own, the Worker extension, which goes into the app's own Chrome and never
  the student's (design doc 3.1). It is not WorkIt for Chrome, so the two
  are never named as one.
- **A row is something the app does because it is a desktop app, never
  something a plan gives** (the user's call, 2026-12-21). "Written
  answers drafted for you" went: the app's written answers come from
  WorkIt's models (D5, W1), a cost WorkIt pays per call, free only during
  the beta under a daily cap of about three forms with essays (D6), and
  the extension leaves them to the student's own Claude by choice (its
  essay route, KAN-164, was taken out), not because a browser can't. Sold
  as a reason to pick the Mac, it would be wrong once billing ships and
  WorkIt's AI becomes a plan's feature. Whether it does, on both, is the
  team's decision.
- **A cell is a tick or at most four words.** A sentence in a
  cell makes the table two paragraphs again; what a row means goes in
  its feature's name.
- **A row's name is a feature's name, never a sentence about how it
  works** (the user's asks, 2026-12-21: "Leaves your own Chrome free
  while it fills" read as an explanation). A few words a reader takes in
  at a glance, the way a product's feature list reads ("Review every form
  in one window", "Keeps your own Chrome free"), each on one line at a laptop's
  width. How the feature works is the feature page's job. **A name says
  the difference, not a thing both have**: "Live view of every form" was
  confusing, since the Chrome tabs show their forms too; what differs is
  that the app shows them all in one window. "One place for missing
  details" was vague. No two names end on the same
  words ("at once" was on two).
- **What it replaced**: a green hero with a drawing of the app's window
  over a Chrome window, four tiles of drawings of a run and "Two ways to
  auto apply" (`components/auto-apply-desktop/graphics.tsx` and
  `needs.tsx`, deleted; git history has them). On the tab, for a day,
  the same claude.com layout with the Queue scene under the hero; before
  that a hero card split between the words and the scene, under "Fill
  Out Applications While You Do Something Else". The user found the
  headlines and the layout off, such drawings AI-made, and the subject
  split.
- **Its picture is the app, never a drawing of it** (2026-12-21, after
  the user found the page bare, with no visuals and no icons for Chrome
  or the Mac): `public/download/workit-for-mac.webp` is a screenshot of
  the app's own window page (`apply-agent/window/`, built into the
  student page) with sample jobs and the Mac's window buttons drawn where
  the title bar leaves them room, and `app-icon.webp` is the app's Dock
  icon (`apply-agent/assets/app-icon.png`). Both are made by
  `apply-agent/scripts/download_page_pictures.py`, which runs the real
  page in the system's Chrome behind a fake bridge; retake them after a
  change to the window's look that the picture shows. The sample student
  is the marketing site's Alex Morgan, with an `example.edu` address.
- **Each system wears its own mark** (`download/brand-marks.tsx`, the one
  place they are drawn), on its download button. **Apple's is its real
  one** (the user's ask, 2026-12-21): Phosphor's glyph is a drawing of the
  logo and did not look like it, so it is Simple Icons' path of the real
  mark. Windows' is four plain squares, drawn there. Apple's trademark
  guidelines allow its logo only under a licence from Apple, which WorkIt
  does not hold. The comparison's heads are plain glyphs, a desktop and a
  browser window: Chrome's logo there read as one more thing to get.
- **Its button follows `DESKTOP_DOWNLOAD_URL`** (frontend/CLAUDE.md, "The
  Mac app's offers wait for its build"). The tab had its own address,
  `https://downloads.workitjobs.ai/WorkIt-Auto-Apply.dmg` (KAN-950), so a
  signed-in student could download the one build there; with the tab
  gone, nothing on the site offered that file until the constant was
  set, which was the launch: on 2026-12-22 (KAN-1045), to that same
  address, after the first notarized build.

**The Queue scene** (KAN-1126, 2026-12-21,
`components/auto-apply-desktop/queue-scene.tsx` and its `.css`) is the
Auto Apply feature page's `onDesktop` section, on that page's ground in a
`StudioBox` (through `QueueSceneAnimation` in `features/animations.tsx`,
so only that page loads it); it stood under the tab's hero for a day. It
replaced a still drawing of the app's window over a Chrome window, on
violet. It follows Calendly's scenes: a white card of rows on a gradient
box, and a pointer doing the one thing the scene is about. Four jobs of
the queue (Stripe, Figma, Spotify, Nike) pass through every status in one
16 s loop: queued, filling, a question for the student, filled and
waiting for review, submitting, submitted. The student's pointer answers
Figma's question and presses each Review and Submit, since the app
submits only what the student approves (ADR 0006); the loop ends with all
four Submitted and Applied, holds, fades and starts again. **The user's
ask, 2026-12-21**: the first version, three rows under the Queue's tabs
and a title in a 10 s loop, was too simple, since only a ring turned and
no status changed, and it ended mid-run; the tabs and the title said
nothing the rows did not. Calendly draws each scene in Rive; this one is
HTML and CSS, so its words stay text and its parts stay the app's. The
rules it set:
- **A scene is built from the app's own words and looks, never grey
  bars**: each step's name and dot as `progress.tsx` draws them
  (`stepsOf`, `Dot`), each row's one button as `view.ts` names it
  (`opensFor`), and real employers with their logos; change them with
  the window's. Applied, the Tracker's stage, is the one word the
  window has not got.
- **A timer steps the story and CSS draws each change**: `BEATS` holds
  the timeline, and each place stacks every state it can take and
  shows one (`data-on`), so a swap moves nothing around it. The server
  draws the first frame. The timer stops off screen and in a hidden
  tab, and the turning rings pause with it (`data-paused`).
- **Two states in one place never cross-fade**: the old one goes 0.1 s
  before the new one comes and a label rises into place. Cross-faded,
  "Filling" over "Filled" read as garbled, and the loop goes back to its
  start while every step is faded out.
- **Its sizes live in its CSS file**: the card's em is a share of the
  box's width (`cqw`), 15px at most. A size class added only in the
  `.tsx` drew nothing on the dev server (the Turbopack trap under
  Commands in `frontend/CLAUDE.md`).
- **A box under 35rem gets its own layout**: each job's steps go under
  its role and each button shows its icon only. Scaled down whole, a
  375px phone drew the step names 6px tall; now they are 10px. At 36rem
  the 572px box of a 1280 × 800 window drew that layout, a 330px card
  alone in the box.
- **A bold glyph must be in `components/icon-weights.ts`**, or it draws
  nothing: the first version's amber dot showed no "!". `npm test`
  (`icon-weights.test.ts`) catches it.
- With reduced motion it is the finished frame, still, with no pointer.
  **Still open:** it loops with no way to stop it on the page, which
  WCAG 2.2.2 asks of motion longer than 5 s; the team took the site's
  Pause Animations out on 2026-11-19, so a control here is its call.

**Setup is not on the website** (2026-11-23, kept on 2026-12-21): the app
walks the student through its first run itself (open the download, sign
in with WorkIt, add the app's Chrome extension), so no page repeats it.
The tab once closed on a Set Up WorkIt Auto Apply section, a violet
Before You Start band and six numbered cards that drew the app's first
run (`setup-graphics.tsx`, in git's history).

## Calendar

**The Calendar is back** (KAN-413): it was hidden from KAN-261 (the proxy
sent `/calendar` to Home) while the tracker stored no dated
events. Events added on an application's page fill it now; its sidebar row
is restored after the Applications Tracker. The Applications panel's Show
on Calendar button is still gone, since an application opens its own page
now; a link to the Calendar from that page is not built.

**The Calendar** (`(seeker)/calendar/`) shows every application's dates
(KAN-429): the student's own **Apply By** for a job not applied to yet
(`job_applications.apply_by`, set on its page's headline; it
saves on a pick and says so in a toast whose Undo puts the day before
back, KAN-818), the
posting's **Closes** date where it publishes one (`closes_at`: company
jobs; most scraped postings have none), **Applied**, and the tracker's
events, **Assessment** (its own kind now, not folded into a deadline),
**Interview**, **Offer**, **Rejection** and **Follow-Up**. Apply By and
Closes stop showing once the job is applied to. Saved dates are left out
on purpose: a student who saves 40 jobs would get 40 entries. Each kind
wears its stage's colour and its own glyph (`KIND_STAGE` and `KIND_ICON`
in `stage-colors.ts`, which Home's Up Next, the timeline and Interviews &
Dates draw with too). `?view=` picks
Month, Week or Agenda (two weeks), `?date=` anchors it on a bare day, and
`?app=` opens the application in a detail panel (`applications/detail-panel.tsx`,
now the Calendar's alone), with a way across to its own page.
Without `?date=` it opens on the viewer's today, which the server cannot
know, so the views render in the browser behind a placeholder
(`calendar-view.tsx`, `useHydrated`): the toolbar and a month's grid as
bars, its cells white so it reads on the grey ground (KAN-561). They read the view and the day from
the page's query themselves (`useCalendarQuery` in `view-switch.tsx`), and
the view switch, the arrows, Today and a day's number move it in place.

**Create Event** (KAN-429, `applications/create-event.tsx`) is the
toolbar's last control, the page's one filled button, as Google Calendar's
Create: the same dialog as an application's timeline opens, with an
Application to choose first, opening on
today when today is on screen, else the span's first day. **It is wide,
not tall**, as Google Calendar's editor: 672px (`sm:max-w-2xl`), the
title first, Application (picked in Choose Application, the Tracker's rows
from `applications/pick-application.tsx`, as a step of this same dialog:
from the Calendar it opens on that step, a pick goes to the form, Change
comes back with a Back arrow, and the form keeps what was typed; never a
dropdown, never a dialog over this one) beside Type
(each kind in its glyph and colour), Date (WorkIt's calendar), Start and
End (quarter hours, the End list naming each length, an hour after the
start until picked) on one row, All Day under them, then the link and a
two-line note, about 600px in all; no control is the browser's own
(`docs/design.md`, Components); it scrolls inside
itself on a shorter window. In the stock 384px dialog, one field a row
ran past the foot of a 900px window. Until then the
only way in was an application's page, so a student on the Calendar could
not add to it or tell where its entries came from. The card's second line
says who made an event ("Added by you", "From an email"), and its note
sits under "Your Note" or "From the Email", never as a bare grey box.

**What the Calendar holds, by where it comes from** (KAN-429):

- The tracker's own dates: Applied (the day it went in), Apply By (the
  student's own date) and Application Closes (the posting's), the last
  two only while the job is not applied to. Always all day.
- Events the student adds on an application's page: an interview, an
  assessment, an offer, a rejection or a follow-up, each at a time (with
  an optional end) or on a day, with an optional note and meeting link.
- Emails filed onto an application (`source` gmail). **Only the ones that
  name a date or an outcome show**: an interview or an assessment at the
  time it names, and an offer or a rejection all day on the day it came.
  A confirmation or an update (`emailKind` confirmation or other) is a
  record, not a date, so it stays on the application's timeline and off
  the Calendar (`onCalendar` in `entries.ts`): it sat on the grid at the
  minute it arrived, as if it were a meeting, beside the Applied entry it
  repeats.

**An entry opens its own card, not the timeline** (`event-card.tsx`), as
Google Calendar's event card, **in one layout for every kind**: the glyph
and the title; a line saying what it is (the kind, "· From an email" for
an email, and for the tracker's own dates what the date means: "Application
sent", "Your own day to apply by", "The posting stops taking
applications", since "Applied" and a day alone said nothing); then When
(a range, a closing cut-off or All Day, and for Apply By and Closes how
far off, "In 3 days"), Application, Resume (the one an Applied entry went
out with), Meeting and the note, each only where the entry has it; then
View Application, a real link to `?app=` since the panel is drawn on the
server. A note longer than about six lines scrolls in its own box. Each
entry opened the panel straight away until then, so a bare closing day
and an interview with a note showed the same timeline.

**The card sits beside its entry and never leaves the window**: to the
right, or the left where the right has no room, its top level with the
entry's, moved up only as far as it must (`align: "shift"`), at least 16px
from the window's edge, and no taller than the window (it scrolls inside
then). base-ui's default flips the alignment instead, so a tall card that
did not fit below ended level with the entry's foot, well above it, and
its default boundary is the grid's scroll box, not the window. Checked on
2026-10-28 by opening every entry at 1024 × 768, 1440 × 640 and a 375px
phone: none left the window.

**The page is the screen under the bar and never scrolls** (KAN-429), as
Google Calendar's is: `h-[calc(100svh-4rem)]`, no visible heading (an
`sr-only` one; the toolbar's span title says where you are), the toolbar on
top and the view taking every pixel under it. A window under 32rem tall
lets the page scroll rather than crush the grid.

The layout (KAN-429), after Google Calendar: **one toolbar**, the span's
title at the left, then the **Type** filter (a `FieldFacet` dropdown, as on
every page with filters: each kind in its glyph and colour with how many
fall in the span on screen, a cross to clear it; this visit's own state),
Today, the arrows, **Week / Month / Agenda** and Create Event; then the
view, the full width of the page. **Below `@3xl/main` the toolbar is two
rows** (KAN-578): the title with Today and the arrows, then the view
switch, Type and Create Event as a plus. It wrapped to four rows on a
phone, about 170px of an 812px screen; it is 80px now. **A Month or Week
with nothing in its span says so** in one line under the toolbar
("Nothing in this month. Use Create Event to add a date."; with Type
picked, "Nothing of the picked types…"); the Agenda keeps its own empty
state. An Upcoming list beside
it (the next two weeks of what was due) was tried and taken out: the grid
itself says what is next, and it narrowed the week.

- **No Day view** (dropped after a draft, KAN-429): a search's entries are
  points in a week, not a day's schedule, so one day's grid was mostly empty
  hours. An old `?view=day` opens the default view.
- **Week is a time grid** (`time-grid.tsx`): a header of days, an
  **all-day row** for what has no time of its own (folded to two a day and
  "+N more", with one toggle under All Day that opens the whole row, as
  Google's does: five all-day entries on one day pushed the morning off the
  grid),
  and 24 hours at 48px an hour that scroll inside the box, which fills the
  page's height (the header and all-day row stay put), and open at 8 AM,
  or an hour before the day's first event. A timed event is a block from
  `at` to `endsAt` (`application_events.ends_at`, Create Event's End field), an
  hour long without one, in its kind's tint with its stage's bar;
  overlapping events sit side by side (`layout`). A red line marks now on
  today's column. They were a list a day with no hours, which hid when
  things were. **Below `@3xl/main` it shows three days** from the day in
  view (KAN-578), and its arrows move three days: seven columns were about
  55px at a 768px window, and a block read "B 1". The All Day toggle and
  "+N more" are 24px targets.
- **What is timed** is one rule, `isTimed` in `entries.ts`: an entry with a
  time of its own, except Applied (its instant is only when the button was
  clicked), Apply By (a day) and Closes (a deadline, not an appointment),
  which go in the all-day row, Closes with its cut-off in its label.
- **Month is one ruled table**: white days on hairlines (1px gaps over
  `--color-border-subtle`), weekday names in a grey band, other months' days
  grey with faint numbers, today's number in a brand disc. As Google draws
  it, an all-day entry is a filled bar in its stage tint with its kind's
  glyph, and a timed one a dot in its colour with its time and the company,
  unfilled. **The weeks share the page's height** (`gridTemplateRows`, five
  or six rows), so a day shows as many entries as its row has room for
  (`useFit`, from the grid's measured height) and folds the rest into "+N
  more"; a short window shows fewer a day, never a scrollbar. A date or "+N
  more" opens the week that holds it. Rows were 112px at least, so a month ran past the
  fold. **Below `@3xl/main` a day has room for dots only** (KAN-578), so
  each day is one button the size of its cell, an entry a dot, and a tap
  opens **the day's sheet** (`day-sheet.tsx`, from the screen's foot): the
  day's entries as the Agenda lists them, each opening its card, and Open
  Week. A key under the grid names each kind the month shows. The dots
  were all there was, so colour was the only information.
- **Agenda** scrolls inside the page's height too.
- **The sample week** (`demo.ts`): `/calendar?demo=1`, in local
  development only, adds a spread of made-up entries to the current week
  (overlaps, a chain of three, a 15-minute call, a 90-minute interview, a
  7 AM start, a stacked all-day day, every kind, a few with a note or a
  meeting link, a rejection filed from an email with a long note), each on a real application so its card's View
  Application opens a real panel. Nothing is written, every
  Calendar link keeps the switch, and production ignores it. Use it to
  judge a layout change against a busy week.
- It replaced a wall of separate grey rounded tiles, lavender company-only
  chips, a key of tiny dots under the grid, and a view switch in the page's
  header.

A
link into the Calendar from anywhere else goes through `DayLink` in
`(seeker)/local-time.tsx`, which picks the viewer's local day the way
`<When>` picks their words.

## My Profile (gone since 2026-12-19)

**There is no My Profile page.** It was the student as an employer sees
them (KAN-550): an identity card (the photo, the name, the headline, the
home location, the school), Contact & Links, Job Preferences, Top Skills
and three link cards. Both it and Home felt half made, so the user had
them merged (2026-12-19). Where each part went:

- **The identity card and Contact & Links' values** are Home's profile
  card, at the top of its right rail (`home/rail.tsx`; Seeker Home,
  above). Its Edit Profile opens Settings' Personal Details.
- **Contact & Links' editor** is Settings' Personal Details, the card
  under the photo, name and headline (Settings, below). It was edited
  only on My Profile, and Auto Apply, the extension and the resume header
  read it, so it moved before the page went.
- **Job Preferences** gave way to the Jobs page's saved filters
  (KAN-1104). **Top Skills** and the three link cards went: Home is for
  the search, and the rail already links to each place.
- **`/profile` forwards to Home**, and `/profile#writing-samples`, which
  extension versions before KAN-550 open, to Writing Samples in
  Settings' Files & Sign-Up, with a full load (`(seeker)/profile/page.tsx`, a client page:
  a hash never reaches the server). The sidebar's Profile row, its bar
  title and its Back link went with it.
- **Its cache went too** (`profile-cache.tsx`, `getProfilePage`): Home
  reads on the server.

**What left on KAN-550:** the work authorization and self-identification
answers, Application Answers, the Transcript and Writing Samples moved to
Application Info (in Settings since 2026-12-21, below), since only the autofiller and
the student's Claude read them; they made My Profile a long form the
student scrolled past to find their own name and links.

**Resumes moved
out on 2026-10-18**: the Resume card (the uploads and their dropzone) became
the Resumes view's Your Resumes card (below), beside the base resumes,
which then shared its limit of 5. With one limit split across two pages,
each page's "n of 5" and star depended on a list the other page held. The Application
Settings section, an "Autofill Applications" switch that saved nothing,
went the same day; the extension's own popup runs autofill.

**Resume facts are not edited in Settings or on Resumes** (KAN-211). The
parsed-JSON editor (a review dialog after upload, and Work Experience and
Skills cards editing the primary resume's `parsed_json`) is gone, so the
experience bank is the only place to edit resume facts. KAN-240 dropped
`parsed_json` itself. Do not bring back an editor of an upload's facts: two
places to edit the same facts drift apart, and the bank is what built
resumes read.

**Profile photo upload is wired** in Settings' Personal Details (KAN-326),
where it moved from My Profile before the page went. Its button opens a file picker restricted to JPEG/PNG/WebP; the file is checked against
`avatar-rules.ts`, previewed immediately, and sent through `uploadAvatar`,
rolling back on failure. The API re-encodes it to a 512px WebP and returns a
signed URL valid for an hour — so it is fetched per page load, never stored.
`docs/avatar.md` (repo root) owns the formats, limits and why. The seeker bar
fetches it per render (`(seeker)/account-status.tsx`); the company bar still
shows initials.

## Application Info (Settings, `/settings/<part>`, KAN-550)

Everything the extension and the student's Claude fill into a form that is
not on a resume. **It is in Settings since 2026-12-21** (the user's call,
`settings/application-info/sections.ts` says why): its five parts are
Settings sections, under an "Application Info" group name in Settings'
menu after Settings' own five (`MENU` in `settings/settings-nav.tsx`; the
name shows from `sm` up, since a phone's row has no room), and the
modal's title names the open part. Settings draws the parts in one block
(`application-info.tsx`) in its scroller, beside its own sections. It was
a tab of Auto Apply from 2026-11-23 (the top bar read "Auto Apply"), and
before that a page reached from My Profile.

**It works as Settings does** (2026-11-24): a menu beside one part at a
time, the shared side menu (`components/side-nav.tsx`), a glyph and a
label per part at body size. The parts are Work Authorization,
Self-Identification, Application Answers, Answer Bank (W11, its own
section below, with Answers From the WorkIt App under it) and Files &
Sign-Up, each at `/settings/<part>` (`settings/[part]/page.tsx`). A
click in the menu switches the part in place, with no read, and one
history entry stands for the modal. **The old addresses forward**:
`/auto-apply/info/<part>` and the cards that had pages of their own go to
their Settings section on the server, and the bare `/auto-apply/info`
forwards by its hash in the browser, with a full load so Settings opens
over Home and its close goes there.

**Each card is an open form**: every answer is a picker or a field, with
Settings' Save row under them (`save-row.tsx`). Save is off until
something changes; then Discard shows beside it and puts the saved answers
back; a save says "Your answers are saved." in a toast. The row stays at
the foot of the screen while its card runs past it, which Application
Answers does. The cards read first with a pencil until then: a student
comes here to change an answer, so the pencil was one more click on every
visit. Nothing saves on a pick, since these answers go into real
applications. **Self-Identification stays closed until Show** (KAN-550),
the one card that does not open with its page. School Year, which WorkIt
works out, is facts under Application Answers' fields.

**Unsaved changes are guarded by Settings' own guard**
(`settings/unsaved-changes.tsx`). A move to another part or section loses
nothing, since every one stays mounted. Closing the modal with something
unsaved, or a link in it that leaves Settings (Answer Bank's Open Written
Answers), asks "Discard Your Changes?" in the bar at the modal's foot,
with Keep Editing and Discard Changes; Escape keeps editing. A reload or
a closed tab gets the browser's warning. Until 2026-12-21 Application Info
had a guard of its own, which also opened the part the changes were on
before it asked; the modal's bar does not.

**Files & Sign-Up holds Transcript, Writing Samples and Workday Sign-Up**:
each is about 150px tall, and a page each was a card over an empty screen.
Their old addresses forward here, and so does `/auto-apply/info#writing-
samples`, which the WorkIt Autofiller opens (to `/settings/files#writing-samples`).

**Each card opens with the same head** (`card-head.tsx`, 2026-11-23): the
card's glyph on the option row's grey tile (`GLYPH_TILE`,
`ui/option-row.tsx`), then the title over the description and the answered
count, with the card's glyph buttons at the right. Everything under the
head starts at the title's left edge, so a card has one edge of text. The
cards were a title and grey text alone, which the user found boring and
hard to tell apart. Transcript, Writing Samples and Answer Bank keep the
head while they hold nothing and show a bordered button in the body
(Upload Transcript, Add Writing Sample, Add Answer), as Workday Sign-Up
does; from 2026-11-11
a centred empty state stood in each card's place, a second look.

**The structure changed three times in two weeks**, and the rule that
settles it is in `sections.ts`: an open form gets a page; a card that
reads first can share one. Six cards down one page (until 2026-11-11, and
again for a day on 2026-11-23) fits cards that read first; six pages of
read-first cards left each page mostly empty. On a phone the menu is a row that
scrolls sideways above the part. It has had no Back at its head since it
became a tab (2026-11-23); from KAN-822 its head was the app's `BackLink`
("Back to Auto Apply", or "Back to Profile"). Each part's glyph is its own, drawn nowhere else (a stamp, a framed
person, a speech bubble, a scroll, a pen nib, a key); the first set
borrowed the Tracker's checklist, Tailored's pencil and the Student
backpack. Each card's actions (Edit, Show Answers, Replace, Add, Remove)
are glyphs with their word in a tooltip (`SectionAction`), in
Experiences' heading action's 32px round look.
**A fact reads its value first** (2026-11-11, `(seeker)/field-styles.ts`):
its name small and grey, its answer in ink under it, a missing one a faint
dash, with no glyph per field (14 named what the labels said, and each
16px label outweighed its answer); Application Answers' groups are 13px
semibold names over their facts, School Year among them, its source and
any gap in one note line. Every answers card says how many are answered
under its description. A part with nothing yet (Transcript, Writing
Samples) is the app's empty state with a bordered action; Workday
Sign-Up's Set Up in the Extension is a bordered button in its body, since
it opens the extension's page. The parts are at most 48rem wide, and the
page's one line ("Only you can see these") sits under the menu, once. Workday Sign-Up's Set Up
opens the extension's own page for one Workday email and password, which
stay in that browser; it sat in Settings' Sign-In & Security until KAN-571,
among the sign-ins to WorkIt itself. The answer bank and the experience
bank (for School Year) are read on the server by the parts that need them; a failed answer-bank read shows one notice, a failed
experience-bank read leaves School Year unknown. Transcript and Writing
Samples read their own, each over a skeleton line until it lands, so
nothing below moves (KAN-561). The page has its own `loading.tsx`, and Up
Next's sits in the `(queue)` route group, so it never stands in for this
page or Written Answers on the way in. The layout reads nothing, so the
menu stays live while a part loads.

**Work Authorization and Voluntary Self-Identification (KAN-269)** are two
cards drawn by one component (`application-questions.tsx`), the questions
most applications ask, with the student's answers: work authorization,
sponsorship, which onboarding's Authorization page asks, and citizenship
and visa status and clearance, asked only here since 2026-11-16; then gender, Hispanic or Latino, race, veteran and
disability, which the extension asks on the first form that does
(KAN-387), and the EEO extras. They were one Application Questions section
on My Profile until KAN-550. Each card's Save sends only its own changed
answers.

- **Self-identification is closed while reading** (`concealed`, KAN-550):
  "5 of 8 answered. Hidden so they stay private on a shared screen.", with
  Show Answers (and Hide Answers) beside Edit. Edit opens the pickers
  either way. On My Profile these answers showed in plain view on a page
  students open often and share on a screen.

- **U.S. Citizen as the citizenship answer puts "U.S. Citizen" on every
  resume header** (PDF, Word and LaTeX), first on the contact line.
  A separate check box for it in Contact & Links was built and removed
  on 2026-10-21: it asked the same question twice.
- **The same two modes as Contact & Links.** Reading, each question is its
  answer's label or "Not answered" in grey, and a card with no answers is
  one "Not answered" line (KAN-568). Each question's glyph is grey
  (`ink-meta`), since it only informs (`docs/design.md`, the icon colour
  rule). Edit turns every answer into a
  picker (`ui/select-field.tsx`) in place, the first one focused, each over
  the question as forms word it, with Cancel and Save; "Not Answered" in a
  picker clears that answer. Escape cancels, but Escape in a picker's open
  list closes the list alone: the list is portalled outside the form, and
  only a key from the form's own fields cancels.
- **Pickers, not onboarding's tiles**: nine questions of up to seven large
  tiles made a screen-long form on a page of settings.
- **Two screens edit these answers, safely.** Onboarding asks them once;
  this section is where they change after. Both read one question list
  (`lib/autofill-answers.ts`) and save through one server action
  (`lib/autofill-answers-actions.ts`), and the API merges only the answers
  sent, so neither screen erases what the other saved.
- **Shown only once loaded.** A failed read of the answer bank shows the
  failed read's card with Try Again (`LoadFailed`, KAN-819) in place of the
  cards, never "Not answered" lines that would pass for real answers.
- **Save sends what changed since Edit was clicked**, compared with the
  answers the edit started from, never the latest ones: a return visit
  shows the cached answers and refetches, and a refetch landing mid-edit
  made another tab's newer answers look changed, so Save wrote the cached
  ones back over them (review, 2026-10-20).

**Application Answers (KAN-369)** is the card after the two question
cards, edited the same way (Edit at the top right; Cancel and Save under
the fields; Escape cancels; Save sends only what changed). Its groups:
Availability (on-site, full time), Start Window (earliest start, latest end,
the next six terms as chips), Relocation (willing, places ranked best first
as numbered chips, where they'll live), Address (street and ZIP; city and
state are the profile's location), Languages (English shown as a suggestion
until saved), Age and Pay (18 or older; expected dollars an hour, typed by
the student and never guessed; whether a posted range is fine), More About
You (kinds of work as chips; an X profile; the countries they are a citizen
of), Communities (chips, with
None of These and I Don't Wish to Answer, each standing alone) and Screener
Facts, one card with Yes and No each and a None of
These Apply button that answers only the unanswered ones; a Yes on a list
question asks which companies. School Year (class year, back to school after
the internship) is worked out from the latest education entry's end month
(`lib/school-year.ts`) and only shown, with "From your education: ...".
Reading, each group is its heading (a grey glyph) over its facts, **each
fact a label in 12px meta grey over its value in body ink** (KAN-568): on
one line, in two greys a point apart, a label and its value read as one
phrase. A group with no fact answered is one "Not answered" line, not one
per fact, which put it on the card more than 15 times. The
same controls are `components/answer-fields.tsx`, shared with onboarding.
(`lib/school-year.ts`) and only shown, with "From your education: ...". The
same controls are `components/answer-fields.tsx`, shared with onboarding,
which draws them at their `lg` size (KAN-572).
Voluntary Self-Identification also lists the EEO extras (sexual orientation,
transgender, pronouns), each with a decline answer; onboarding skips them
with the other self-identification, and the extension never asks them.

**Answer Bank (W11, 2026-11-24)** (`answer-bank.tsx`,
`lib/answer-bank-actions.ts`, `lib/answer-bank.ts`) is the student's
Answer bank: one answer to each one-off question a form asks, which the
extension and WorkIt Auto Apply fill into every later form that asks it.
It is the one screen for it on the website, and WorkIt Auto Apply's window
has the same design (`apply-agent/window/src/answers.tsx`): a change to one
goes into the other.

- **Its own part, between Application Answers and Files & Sign-Up**, drawn
  with the others in the layout and kept mounted (`layout.tsx`), with the
  one card head (`card-head.tsx`): with no answer yet it keeps the head and
  shows Add Answer in the body, never an empty state in the card's place.
- **Read once, changed in place.** The card reads the whole bank (`GET
  .../answer-bank`) once, as Application Info loads, and each change is one `PATCH
  .../answer-bank`; the list changes from its reply, never by reading the
  bank again. A draft waiting for review shows Needs Review and comes
  first.
- **Edit, Add, Reviewed and Remove.** Edit opens the answer's box in its
  row, and Add a Question and an Answer box above the list, each with
  Cancel and Save; Escape cancels. A list answer (the options picked) is
  edited as text, the options separated by semicolons, and an empty one is
  "None of these". Reviewed takes a draft's flag off, its answer unchanged.
  Remove deletes at once and its toast offers Undo, which saves the answer
  back, as Writing Samples does.
- **WorkIt's rule decides what enters.** A save it keeps out (a follow-up,
  an answer about one company) says the rule's reason under the box and
  keeps the text.
- **An open box with a change counts as unsaved** (`useUnsavedChanges` and
  `data-unsaved`), here and in Answers From the WorkIt App and the style
  card, so leaving Application Info asks first, as the forms do.

**Written Answers (2026-11-27)** (`written-answers-link.tsx`) is the
Answer Bank part's last card: the door to Written Answers, the Chrome
extension's essays, always there (Up Next's notice leads there only while
a question waits). Its glyph is the extension's puzzle piece, as the
page's line is. It says "Read or remove": the page's saved answers have
Remove with Undo and no edit.

**Answers From the WorkIt App (W11, 2026-11-27)** (`app-answers.tsx`,
`lib/app-answers-actions.ts`, `lib/app-answers.ts`) is the second card of
the Answer Bank part: what WorkIt Auto Apply's Needs You kept in the
student's Fill engine profile on WorkIt (`fill_profile`), which the
extension and the app fill into every later form. The rule it keeps: every
answer WorkIt stores has a page where the student sees and edits it.

- **Two kinds of row, one list.** A Needs You answer by the form's
  question (an empty one, a Skip, reads Skipped), then each fact the Fill
  engine read from an answer, by its key in words ("Willing to travel").
  The API lists only what fills forms (`GET /apply-app/answered`): a fact
  a WorkIt field holds is left out, since that field wins and is edited
  where it shows. Since 2026-11-27 such a fact rarely lands here: a Needs
  You answer that fits one of the website's fields (an Application
  answer, the phone, a link) is saved in that field, so it shows there.
- **Read once, changed in place**, as the Answer Bank: Edit keeps the
  value's kind (a list one item a line, a number, Yes or No picked on
  chips), and Remove takes it out at once with Undo, so the next form asks
  again. Both go through the app's own `PATCH /apply-app/profile`.
- **Shown only once it holds something**: a student who never ran the app
  has nothing in it, and a card with nothing to show or do is noise. It
  is the one card here with no empty state; a failed read still shows.
  The app's window shows the same answers with the same Edit and Remove
  (`apply-agent/window/src/profile.tsx`).

**Writing Samples (KAN-384, KAN-387)** is the last card
(`writing-samples.tsx`, at `#writing-samples`): up to three
pieces of the student's own writing (a class essay, a cover letter), so the
answers written for them read the way they write: WorkIt Auto Apply's essays
read them through WorkIt's AI, and the student's own Claude builds a style
card from them through the connector. Optional. The card promises only that
the student's name and contact details are hidden before an AI reads them
(2026-11-26, the team's call); it said only their Claude reads them until
then. Student-facing copy names no Claude.

- **Asked for once, after the first written batch.** The extension's panel
  asks, with Add Samples and Skip, once the first batch's answers from the
  student's Claude have all landed, and only when the student has none;
  Add Samples opens `/auto-apply/info#writing-samples`, which opens Add at
  once (`/profile#writing-samples` before KAN-550, still forwarded).
- **Add, in place.** Add (the section's action, gone at three) opens a text
  box with Cancel and Save; Escape cancels. The API refuses an empty one or
  one over 10,000 characters, with its reason under the box.
- **Each sample is its first three lines, with Remove**, in rows ruled
  apart inside the card, not a bordered box each (KAN-821: a card holds no
  second card). A sample is
  replaced by removing it and adding the new one: changing a sample drops
  the style card either way, and Claude builds a new one next time.
  Remove deletes at once; its toast's Undo adds the same text again, last.
- **The style card is under the samples, while there are any**
  (`style-card.tsx`, W11): the short description of how the student writes
  that every answer their Claude writes and every essay WorkIt Auto Apply
  writes follows. Their Claude builds it from the samples; here the
  student reads it, writes it in their own words (`PUT
  /applicants/{id}/style-card`) or deletes it with Undo. A change to the
  samples clears it on the server and on the card. With no samples it is
  not drawn: the API refuses a card that describes no writing.

**The Transcript (KAN-369)** is a card: one file, PDF or DOCX, uploaded,
replaced or removed there (a plain row in the card, not a box of its own,
KAN-821), which the autofiller attaches to a form's
transcript upload. Remove drops the file from the card and shows a toast
with Undo; the file is deleted only once the toast closes (KAN-562).

## Experiences and Resumes & Letters

Two sidebar rows since KAN-766: **Experiences** (`/experiences`, the
experience bank) and **Resumes & Letters**, one page with two tabs, **Resumes**
(`/resumes`, the row's link) and **Cover Letters** (`/cover-letters`).
Experiences comes first, as the source every resume, match and written
answer reads; Resumes & Letters holds what is made from it. **It was
Documents until 2026-12-25** (the user's call), and notes from before then
still call it that: a transcript is a document too, and it is uploaded in
Settings (Files & Sign-Up), so the name sent students to the wrong place.
Never "CLs", a recruiter's short form. "Resumes & Cover Letters" is cut
short on the 88px rail, whose tiles hold two lines. Both pages draw one
header (`resumes/header.tsx`): on Resumes & Letters a row of tabs (`ui/tabs.tsx`,
`TabLinks`), Resumes then Cover Letters, over the view's search on
the left and its actions on the right; on Experiences the search and its
primary action, Fill With Scout, while it is offered (off since KAN-732,
`FILL_WITH_SCOUT_LIVE`). On a phone the search takes its own line. The
row of tabs has no hairline under it (2026-12-25, the user's call): a rule
between the tabs and the search cut the page's top in two. The
title is in the top bar: "Resumes & Letters" on both tabs (and in the resume
editor under `/resumes`), "Experiences" on the bank. The tabs are plain
links between routes, since each reads its own data on the server; the
Resumes & Letters row is lit on both tabs (`also` in `shared-ui/shell.tsx`).
**History:** they were two pages and two rows, Experience Bank and My
Resumes, each with a button pointing at the other, until KAN-249 made them
one row, Resumes & Experiences, with a switcher between two views. KAN-766
split them again: Experiences is the source, not a kind of document, the
switcher (for two looks of the same content) sat where a tab should, and
cover letters needed a home beside the resumes. **Cover Letters**
(`cover-letters/cover-letters.tsx`, step 1 of `docs/cover_letters.md`)
lists every cover letter WorkIt wrote as a written answer or WorkIt for
Mac sent. **Since 2026-12-25 it is the Resumes tab's table** (`ResumeList`)
with Name ("<company> Cover Letter"), Target Job, Type and Date Modified,
under a search over the name and the job and a sort kept in the address
(`?sort=`). A row opens **the letter's own page** (`/cover-letters/<job_id>?letter=<name>`,
`[jobId]/page.tsx`): Back, the name, and the letter on the editor's desk
with its zoom. The query names the question because a form can ask for two
letters; an address whose question is gone shows the job's newest letter,
since a saved letter becomes the sent one, under another key, once the
student submits. **Download** (`letter-title.tsx`) is the page's one filled
button and saves a PDF the API makes: the letter under the student's name and
contact line, as the letters both Auto Apply apps send are headed. The page
shows the words alone, so the heading is only in the file. The button says
"Making PDF…" and takes no second click; characters the font lacks wait for
Download Anyway, as a resume's do. **It holds only what works today**: Upload,
Rename and Delete wait for the API, and with them the select boxes and
the ⋮ column (`ResumeList`'s `actions={false}`), which would hold nothing;
the Type filter and Group By wait for a second type. Until then it had
columns of its own (Job, Status, Date Written, Copy), a search over the
letter's text and a dialog with Copy and Open Application; the user took
all of those out in the design's review. With none it says "No Cover Letters
Yet". **The whole design is drawn at
`/cover-letters/mock`** (a 404 in any build but `next dev`, and no sign-in
needed: its page is in `app/(mock)/`, whose layout draws the seeker's frame
and reads no session; its parts are in `(seeker)/cover-letters/mock/`;
`?empty` shows the empty state): made-up letters, with no API call and
nothing saved. **It is the Resumes tab's table** (`ResumeList`, 2026-12-25,
the user's call): a select box, Name, Target Job, Type, Date Modified and ⋮,
with the same toolbar, group setting and bar for picked rows. One list holds
every letter. A letter written for a job is "<company> Cover Letter" and its
type is Tailored, as a resume made for one job is; an upload is named by
its file and has no target job. **Two types, no Pasted** (the user's
question, 2026-12-25): how a letter's text came in is nothing a student
sorts by, and WorkIt can't always tell. **Its one button is Upload Cover
Letter**, not Generate as on Resumes (the user's call, the same day):
nothing writes a letter from this page yet, and a button never promises
what it can't do. ⋮ holds Open, Rename, Download
and Delete, for every letter, and nothing copies its text (the user's call);
Delete says so when an application not sent yet would lose its letter. The first design had its own columns
(the company's logo and name, Status, a Copy button on each row), and the
user found no reason for two tables on one page to differ. **The search
reads the name and the target job, as Resumes' does** (2026-12-25, the
user's call), never the letter's text or the applications an upload went
with: neither shows in a row, so a row stayed with no visible reason. The type and the order are the
address's (`?type=`, `?sort=`), so Back and a reload keep them, and the
search's words are the page's own, as on Resumes. **A click opens
the letter's own page** (`/cover-letters/mock/[letterId]`, 2026-12-25, the
user's call), laid out as the resume editor's: Back, the name, renamed in
place, and Download, with nothing after it; then the editor's desk, its bar
holding the zoom, and the letter on it as a letter-size page. **What the
editor leaves out on purpose stays out here** (the user's catch, the same
day): the list deletes a letter and shows its target job and date, and the
Application Tracker holds the application and its status. The first version
copied an upload's page and added to it: the date, a trash, the job with its
status and Open Application, and the applications an upload was Used For.
**Compare a new document page with the editor, not with an upload's page.** A
Word file says "This File Can't Be Shown Here", as a resume's does. The
letter opened in a panel beside the list before that, which hid two of the
table's columns, and in a dialog under 1024px. The two pages share one set
of letters (`letters-store.tsx`), so a rename on one shows on the other
until a reload. The resume pages' own parts draw it: `TitleName`
(`resume-title.tsx`), the desk (`slim-bar.ts`) and `Zoom`. The real tab and
the mock draw one row and one paper (`letter-row.tsx`, `letter-paper.tsx`).
When the real tab has the rest of this design, delete the mock.

## Experiences (`/experiences`)

`(seeker)/experiences` (KAN-206). The experience bank is where resume facts are
kept, once (`GLOSSARY.md`), and the only place they are edited: the
Resumes view keeps the uploads, and its upload note links here.

**Layout, top to bottom** (the design review of 2026-12-03, which the user
picked from three layouts tried in the page): one toolbar, as every page
table's (`docs/design.md`), held at the top while the cards scroll under
it (the Jobs page's `FeedHeader`): the search with **Add Experience** at
its right (a menu of the sections and Add a Section, each opening what
that card's + opens; Fill With Scout beside it while it is offered), and
Clear beside the search while it narrows the page. **It has no filter row
since 2026-12-21** (KAN-1129, the user's call): the **resume filter** (All
Experiences, or one resume: a dropdown with a search, as the Tracker's
Company dropdown), Open Resume and Clear were its row, and the page now
shows All Experiences only (`docs/bank_by_resume.md`). Under it, 16px
below its hairline, the **side menu** (Settings' and Application Info's)
with every section and its count, held beside the cards and lit on the one
in view; then the section cards and Skills. The menu and the first card
start level, 16px under the line, as far as the search stands over it:
with no room, the stuck menu sat on the line (the user's catch).
**The menu is drawn as the page's contents** (`SideNav`'s `track` look,
KAN-1129): a 2px grey track down its left edge, the cards' timeline line,
and a brand mark on it beside the section in view, which glides along the
track as the page scrolls or a click jumps; a grey fill glides under the
pointer and the keyboard's focus. The lit section is ink and semibold
with a brand glyph and no fill, and an empty section (0) is a step
lighter. The track draws down and the items rise in turn as the page
opens. **The track's ends meet the mark's**: it stops 8px short of the
list's top and foot, as the mark stops short of its item, so with the
first or last section lit no grey runs past the mark (the user's catch,
2026-12-21: edge to edge, 8px showed above it and 12px below). It had the brand tint on the lit item, as Settings does: beside
the app's sidebar, lit the same way, the page showed two menus with two
lavender blocks, the strongest shapes on it (the user found it ugly,
2026-12-21). Settings and Application Info keep the tint.
Only the cards scroll. Where the page is narrower than `@4xl/main`, the
toolbar scrolls away and the section nav (KAN-349) takes the menu's
place: a row of links, one per card with its count (a muted 0 for an
empty one, KAN-814), held at the top while the cards scroll under it; on
a phone Add Experience wraps under the search. A click on a
section glides to its card and the card in view is lit, so a long bank is
one click from end to end. An entry's editor names the other built
resumes a save changes too (KAN-363), as plain names since the filter
went (each was a link that showed that resume here). While the bank loads, `experiences/loading.tsx` draws this layout as
bars (KAN-561): the one-row toolbar, the menu on its track, the row of
section links on a phone, and two cards as timelines (Education's rows
with a degree line, Work Experience's with a bullet), each bar in its
line's box, so the page lands with nothing moving (measured against the
page at 1440px and 375px, 2026-12-21). A change to this layout changes
the skeleton in the same change: it kept the filter's bar, solid menu
blocks and plain rows for a day after the page lost them (the user's
catch). The page is the filled-out bank itself.
**It replaced three bands of tools** (the review's findings, ranked):
the search alone on a row, a full-width Showing card that opened a dialog
of radio cards (three presses to a pick), and a row of section links that
hid Certifications and Skills past its fade at 1024px, 184px of tools at
1300px before the first card, none in the toolbar shape the Tracker and
Documents share.
The resumes it makes moved out in KAN-249 (Resumes, below). At the foot of
the bank, as settled on 2026-10-13, a student editing entries scrolled past
every section to reach a resume, and the page read as two pages in one.

**The page was `/bank` until KAN-440**; `next.config.ts` redirects it, query
included, so old links and `?import=1` land. The API's route stays `/bank`.

**The page's own icon is a folder with a person** (Phosphor `FolderUser`,
KAN-1164), the student's own file: in the sidebar, WorkIt for Mac's rail and
the editor's Add Experiences. It was `Stack`, which reads as layers in a
design tool.

**Each experience group wears one icon** (`section-icons.tsx`, KAN-440) in
the side menu and the section nav, on its card and in the resume editor's
panel. **It is grey** (the design review of 2026-12-03, the settled rule
of 2026-11-03 at last applied): on a card it is the bare glyph in the
column the rows' chevrons take, so the heading's words and every row's
title start on one edge (`SectionGlyph`); beside a dialog's title it sits
on a grey tile (`SectionMark`). Brand is the lit menu item alone. Until
then the bank was the one page where brand marked structure: lavender
tiles, purple chevrons and bullet dots and 123 purple skill chips, about
14 purple marks in the first screen, so purple read as a page of links
and nothing stood out. The skill chips are Profile's Top Skills pill
(`Badge` `tag` `pill`), so a skill looks the same on both pages.

**One search box** under the card finds an entry by any word in it, a
project's tools and the bullets included, or a skill by its name or group;
every word must match. It opens what it finds, since a word may be in a
bullet, and turns Clear All off, which would still take the rows a search
hides, and hides a card it finds nothing in. **Every section shows, empty
too** (KAN-814): an empty section is a short card, its heading with its +
and pencil and one line on what goes there ("No awards yet. Add
scholarships, honors and prizes."; "No awards on this resume." under a
pick; `emptyLine` and `WHAT_GOES_HERE` in `sections.ts`), and its link in
the section nav shows a muted 0. Its pencil opens its list, which says the
same line. KAN-440 had put every empty group on one quiet line under the
page ("Nothing yet in Awards + Certifications +"), since three "Nothing
here yet" cards pushed Skills off the screen; at the foot, in small grey
type, students missed it, and a short card is little taller than the line.

**Work Experience** is the section's name on every screen (KAN-814): the
section nav, its card and list, the resume editor's Experiences picker,
Scout's intake and onboarding's resume preview (`SECTIONS` in
`sections.ts`). It was "Experience", one letter from the page's name, so
"Experience 14" in the section nav read as a count for the whole page. Its
entries are still a "Job" ("Add Job", "Edit Job"), and a printed resume,
like the editor's Sections outline of it, keeps the heading "Experience"
(`SECTION_LABELS` in `resumes/[resumeId]/model.ts`). Its mark is
buildings (Phosphor `Buildings`, KAN-1164), the places worked at: the desk it
had for a day read as a table, and the path after it as a squiggle at 18px.
**Projects' mark is a cube** (Phosphor `Cube`, KAN-1164), a thing made, for
any major: the rocket before it said launch, among marks that are plain
objects, and crowded at 18px.

**Sections the student names** (KAN-498, `../../docs/custom_sections.md`)
follow Skills (KAN-814), each with a link in the side menu and the section
nav. **A custom section's icon comes from its name** (`customMark` in
`sections.ts`, KAN-1164): a paragraph mark for a Summary, a heart for
Volunteering, the translate glyph for Languages, a palette for Interests and
an open book for Publications, the names Add a Section offers and close ones
("Volunteer Experience", "Hobbies"). Any other name wears three shapes
(`SECTION_ICONS.custom`), never a guess, so names match whole ("Programming
Languages" is not spoken languages), but for a Summary, which is any name
that prints first on a resume (`readsAsSummary`, shared with the editor's
`printedOrder`). The student picks no icon: it never prints, and a pick would
need a column. All wore one bulleted list before, the editor's own Sections
button.
**Add a Section** is the last row of Add Experience's menu, in the held
toolbar, so it is in reach from anywhere on the page: a section of the
student's own is rare, and a button of its own would outweigh every
card's +. It was a text button under the side menu until 2026-12-21,
which the user found hard to find and reach under a long menu. Its card (`custom-sections.tsx`)
takes a name, offers Summary, Volunteering, Languages, Interests and
Publications (each setting the layout it usually takes), and asks how it
prints: **Entries** (title, organization, dates and bullets, no location)
or **Lines** (plain lines, a summary or the languages spoken). It saves into
no upload, then opens the new section to fill. An Entries section
lists rows as any section does; a Lines section shows its lines as plain
text, and its + opens them in the entry editor with only the lines
(`EntryEditor`'s `lines`: no title, place, dates or dots, "Add Line", no
Delete). An Entries section's card works as a fixed card does (KAN-740):
its first three entries, a + and a pencil that opens its list, whose ⋯
holds Rename Section (the list's title becomes a name field), Delete
Section (asked across the list's foot; the entries go with it, off every
resume) and, under one resume, Clear All; its pencil shows while it is
empty too, since the list is where it is renamed or deleted. A Lines
section has no list: its pencil (a + while it has no lines) opens its
lines in the form, "Edit Summary", and its ⋯ keeps Rename Section (the
heading becomes a name field) and Delete Section (asked in a modal). A section shows under the pick that
owns it or shows one of its entries, and the student's own while it is
empty; under All Experiences two of one name (two uploads' Summary) each add
their owner's name. The API's error says when an owner has five or the name
is taken.

**The resume dialog's footer stays put** (`ChooseResume`): its middle scrolls,
since the whole dialog scrolling put Cancel and Show past a short window.

**On the page, a section with dates is a timeline** (KAN-1129,
`experiences/timeline-entry.tsx`): Education, Work Experience, Projects,
Leadership & Activities and a custom section of entries. One grey line runs
down the card through a dot per entry, newest first (the API's order), in
the column under the heading's glyph, so every title starts where the
heading's words do. An entry reads as a career timeline does: the
organization and place, in words alone, the title at 16px with its
badges and the dates at that line's right end, as a printed resume sets
them (under the title with a calendar mark below `@xl/main`; under the
title on a wide card, every row stopped two-thirds across and left the
right side bare, the user's catch, 2026-12-21), a school's degree, a
project's tools as pills (Skills' pill), then the other details
(coursework, honors, a link) and every bullet, whole. **Nothing in a row
folds** (the user's call, 2026-12-21): it had Show More and Show Less, the
first bullet cut to two lines, and a student had to press once per row to
read their own bank. A card still lists its first three rows, then Show
All. To see every section filled, open `/experiences/mock` under `npm run
dev`: the page on a fake bank, where nothing opens or saves. **The dot carries no state**
(KAN-1164, the user's pick, 2026-12-25): every entry, dated or not, draws
one 8px grey dot (`ink-faint`), and an empty section's card draws none. It
had three looks for four days: a grey ring for the past, a brand ring for
Expected and a filled green dot for Present. Empty, outlined, then filled
read as steps not started, active and done, so a finished job looked
unfinished; an application's timeline fills what is done and rings what is
ahead, the reverse; and an entry with no dates wore the past's ring. **The
words say when**: the dates, "Expected", and the green Present badge
(`positive`, the user's pick over the brand's purple) that ends a current
row's dates, "Sep 2026 –" then the badge. **No icon or logo on an entry**
(the user's catch, 2026-12-21): a small grey tile of the section's glyph
stood beside the organization, in the place of a company's logo. WorkIt
holds no logos for a bank's employers and schools, so every row of a
section repeated the mark its heading already shows. A tile of the
company's initials is no answer: it can read as a logo that failed to
load. **Awards and Certifications are tiles**
(`EntryTile`): grey boxes two across from `@2xl/main`, each the title,
who gave it and when, and its first bullet, four to a card before Show All
(three left one tile alone on its row). The line and the dots are the
tracker's (`ui/timeline-rail.tsx`, shared with an application's timeline).
It replaced one row per entry with a chevron, the same in every section,
whose company was the weakest line, whose dates sat at the card's far
edge, and whose bullets all waited behind a press (the design review of
2026-12-21).

**Everywhere else an entry is one row, `EntryRow`** (`bank/entry-row.tsx`,
KAN-440): a section's list (Show All and the pencil), the resume editor's
panel and onboarding's resume preview, so those never drift apart. It
opens closed: the title with its badges and the dates, then the place or a
school's degree, and a project's tools, one italic line under the place, as
the resume prints them under the project's heading (KAN-738). A press opens the other details and the
bullets, which stop at 75 characters a line (a 1440px page ran them past
130). The row Scout is working on stays open. Every entry fully open made a
bank of six entries a long page.

**What a row flags is a badge on its title line** (KAN-740). It had grown
three loose lines of small text in three colours, each from a different
ticket: a purple "3 bullets" that looked like a link, a grey "Other bullets
on [file] Resume #3, [file] Andrew Shi Rogue Fitness Product Designer
Inter… and 3 more" longer than the title, and an amber "No start date yet.
Add it before you Generate a resume." on nine Education rows in ten. Now
the count is gone (the chevron says the row opens), and each gap is an
amber tag with a warning mark after the title ("No Start Date", "No
Company", "No Bullets", `rowGaps`). The badges say it alone (the user's
calls, 2026-11-09): a line under each card's heading, "10 entries are
missing details a resume needs. Add them before you Generate a resume.",
was one more long line, and a "2 Other Versions" button at the row's
right, which listed the resumes whose copy has other bullets, looked out of
place. Both are gone, and so is the editor panel's "Other bullets on …".
**Still open:** a copy with other bullets has no mark on any row; under
All Experiences it shows by picking its resume. `otherVersions`
(`holdings.ts`) still finds them for whatever marks them next.

**Intake lives in Scout's panel** (2026-10-13), where Scout does: the bar's
Scout button or Fill With Scout opens it. **Both are off** (the launcher
since 2026-11-01; Fill With Scout since KAN-732, `FILL_WITH_SCOUT_LIVE` in
`components/scout/live.ts`), so intake has no way in and the page takes no
panel: a panel the editor left open showed intake here with no button to
explain it. The flag brings it all back. On this page the panel shows
intake in place of Scout's job chat (`components/scout/scout-takeover.tsx`)
and widens to 448px (460px of room with its gap). Three bands, top to
bottom: the stage card (the step chips), the chat (with the draft in it,
`draft-preview.tsx`), the composer.

**The resume question comes first, alone** (KAN-249), when the bank is
empty and no draft is kept: Scout's greeting asks "Have a resume?" with
Upload Resume, Use One I Uploaded and Start Without One under it, and no
section or stage card shows until one is picked. **Every answer Scout
offers is a suggestion Chip** (`ui/chip.tsx`, KAN-251), these and the
section chips alike: one size, one look, each with its glyph. The resume
answers were a fill, an outline and a text link of three heights, the last
on a line of its own. Start Without One goes in
the chat as the student's answer, then the first section starts; an import
starts the walk on what the resume left out, as before. Upload Resume
uploads, and the upload fills the bank itself; Use One I Uploaded runs
Import Again on the default upload. A bank with
entries has no stage: the walk opens on its gaps at once, and Scout's
second line asks "Have a resume?" with Upload Resume and Use One I
Uploaded, until the student imports once. With no offer there, as the
first version of KAN-249 had it, a student whose bank held one entry had
no way to import a resume. The first version also asked about the resume
and Education at once, which read as two tasks on one screen.

**The stage card is the one block above the chat, and it only finds the
way** (KAN-249, KAN-257): the current section's name and "Section 1 of 6" over
the step chips (`compact`; a chip still jumps, so there is no Back). The
current chip carries the section's icon. With no section open it reads
"Your Sections" and how many are done. It is lavender
(`--color-stage-card`): white on the panel's white, behind a ring of the
same pale tint, it read as one more line of the chat.
**The draft and its actions live in the chat** (KAN-257), under Scout's
newest line, the way an assistant's answer carries what it made. Once
Scout has a title, it is a white card: the title, the status and the
entry, each line fading in as Scout fills it, and in its foot Skip Section
(or "Leave As Is" on a visit), Edit and Save Entry. There is one, and it
follows Scout's newest line, so it sits by the composer and never goes
stale higher up. Before a title there is nothing to preview, so the same
ways on are suggestion chips under Scout's question: Fill In Myself (the
form, for when Scout cannot answer: the API's "Fill in the card
yourself") and Skip Section. Skip is disabled, not hidden, while Scout
answers or a save runs. The draft, Edit and Skip had been pinned in the
stage card above the chat, where they crowded a card that is for finding
your way and stood apart from the conversation they answer. Before that
(KAN-249), a step bar with its own Back, step line and Skip sat over a
separate draft card with a second Skip, the section named again, a hint
line and a disabled Save Entry: two blocks that read as unrelated, which
left the chat about 300px at 800px tall. A student happy with an entry
looked for "next" near it and found only the step bar's small Skip, which
is why Skip sits with the draft it skips.
**The draft reads from most to least important** (KAN-257): the title;
what the entry is with, in the darker body grey (a school's degree and
GPA, a job's or club's organization, a certification's issuer); when and
where, in the meta grey; then a school's college, coursework and honors,
or a project's tools and its link without its `https://`; then two
bullets of two lines each. Every line under the title had been the same small grey, so a
school's degree read like its coursework, and the dates floated right on
the organization's line, alone at the edge of an empty row for an
import's school, which has none. **Under the title, the status says what
the draft still needs** (`DraftStatus`): "Still needed: Start Date" in the
bank's warning amber, or "Ready to save" in green once Scout has no
questions and nothing is missing, and nothing while Scout asks about
optional facts. It replaced a pulsing dot with "Filling in as you talk",
which said nothing the chat did not, and a row of dashed "Still needed"
chips at the card's foot. The form over the panel shows the same status.
**The page marks what Scout is working on** while the panel is open
(`Intake`'s `onFocus`, `ScoutMarked` in `bank-screen.tsx`): the section card
takes the brand outline, and a visited entry takes a brand tint with a band
of light crossing it (`animate-shimmer`), so it reads as Scout at work on
it. A "With Scout" tag did this until KAN-249 and read as one more line of
the entry; a screen reader still hears it, and reduced motion keeps the
tint still. A new entry gets no row (KAN-257): the outline already says
where Scout is, and a "New Education entry, Filling in as you talk to
Scout" row only repeated it. **When Scout moves to another section** (a
step chip, or a save or Skip moving on), **the page scrolls that section's
top into view** (instantly under reduced motion); within one section, the
next entry Scout visits scrolls only as far as it needs to be seen. The
marked row had scrolled itself to the nearest edge, which landed the page
on a section's foot or middle. Gemini in
Docs and Grammarly mark the text their side panel acts on the same way;
before this, the student could not tell which entry the questions meant. The status's list is
`sections.ts`'s `neededFacts`: only what intake asks about (a school's or
job's dates, a job's or role's organization, a school's degree and field,
bullets) and the title. An optional field such as a school's college never shows; an early
version listed every empty field and asked for "College or Department".
Before the draft has a title the status stays hidden, since the chat's
question is the next step. Edit opens the
full form over the panel, with Back to Chat (Escape goes back too). The
import card opens in the chat's place. A save
reads the bank again, so the page behind updates at once. An empty bank
gets no card of its own (removed in KAN-249): each card's + already says
where to start (with the title's Fill With Scout, while it is offered), and the card only
repeated them. Any other page gets Scout's own
chat back. Intake used to lead the page, with the card in a column beside
the chat; onboarding still shows it that way.

The bands were settled 2026-10-14. The first docked version stacked the
whole form between the chat and the composer and left the chat one line
high. The fix follows Cloudscape's inline versus canvas previews (a summary
card in view, the editable form opened on demand) and Gemini's side panel
in Docs (suggested answers in the chat, not a banner).

- **Live, with an error state.** `page.tsx` reads `GET
  /applicants/{id}/bank` through `src/lib/bank-actions.ts` on the server; if
  that fails it shows "Your Bank Isn't Loading Right Now" and a Try Again
  link, never fixture rows. A failed save or delete shows the API's message
  beside the control and leaves the screen as it was. The Skills dialog is
  the one exception (KAN-388, KAN-816): a move, rename, merge, add or ×
  shows at once and saves behind it, and a failed save puts the list back
  as the bank has it, with the message in the dialog.
- **One card per section, always**, in the fixed order (Education, Work
  Experience, Projects, Leadership & Activities, Awards, Certifications),
  then Skills, then the student's own sections; an empty one is a short
  card (KAN-814, above).
  Entries come back from the API ongoing first, then newest; the screen
  never sorts. After every change it reads the whole bank again, so the
  order shown is always the API's. Skills come in the student's order
  (KAN-816), set in their dialog; a skill never ordered sorts after the
  ordered ones by group and name, as every skill did before.
- **Editing is two levels, after LinkedIn's profile** (KAN-740). A card
  shows its first three entries, then "Show All 17 Projects", full width
  under the rows; a search shows every entry it finds, open, with no Show
  All. The heading holds a + (Add Project, the form empty) and a pencil
  (Edit Projects), which opens the section's whole list as Show All does:
  a dialog 768px wide on a laptop, as tall as its entries between 24rem
  and the window, hung a tenth of the window from its top so its head stays
  put as a step changes its height (a fixed 52rem left two schools over a
  screen of white; with no floor, two entries made a 230px strip that read
  as a dropdown), and the whole screen on a phone. It opens with the focus
  on the dialog itself, not its first row, which then showed a brand ring
  as if picked. It is titled with
  the section's mark, name and count ("17 projects"), with a + and a ⋯
  (Clear All, and a custom section's Rename and Delete Section) beside its
  close. Every entry there is a row as on the card, with its pencil; the
  card's rows have none, since the heading's pencil is the card's one way
  to edit and a pencil on every row beside it read as two ways to do one
  thing (the user's call, 2026-11-09). An entry's pencil opens its form,
  titled by
  what the section holds ("Edit School", "Edit Job", "Edit Project",
  "Edit Role", "Edit Award", "Edit Certification", "Edit Entry" with the
  section's name under it; `NOUNS` in `sections.ts`): every field, a body
  that scrolls, and a foot that stays put, Delete Entry on the left (one
  name on every section's form, as LinkedIn's) and Cancel and Save on the
  right. From the list the form is a step of the same dialog,
  with a Back arrow; Back, Cancel, Escape and a save return to the list
  with the focus on that entry's pencil. With typing in it, Escape, the ×
  and a press outside ask "Discard Your Changes?" across the foot (Keep
  Editing, Discard Changes); Cancel discards at once. The page read 14 to
  17 rows a card on the shared test account, and every edit opened inline
  in it with the other controls hidden. **Skills edit in a dialog too**
  (KAN-816, below): the card's + opens it on its add form and the pencil
  opens it, so the card only reads. Until then the pencil turned the card
  into an edit mode, a pencil and × on every chip, with Done in the
  pencil's place: the one section that edited in place. Every card had
  that mode until KAN-732 (KAN-363), and entries showed their pencils only
  in it, which put a press before every edit. Before KAN-363 each heading
  held Clear All and Add as words, and every entry a pencil and a trash, so
  a card read as a row of controls before what it holds.
- **Clear All empties a section** (KAN-352): in the ⋯ of a section's list
  (KAN-740) and of the Skills dialog (KAN-816), while one resume is picked.
  It deletes what the section shows in one call (`POST
  .../experiences/entries/delete` or `.../skills/delete`, all or none),
  after a question across the dialog's foot (`experiences/clear-all.tsx`;
  Skills' was a modal while they edited on the card) that names the count
  and the built resumes that show them
  (`builtShowing` in `holdings.ts`, from the bank's `resume_ids`). It
  deletes from the whole bank, as Delete Entry does: under a built
  resume's pick the items belong to uploads (ADR 0005), so the confirm
  names the uploads that lose them too (`uploadsOwning`). It never deletes
  what the pick hides: a button on a card acts on what the card shows.
- **An entry's row in the list holds its dates and its pencil** (KAN-732,
  KAN-740); on the card it holds its dates alone. Delete sits at the foot
  of the form the pencil opens (`entry-editor.tsx`'s `onDelete`). A trash
  beside the pencil, under a heading with Clear All and Add, put four
  controls in one corner, and a student could not tell which acted on the
  section and which on the entry (KAN-363). Save and Cancel give the focus
  back to the pencil, and Delete to the pencil of the entry beside, else
  the list's +. An empty card's + opens its section's form ("Add Award"),
  and the card fills with the saved entry. The form is modal, so one editor at a time (KAN-732) holds
  by itself.
- **An entry's dates sit under its title below `@xl/main`**, beside the
  pencil above it. Beside them on a phone, the dates never
  shrank and left the title a column a few letters wide ("Universi / ty").
  An import draft does the same below `@sm` of its own width (each draft is
  a container, since Scout's panel is not).
- **An entry warns what a resume would miss** (`sections.ts`'s
  `missingFacts`, story 17): for Education and Work Experience no start
  and end (or "present"), and for Work Experience and Leadership no
  organization. A
  project, role or award has no dates warning: no application form asks for
  them (Greenhouse, Lever, Ashby, Workday; settled 2026-10-14). A job,
  project or role with no bullets is flagged too (KAN-740), since a resume
  prints it as a bare heading. It still saves. Each is a badge after the
  title (`rowGaps`), and onboarding's resume preview shows the same badges
  (KAN-732, KAN-740).
- **Deleting an entry confirms with how many built resumes show it**
  (story 18): the form's Delete reads `GET .../entries/{id}/resumes` first,
  then asks across the form's foot, in place of its buttons, naming the
  entry ("Delete Treasurer?"), with Keep It, the safe answer, focused; Keep
  It or Escape gives the focus back to Delete. A modal over the form would
  be a dialog over a dialog (`docs/design.md`, Dialogs). A resume that hides the entry is not counted.
- **Bullets show their original wording only** (KAN-218). Wording typed on
  a resume in the editor is that resume's local variant and never shows
  here (`docs/resume.md`).
- **Import Your Resume** (`import-card.tsx`, KAN-240) opens inside intake,
  from the resume question's answers in the chat (the first stage for an
  empty bank, Scout's second line otherwise), offered until the student
  imports once. It says what went into the bank (`lib/import-summary.ts`)
  and holds Continue (Read It With AI sat beside it until KAN-353).
  Nothing waits for review: the entries are in the bank, and the page
  behind shows them at once.
  Upload Resume (PDF or DOCX) uploads through `uploadResume`, as the Resumes
  view does; the upload writes its reading into the bank and the card shows its
  `bank` result. Use One I Uploaded, and `?import=1` (the Jobs page's
  prompt, which opens the panel on arrival), run Import Again
  (`importResume`) on the default upload, else the newest. The card takes
  the chat's place until Continue. The API's 5-upload limit shows as the
  strip's error; with no upload the API's 404 message shows. Until
  KAN-240 this was a review of draft entries the student saved one by one
  or with Save All; students who uploaded on My Profile never reached it,
  and their banks stayed empty (ADR 0003).
- **One entry editor** (`entry-editor.tsx`) for every section and for
  intake drafts: it edits a draft and hands the whole draft
  back, and the caller decides between create and edit. Only the title is
  required. Each section adds its own fields (`sections.ts` names the
  title and organization for each). A month is a `MonthField`
  (`components/month-field.tsx`, KAN-559): a year and its twelve months in
  a popover, never the browser's month picker, which opened Chrome's own
  chrome and drew an empty month as dashes. Inline (intake, onboarding
  before KAN-740) the form stops at `max-w-3xl` (768px), its buttons with
  it (KAN-576): on the bank page at 1440 a School or Coursework box ran
  1242px. In the entry form's dialog (`framed`, KAN-740) the dialog is that
  width, its fields scroll and its foot stays, and its body is the
  `@container/main` the fields pair up against, since a dialog's portal is
  outside the page's. **A school's end is its Graduation Date**
  (2026-11-17): one month and year, which is Expected when it is after this
  month and Ended otherwise (`graduationEnd` in `sections.ts`); End's four
  kinds (No End Date, Ended, Present, Expected) asked a student what the
  date already says. Every other section keeps End. **An entry with no
  bullets opens on one empty bullet box** (2026-11-17), with its handle and
  ×, and Add Bullet Point under it: alone, the dashed Add box sat indented by
  the handles' column with no handle beside it, and asked for a click before
  any typing. The empty box never saves (`savable`) and is no edit, so it
  sets off no Discard Your Changes?; only a bullet the student adds takes the
  cursor, never that first box. **A project has no Location** (2026-11-17),
  as a custom section's entry has none: a project's heading prints its name,
  the text after it, link and dates, never a place, so the box only made the
  form read as a job's. **That second field is "Context"** (2026-11-17,
  `organizationHint` in `sections.ts`): where students put a course, a
  hackathon or a few words on the project. It is named by what it means,
  never where it prints, since the resume's Format moves it ("Gitlytics |
  CSE 316", or under the name once the tools take that place), and its
  placeholder lists general kinds of answer ("Course, hackathon or personal
  project"), never one example, which read as the only right answer. "Team or
  Course" named one use, and "After the Name" was wrong once tools could
  print there. With no Location beside it, it takes the whole row. **A school, its degree
  and its field of study are suggested as the student types** (2026-11-17,
  `SuggestField`, `components/ui/suggest-field.tsx`): schools and fields
  from the API (`lib/education-actions.ts`, GET /education/schools and
  /education/fields: the US Department of Education's lists and Hipo's
  world list of universities, about 12,000 schools and 1,500 fields, with
  each school's place), degrees from a short list of our own
  (`lib/degrees.ts`, found by their short forms: "BS" is Bachelor of
  Science), all 25 listed on any click in the Degree box, with its current
  degree active (each open is its own search: keyed on the text alone, a
  second click asked for the same empty search and the list stayed shut). **Only Degree
  has a caret** (`browse`): its 25 degrees can be looked through, so the
  caret says there is a list to open and lists all of them; School and
  Field of Study have none, since nobody browses 12,000 schools, and a
  caret would promise a closed list where anything typed saves. A pick fills the
  box; anything typed still saves, so a school no list has is never
  refused. Same names for every student is the point: matching and the
  extension's fills read them. A caller can show only
  some of a section's fields (`fields`, onboarding's builder), each in its
  usual place.
  **Two columns at every width** (KAN-257): a pair of short fields shares
  a row (the start and end, with the end month under End; a degree and its
  field; a GPA and its scale), a long one takes the row, and the
  organization and location pair up where the form is wide (the bank
  page). A school leads with its degree, dates and GPA and ends with its
  optional college, location, coursework and honors. In Scout's panel the
  form had been one column of up to thirteen boxes, with the college and
  location ahead of the dates intake was asking about. A GPA has no spin
  arrows.
  **A school has Minors and Concentration beside its major** (KAN-891):
  under Degree and Field of Study, as a pair. Field of Study is the major
  alone, which a form's Discipline gets; a second major stays in it
  ("Computer Science and Economics"). Minors is picked as Coursework is
  (below), each minor typed and added as a pill, since there is no list of
  minors. Concentration keeps the resume's word ("Concentration in
  Finance"); the subject alone prints as "Concentration in X". The bank
  row's degree line and the onboarding review (the same row and form) show
  both as the resume prints them (`sections.ts`'s `degreeLine`,
  `minorsText`, `concentrationText`, the API's `resume_render/fields.py`).
  **Coursework and Tools are picked from a search list, each pick a pill
  with a ×** (KAN-894): the Jobs filters' `SearchPicker` in its `typed`
  mode (`ListPicker` in `entry-editor.tsx`), drawn as the form's field
  (`field`: a field label over a `TextField`'s box). Each was one box
  typed with commas. The list suggests; it never limits what is saved:
  - **Tools** offers WorkIt's skills list (`backend/data/skills.txt`,
    `GET /skills/catalog` through `app/api/skills`, kept a day in the
    browser, read once per page load by `skill-catalog.ts`, and only by a
    form with Tools). **Coursework** offers the courses of the student's
    other schools (`coursesOf`, every resume's on the bank page and in
    the resume editor's form, the other read schools in onboarding's
    review), since there is no course list.
  - A name the list lacks is added as typed: "Add “…”" is the list's last
    row, and Enter takes the active row, with the list shut too (after
    Escape), so Enter in the field never submits the form. A search lists
    the name typed whole first, then names that start with it ("go" leads
    with Go, not Django). A typed name an option already is ignoring case
    picks the option. A pick clears the search for the next name and keeps
    the list open; a × hands the focus back to the field.
  - **What is typed is never dropped**: a name typed and not added stays in
    the box and is saved with the entry (`withTyped` in the editor,
    `pendingNames`), as the comma box saved every word typed, and the
    editor's `onChange` reports it (intake's card, Discard Your Changes?).
    It is not made a pill when focus leaves: the pill row grew the dialog,
    moved Save from under the pointer, and the click was lost.
  - **The lists saved are the ones the comma box saved**: trimmed names in
    the student's spelling and in the order picked, never checked against
    the list (the API stores `bank_entries.tools` as sent). A pasted comma
    list adds one pill per item, split as the box split it; a comma inside
    parentheses stays in its tool ("Supabase (PostgreSQL, pgvector)"), as
    the API splits a tools line typed on a resume. The rules are
    `components/pick-list.ts`, tested.
  **A project lists its tools** (KAN-738), under the dates, saved as the
  entry's `tools`. Which sections hold tools is `sections.ts`'s
  `holdsTools`, the same list as the API's `SECTION_FIELDS`: the field
  shows only there, and the API refuses tools on any other section (422).
  Each tool is at most 60 characters (the field stops typing there) and an
  entry holds at most 30; the API checks both.
  **A project's Link has Put Link on Title under it** (KAN-892), a check
  box in the look of a school's On this resume switches: on, the resume
  prints the title as the link, with no address after the bar. It is
  disabled until there is a link, and clearing the link keeps it. An
  upload turns it on for a project titled by its site ("budgetbuddy.app |
  Personal Finance Tracker"), which gets that site as its link.
  **A company or club has an optional description** (KAN-893): Company
  Description (Organization Description on a club role) sits under the
  organization, in the organization's column where the form is wide. It is
  what the resume says in brackets after the name ("Series A Fintech
  Startup"), saved as the entry's `organization_note`: the resume prints it
  after the name in brackets, and a form gets the name alone. A job and a
  club role always show it; any other section only when the entry has one
  (an upload may read one), by `sections.ts`'s `offersOrganizationNote`.
  The Experiences search finds an entry by it too.
  **Bullets read as the list they make** (KAN-249): each is a box with its
  bullet mark drawn in, and under them a dashed box of the same size, Add
  Bullet Point, whose + sits under the marks. The box it makes takes the
  cursor; while the last box is empty it goes back to that box rather than
  stack another. It is the shared field box (`FIELD_CONTROL`) drawn dashed.
  Add Bullet used to sit under the label as bare brand text, which read as
  crowded against it. **A bullet box grows with its text**
  (`field-sizing-content`, as the resume editor's lines do, through
  `GrowTextarea`, which fits it by script where Safari lacks the property:
  before 26.2 it stayed one row), so a long
  bullet wraps in view; a one-line input scrolled it sideways out of sight.
  Its mark and × stay on the first line. A bullet is one line on the
  resume, so it never holds a line break: Enter goes to the next box (from
  the last, it adds one, as Add Bullet Point does), and a pasted break
  becomes a space. **A bullet moves by its handle** (KAN-815), left of its
  box: drag it, or focus it and press the up and down arrows, as in the
  resume editor's form (KAN-586), the same handle in the same place. The
  two forms differ only in the check boxes, which stay in the resume
  editor: there the order is that resume's, and here it is the bank's,
  which every new resume starts in. Until KAN-815 the Experiences form had
  no handle, so a bank's order was the order the bullets were typed or
  imported in.
- **A duplicate warns and never blocks.** When a new entry matches one in
  the bank (section, title and organization, ignoring case), the editor
  says "This looks like …" and its save button becomes Save as New; Cancel
  closes it. Two real roles may share a title.
- **Editing an entry** sends its fields in one PATCH, then its bullets as the
  adds, edits and deletes that turn the saved list into the draft's, then
  the moves that put the bank's bullets in the draft's order
  (`entry-save.ts`'s `editSteps`, shared with intake's entry visits). The
  API adds a bullet last and moves one at a time (`PATCH /bullets/{id}`
  with `position`), so `bullet-order.ts` finds the fewest moves it can: one
  call for one bullet dragged up or down. The resume editor's form skips
  the moves (`order: false`), since its order is that resume's.
- **Delete asks once**, across the form's foot, with the count above.
- **Skills are a plain list** with an optional group, one row per group,
  in the student's order. A name appears once per owner, ignoring case; the
  API answers 409 otherwise. The group names make one column from
  `@md/main`, so every group's skills start at one edge; on a phone each
  name sits over its skills. The card only reads: no pencil or × on a chip.
- **Edit Skills is a dialog in the bank's frame** (KAN-816,
  `experiences/skills-dialog.tsx`, `BankDialog`), titled with the Skills
  mark and "24 skills in 6 groups" ("Saving…" while a save runs), with a +
  (Add Skill) and, under one resume's pick, a ⋯ with Clear All. Each group
  is a row: a handle, its name and count, a + (a skill into it, typed after
  its chips: Enter adds and leaves the field open), a pencil (Rename) and a
  trash (Delete Group). Its skills are chips under it, each its own handle
  with a ×. **A group drags whole and a chip drags within its group or into
  another**; each handle's arrow keys do the same, a chip's step past its
  group's edge going into the next group, as the editor's Sections panel
  does (the drag parts are shared, `components/sortable-list.tsx`). The
  focus stays on the moved handle. The head's + opens the add form at the
  top (Skill and Group, as the card's form was; a group typed as an
  existing one, ignoring case and "&" against "and", goes into it), which
  stays open for the next skill; the card's + opens the dialog on it.
  **Merging is one step**: a rename to another group's name says "…has
  this name, so the two groups become one" and its button reads Merge
  Groups; and two groups whose names are likely one (the same ignoring
  case, spaces and "&" against "and"; no group reads as Other) get a notice
  over the list with Merge, which keeps the earlier group's name and place.
  The test account had "Frameworks & Libraries" beside "Frameworks and
  Libraries", and a group named Other beside the skills with none ("You
  have two groups named “Other”."). **Every change shows at once and saves
  behind it, one at a time**: a move, rename or merge sends the whole order
  (`PUT .../skills/order`), a × deletes, and once nothing is left to save
  the bank is read back; nothing closes while a save runs. Delete Group and
  Clear All ask across the foot (`ConfirmBar`: "Delete Languages? Its 6
  skills go with it.", with where they are deleted from) and wait for the
  API. Escape closes an open field first, then the dialog; the × and a
  press outside ask "Discard Your Changes?" while a field holds typing.
  **Under All Experiences a chip is every copy of its name** (ADR 0005), so
  a move, rename, ×, or Delete Group takes every copy; under a resume's
  pick, the skills that resume shows, and the order they take keeps every
  other skill in its place.
- **The entry editor has no skills field.** KAN-216's "Skills Used Here"
  toggles (skill links) were removed: a skill is one list per student,
  edited in the Skills dialog only.
- **Intake** (`intake.tsx`, KAN-213), in the look of the intake prototype's
  variant G: a lavender chat with Scout's gradient mark and a chapter line
  per section. On the bank page it is in Scout's panel, in the three bands
  above. In onboarding it leads the page: the draft card sticky beside the
  chat from `@4xl/main` and, below that, a one-line draft that opens as a
  bottom sheet. The student picks a section from its chips; the opener
  for it is fixed text, not a model turn. Each turn goes through
  `app/api/intake/` to `POST /intake/turn` with this entry's chat and the
  card, edits included; the reply comes back as NDJSON lines: the line, the
  whole draft (the card remounts on it) and the messages left today. A
  field the student changed while the reply was on its way keeps the
  student's value (`mergeReply`), and a card discarded or moved to another
  section meanwhile ignores the reply. The card is
  the shared entry editor (its `onChange` reports each edit), and saving is
  the bank's own create with its duplicate warning, one entry at a time.
  The bubbles, typing dots and composer with its mic are Scout's
  (`components/scout/chat.tsx`). **The unsaved draft lives in localStorage**
  (`lib/local-drafts.ts`), so a reload keeps it; Sign Out and the login
  page clear every key under its prefix, so the next person in the browser
  never sees it. The chat is never stored anywhere.
- **Intake's step bar** (`intake-steps.tsx`, KAN-214): one step per
  section in the order intake walks (Education, Projects, Leadership &
  Activities, Work Experience, Awards, Certifications: user story 41, not the
  bank's order), Back on the left, Skip on the right (in Scout's panel, the
  steps alone inside the stage card, as above). A step jumps to its
  section; the steps are disabled while Scout answers or a save runs, so
  a late reply never lands on another section. The percentage starts at
  25% and grows as sections are dealt with.
  **A skipped section counts toward the percentage** (settled in KAN-214,
  as the prototype does): the bar measures sections dealt with, so a
  student with no awards still reaches 100%; a later save in it marks it
  done. Skip and a jump drop the unsaved draft, as in the prototype.
  Skipped sections persist beside the draft in `lib/local-drafts.ts`.
  **The steps are icon chips** (KAN-257), the same in both bars: a 32px
  round button per section with its own glyph (the chat's chapter icons),
  on a line from the first to the last. One signal per meaning: where the
  walk is, the chip filled with the brand and ringed; what became of the
  section, a corner badge (a green check for done, a grey dash for
  skipped, with a dashed edge); which section, the glyph, a tooltip with
  the name and status in Title Case ("Projects · Not Started"; lower case
  read as a broken sentence), and the name under the chip in onboarding.
  Only a save changes
  a badge, so a visit to a done entry ("Leave As Is") keeps its check and
  its share of the percentage. The draft's own progress is the draft
  card's status ("Still needed: Start Date"), not the bar's. It replaced a
  bar of thin segments, unlabelled in the panel, where a 6px sliver was the
  target for a jump and colour carried everything: done green, untouched
  grey, skipped hatched, the current one ringed or filling in brand as its
  draft grew. Visiting a done section had turned it purple, as if it had
  come undone, and dropped it from the percentage.
- **Walking.** The bank page always walks, in the step bar's order: a
  section with entries is passed over, except that each entry with gaps
  (`sections.ts`'s `gapQuestions`: no dates for a school or job; no organization for a job or
  role; no bullets for a job, project or role; no degree, field or GPA for
  a school, which a resume import often lacks) gets a visit. The card opens
  on the saved entry, Scout's first line asks about the gap, the model is
  told what the card has and lacks, and saving edits the entry. Skip on a
  visit passes over that entry only. An entry visited once is not visited
  again on the page. A section with no entries gets the full questions.
  **A jump or a chip visits too**: picking a section opens its first entry
  with gaps not yet visited, never a blank card that asks the student to
  retell what the bank holds. Otherwise it opens a new card, and Scout's
  first line names the entries the bank already has there, each once with
  its organization ("Software Engineer Intern (Clever Devices)"): copies
  read as the same title over and over. A visited entry
  is not reopened, or a student who declined a school's GPA could never
  add another school.
  After an import closes, the walk starts again on the bank as it now is,
  unless the student has already talked into the current card. A kept card
  with nothing in it is dropped on load, so the walk picks afresh, and so is
  a gap card whose entry has been deleted since (saving it found no entry,
  and it hid the walk's questions about the import). When no
  stop is left, the student picks from the chips.
- **Intake is not part of onboarding** since KAN-275: the wizard's last
  step is a resume upload (Applicant onboarding, below). Intake had run
  there from KAN-214 on a page of its own, always walking; its step bar
  counts the sections alone ("Section 3 of 6"), since that page's step rail
  above it already counted the wizard's steps (KAN-259).
- **Students see "Experiences"** (KAN-249) on the bank's view; it was
  "Experience Bank" from KAN-214 until then. The glossary term stays
  "experience bank".

### Tailor (`/jobs/[jobId]/tailor`, KAN-217)

The design is `../../docs/tailor_resume.md`: one click tailors and saves,
with no proposals to accept and no Done (2026-10-25).

- **Opened from "Tailor My Resume"** on the job posting page, which reads
  "Tailored Resume" once the student has one for that posting.
- **Each pick step has its own title** (`HEADINGS` in `tailor-screen.tsx`,
  drawn by `TailorHeader`): "Pick the Resume to Start From" and "Add the
  Keywords You Have Used". Both read "Tailor Your Resume to <job title>" over
  one line about the whole flow until 2026-10-26, and each had a line of its
  own under the title until 2026-11-01, on what WorkIt saves and what a run
  does; the user had them taken out, since the controls say enough.
- **Every step names its job in one line under its title**
  (`TailorJobLine`), the review's resume name included: the employer's
  small logo, then "Title · Company", a link to the job posting's page.
  Step 2's keywords and step 3's changes are read against that job, and
  the resume's name, which the student can rename, is no stand-in. The
  pick steps showed a job card until 2026-10-26, with the posting's
  location, pay, type and level, which help neither pick, and the review
  showed none. The intro sat
  inside the picker card until 2026-10-26, as the card's heading and a
  paragraph; the user wanted the card to hold the list alone.
- **The review step's header is one slim row** (`TailorReviewBar`,
  2026-10-26), so the resume starts near the top: Back (`TailorBack`, to
  Choose Keywords on the run's source, `?step=keywords&source=`),
  "Review Changes · Step 3 of 3" on one line in the middle, and
  Finish (filled) at the right, which opens **Your Resume Is Ready**
  (`tailor/ready-to-apply.tsx`, KAN-217) over the strong backdrop: a
  check disc and the title, then the status line "Saved to your Tracker."
  with View. Apply Yourself (an h3) is an ordered list of two steps, each
  with a number disc: 1, Download PDF; 2, Open <Company>'s Application
  (the employer's form in a new tab; the dialog turns into "Did You
  Apply?", starting on this resume). The primary is the next step: Download
  PDF has it and focus first; once the file is saved, Download turns
  secondary with a "Downloaded" check, and Open turns primary and takes
  focus. Or Let Auto Apply Do It (an h3, under a rule) holds one line,
  "Fills <Company>'s form with this resume.", and a secondary Auto Apply,
  only where the form can be filled. The first version, "Ready to Apply",
  put Auto Apply, Open and Download in one row of equals under a paragraph
  that mixed the status with the steps; the user found it hard to read.
  Closing it, Not Yet or Yes goes to the page that opened Tailor, else the
  job posting.
  Finish went to the job posting's page until then, which showed nothing
  new and left the student with no file. The page's h1, "Tailor for
  <title> at <company>", is for screen readers only. Under it the
  resume's name leads, renamed in place (`ResumeTitle`, below). The step
  had the pick steps' Back, the resume's name as a big title, a line, the
  job card and the timeline, about 300px over the resume, which the user
  found overwhelming (Quinncia's slim bar was the model); then the
  employer's logo and "Title · Company" beside Back, which crowded it and
  repeated what the tailored resume's name already says.
- **One step at a time** (2026-10-26), each under the same top row in the
  brand tint (`TailorBar`): Back, the step on one line ("Pick a Resume ·
  Step 1 of 3"), and the step's way on, Next, Tailor Resume or
  Finish. Pick a Resume's Back goes to the page that opened Tailor
  (`BackLink`, the job's page on a direct visit): it went to the Jobs page
  until KAN-822, though Tailor opens from the job's page. Choose
  Keywords' Back returns to Pick a Resume in place (`TailorStepBack`,
  drawn as `TailorBack`). Then the step's title and its job line (`TailorHeader`), then the step's own view (`TailorScreen` keeps the step in state; a
  reload starts at the pick). The keyword match appeared under the picker
  on one page before, so the student scrolled past the list to read it.
  Pick a Resume shows the list across the full width, running down to the
  page's foot as the Resumes page's does (`ResumeLists`' `fill`, KAN-576):
  a dialog's five-card cap left about 230px empty under it at 1440 and cut
  the last card in half. Each card's
  Preview opens that resume in a dialog (below). The top row replaced a
  step timeline (`TailorSteps`, circles and lines), the pick steps' Back
  above the title, and the way on, Back and Tailor Resume at each
  card's foot. Back never loses a pick:
  the same resume picked again keeps its match and its picked keywords,
  with no second read. Review Changes is the tailored resume's own page.
  The run was a fourth step, Tailor, until later the same day; it only
  waited, so the user had it folded into a loader (below).
- **A posting has one tailored resume, and a new run replaces it.** The
  posting's Tailor page opens its review once it has one. The review's
  Back opens Choose Keywords on the run's source (`?step=keywords&source=`;
  `?step=pick` for Pick a Resume), where a line above Tailor Resume says
  the run replaces the tailored resume; the run keeps its id, name and
  star. The posting's own tailored resume is never the first pick and
  cannot be a source (422). It was tailored once, a second run refused
  with a 409, until 2026-10-26.
- **The screen picks through the shared resume list** (KAN-318, KAN-406):
  `ResumeLists` from `jobs/resume-picker.tsx`, as every resume dialog
  does, with its search, Type filter and Upload Resume (the same limit,
  replace step, duplicate rule and review, KAN-895: here the review is a
  dialog of its own over the page, `ReadingDialog`) and the Uploaded, Generated and
  Tailored groups. A dropdown and a dropzone under it stood here first;
  the dropzone took more room than the list. It starts on the resume
  tailored to this job, else the primary unless that is tailored to
  another job, else the first resume not tailored to any (`tailorFirst`):
  tailoring another job's tailored resume starts from that job's changes.
  Next moves to Choose Keywords and reads the resume's keyword
  match (`matchTailor`); while it reads, the step's two columns say what
  WorkIt is doing, over their shape (`MatchWaiting`), not made-up stages: the read is one call with none to report. A failed
  read returns to the pick with its error on the card. An upload is read into the bank and
  tailored as its own entries; a run changes only what the picked resume
  shows.
- **Each card has a Preview button** (an eye, labelled "Preview <name>",
  `onPreview` on `ResumeLists`), which opens the resume in a dialog
  (`ResumePreviewDialog`, `resume-preview.tsx`) without moving the pick.
  The other resume dialogs pass no `onPreview` and show no eye; the
  Resumes page's built resume cards opened the same dialog (KAN-358) until
  2026-11-10. A preview
  sat in a column beside the list until 2026-10-26; the list needed the
  width, and a dialog gives the page room to read. The dialog takes a
  name and a `TailorSource`, so the review step opens it too, for View
  Original. A built resume's PDF is rendered (as it is now) and an
  upload's PDF is read, then drawn page by page with the editor's
  `PdfPages`, read-only, with no click targets. A DOCX upload gets a
  note and Download, as its own page does: pdf.js cannot draw one. The
  PDF comes from `GET /api/resume-preview?built=<id>` or
  `?uploaded=<id>`, a route handler, not a server action: Next runs a
  client's actions one at a time, so each render would hold back Next. Each answer is kept by its resume while the dialog stays
  mounted, so a late answer for another resume never shows and a resume
  opened again shows at once. The page's skeleton shows while it loads,
  and a failure says so in one line with Try Again.
- **Choose Keywords is two columns at one height** (`KeywordCard`,
  2026-11-01): the missing keywords to pick, and what the resume shows today
  (`MatchPanel`). The left card opens on one note (a picked keyword joins this
  resume and may be named in its bullets, since picking it lets the truth rule
  pass it, and an interviewer can ask about each one), then the missing
  keywords as large toggle chips (+ when off, a check that pops when on),
  Required then Preferred (`MissingKeywords`, KAN-408), after a first group,
  **In Your Experiences** (KAN-587, 2026-11-05): the missing keywords the
  student's Experiences already show, though this resume leaves them out,
  with one line saying so and a visible "Required" tag on a required one.
  KAN-587 asked for Add All back; the user chose to show which skills the
  student has instead, so each still takes its own click. A resume Generate
  made from the whole bank has no such group: everything is on it. The right card is a
  ring in the match score's colours (`matchColor`) with the share in it, "1 of
  9 keywords", the resume's name, and what is Already on Your Resume as quiet
  tags. **A pick never moves the score, and nothing picks in bulk.** The ring
  rose with each pick for an hour, and Select All took it to 100% in one
  click: the score paid the student to claim skills. It now counts only what
  the resume shows, Select All and Clear are gone (asking first stopped no
  one), and each keyword takes its own click. The review shows no score, so
  none rises later. Below lg the match comes first, as one row. With nothing
  missing the left card says so, and a posting with no keywords shows no ring.
  A keyword not picked is never written in. A posting with no description
  shows the "weak match" notice. **Keywords read as a resume prints them**
  (`keywords.resume_case`, the API's), so "user research" shows and joins the
  skills as "User Research". It was one card until 2026-11-01, with "Keyword
  Match", "Add Missing Keywords" and the step's title over two counts, which
  the user found poorly designed. Before that, a big "12 of 18", required
  matched keywords in brand, a checkbox drawn in every chip, and Add All as a
  text link that turned into Clear All, which the user found overloaded.
- **Tailor Resume runs once** under a loader in the middle of the window
  (`TailorRunning`, `tailor-running.tsx`, a modal over Choose Keywords that
  Esc and a click outside do not close, since a run cannot be stopped): a
  small resume standing in the brand tint whose bullets turn brand one after
  another (`--animate-rewrite`), "Tailoring <resume>", and the run's four
  phases as a list as they stream: a check on each done, a spinner on the one
  running and a small dot on those to come. Under one spinner, a circle on
  every row read as radio buttons until 2026-11-01; one sentence over a thin
  bar was tried the same day, and the user wanted to watch the steps finish.
  A failed run
  closes it and shows its error on the card. It saves the posting's tailored
  resume, then opens it in the editor on this route (`?resumeId=`). The run's
  record of changes and its dropped count go to sessionStorage
  (`tailorEditsKey` in `lib/local-drafts.ts`, cleared by Sign Out) for the
  editor's review (Resume editor, below), with the keyword match before and
  after (`MatchShift`). Like the marks, it lives in that tab only.
- **The review is one resume with a Suggestions panel**
  (`tailor-suggestions.tsx`, `../../docs/tailor_resume.md`,
  "Suggestions"), kept quiet after Quinncia's resume review: the
  resume's name over the page (`ResumeTitle`: plain text with a grey
  pencil, a faint outline when pointed at, and a click makes it a field
  in the same box; Enter or a click away saves, Esc cancels), the
  editor's slim toolbar over the page with the panel level beside it, and
  "Suggestions" with its count in a
  filled pill over a 384px panel in the brand tint (the editor's bar's
  colour) of white sections that sticks beside the page, its top fixed
  and its sections scrolling under it. It docks beside the page only
  from `@6xl/main` (72rem of page width); narrower, it floats over the
  page's right side under the toolbar, with `shadow-lift`, and the page
  keeps its width (KAN-576): docked at 1024, it left the resume about
  480px wide. The
  page is laid out as a Google Doc (KAN-499), edge to edge with a 16px
  gutter and no width cap: the resume's name over the job under the step's
  row, with the save status, the Original and Suggestions icons (36px) and
  Download (secondary, since Finish is the step's fill) at that row's
  right, as Docs keeps its comments and Share, over the editor's own slim
  toolbar (KAN-799; a pill of Undo, Redo and zoom of its own until then).
  The two icons
  open what sits beside the page, each closing it when pressed again, and
  the panel has its own X. Both closed, the page takes the full width. Original
  sets the source resume beside the tailored one at one width in
  place of the panel: a plain heading over each, Tailored Resume and
  Original Resume, no toolbars, no click targets or marks on the page, and
  the two scroll together, with an X on the Original Resume heading (KAN-499). The
  top row sits in the brand tint, rounded. The toolbar is the editor's
  (above), with no Add Experiences (the editor's own page has the
  picker); no Ask Scout. Each changed line is tinted in its
  type's colour, with a 1px dark border, rounded, while its suggestion is
  pointed at or open. A click on one opens the panel, scrolls to its
  suggestion and outlines it as the line is; a small card beside the line did
  this until 2026-11-01 and is archived (`POPUP_LIVE`). The panel's eye
  icon (Hide Marks on the Page) takes the tints off the page; it was a Show
  and Hide Suggestions toggle on the toolbar beside the title row's
  Suggestions until KAN-799, two controls for one thing. A phone keeps a
  margin dot per line. The panel's top holds a
  type filter in the heading row (a dropdown of All Types
  and each change type, each with its coloured badge, added green,
  reworded blue, removed red, moved amber, and its count); under it one white section per resume entry, top to bottom
  as on the page, each heading with the entry's title, organization,
  count and a caret, and each suggestion a row with its type's badge and
  Undo, always open over its change (only sections
  fold): a white outlined card with one row per thing that changed (each
  moved bullet with an amber "3 → 1" tag). Undo All is an icon button with
  a tooltip beside the type filter. Accept and Reject sat on each row until
  KAN-499: the change is saved already, so Accept did nothing to the resume.
  Pointing at a row highlights its lines;
  only a click on its name scrolls the page to them. On a phone the panel is a sheet opened by
  the toolbar's Suggestions lightbulb, with the count on it. With no record (a new tab or device) the editor
  shows alone, with a line saying the suggestions live in the tab that ran
  Tailor. A before and after side by side came first (2026-10-26) and was
  replaced the same day: two full resumes and hover Revert controls showed
  too much at once; then a panel of open cards over fully tinted lines,
  which gave everything the same weight; then a grey panel under quiet
  small-capitals labels ("RESUME · <name>", "SUGGESTIONS · n"), which the
  user found muted; then numbered cards and dots, which read as an order
  to follow, and a panel that folded to a rail, which looked dated.
- An empty bank (409) shows a link to the bank page, where intake starts.

## Resumes (`/resumes`)

`(seeker)/resumes` (KAN-249), Documents' Resumes tab (KAN-766): the
resumes the bank makes and the uploads, under the shared header. **One
list holds every resume** (KAN-362, `built-resumes.tsx`), laid out as the
Applications Tracker is, with the toolbar every page table has
(`frontend/docs/design.md`, 2026-11-11): the search (names and postings)
with **Generate Resume** at its right, then the
filter row: the **Type** filter (Uploaded, Generated,
Tailored, each with its glyph, `RESUME_TYPE_ICON`; the Applications
list's dropdown, `FieldFacet`) and the **Sort** dropdown (no Company,
2026-12-03, the user's call: the search matches a tailored resume's
company, word by word, and an old `?company=` link starts the search with
it), then at the right Clear (while anything is searched or
picked), **All Filters** (the shared panel: Type chips,
`resumes/resume-filters.tsx`) and **Table
Settings** with Group By: Type or None. None is the default, since the
user found the old type headings ugly beside the grid (2026-11-10); a
student who groups gets the shared quiet heading row
(`components/table-group.tsx`), and the grid stays flat. Type steps out
of a narrow row (from 488px of row); Sort stays. Upload and Generate sat at the right of the filter row
until 2026-11-11, where the Tracker and Up Next end theirs with the table's
controls. Then the list (below).
**Generate Resume opens the ways to start a resume**, the **New Resume**
dialog (`resumes/new-resume-dialog.tsx`, 2026-11-11, after Simplify's "How
would you like to create this resume?"; the user wanted one button named
for the main way, and the dialog was "Generate a Resume" until KAN-825
named it for all three ways, Upload among them): **Start
From Your Experiences** (Generate as it was: the duplicate check, the
steps dialog, then the editor) and **Upload a Resume** (the page's file
picker; off with the reason at five uploads) as the shared option rows
(`components/ui/option-row.tsx`, Auto Apply's setup row), then "Or"
(`components/ui/or-divider.tsx`, the login card's divider) and **Start
With a Resume You Have**: a search over a small Documents table, a radio
per row, Name with the Primary badge beside it, Target Job (the
company's logo, the posting over the company; a dash for none), Date
Modified and View, always shown, with no Type column; then **Start From
This Resume** in the footer. **View shows the resume in the dialog's
place** (`ResumePreviewPane`): a back arrow beside its name, its pages,
and Back with Start From This Resume (which starts from it) in the
footer; Back finds the list, its search and its pick as they were. It
opened Tailor's preview dialog over this one until 2026-11-11, which the
user found odd. The dialog
is 56rem wide; its header, its ways to start, the search and its footer
stay put, and **the table scrolls inside itself** under its pinned
headings, taking the room left (at least 14rem; on a window too short for
that, the body scrolls instead). It was "Copy a Resume You Have" over Tailor's picker cards
(a star at each card's end, a type badge on every card, View on hover)
on the day it shipped, and the dialog scrolled as one with its footer
below the window.
A built resume's copy prints as its source does, its own skills and typed
wordings copied with it, untailored; an upload's is a resume of that
upload's own entries (`POST .../built-resumes/copy`, backend
`copy_resume` and `from_upload`). Either is "<name> (Copy)" and opens in
the editor. Upload Resume was its own button beside Generate until then.
Sort
(KAN-366) is one pick of four: Date Modified, newest first and the
default ("Last Edited" until 2026-11-10, renamed with the cards' column);
Recently Created, the newest made first whatever was edited since; Oldest
First; Name (A to Z). For the modified orders an upload dates from its
upload, a built resume from its last edit. It is drawn as the Type filter is, but
never takes the filter's brand tint, since an order is always in force;
it is a dropdown because the header already holds the Resumes or Experiences
pills, the shared `SortMenu`, which the Jobs page's filter row uses too.
It sits first in the filter row, before Type (KAN-827), as on
every page toolbar; it sat after them until then.
**The List is a table after the Tracker's** (2026-11-10, `ResumeList` in
`resumes/resume-list.tsx`, rows by `ResumeCard` in
`components/resume-row.tsx`): one white card with 12px grey headings and
rules between the rows, after Jobright's resume table. **Name** holds the
name alone in medium weight, with a Primary badge (a star and "Primary") on
the primary;
**Target Job** a tailored resume's posting as the Tracker's Job cell draws
a job, the company's 32px logo, then the posting's title over the company,
in the row's ink (a link while it is open, brand and underlined under the
pointer), and nothing for a resume made for no job;
**Type** its glyph in grey and its word, with no pill (`TypeLabel`): the
icon of the button that makes it, Upload Resume's arrow, Generate Resume's
page, Tailor's pencil;
**Date Modified** the day; then ⋮. A resume made for no job shows a
faint dash under Target Job, so most of the column does not read as
blank. **The table is quiet**
(2026-11-10, the user found it "off"): it drew a tinted pill per row in
three colours beside the Primary pill, open postings' titles in brand
beside closed ones in ink, every name in semibold, and the time on every
date ("Nov 10, 6:42 PM"). The resume pickers keep the badge
(`TypeBadge`); the grid card draws the type as this column does since
2026-12-03 (below). No tile leads a row
(each had one, with the logo on a tailored resume's, from earlier the same
day): Type says what a resume is, and the logos line up in Target Job. No
"For" and no Posting Closed badge, which the user found not needed. Every
row is 56px, with a job's two lines or without. A click anywhere on a row opens the
resume. The headings say once what every card said for itself: as wide
white cards (earlier the same day) each resume labeled its own date
"Modified" or "Created", which the user found repetitive. Below `@2xl` of
the table, a phone's, the Type column folds away, the date keeps only its
day, the Primary badge keeps only its star, and the actions column holds
only ⋮. Below `@4xl` (896px) Target Job folds
too, and the job reads under the name ("<posting> at <company>"). Rename turns the
row into the name's field with Cancel and Save, at the row's height (the
one rename every resume has, below).
**Date Modified** (2026-11-10, after Google Drive's) is the latest of two
events: the last edit, or when it was made or uploaded, for a resume never
edited, on the student's clock, the year only when it is not this one. It
was two columns, Created and Last Edited, which the user condensed into
one. **Rows are picked, as Up Next's are, and a bar acts on them**
(2026-11-11, after Notion's): a select box starts each row and Select All
the Name heading; while any row is picked, a small white bar
(`components/selection-bar.tsx`) floats over the filter row with "N
selected", Make Primary and Rename for a single pick, Download, then
Delete as a trash glyph (asks first: "Delete N Resumes?"). The filter
row's own controls hide while it shows. There is no close button (a ×
beside the actions read as one more action); Escape, or Select All while
any row is picked, clears the pick. Up Next's picked jobs use the same
bar. A picked
row takes the brand tint. Each row keeps ⋮ (More actions) for one resume:
Open, Rename, Download PDF, Make Primary (on a resume that is not the
primary), then Delete in red, which asks first (`RowMoreMenu` with
`always`). **History:** Make Primary, Rename, Download and Delete showed
as icons on hover, first over the Date Modified cell, as Gmail's row
actions take the date's place (2026-11-10), then in a column of their
own; the user found them covering the row's fields and ⋮ redundant beside
them. The grid has no select boxes.
The date and the actions sit in fixed columns, so every card's date lines
up.

**The Grid view is archived** (2026-12-25, the user's call,
`GRID_VIEW_LIVE` in `resumes/view.ts`): the Resumes tab is the table alone,
with no switch, and a `grid` cookie opens the table. Cover Letters beside
it is a table only, so the switch came and went between the two tabs. The
grid's code stays, as the Jobs page's Card View does. The paragraph below
describes it as it draws when it is shown.

**The Grid view** (KAN-766, after Google Drive's and Simplify's): a List /
Grid switch at the right end of the search's row, where the Jobs and
Applications pages put their view switch (`SegmentedToggle` with icons:
two looks of the same resumes, so a switcher, not tabs), kept in a cookie as the Jobs
page's view is (`resumes/view.ts`, `setResumesLayout`), so the server draws
the chosen layout. The grid, as the list is since the same day, is one
flat set of cards in the sort's order, the primary first, with no group
headings (each card says what it is; the Type filter finds one type):
the top of each resume's first page (4:3, `THUMBNAIL_RATIO` in
`resumes/view.ts`: the name, contact line and first section; the whole
page took 83% of a card and 1.5 rows filled a laptop screen, and resumes
from one bank look alike below their first section), over three lines,
one kind of fact each (2026-12-03, the user's pick of three directions
shown in the page): **the name on one line** with ⋮, cut with "…" and
whole on hover, at the card title's size and weight (`text-subtitle`, as
the Tracker's cards and WorkIt Auto Apply's Grid View name theirs);
**a tailored resume's job, as Target Job draws it** (`TargetJob`: the
company's logo, then the role, a link to the posting while it is open,
over the company), and no line for a resume made for no job; then, at the
card's foot so a row's cards end level, **the type as the Type column
draws it** (`TypeLabel`: grey glyph and word) and at the right "Modified"
and the day (the day alone below a 12rem line), the table's word for the
latest of the two events on every card. **Before**, the name took two
lines and the type (a filled grey pill), the company and the day shared
one: the company was the only part that could shrink, so it read "Hex
Tech…" on a laptop and "T…" on a phone, and at 500px its name was gone
and its logo touched the day. The pill was the loudest thing under the
name, and on a narrow card it kept only its glyph and read as a button
(Tailor's pencil as Edit). Tailor's names open with the student's name
and the company, so the two lines showed what every card and the job
line said, and cut the role; a file name broke inside a word. One row
said "Created" beside "Modified". **The user asked for a colour per
type; a type is a kind, not a status** (it never changes), and WorkIt's
colours mean a stage or a match band, so the type stays grey
(`docs/design.md`, Colour); three tints came off on 2026-11-10 for this
reason. The other two directions: a 40px tile row on every card (the
logo, the brand page tile or the file tile, with two lines; the cards
grew and non-tailored ones carried a filler line), and tailored cards led
by their job with the violet Tailored chip (two kinds of title in one row,
and at 1024px and on a phone the title showed one word). **The cost the
user took:** on a phone a name holds about a dozen characters, so two
names that differ only at the end look alike there; the List shows them
whole. ⋮ holds every action (no hover icons, as on Drive's grid), and the
Primary badge sits on the primary's page corner, where Simplify puts its
star (a black disc with a star until KAN-825). No card shows
a Posting Closed badge: as one more line it made some grid cards taller
than their row. A New Resume tile led the grid until the
same day; Generate Resume above does the same (2026-11-10). Rename puts
the name's field under the page, Cancel and Save wrapping under it on a
narrow card. The pages (`ResumeThumbnail` in `resume-preview.tsx`) are drawn in
the browser from the preview the duplicate modal uses, asked for only once
a card comes within a screen of view and at most two at a time (`inTurn`),
and kept for the visit: an upload's file costs nothing, and a built
resume's is one PDF render on the API. A DOCX shows its type. Four to
a row, two on a phone (below the list's `@3xl`), the user's call. The
grid scrolls with the page, as the table does.
**The tile**
(2026-11-10): an upload's file type ("PDF", "DOCX") on a neutral tile; a
generated resume's small page in the brand tint, the drawing Generate's
dialog uses; a tailored resume's company logo, the job card's own
(`jobLogo`, from the API's `posting_logo_url` and
`posting_company_domain`), initials without one. Every card wore a PDF
mark before, though a built resume is no file (it prints from the bank
each time it opens) and an upload can be a Word file. The rows before were
52px grey strips in one white card with the date against the icons, which
the user found skinny and cramped, and whose Created column moved with
each row's icons. Below `@2xl` of the card (672px) the column hides and
the date joins the line under the name ("Created Oct 23, 3:27 PM",
"Modified Nov 5, 2:10 PM"). The server prints the UTC day alone and the
browser adds the time after hydration (`LocalDateTime`). The pickers' rows
keep their one-line strip (`ResumeRow` without `page`). On a phone the Sort
button cuts "Recently Created" to "Recently Cre…". With no resume at
all the list's place holds "No Resumes Yet" with **Upload Resume** (the
file picker, at once) and **Generate Resume** (the New Resume dialog, as
the button above opens it), both secondary under the page's one filled
button (KAN-825): it said "Upload a resume…" with no button, and the only
upload was inside that dialog. Filters that hide every
card show "No Matching Resumes" with Clear Filters (`EmptyState`, as the
Applications page's). The type and the order are the URL's (`?type=uploaded,tailored`,
`?sort=created`, `oldest` or `name`; Date Modified has none), moved in place and
replacing the entry, so a reload or a shared link keeps them and a tick
is not a step of Back; Clear Filters keeps the order; the search's words are the
page's own. A Generate clears a Type filter that would hide its new
resume before it opens the editor, so a Back finds it. It took six shapes in KAN-362: three cards stacked one under
another (Your Uploaded Resumes, Generated Resumes, Tailored Resumes),
which a student with many resumes scrolled past; one card behind a pill
switcher, under the header's own; underline tabs with counts; and the
two tables under The list. The views split one list in three though
every card acts alike once Import Updated Resume left the upload's card,
and a student looking for their latest resume looked in three places.
Generate Resume sat in the header, on every view though only generated
resumes come from it, and the upload dropzone sat in a track beside the
uploads. The resume picker dialogs draw this same flat list, with a type
badge per card (KAN-406, Job posting page). They sat in one "Your Resumes" card at the foot of the bank page
until KAN-249; the spec's "the resumes page" now means this view. The
editor lives under it (`/resumes/[resumeId]`), so the sidebar keeps the row
lit there and the phone editor's back arrow lands here. The page needs
the built list and the uploaded list: if either fails it
shows "Your Resumes Aren't Loading Right Now" and a Try Again link. While
both load, `resumes/(list)/loading.tsx` draws the page's frame (KAN-561);
it sits in a route group so it never stands in for the editor or an
upload's page.

- **Uploaded** (Upload Resume and the upload's row are
  `upload-resume.tsx`; the Your Uploaded Resumes card until KAN-362,
  "Your Resumes" until KAN-268). Only uploads count toward the API's
  limit of 5 (generated resumes counted until KAN-268): an upload past it
  says so; an "n of 5" badge showed it until KAN-362. Upload Resume opens the
  file picker (PDF or DOCX, under 5 MB, the dropzone's checks through
  `resumeFileError` in `components/resume-upload.tsx`). The dropzone went
  in KAN-362, and with it drag and drop onto the page. It held
  base resumes alone until 2026-10-18, when My Profile's Resume card moved
  in; both kinds then shared it until KAN-268, and a student could not
  tell which resumes they had generated.
- **Generated**, the base resumes (KAN-207). It was "Base Resumes", saying
  "Made from every entry in your bank" until KAN-258: students see
  "Experiences", never "bank".
  **Every change to either list reloads both** (`reload` in
  `built-resumes.tsx`): one primary star spans them, and the API makes a
  student's only resume, uploaded, base or tailored, the primary on every add and
  delete, so the page never guesses at stars.
  Generate makes a base resume with every entry, bullet and skill in the
  bank, except a copy of an entry already on it (same section, title,
  organization and months: an import saved "as new"), which waits in "Not on
  This Resume"; two copies of one job sent a resume to two pages. It is
  named "Resume #N", one past the highest number the student's resumes
  carry; every one was "Base Resume" until KAN-258, so the list read as one
  name repeated. Generate has no limit (KAN-268); a failed one shows its
  message as Generated Resumes' error. **A Generate that would make a
  resume the student already has asks first** (KAN-267, KAN-444): a modal
  says "You Already Have This Resume. Resume #3 has the same content. You
  can still make a copy." with Close and Make a Copy
  (`resumes/duplicate-resume-dialog.tsx`; Cancel and Confirm until
  KAN-817, which named nothing). Close makes nothing; Make a Copy
  runs Generate again with `allow_duplicate` and opens the copy. Under the
  sentence it shows the resume it matches: a card with its name and when it
  was created and last edited, and its first page (`ResumeFirstPage`, one
  render from `/api/resume-preview`), so the student sees which one it is.
  It opens before Generate's dialog, never over it: while the API compares,
  the button says "Checking…". It said only "Duplicate Resume found:
  <name>" with OK until 2026-11-10, which flagged the copy but neither
  explained it nor let the student go on.
  "The same" is what prints: a new resume holds the whole bank, so it
  matches only when nothing changed since an earlier Generate.
  **Generate shows its steps, then opens the resume in the editor**
  (KAN-444, `resumes/generate-running.tsx`): a dialog with a small page
  writing itself lists Reading your experience bank, Checking your resumes
  for a copy, Saving your new resume and Opening your resume, each ticked
  as it ends. The middle two are the API's own lines (`POST
  .../built-resumes/stream` through the route handler
  `/api/resume-generate`), never a timer; the first runs until the first
  line, the last while the editor loads, as a Tailor run ends. The dialog
  opens only once the API says `saving` (its duplicate check passed), with
  the first two steps ticked, or at once after Make a Copy: a copy is asked
  about first. The student
  reviews the new resume there: left on this list, it was one more row to
  find and open (the user's call, 2026-11-10). It is the steps dialog
  Tailor's run draws (`components/steps-dialog.tsx`), and it cannot be
  closed. Any failure closes it and shows the message over the list. Until then the
  button's label read "Generating…" for the whole wait, about 3.6 s from a
  laptop, and nothing else moved.
- **Uploads** in Your Uploaded Resumes: picking a file reads it first and
  saves nothing (`previewResume`); the API reads it itself, and the
  client sends back only what the student checked, which the API checks
  as an Add (below). **Every upload is checked first** (KAN-895): the
  review every upload screen shows (`components/resume-reading/`) opens
  over the page as the experience bank's dialog (`BankDialog`): the file's
  name over the hint "Check that every detail from your resume is here",
  then the reading as onboarding's resume step draws it (`ReadingCards`:
  a card per section with Experiences' rows, every entry open with its
  pencil, Skills with their edit mode), and a foot with Cancel and Save
  Resume. An entry's pencil opens Experiences' entry form as a step of the
  dialog, with Back; its Delete leaves the entry out. Escape, the × and a
  press outside ask "Discard This Reading?" across the foot (Keep It,
  Discard Reading), since the reading may hold edits and a second reading
  the same day is the parser's; Cancel discards at once. Save Resume
  uploads the file with the reading as the student left it and the skills
  they took out, and the API saves that without reading the file again:
  one AI reading per upload. While the file is read the list's first row
  says "Reading your resume…", and once saved "Saved" until the list has
  it. Until KAN-895 every upload here saved at once, so a misread reached
  the bank unchecked. **A file whose text the student already uploaded is
  refused** (KAN-267), by the preview before any reading, so it spends no
  AI reading: nothing is kept, whenever and however the file was
  exported again, and the same modal opens: "You Already Have This
  Resume. Your upload <name> has the same text." with the upload's card,
  its first page and Close (OK until KAN-817)
  (`resumes/duplicate-resume-dialog.tsx`). An upload is never confirmed:
  the database keeps one upload per text, and a copy would take one of
  the 5 slots.
  Intake and onboarding uploads show the message as their error line. **The upload fills the experience bank** (ADR 0003): a
  note under the filter row says what went in ("Added 6 entries and 2 skills
  from resume.pdf", or "WorkIt couldn't find any entries in …") and links
  to Experiences. It offered Read It With AI until KAN-353. Before KAN-240 an upload showed nothing, and its facts
  reached the bank only if the student found the import inside intake;
  most never did. **A click anywhere on an upload's card opens its own
  page** (`src/components/resume-row.tsx`'s link, KAN-366; Uploaded
  resume page, below), as a generated resume's card opens the editor.
  Until KAN-366 it opened a short-lived signed Storage link in a new tab
  (a DOCX downloaded), and an eye button did that before KAN-268. The row's icons are a star that makes
  it primary (`setPrimaryResume`), **Rename** (the pencil, the same form as
  a generated resume's; `renameResume`, and the API keeps the file's
  extension on the name), **Download** (the stored file through
  `getResumeFileUrl(id, true)`, which makes even a PDF download; an upload
  keeps no sent resume, since its file never changes) and Delete, which
  asks first in the line under the row, as a base resume's does. **A newer
  version of a file is a delete and an upload.** The row had **Import
  Updated Resume** from 2026-10-18 until KAN-362, a dialog that swapped a
  newer file onto the same row (`replaceResume`) and replaced the upload's
  entries; KAN-362 took it off the row to keep the row to four icons. The bank ends
  the same: deleting an upload deletes its entries and skills, and the new
  upload brings its own (ADR 0005). Only the primary star does not carry
  over. The resume picker's replace at the 5-upload limit (Job posting
  page) still uses `replaceResume`, after the same review (KAN-895). The `ResumeUpload` component
  (`src/components/resume-upload.tsx`) is a pure dropzone + file preview —
  it knows nothing about upload logic or limits.
- **The list** (`resumes/resume-list.tsx`) is one card that scrolls
  inside itself and runs down to the foot of the page, 24px above the
  window's bottom (`ResumeScroll`'s `fill`, KAN-434), never shorter than
  five cards high (`FIVE_ROWS`, 352px), so the search
  and the buttons stay in view however many resumes a student keeps. On
  a window too short for that the page scrolls too. It stopped at five
  cards until KAN-434, which left half a laptop screen empty under it;
  the resume dialogs keep five cards, and Tailor's Pick a Resume, a page,
  fills too (KAN-576). It is
  grouped by
  type, as Notion's Group by (KAN-404): **Uploaded**, **Generated**, then
  **Tailored**, each under a heading with its name in a pill (`Badge`,
  brand, alike for all three) and its count, which sticks to the card's
  top while its cards scroll and folds the group away on a click
  (`ResumeGroup`; the folded groups ride in `?collapsed=`, with the type
  and the order). The search, Type and Sort run over every row first; the
  order then runs inside each group, the starred resume leads its own,
  and a group with no row left hides. The list keeps one scroll, not one
  per group, and every resume in a group shows: a Show N More after the
  first 5, as Notion's load limit, was tried and dropped. Uploaded stays
  open while a file uploads, and a Generate opens Generated. Uploads are capped at 5 and
  Generate refuses a duplicate, but a student has one tailored resume per
  job posting with no cap, so ungrouped by Last Edited the tailored ones
  buried the uploads, and a student needed the Type filter to find their
  own file. A teammate asked for the three stacked cards back; groups in
  the one list kept the one search. A first version had two groups
  (Uploaded and Generated, then Tailored) named in grey capitals. Below a
  42rem row the filters are two even rows, Type and Sort over Upload
  Resume and Generate Resume, and below 24rem those say only Upload and
  Generate. Two table versions
  came first in KAN-362: one with Type and Last Edited columns and sort
  headings, then one with each row's icons in a `⋯` menu. The columns
  said what each card's line already says, and the menu hid the actions a
  student uses, so the cards came back. A phone's card has a `⋯` menu
  again (KAN-575), for its rarer three only (next bullet but one).
- **Tailored** (KAN-258): each is made for one job posting with Tailor
  (KAN-217). They sat in Base Resumes with a Tailored tag until KAN-258,
  under a name they do not have. A tailored resume takes the star like any
  other since KAN-268 (the API refused it before); Apply and auto apply
  still send a posting's own tailored resume first, and Apply's list shows
  a primary tailored to another posting as "Tailored resume". It gets a
  "Posting Closed" badge once the Jobs
  page no longer lists its posting (story 90, the API's `posting_closed`),
  at the end of its day line, or under it where both do not fit (KAN-575:
  beside the icons it took a phone's card's whole name).
  It still opens and downloads; only Tailor needs a live posting. Its day
  line names the posting it was made for ("Made Oct 17 · For Intern at
  Acme", the API's `posting_title` and `posting_company`, KAN-268), a link
  to the posting's page above the card's stretched link; once the posting
  closes the name stays as plain text, since that page is a 404.
- **Each built resume is a row drawn as an upload's is**
  (KAN-258, `resumes/built-resume-row.tsx`), from `components/resume-row.tsx`'s box (`RESUME_ROW`), star
  (`PrimaryStar`) and icon buttons (`place="row"`), so the two lists cannot
  drift apart: the PDF mark, the name, one line with one day, then the
  star, Rename, **Download PDF** and Delete, the same four icons as an
  upload's card. Preview (an eye, KAN-358) opened the resume read-only in
  Tailor's Preview dialog until 2026-11-10; it came off, the user's call,
  so every card has the same four icons and its dates line up. The card
  itself opens the resume. **The whole card opens the resume editor**: the
  name's link stretches over it and the icons sit above that link, and it
  lifts under the pointer as every whole-target card does (`docs/motion.md`).
  It held Open, PDF and Word buttons until KAN-258, when downloading moved
  into the editor; KAN-268 put Download PDF back on the card. It is the
  editor's PDF download (`useResumeDownload`: a sent resume), and its
  missing-character warning shows under the row; Word stays in the editor.
  The star works as an upload's does and uses its word, "primary": filled
  on the primary resume, an outline on the others, always shown (KAN-268;
  it showed only under the pointer before). The view said "default" and showed a
  Default badge for the same setting (the API's one default resume,
  uploaded, base or tailored).
- **A phone's card** (KAN-575): below `@xl` of its own width (the row is a
  container; about 317px on a phone, 606px from a 768px window), every
  card, built or uploaded, keeps the star and Preview and puts Rename,
  Download and Delete, worded, in one `⋯` menu (`RowMoreMenu`), Delete
  last and red. Delete still asks in the same popover, hung from the `⋯`
  once the menu has closed. The PDF mark goes below `@sm`, and the name
  never takes under half the row (`ROW_NAME`). At 375 five 32px icons and
  the badge left one card a 0px name and pushed its trash past the card's
  edge; `@sm`, as the audit asked, still let five icons take more than half
  of a 400px row. On touch the icons stand 12px apart (`ROW_ACTIONS`), so
  each one's hit area, 8px past its 32px box, is 44px wide.
- **The day**: when the resume was last edited ("Last edited Oct 20"), or
  when it was made until its first edit ("Made Oct 17"). The year shows only when it
  is not this one, as on an upload's row and in the tracker. With it, "Last
  edited" wrapped on a phone. Both days together said one day twice for a resume
  edited the day it was made, and the made day mattered less. The
  template's name was on that line until 2026-10-18, when it went: there is
  one template, so every row said the same.
  "Last edited" is the API's `edited_at`, the last change to the resume
  itself (what shows, its order, its wording or its name); a fix in the
  bank changes every resume and does not count. The days are the student's
  own (`LocalDate` in `(seeker)/local-time.tsx`); the UTC day showed a
  resume sent on an evening as sent the next day.
- **Rename is one form in every list** (KAN-825, `RenameField` in
  `components/resume-row.tsx`; a resume's own page renames in its title,
  below under Resume editor, `TitleField`): the name becomes its field in its own
  place, selected, with Cancel and Save after it (a card edited in place,
  `docs/design.md`); Enter saves, Escape cancels, and an unchanged name
  saves nothing. A table row keeps its height; a grid card puts it under
  its page, with the brand edge; a resume's own page (the editor's, an
  upload's, Tailor's review) puts it in the title's place, opened by a
  click on the title or by ⋯'s Rename. Where the field would fall under
  9rem, Cancel and Save wrap under it. ⋯'s Rename opens it once the menu
  has closed, so the menu's focus return never takes the field's focus.
  Until KAN-825 there were four: the editor's title saved on a click away
  with no buttons, an upload's page had a labeled form of its own
  (`RenameForm`), and the row and the grid card each drew theirs. A
  labeled field across the list with "Save Name" came first, whose focus
  ring the list's scroll cut off. A sent resume keeps the name it went
  out under.
- **Delete asks first**, on every resume, in a popover hung from the
  trash that opened it (KAN-347, `DeleteResumeConfirm` in
  `delete-confirm.tsx`): the question, then Keep It and Delete Resume, in
  the order every delete's question has them (`ConfirmButtons`, KAN-817),
  as the dialog for several picked resumes does. Escape or a click outside keeps the
  resume. It opened under the card until KAN-347, below the row's notes
  and away from the icon, and pushed the cards under it down. Both went at
  one click until KAN-258. Deleting a resume keeps the files already sent
  from it. The card
  leaves the list as Delete Resume is pressed (KAN-388); a failed delete
  brings it back, with the error above the list.
- **No Sent card since 2026-10-18.** It listed every file the student
  downloaded or applied with (KAN-208), to download again or delete. Sent
  resumes are still kept on every Apply (a download keeps nothing since
  KAN-267), and a job posting's page still says "You sent <name> on
  <date>"; no screen lists them all or deletes one now.

## Uploaded resume page (`/resumes/uploaded/[id]`)

KAN-366: an upload's own page, opened from its card on the Resumes view,
so every resume opens inside WorkIt (a built one opens the editor, next).
Back (to the page that opened it, such as Experiences, else `/resumes`;
`(seeker)/back-link.tsx`), then **the editor's own title row** (KAN-825;
the editor's layout since KAN-799): the file's name (`ResumeTitle`, the
editor's h1 at the same size, renamed in place) with the star after it
(filled on the primary, Make Primary on any other), then at the right
"Uploaded Oct 21", **Download**, the page's one filled button, and the
trash (`ResumeDelete`, which asks first; a ⋯ with Rename, Make Primary and
Delete until 2026-11-19). Until KAN-825 the name was larger, "★ Primary" sat under it, and Make Primary,
Rename and Delete were bordered buttons. Under
it the editor's desk (`DESK`, `[resumeId]/slim-bar.ts`, 2026-11-23), its
sticky bar (a lavender bar with a ring and a shadow until KAN-576, then the
editor's white card until the desk) holding the page's one
tool, the zoom, at its end: the editor's control and its kept step
(`useZoom`, opening on Fit Width, with pinch to zoom), so both resume pages open at one zoom
(KAN-825; it opened at 100% and kept nothing until then); the desk ends at the window's foot and
the PDF scrolls inside it, so a zoom never scrolls the page (`DESK_SCROLL`); then the PDF, drawn page by page with the
editor's pdf.js preview (`PdfPages`, no click targets: an upload is read
here, its facts are edited in Experiences). The buttons and the date sat in
the bar until KAN-799, which wrapped the date under them on purpose. The
server reads the file
(`readUploadedResume`, which asks for the list and the file link together,
KAN-368), so the browser never opens the Storage link. A DOCX
cannot be drawn, so its place holds "This File Can't Be Shown Here" and
Download, and it has no bar. Rename turns the heading into the one
Rename form; Delete asks in a popover under ⋯, as a row's does, and
then returns to the Resumes view.
An id the student has no upload by is a 404; a list or file that fails
to load shows "This Resume Isn't Loading Right Now" with Try Again. The
title row never wraps: below `@md/main` "Uploaded" and Download's word
fold to the day and the glyph, the badge keeps its star, and the bar goes,
since even the zoom's 50% step is wider than the page there. On a phone
the pages take the width.

## Resume editor

`(seeker)/resumes/[resumeId]`, opened from a resume's card on the Resumes
view. KAN-209 proved the overlay; KAN-218 edits on it; KAN-219 adds the
phone layout; KAN-221 adds the assistant. The page loads the render, the bank, the resume's choices and
the profile (the header's fields), and shows the error state if any fails.
A **Back** button above the title returns to the page that opened the
editor (KAN-363, `(seeker)/back-link.tsx`), such as Experiences, else the
Resumes view (`[resumeId]/back.ts`), going back in history when that page
is the one before. It is drawn as the job posting page's Back is; until
KAN-258 the editor had no way back but the sidebar. The phone layout's
back arrow goes the same way. Back went to Resumes from everywhere, so a
student who opened a resume from Experiences landed on another view.

- **The page is the PDF itself** (ADR 0002): the render response's PDF,
  drawn with pdf.js on one canvas per page, never an HTML copy. Each of the
  response's boxes is a button laid over its line in percent of the page,
  so the targets follow the canvas at any width without a redraw.
- **The page is its own outline** (KAN-920): teammates and students found
  the editor too like Jobright's, a preview beside a side list of sections,
  entries and bullets, so the page itself moves and adds, and the Sections
  panel is optional. **Both pages have it**: the editor's own page and
  Tailor's review (2026-11-23). The review had none at first, as a page
  for reading its changes; the user wanted to move and add there too. A
  move or an edit of a changed line drops its suggestion, as any edit
  there does.
  - **The entry form opens from anywhere** (2026-11-23): the page's Edit
    and Add and the Sections outline share one form, drawn beside both
    layouts (`entryDialog` in the editor). It was drawn inside the
    outline, so the page's Edit and Add did nothing while the Sections tab
    was not showing: the panel closed, the Format tab, or Tailor's review.
  - **Hover a section heading, an entry or a bullet**, and a + and a drag
    handle (the Sections panel's six dots) show in the margin beside its
    first line (`page-handles.tsx`). Where each block sits is read from the
    line boxes (`page-outline.ts`, tested): an entry is its fields' and
    bullets' boxes, and a section, whose heading has no box, starts where
    the block above it ends. A section's handle clears its heading (Jake's
    lists sit 0.15in in, `INDENT`), and a bullet's clears its dot (`DOT`). The
    Skills section's left edge is where its lines start (the render's
    `skillrow` points), not its first skill's box: only skills have boxes,
    and they start after each line's bold label, so its handle sat inside
    the heading's words until 2026-11-23.
  - **Drag the handle** (pointer events, not HTML drag and drop): a brand
    drop line shows where it lands, among its siblings only (a bullet in
    its entry, an entry in its section, a section between sections). The
    drop is a move with Undo, as the panel's: an entry or a bullet shows it
    at once (`swapsOf`), and so does a section when it and its neighbour
    sit on one page (`sectionStrip`, `orderSwaps`; a section is a page
    setting, so across a page break it waits for its PDF). Near the
    window's top or foot the page scrolls under the drag. **It moves as
    Notion's blocks do** (2026-11-19, the user found it unclean beside
    Notion's): the block's picture, cut from its page's canvas, rides the
    pointer with a lift shadow while its source fades in place
    (`snapshot`, `Ghost`); the drop line is 3px; and a move or a hide on
    its way slides or closes on the page over 200ms, ease out
    (`MOTION_MS`, a strip's or a band's `t` in `PageCanvas`), where it had
    jumped there in one frame. With reduced motion it jumps. The click
    targets land at once. A typed line's or a new bullet's shift moves the
    handles too: the blocks are read from the boxes where the page shows
    them, and a handle sat a line off its block.
  - **The + means one thing where it shows**: on a bullet, a new bullet
    typed in on the page under it (below); on a section heading, a new
    entry in that section's form, put first in it (`place`).
    An entry's own rows (title, organization, dates) take only the handle:
    a + there read as either another entry or another bullet, which the
    user found made no sense (2026-11-18). A Lines section has no + yet.
    Each button is 24px, WCAG 2.2's smallest target.
  - **Each skill line is a block too** (2026-11-23, `group` in
    `page-outline.ts`): "Design: Figma, Prototyping" has the six dots, and
    no +. The dots drag the whole line up or down among the lines
    (`arrangeSkills`), and its menu holds Edit Skill Group, Move Up, Move
    Down and Remove From Resume. **Edit Skill Group is the one place a
    line's skills change** (`SkillGroupDialog`): its name, its skills as
    chips in print order, each chip a handle (drag, or the arrow keys)
    with its ×, and Add a Skill, in the Experiences page's Skills dialog's
    frame and chips. A + on each line, with a small form beside it, came
    first; the user chose the dialog. Every change there is this resume's,
    at once, with Undo; a × takes the skill off this resume, never out of
    the bank. Technical Skills' heading's + adds a new line with its first
    skill, from a short form hung from the section's tint
    (`SkillPopover`, `PICKED_BLOCK`). Both hold the usual shape: a group
    name at most 40 characters, a skill at most 60, and no name another
    line already prints. Moving one skill sideways on the page itself is
    not built: every move there reads only the pointer's height.
  - **A new bullet is typed in on the page** (2026-11-19, `newBullets`,
    `openNew`, `leaveNew`): a bullet's + or Add Bullet Below, or an entry's
    Add Bullet, opens an empty line at once under that bullet (or the
    entry's last one on this resume), and the caret in it. **Every number
    of the line comes from the page**, so it keeps whatever the Format
    panel sets (2026-11-19): it opens by the space between bullets on its
    own page (`bulletSpace`; LaTeX stretches it per page and with the font
    size, 2.92pt at 10pt and 4.74pt at 12pt on the test resume), its
    baseline sits as far under its top as a printed line's (the box's fixed
    ascent), and **its marker is its anchor's own, copied pixel for pixel**
    from the page as drawn into the space it opens (`Marker`, in
    `compose`), so a dot, a dash, a size or a font needs no number here.
    Measured at Latin Modern 10pt and at Lato 12pt with dashes: the marker
    within 0.2pt of its place, the text's baseline within 0.03 to 0.14pt of
    the PDF's. A dot drawn by the page came first: a guess, then
    measures taken against the page frame's outer edge, which a 1px border
    puts off the canvas, so the dot sat 0.6pt low and 0.7pt left, which the
    user saw. **Measure the page against its canvas's own rect, or a box's
    `style` percentages, never the frame's.** The dot is drawn only for an
    anchor over a page break (`DOT_LEFT`, `DOT_OVER`, `DOT_SIZE`: 7.35pt
    left of the text, 0.266em over the baseline, 0.273em across), as an SVG
    circle (a 3.4px `rounded-full` box was snapped to whole pixels and drew
    an oval). It is the field any line is typed in, its ring included, in
    the page's type and pure black ink, with no grey "New bullet" hint,
    which looked like no line on the page. Every typed line's text is pure black on white
    (`lineLook`): the app's near-black `text-ink` set it a shade off the
    printed lines; the page under it opens by a line and by each line it wraps
    to (`inserts` on `PdfPages`, a line of no height whose `by` moves what
    is under it, as a typed line's wrap does). Enter adds it and opens the
    next line under it; Enter or Esc on an empty line, or a click away from
    one, takes it away with nothing saved; Esc or a click away from one with
    text adds it. Added, its text stays drawn until the PDF that prints it
    paints, over its printed line once that PDF is in hand (`by` 0, no
    marker) and gone only as the page paints it (`drawn`); dropped as the
    PDF arrived, the text was gone for the moment the page took to paint.
    **An overlaid line moves only by the lines before it** (`livesShown`
    in `PdfPages`, the order `compose` opens them): the added bullet and
    the empty line Enter opens under it sit at one place, each counted the
    other as over it, and the empty field covered the added text for the
    seconds its save took (2026-11-19). On the save: the bank gets the bullet (`addBullet`), then this resume shows
    it after the bullet it follows (`bulletsWithNew`, tested), as one change
    with Undo, which hides it. The bank keeps it, as every form does. It
    opened the entry's form on an empty row until then, which broke the
    editing in place. A menu's item runs a tick after the menu closes: the
    menu hands the focus back to the handle once closed, and the new line,
    focused first, lost it there and went as an empty line does.
  - **A click on the handle with no drag picks the block and opens its
    menu** at the handle, as Notion's block handle does (2026-11-19,
    `actionsOf`, `BlockAction`, `BlockMenu`). The block takes a soft brand
    tint that multiplies into its ink, fading in, from its first line to
    its last (a section's from its heading's capitals, `HEADING_INK`, its
    `top`), as Notion's selection: a 2px brand ring came first, drawn from
    where the block above ended, and over Education it crossed the
    contact line. The toolbar's middle shows where it sits, as a breadcrumb
    ("Experience › Acme › Bullet 2", `Crumbs`); an open line shows its
    breadcrumb too, and a step of it picks that block. The menu is the
    app's ⋯ menu (`DropdownMenu`, anchored to the handle), its buttons
    alone in three groups: what changes it (Edit, Add), where it sits (Move
    Up, Move Down), and Remove From Resume, last and red. A heading with
    the block's name, the moves' ⌥↑ and ⌥↓, and a "…" after an Edit that
    opens a form were drawn first; the user found the menu off with more
    in it than its buttons (2026-11-19). A bullet's are Edit Bullet (opens
    it for typing), Add Bullet Below, the moves and Remove; an entry's Edit
    School (its form, for the dates and place the page does not type), Add
    Bullet (a new bullet typed in under its last one on this resume; its
    form on an empty row when it shows none), the moves and
    Remove; a section's Add <noun>, the moves and Remove (every entry, or
    every skill), with no Edit, since its heading has nothing to type.
    Remove is the panel's hide, with Undo, the bank keeping the item; a
    move keeps the block picked. Enter or Space on a focused handle opens
    it too. The item runs once the menu has closed, so the focus it hands
    back to the handle lands before a form the item opens takes it. With
    the menu, nothing a panel row does needs the panel. **A bar of icons
    at the block's right end came first**: a click there was far from the
    pointer, nothing on the handle said a click did anything, and its
    icons needed tooltips to read. **The menu is marked `data-block-menu`**,
    which the page's own press-away leaves alone: React passes a press in
    the menu's portal up through the page, and the page let go of the
    block the menu acts on.
    **Esc climbs**: an open line to its entry, an entry to its section, a
    section to nothing; it only closed the line before. **Option with an
    arrow moves** the picked block, or the open line while its field has no
    focus, and the handle's own arrow keys move its block.
  - Not on Tailor's review or a phone. Still open: empty sections drawn
    on the page, and the panel as an
    optional Outline (KAN-920's later slices).
- **Click a line and type** (`editor.tsx`). A text field opens over the
  line's first box, in type sized in `cqw` of the page (each page is a size
  container), so the typed text shows at once. The field is set in Latin
  Modern, the PDF's own font (`fonts/`, loaded with `next/font/local` on
  this page only), at the line's size, weight and slant, with its baseline
  on the PDF's, so its text covers the printed glyphs and wraps where the
  PDF does; before this, a wider fallback serif wrapped early and the field
  covered the lines below. The field's baseline comes from its font's
  own ascent and descent, measured in the browser (`metricsOf`), since
  each family the page prints differs: Latin Modern's numbers set every
  family until 2026-11-19. Its 1.5px ring (2px read too thick over the
  page's fine type) is a box of its own over the field (`ringed`), from
  0.82em over the baseline to 0.28em under it, so it centres on where a
  list's dot sits (0.266em up) and wraps the letters evenly: as the
  field's own line box it reached over the font's whole ascent and stood
  1.8pt above the dot beside it. It is the line's only outline while it
  is open: the
  line's own selected outline sat a few pixels off the field, and with the
  field's drop shadow it showed as extra lines under the ring, so both go
  while the field shows, as does a Tailor highlight's border. It opens with the caret where the press landed
  (`caretPositionFromPoint`, measured from the pages' top left, because the
  bar can change height in the same render). It saves after a 700 ms
  pause, on blur, on Enter, or when another line is selected; then the PDF
  renders again. Every save bumps one request counter and a response older
  than the latest is dropped, so a slow render never paints over a newer
  edit. A bullet's text becomes this resume's local variant; an entry's
  title, organization, location, GPA, coursework and honors and a
  project's tools line (KAN-738, box kind `tools`, typed as a comma list
  that the API splits) change the bank (user story 61), and the header's
  name, phone, location and links change the profile. A tools line has no Show/Hide:
  emptied, it clears the project's tools, so it leaves every resume that
  shows the project. It never wraps (a heading's row), so it types in a
  one-line field. `model.ts`'s codecs say how each field reads and saves; a
  detail line shows its printed label ("GPA: 3.81/4.00"), so the field
  covers the whole line. Dates and the degree line are built from several
  fields, so they are not typed here: the bar links to Experiences.
  The email is the sign-in address and is not typed either. A contact the
  profile lacks, or one this resume hides, has no line to click: the
  Header row, first in the side panel's Sections tab, holds every field
  (below), and a header line leaves the bar idle. Edit Header in the bar
  opened that row until KAN-586, and the bar's "Add Phone" and next-link
  fields went before it (KAN-436). Picking a wording (the assistant) drops
  the typed draft, so the field shows the picked text.
  Escape or Enter clears the selection (Enter saves first), and so
  does a press outside the page, the bar and the assistant (in Scout's
  panel), which carry `data-keeps-selection` (the assistant acts on the selected line).
  The phone editor keeps its own sheet: Enter there only saves.
- **The title row** (`ResumeTitle`, `[resumeId]/resume-title.tsx`) holds
  the resume's name, renamed in place as on Tailor's review: plain text
  with its pencil in `ink-meta` at rest (KAN-574: shown on hover alone, touch
  never saw it, and the name read as a plain heading), a faint outline when
  pointed at, and a click makes the name itself the field (`TitleField`,
  2026-11-19), as a Google Doc's title is: the same words, size and
  place, selected, a ring its one sign, and no buttons; Enter or a click
  away saves, Esc puts the name back, and an empty name keeps the old one.
  KAN-825 opened the lists' Rename form there (`RenameField`, above under
  Resumes, with Cancel and Save), which the user found a different editor
  opening in the title's place. It is
  the page's h1 here, at a sub-page's size (`text-heading`, `text-title` on
  a phone's column), and an h2 on the review (`text-subtitle`), under its
  step's sr-only h1. **The star** follows the name (2026-11-19; the
  Primary badge from KAN-825, when the editor showed no sign of it): filled
  on the primary, and on any other a button that makes it the primary at
  once, a failure putting it back with the reason under the title. The
  review has none. It spans the page and the
  column beside it, so the review's panel starts level with the bar.
  It was a plain h1 at heading size until KAN-411, and `text-subtitle`
  from then until KAN-825; a failed load still
  shows it over the error. At its right (KAN-799) **Download** (PDF, Word or LaTeX, each with its
  file's icon, `../download-menu.tsx`), the
  page's one filled button, and nothing after it (2026-11-19). The editor
  is the document and Resumes the drive, as Google Docs and Drive are: the
  title renames in place, **the star** after the name makes the resume the
  primary (`PrimaryStar`, filled on the primary; the Primary badge until
  then), the toolbar's **?** before the panel's button takes the tour
  (from 64rem, `docs/editor-walkthrough.md`), and a resume is deleted from
  Resumes. A ⋯ after Download (`ResumeMenu`, KAN-825) held Rename, Make
  Primary, Take the Tour and Delete until then. An upload's page draws the
  same row, with its trash after Download. Download and the status sat in the bar until KAN-799: Download as a
  secondary button among the tools, which left the bar while a line was
  open, and the status as "Saved, 412 ms", hidden below 58rem. Download
  keeps nothing (KAN-267) and holds a PDF with characters the font lacks
  for Download Anyway; the warning and any error show under the title
  row.
- **The sticky bar is the slim toolbar** (`Bar`, `[resumeId]/toolbar.tsx`),
  the same on this page and on Tailor's review (KAN-411), so a line's
  tools never cover nearby lines. It is a quiet white row
  (`--color-panel`) of editing tools only (KAN-799), in three groups that
  keep their places:
  `Undo Redo | the middle ........ Zoom (⋯) | Panel`.
  Every button on it is 36px: text buttons secondary `sm`, icon buttons
  ghost `icon-lg` (KAN-576). Idle, the middle is the page's tools: **Add
  Experiences** (this page only), **Fit to One Page** while the resume runs
  over a page (`FitButton`, its own glyph of lines pressed together, its
  tooltip saying by how much from the render's `lines_over`; it shared Cut's
  scissors until KAN-799), and **Cut From Resume** after a fit cut
  something, amber with the scissors. **With a line open only the middle
  changes, to the line's two arrows** (`lineTools`, KAN-586, the user's
  call): a bullet's or an entry's **Move Up** and **Move Down**. A header
  line, a skill and a lone entry have none, so the bar stays idle. Esc,
  Enter or a click off the page saves and closes the line. Each tool the
  bar dropped has a home that fits it better: a size changes every line of
  its kind, so it is the Format tab's; Hide, Hide Entry and a bullet's
  boxes are the Sections tab's Remove and the entry's form; a school's
  Show GPA and Show Coursework are boxes in its form ("On this resume");
  Add Bullet is the form's Add Bullet Point; Edit Header is the Sections
  tab's Header row; bold and italic are Ctrl or Cmd+B and I in a bullet's
  field. **Original** (the bank's wording back) went too: Undo takes back
  a wording, and Tailor's panel each of its changes; "Resume edits stay on
  that resume" (KAN-800) decides where a resume's own wording is undone.
  Until KAN-586 the open line also had its kind of text and size
  (`SizeStepper`), Bold, Italic, Add Bullet, Hide, Original, the GPA and
  Coursework switches, Edit in Experiences, Edit Header and Done, which the
  user found too many tools for one line, when the page formats groups of
  text together. Until KAN-799 the panels, the zoom, Download
  and More left the bar when a line opened, Fit moved after the line's
  tools, "Esc when done" and "Change this in Experiences." stood as text
  among the buttons, a bullet had no Hide or Original and a skill no Hide
  here (the phone had them), and Add Bullet was the bar's one filled button.
  A press on a bar button keeps focus in the field. A fit is one Undo step
  like any edit: Undo (or Cmd+Z) shows again everything it hid, and Redo
  hides it again. A one-page resume shows no count: a green "1 page" said
  what the page itself shows. No "Click a line to edit it." hint: the
  pointer's own highlight on a line says so. **No Ask Scout**: the top
  bar's Scout opens the assistant (below). **One row at every width**,
  idle and with any line open: words fold first, then controls move into
  More (⋯), which lists only what left (`../../CLAUDE.md`, "One row, never
  two"). **Until KAN-411 this page had its own full bar**, brand-tinted, with
  the hint first, the page count and Fit to One Page as one amber group
  (`FitNotice`, the phone's until KAN-586, now removed), a Done button, and
  Download and Ask Scout in both states, while Tailor's review had the
  slim one: a student saw two editor designs.
- **Tailor's review opens its views from a rail** (2026-11-23,
  `ReviewRail` in `[resumeId]/toolbar.tsx`): icons down the page's right
  edge for Suggestions, Sections, Format and Original, which fold away to
  a tab at the window's edge; `../../docs/tailor_resume.md`, "Suggestions",
  has why and what was tried.
- **On Tailor's review step the editor takes a Suggestions panel**
  (`suggestions`, a render prop; `tailor-review.tsx`,
  `../../docs/tailor_resume.md`, "Suggestions"). Only then does the page
  carry the run's changes: a see-through tint, so the PDF's text shows, on each
  changed line (`marks` on `PdfPages`), with a border on the lines of the
  suggestion in focus or open (`lit`). The card that sat beside a clicked one
  (`popup`) is archived (`POPUP_LIVE` in `tailor-suggestions.tsx`). A phone adds a margin dot per line (`dots`). The tints: an added
  skill green (`positive`, bordered in `positive-ink`), a new wording blue
  (`advanced`), an entry's bullets in a new order amber (`warning-fill`,
  bordered in `warning-strong`). There the page has no Experiences
  picker (a run's own removals have Undo), and the top bar's Scout
  stays the job search chat. The panel sits in the column beside the
  page; on a phone it is a sheet from the toolbar's Suggestions button. Undo goes through the choices PATCH
  (the wording back to the source's, the old order, the skill hidden),
  and any later edit of a changed item drops that change's mark. The
  run's record is in sessionStorage (`tailorEditsKey`, under
  `lib/local-drafts.ts`'s prefix, so Sign Out clears it): a reload in the
  same tab keeps it, and a new tab or device opens with none. `phoneBar`
  is a row the phone layout's header shows, since that layout covers the
  page: on the review always "Review Changes · Step 3 of 3" and Finish,
  the step's one primary action, then the no-record line when it shows
  (KAN-574). The job line is under the name in the title row, which shows
  the editor's `heading` (KAN-586), so the row no longer repeats it. `phoneBack` sends the phone's arrow to the review's
  Back target (`useTailorBack`, Choose Keywords, or Pick a Resume with no
  record), not to Resumes.
- **The phone layout has the desktop's two rows** (`phone.tsx`, KAN-586):
  on the page's ground, the title row (back arrow, the name renamed in
  place, the save status and Download, the one filled button, its word
  folded under 22rem, then on the editor's own page ⋯, KAN-825), then the toolbar in the desktop's white box
  (`SLIM_BAR`): Undo and Redo, Add Experiences, Fit to One Page (the
  shared `FitButton`), Cut From Resume, and at its end Suggestions on
  Tailor's review (`ReviewButtons`), the zoom toggle and the side panel's
  button (`PanelToggle`), which opens the panel as a sheet with the
  Sections and Format tabs as its title. Words fold by width
  (`PHONE_FOLD`): Add Experiences' first, then Fit's. Until KAN-586 the
  phone kept its old bars: a lavender top bar with the hint or the amber
  "3 lines over · Fit" notice, Format and Zoom as worded buttons, a bottom
  bar of Add Experiences and Cut From Resume, and separate Format and
  Header sheets; the user found it all over the place beside the new
  desktop design.
- **A toast says it first** (`fit-notice.tsx`, KAN-258): when the editor
  opens on a resume over one page, or an edit pushes one over, the app's
  own toast (`useToast`) says by how much in one line ("Your resume runs 3
  lines onto page 2.", or "Your resume runs to 3 pages." past two pages,
  `overText`), with Fit to One Page as its action. It goes on Fit, on its
  cross, after the toasts' 8 seconds, once the resume fits, or when the
  editor closes, since the bar's Fit to One Page keeps the same fix. It was
  a white card of its own until 2026-11-19: an amber warning disc, a
  title, two sentences, a scissors button and a cross, which the user
  found outdated and too dense; scissors are Cut From Resume's glyph, and
  Fit's has been lines pressed together since KAN-799.
- **Fit to One Page is the API's** (`POST .../fit`,
  `docs/cut_to_one_page.md`): bullets down to two per entry, then one,
  then whole entries, least needed section first, with skills, awards,
  certifications and schools on schedules, by the posting's rank on a
  tailored resume and by position on any other. It always reaches one
  page. Cut From Resume lists everything it cut: entries and bullets by
  section, and skills in a Skills group, a card a skill group, each with
  its own tick (`cutSkills`, `CutSkills`).
 - **The Header panel** (`header-panel.tsx`, KAN-436), after Simplify's
  Resume Header: a row per header field (Phone, Email, Location, LinkedIn,
  GitHub, Portfolio, Other Link, Additional Line), each a check box, its glyph and label,
  and its value. **The check box is this resume's** (`hidden_header`, a page
  setting, saved and rendered as one, with Undo); **the value is the
  profile's**, so a change shows on every resume. **Kept plain**
  (2026-11-11, the user's call): each field's label line is its check box,
  glyph and label, the field under it at the panel's left edge, and no
  sentence sits above the fields or under one (a line on what the boxes and
  values do, a note under the email and a hint under the Additional Line
  read as clutter). The name is not in it: it always prints, so it needs
  no box, and a click on it on the page types it like any line. A value saves as the student leaves its field (Enter or
  a click away), through the same typed-line path as the page
  (`saveText(HEADER, ...)`), so it has Undo. The email is read only (it is
  set in Settings' Contact & Links). Its fields are onboarding's own
  (`TextInput`, the label in `FIELD_LABEL` with its glyph,
  `(seeker)/link-glyphs.tsx`): a link
  is typed without "https://", which the API adds, as in Settings;
  Simplify's fixed "https://" prefix was not drawn, since no field in the
  app has one. **It is the Sections outline's first row** (KAN-586), the
  Header, which never moves, in the side panel's Sections tab: in Scout's
  panel on the editor's page, beside the page on Tailor's review, and in
  the panel's sheet on a phone. It was a side
  panel of its own beside Sections for a day; two panels for one outline of
  the resume was one too many. Format Options' Reset Formatting leaves the
  hidden fields, as it leaves the section order.
  **An upload fills the header's empty fields** (KAN-436, the backend's
  `services/header_fill.py`): the note under an upload (Resumes, intake's
  import card, the Jobs page's resume picker) adds "Added your location
  and phone to your profile." (`headerSummary`), and each value that
  differs from the profile's gets a line with Use This
  (`components/header-offers.tsx`), since the upload never overwrites one.
  Onboarding's Contact page shows what Save Resume added in its Location
  and link fields.
  **The Additional Line is one free text line** under the contact line
  (`resume_header_extra`, 100 characters), for what a resume header holds
  that has no field: a clearance, "Open to relocation". Simplify has no
  such field; one line was chosen over unlimited custom lines, which bloat
  the header, which Fit to One Page cannot cut, and which neither a hiring
  system's parser nor the autofiller can read.
 - **Moving is the Sections panel** (`sections-panel.tsx`, KAN-435, KAN-586):
  an outline of what prints, top to bottom, as Jobright's, opened from the
  toolbar's end beside Format Options. The Header comes first (above), then
  the sections; sections fold to their entries and entries to their bullets,
  and Technical Skills folds to its groups and each group to its skills.
  **Education, Experience, Projects and Technical Skills are listed even
  when empty** (2026-11-17, `printedSections`' `withEmpty`), with their Add
  (an empty Technical Skills' + opens a skill field, kept open for the next)
  and no Remove: a resume made with its header alone listed no section, and
  its student had no way to add a first school. Each
  row drags by its handle, or moves with the arrow keys on it. A section's
  order is a page setting (`section_order`), which Word follows too; an
  entry's, bullet's or skill's is a choice. **A skill moves within its group,
  into another group, or with its whole group**, and a group prints where its
  first skill does, so dragging a group renumbers its skills
  (`arrangeSkills`). **The outline's groups are the printed ones**
  (`printedSkills`, KAN-810): names that differ only in case or "&" are one
  group under one label, as `fields.skill_lines` prints them, and a skill
  already in its merged group is no move. A move to another group is this resume's alone
  (`built_resume_skills.group`: null the bank's, "" no group, else that
  group), never the bank's; a skill dropped on a closed group goes to its
  end, and a skill's arrow keys step past its group's edge into the next.
  **Three levels, three looks**: a section's name semibold at the label size;
  an entry, a group and the Header a medium note; a bullet or a skill a muted
  note; each level below a section one step in on a guide line. Until KAN-586
  an entry was as bold as its section at the same indent, which read as one
  flat list, and Technical Skills was a row with nothing under it. The panel
  wears the toolbar button's list glyph, and Format Options its sliders,
  never Scout's sparkle, which marks AI alone.
  **Each row acts on itself** (KAN-586, after Simplify's and Jobright's
  per-row controls), its actions showing while the pointer or the focus is
  on its line (always on a touch screen). The outline is two levels:
  sections, then entries (and Technical Skills' groups, then skills).
  **Remove** (trash) on a section, entry, skill group and skill takes it off
  this resume only, a hide with Undo, never a delete; Add Experiences puts
  it back. **An entry's row opens its form** (its name or its pencil,
  `outline-entry.tsx`, the Experiences page's own `EntryDialog` in resume
  mode): its fields and its bullets' words, which are the bank's (until
  KAN-800 makes resume edits local, so the form names the other resumes a
  save changes), and **this resume's bullet order and which bullets show**:
  each bullet has a handle (drag, or its arrow keys) and a saved one a check
  box in place of the ×, every bullet the bank holds listed, the ones this
  resume leaves out unticked (`entry-order.ts`). The order and the boxes save
  as one choice change with Undo, and a save that changed no field and no
  word never writes the bank. The bullets were a third level of the panel
  until then, cut at two lines in its narrow column, with a × that would have
  meant two things beside the form's. **"+" on a section's row** opens the
  same form for a new entry saved onto this resume (not in a Lines section),
  and **"+" on a skill group's row** opens a field at the group's foot; a
  skill the bank already has goes on the resume in that group instead of a
  second copy. A school's row shows its degree under its name. **One
  section opens at a time**, the Header among them (the user's call, for
  the load of reading it): opening one closes the other, and the Header
  opening from the page's header line closes the open section. It replaced the bar's up and down buttons,
  which moved one line one step and could not move a section. A phone keeps
  those buttons, since a drag there fights the scroll. **It is the Sections
  tab of the editor's one side panel** (KAN-586), beside the Format tab, with
  the toolbar's panel button at the bar's end to open and close it
  (`frontend/CLAUDE.md`, the bar). Sections and Format Options were two
  toolbar buttons that folded to glyphs and then into More until then.
- **The toolbar holds what acts on the line clicked; Format Options holds what
  acts on the whole resume** (`page-format.tsx`, KAN-435). With a line open the
  bar shows only the line's arrows (above, KAN-586); a size lives in the Format
  tab alone, named by its kind of text, since it changes every line of that
  kind: the bar's size beside bold, even named (`RoleTools`, until KAN-586),
  read as acting on the selection. Bold and italic are Ctrl or Cmd+B and I in a
  bullet's field (`richLine` sets them itself, since a browser's own shortcut is
  not certain), and they change the words where they stand: the field is a rich
  one (`contentEditable`), so no marker shows, on the phone's sheet too. Only a
  bullet takes them: a title or a date is printed in Jake's type. Bold or italic
  makes the words the resume's own wording, and Word stays plain.
  **Format Options is laid out as Jobright's Style panel** (2026-11-11), which
  the user found well organized and neither crowded nor cramped, in WorkIt's
  own style: **flat groups, not cards** (2026-11-11), each a name in a
  Sections row's type (13px semibold ink) over its settings' 13px grey
  labels, with a hairline between groups as the Sections tab has, and every
  group open (settings are scanned and changed across groups, so folding
  would cost a click per change), whose controls show the choice. Jobright's
  white cards, each titled over a hairline, came first and went the same
  day: no other card in the app rules off its heading, and boxed cards
  beside the flat Sections list read as two designs. **Font** (Font Family, a menu of nine, each drawn in itself with the look it
  stands for, the closed menu showing that look too; then a size per kind of
  text in a 2 by 2 grid, Section Headings among them, which have no line to
  click, each with a field to type the points in between - and +; the
  toolbar had the same control until KAN-586); **Content Style** (Date Format, a menu
  that shows how each reads; Bullet Icon, two tiles that draw a dot and a dash
  before grey lines; Section Lines, a switch); **Layout** (Header Alignment,
  Left, Center or Right; Education Order, two tiles that draw the two rows in
  their order, the school bold and the degree italic, as the page sets them;
  Experience Order, Role First or Company First, and Project Tools, Tools
  Below or Tools After Name, each two tiles drawn the same way, 2026-11-17:
  resumes order a job and a project's line both ways, and the order is the
  resume's to choose, not the entry's, so one student's finance and tech
  resumes can differ; `companyLeads` in `page-format.tsx` tells the editor's
  fields that the company now takes the bold row);
  **Spacing & Margin** (a slider each for Section Spacing, Entry Spacing,
  Line Spacing, Top & Bottom Margin and Side Margins, with the value at the
  right, an info button with what the first two space, and Align Text Left &
  Right, a switch for justified text); then **Reset Formatting** across the
  foot, always there and off while nothing is set. A typed size
  applies on Enter or on leaving the field, goes to the nearest half point inside
  its limits (Your Name 14 to 36, Section Headings 9 to 18, Job & School Titles 8
  to 16, Body Text 8 to 14), and Escape or what is not a number puts it back.
  **A slider stops only at the API's values** (Section Spacing 0, 4, 8 or 12
  pt; Entry Spacing 0, 2, 4 or 6 pt; Line Spacing 1.0, 1.15 or 1.3; each
  margin 0.5, 0.75 or 1 in) and **commits once, when it is let go**, or once
  per arrow key: the value at its right follows the pointer meanwhile, but
  each change compiles the PDF, so a compile per stop crossed would queue
  them. On
  Tailor's review it opens
  in the Suggestions column, with the same X, and one column shows at a time. On
  the editor's own page it opens in Scout's panel, as the Experiences picker
  does; below xl that panel floats over the page instead of taking room
  beside it (`ScoutTakeover`'s `float`, KAN-576), since docked at 1024 it
  left the resume 414px wide with about 4px text. On a phone it is the Format tab of the side panel's sheet, under the toolbar's Undo (KAN-586). Each
  pick shows on the page, saves on its own, and Undo takes it back. It held
  eleven controls in five groups until 2026-11-01, then five that left out the
  font and a size per kind of text, which the user found missing. Text
  alignment, the bullet's shape and the header's alignment left on 2026-11-01
  and came back a day later with Date Format and Education Order, once
  Jobright's panel showed they were missed. Until 2026-11-11 the panel was
  five small groups (Font, Text Sizes, Layout, Style, Content), with Spacing
  one three-way choice (Compact, Regular, Relaxed) over line, section and
  entry spacing and Margins one over top and side, so a resume set any other
  way showed no choice picked; each setting is its own control now, so every
  resume shows as it prints. **Still to come, each needing renderer work:**
  a template choice, the page size (A4), the skills layout (Jobright's comma
  lines, bullets or two columns). **No Accent Color** (KAN-586): Jobright's
  five swatches were here for a day, and the user took them out as
  unprofessional for a student's resume; a resume set to a colour before
  keeps it until Reset Formatting. **Custom sections** (KAN-498) are the bank's, made on the
  Experiences view, not here: the Experiences picker and Cut From Resume
  group their entries under each section's name (`groupsOf`), and the
  Sections panel lists them where they print (`printedOrder`, the backend's
  `printed_order`: a Summary first, the rest last until dragged; a drag
  writes their `custom:<name>` keys into `section_order`, and one that no
  longer prints leaves it).
- **Add Bullet on the page was removed** (KAN-586, the user's call). From
  KAN-435 it drew an empty line under the open bullet, or at the foot of the
  open entry's, typed in place, and saved nothing until it had words. Once
  the toolbar's Add Bullet went with the line's other tools it had no way
  in, and the entry's form already adds a bullet (Add Bullet Point) and
  places it on this resume where the form lists it, so two ways to do one
  thing went down to one. Its code is in git history (`add-bullet.ts`,
  `newLine`, `startBullet`) if a quicker in-place add is wanted again.
- **The Experiences picker** (`experiences-picker.tsx`, KAN-440): the whole
  bank beside the PDF, where a student picks what the resume shows. The
  resume is the part of the bank that is on, so each entry, bullet and skill
  has one control, and adding and hiding are one act. **Add Experiences** on
  the toolbar, a secondary button as Download is, always there on this page, opens it in Scout's panel, under its own
  mark, since it is not Scout. The panel shows one thing at a time and holds
  no switch: the top bar's Scout goes back to the assistant (`away`, in
  `scout-store`), and a Scout / Experiences switch only took up the panel's
  top. The panel closed goes back to Scout. **It opens as one line for each
  group**, its mark, name and "2 of 3 added", and a press opens the group's rows:
  every entry at once was too much to read. **Skills end with Remove Skills
  Section** (KAN-435), which takes every skill off in one step, even while the
  list is narrowed, so no heading prints; Undo takes it back. With none left it
  reads Add All Skills, for the skills listed, so a section cut by mistake does
  not cost a click per skill. **Two controls narrow it**: a
  resume button that opens the shared resume dialog (`ChooseResume`, which
  the Experiences page opened from its Showing card until its toolbar took a
  resume filter, 2026-12-03), and Filters at the row's right
  (`FieldFacet`), groups only. A narrowed list opens its groups, since it is
  already short. A row of tabs, then a menu that also held every resume and
  a "Not on This Resume" tick, read as a settings page. The rows
  are the Experiences page's (`EntryRow`), one per job however many copies
  the bank holds, with the copy that prints as the row. Turning a row off
  takes every copy that prints. **A bullet keeps its place on or off**:
  the resume's order, then bullets with no row in the bank's order. Off
  bullets went to the end until 2026-11-01, so a tick moved the list under
  the pointer and the next click hit another bullet (a student saw a
  bullet "missing" and a second one come back). A bullet has a control only while its entry
  is on, and an entry with every bullet off stays on as a heading, as a
  line's Hide leaves it. Each pick goes through the same save and render as
  any edit, so Undo takes it back. It only picks: typing stays on the PDF.
  Not on Tailor's review, where a run's own removals have Undo. **It was
  "Not on This Resume", a wall of buttons under the page**, past both pages
  of a long resume, then a Hidden panel that listed only what was missing;
  students could not see their bank beside the resume, and "Hidden" was false
  for an item they had never hidden.
- **Cut From Resume** (`CutPicker` in `experiences-picker.tsx`): what Fit to
  One Page cut, in the Experiences picker's layout but amber, Fit's own
  color, with its scissors as the panel's mark. Its toolbar button sits
  beside Add Experiences and shows only while something a fit cut is still
  off the page (or its panel is open); on a phone it is a scissors glyph in
  the toolbar that opens a sheet. Tailor's page has no Add Experiences, so there it stands
  alone, and its list opens in the column beside the page, as Format
  Options does (KAN-524). Groups by section, all open, each "1 of 3 added back"; no
  resume or group filters, since a fit cuts a few items. **It shows only
  what Fit cut.** A whole entry Fit cut is the bank's row with its own tick,
  and comes back as the copy Fit cut. An entry Fit only trimmed is its name
  as a label and a tick on each cut bullet or coursework line, with none of
  the entry's other details: it is still on the page, and drawn whole it
  read as an entry that was cut. **A skill shows its name once** (KAN-504,
  `skillCopies`, as the picker shows it): two uploads can each hold
  "Python", a resume that showed both printed it twice, and Fit cut both,
  which listed it twice. A tick puts back the first copy Fit cut, and only
  it, so the page prints the name once; an untick takes off every copy
  that prints. A tick goes through the same save as any pick, so Undo takes it
  back. A row stays once it is back, ticked, so a wrong tick can be undone
  here too. The list is every fit in the tab, read from each fit's `undo`
  body (`addCuts`), kept in sessionStorage per resume (`fit-cuts.ts`): a
  reload in the same tab keeps it, a new tab starts without it. It was in
  memory for a day; a reload lost it. Undo is still empty after a reload,
  which is fine: each item has its own tick.
- Skills can be hidden but not moved: they print grouped, and a move
  inside a group is still open.
- A failed render shows "This Resume Isn't Loading Right Now" with the API's
  message and a Try Again link; a failed save shows the API's message above
  the page and keeps the last PDF.
- **The editor draws before its PDF compiles** (KAN-368). The page starts the
  LaTeX render without awaiting it; `editor.tsx` reads it with `use()` inside
  a `<Suspense>` around the page area only, over a Letter-sized skeleton with
  its own error state, so Back, the title and the bar do not wait on the
  compile. Until the first render lands, the bar's panel buttons and zoom
  are bars, not their names in grey (KAN-561). Line editing, the assistant and the Experiences picker stay off until it lands, and
  the phone's "Click a line" is not offered when the first render failed. pdf.js starts
  downloading as the editor mounts. The editor and an upload's page each have
  a `loading.tsx` in their own frame.
- **On a phone** (`phone.tsx`, the KAN-201 prototype's variant A), below
  40rem of window width, the editor's same state and saves take a different
  layout; `editor.tsx` only hands them over, so the two layouts never save
  differently. The page fills the width and stays the editor. A tap on a
  line opens a bottom sheet with **no scrim** (the page above still scrolls
  and takes taps) holding the line in a **16 px field** (smaller, and iOS
  Safari zooms the page on focus), the sticky bar's actions at **44 pt**
  (Apple's smallest touch target), and **previous and next arrows** that
  step through the boxes in page order (page, then top, then left), so a
  mis-tap on a 7 px line costs one press. **Zoom** draws the page at two
  times the width, scrolled sideways; Fit Width undoes it. Its two rows are
  the desktop's (above, "The phone layout has the desktop's two rows"). The
  line's sheet holds the desktop bar's tools (`lineTools`), the two arrows,
  under a rich field like the desktop's (a textarea showed the `**`
  markers). Over one page the toolbar's Fit button and the toast say so;
  the "Tap a line to edit it." hint went with the old top bar: the title
  row has no room for it, and the desktop has none either.
  **Still open:** whether a first-time phone user finds that a line opens
  on a tap, with no hint and no pointer to light it. The selected line scrolls to the
  middle of the page area. The Experiences picker opens from the
  toolbar's stack glyph in its own sheet (with a scrim). The layout is a
  fixed layer over the seeker shell, bar included, **rendered in a portal
  to `<body>`** (KAN-574): inside the shell's `@container/main` it was
  fixed to the page area, so it sat 64px low and the bottom bar it had
  then ended past the screen. It is
  **sized to `window.visualViewport`** (height, moved down
  by its offset): the iOS keyboard covers the layout viewport instead of
  shrinking it, so a layout sized to the window would put the sheet behind
  the keyboard. The back arrow goes where the desktop's Back goes; on
  Tailor's review, to the step before (`phoneBack`). The first paint
  is the desktop layout (the server cannot know the width), then a phone
  switches. Manual checks on a real iPhone: the sheet stays above the
  keyboard, and the field does not zoom; and the render time on cellular
  data, read from the "resume edit round trip" performance measure in
  Safari's Web Inspector (the bar said "Saved, N ms" until KAN-799).
- **The assistant** (`assistant.tsx`, KAN-221) **opens from the top
  bar's Scout, in Scout's panel** (KAN-411): the editor takes the panel
  over (`ScoutTakeover`, as the Experience Bank does with intake), under
  "Scout · Edits this resume as you talk", so the page has one way to
  Scout. It shares the panel with the Experiences picker (above), and stays
  mounted under it. The panel's header and X close it. Until the first render lands
  the panel stays Scout's job chat, since the assistant reads the page
  count and acts through renders. Not on Tailor's review, whose Scout
  stays the job chat. Until KAN-411 it opened from Ask Scout in the
  sticky bar and docked beside the page (the KAN-195 prototype's variant
  E); with Ask Scout gone from the bar, the top bar's Scout opened only
  the job chat, which left desktop no way to the assistant, so the panel
  took it in. Its root is a div: the panel or the phone's sheet holds
  it, names it and draws its close button. On a phone, while
  `ASK_SCOUT_LIVE`, Ask Scout in the toolbar or in a line's sheet opens it
  in its own sheet. It stays
  mounted while closed, so closing it keeps the chat; nothing is
  stored. The look is intake's (variant G:
  lavender panel, Scout's mark) and the bubbles, dots and composer are
  Scout's `chat.tsx`. It does four things, all through the editor's own
  saves: Fit to One Page, hide and move the selected line, and **Make it
  shorter** for a bullet, which shows the old and new wording with Use This
  (saved as this resume's wording) or Keep Mine. **It does no other
  rewording**: a typed message goes to `POST .../assistant`, which only
  names one of those actions, and every line it says is the API's fixed
  text (backend/CLAUDE.md, "The editor assistant"). The chips (Hide it, Move
  it up, Fit to one page) act with no AI call; Make it shorter and typed
  messages spend one of today's assistant messages ("N messages left
  today"). The sticky bar stays the free path for everything. Manual
  checks: a typed "hide this" on a selected bullet hides it; Make it
  shorter waits for Use This; the phone sheet opens from both buttons; a
  click in the panel keeps the selected line.

## Scout panel

Scout, the job assistant, lives in `components/scout/`; its brain is the repo's
`scout/`, so read `scout/CLAUDE.md` first. `scout-store` holds the one chat per
tab (a module store, so no provider). `scout-panel` docks beside the page, never
over it, and opens only on a click (the Jobs page's Import Your Resume
counts: `/experiences?import=1` opens it on arrival, then drops the param). A page
can take it over (`scout-takeover.tsx`: the Experience Bank's intake, the
resume editor's assistant): the
page's content replaces the chat and the panel widens to 448px. It stays mounted and opens in two moves: its
room appears at once and the page settles into its new width, while the panel
slides in from the window's edge (`docs/motion.md` has why). Escape or its X
closes it and hands focus back to the bar's launcher, which shows pressed while
the panel is open. The launcher is archived (`SCOUT_LAUNCHER_LIVE`, 2026-11-01),
Ask Scout is hidden (`ASK_SCOUT_LIVE`) and Fill With Scout is off
(`FILL_WITH_SCOUT_LIVE`, KAN-732), so Scout has no way in for now. While Ask
Scout is off the panel shows only for a page that holds it, so neither
Scout's chat nor the editor assistant shows; the resume editor still takes
the panel for its toolbar's views. `chat.tsx` holds the message bubble, typing dots and
composer (with the mic, `use-speech-input`) and Scout's mark, shared with
intake on the bank page and the editor assistant; the panel's header wears
the same mark (KAN-257), where a brand-tint circle with a hand-drawn
sparkle had made the panel and its chat look like two assistants; each takes who is talking
as a prop. `stream.ts` mirrors the API's NDJSON events, which
`app/api/scout/` (the one route handler, since the reply streams) forwards with
the session's token. `reply-text` renders a reply's **bold** and "- " bullets,
the prompt's whole formatting vocabulary, with no markdown library (a reply
stays escaped text otherwise).

## Applicant onboarding

/onboarding/applicant is a wizard of one-question pages (KAN-231), outside
both shells, redrawn after Figma's sign-up on 2026-11-16: a 50/50 screen,
the question on the white left half and a live mock of the student's Jobs
page on the right (`onboarding/applicant/onboarding-form.tsx`,
`preview-panel.tsx`). Below lg the right half is hidden and the question
column is the whole screen, centred at 672px (`GUTTER` in
`onboarding-form.tsx`, shared by the header, the page, the footer and the
signed-in line, 2026-11-17): left-aligned at full width, a tablet showed
the question in its left half beside empty white, which the user found not
responsive. Below sm the footer stacks: the progress bar runs the full
width over the skip and the forward button, which takes the rest of its row. **Each page asks one question, and no page
scrolls** (2026-11-17): Role; Job Type; Start Date (only once Internship is
picked, `skippedPage` in `steps.ts`); Experience Level; Where ("How do you
want to work?", the workplace); Location ("Where do you want to work?",
skipped when Remote is the only workplace picked, since a remote job has no
office to reach); Pay; Resume; Authorization; Sponsorship; Contact (where the
student lives); Links. Start Date, Sponsorship and Links were the second
half of Job Type, Authorization and Contact until those pages ran past a
laptop's window (Contact by 273px at 1440 x 800). Every page fits 1440 x 800
and 1366 x 680, the window a small laptop leaves inside the browser, with
no scroll; each page's block is centred down the column (below). The pages
were made shorter to fit (Role's search into a dialog) rather than squeezed
under the logo, which read as pushed to the top. Under 760px of height (the
`short` variant in `globals.css`) the logo bar and the padding tighten, the question drops to 28px, answer tiles to 48px and the
gaps tighten. Pay's line under its
Hourly/Yearly switch shows only when one unit is greyed, to say why. Role, Job Type and Workplace need an answer or Not Sure Yet
before Continue. **A skip says the student is unsure, not done**
(2026-11-17): onboarding treats the student as someone who may not yet
know what to pick, even what role they want, so **every question page has
Not Sure Yet** (Role, Job Type, Experience Level, Where, Pay,
Authorization; `UNSURE_PAGES` in `onboarding/applicant/steps.ts`). It
clears the page's answer, which on the Jobs page means every option there,
and moves on; the preview's chip for that page then reads "Any role", "Any
job type", "Anywhere" and so on, and a student unsure of their role sees a
mix of postings (Software Engineer, Data Analyst, Product Manager;
`ANY_ROLES` in `preview-jobs.ts`), never an empty list. The resume has
Decide Later instead, since whether to set one up now is a task, not a
preference. Contact has none: its fields are all optional and Find Jobs goes on
without them. On Pay, Not Sure Yet does what the Any Pay tile does; it stays
so the footer is the same on every question. "Skip for Now" and "Skip" read
as opting out, and Role, Job Type and Where, with no way past, told an
unsure student to guess. Level's line says what Not Sure Yet does ("Not
sure? You'll see every level.").
**Start Date is tiles** (`StartDateChoices`): the next six upcoming seasons,
where nearly every posting is, and Show Later Dates for the rest. **Pay asks
one thing, the pay the student aims for** (`PayChoices`; "What pay are
you aiming for?", a goal rather than "What's the least you'd take?", which
asked for their worst case): Any Pay first
(the line under the question says many jobs list no pay and a minimum hides
them), the Jobs page's presets as tiles in words ("$80k+ a year"), Hourly or
Yearly as a segmented control on every visit, the unit the picked job
types aren't paid in greyed with a line saying why (`payUnits`: internships
and part-time jobs by the hour, full-time by the year, contracts and mixes
either way, both with none picked; until 2026-11-17 only internships were
hourly, so Part-Time and Contract offered a salary alone, and the switch
hid when the job types offered one unit), starting on the unit Job Type
set (a change of job types that rules the unit out moves it and clears the
goal), and a field for a goal of their own, shown as
money while it is typed ("$90,000", "$22.50"; `pay-format.ts`, tested). The filter's SalaryPicker (two rows of
pills and a minimum-to-maximum pair whose example placeholders read as
filled values) stays in All Filters and Settings, which keep the range. **Role offers eight
hand-picked roles as tiles** (`POPULAR_ROLES`, 2026-11-16): Software
Engineer, AI/ML Engineer, Data Scientist, Data Analyst, Product Manager,
Financial Analyst, Mechanical Engineer and Electrical Engineer, so each main
group of students (CS, data, product, business and finance, the classic
engineering majors) picks in one click, and each has enough postings for a
first feed. The eight with the most postings were tried first: Sales
Representative and Nurse are posted in bulk, but no student had picked
either, while 13 of 22 saved profiles picked Software Engineer. Revisit the
list by what students pick once a few hundred have signed up. **Location is laid out
as Role** (2026-11-17, `PlaceChoices`): eight states as tiles (`POPULAR_PLACES`:
the seven with the most postings on that day, California, New York, Texas,
Massachusetts, Illinois, Florida and Virginia, with Washington for its tech
employers), and Search All Locations for every other state and country. It
was the second half of Where, a Choose Locations button under the workplace
tiles, which read as an extra; Where now asks only how. It is not Contact's
"Where do you live?": a student may live in one state and want jobs in
another, so the two stay apart. The tiles are
picked with one click as Figma's role page offers its roles, and under them
one Search All Roles button opens a dialog, Find Your Role, with the search
of the rest (`MoreRoles` in `role-step.tsx`, 2026-11-17), its list already
open and filling the dialog, scrolling inside it, as a phone's picker is
(`SearchPicker`'s `inline`): a collapsed field that unfolded into the
dialog's empty room read as odd; the roles picked
there show beside the button as chips, each with its cross, and a tile's
pick is not repeated as a chip. The search sat on the page under "Looking
for something else?" until then: its list opened over the page's foot, and
the room the picker made for it scrolled the page, which the user found
annoying.
A search list alone made all 48 a scroll; Settings keeps the search alone.
"Or search all 48 roles" was the first line there: a count tells a student
nothing, and it did not say a role could be typed. **A role WorkIt doesn't
list can be typed** (2026-11-16): when no role has the typed name, the
list's last row is "Add “UX Researcher” as your own role" (Enter or a
click), and the role becomes a pill, a filter chip and the preview's card
titles like any other. It is saved in the first saved filter (`custom_role`, at
most 5) and the Jobs page finds it in job titles, as one Role filter with
the listed roles; its Role dropdown lists the typed ones first, to untick,
and All Filters adds them the same way. A typed role satisfies
"Pick a role to continue". **Contact's Find Jobs saves
everything and opens /jobs**, so a student goes from sign-up to their jobs
with no install in between. Until 2026-11-16 the first page held all seven
job preferences and Profile six more, under a five-mark step rail, and
setup ran on through Availability, the extension's install, Add Claude and a
practice batch before the Jobs page: a student scrolled long forms under
one heading and met a Chrome install before seeing a job. Availability,
Citizenship and Visa Status and Security Clearance left onboarding then;
Application Info asks them. The extension's three pages are now a track of
their own (`onboarding/applicant/steps.ts`), opened only by
`?step=extension` (below). Start Date shows only once Internship is picked,
and unpicking Internship clears it: a saved season keeps only the jobs that
name one, which a new-grad role rarely does. Preference Tags, free-text
skills, were dropped (KAN-231): the feed has no filter for them.

**The left half is one question, in the app's own controls.** The logo at
the top left on every page; from a track's second page, Back above the
question, drawn as every seeker Back is (`BackLink`'s look: a small
secondary button with its arrow, which leans back on hover); the question as
the h1 (28px, 40px from lg, semibold) with one line under it; the page's
controls; and at the foot the progress bar and the forward button (`Button`,
`lg`, the page's one main action). Only the 50/50 layout and the progress
bar come from Figma: a bare chevron in the logo's place, Figma's own Back,
was replaced on 2026-11-16, since no WorkIt screen uses one. **From lg each
page's block (Back, the question, its controls) is centred down the column**
between the logo bar and the footer, as Figma's are (2026-11-17, `lg:my-auto`):
top-aligned under the logo, even with 48px over it, the user found the
question too high. It was top-aligned from 2026-11-16, since centred the
question moves as each page's height changes and a field low on the page left
its dropdown no room; onboarding's long lists now open in dialogs (below). Below lg it stays
top-aligned, as a phone's form is. A long page (the resume's reading, Contact) runs down the
column, with the footer sticky. **A rule tops the footer while anything runs
under it** (2026-11-18, `under` in `onboarding-form.tsx`: an
IntersectionObserver on a marker at the content's end): `border-surface`, the
top bar's rule, on the editor step and a long upload review, so Continue reads
as onboarding's bar and not one of the editor's controls; none on a question
page or once the content's end is in view. **A dropdown never runs under the footer**:
the footer is `data-panel-foot`, and `SearchPicker` ends its list above it
and, under such a foot, opens down whenever its shortest height fits there,
since flipped up it covered the question; Start Date's and Location's lists
were cut off until then. **A long list is searched in a dialog, never a
dropdown on the page** (2026-11-17, `onboarding/applicant/search-dialog.tsx`):
Role's other roles (Search All Roles) and Location's other places (Search
All Locations) are a button with the picks beside it as chips, and the dialog's
list is open from the start (`SearchPicker`'s `inline`). On the page, a list
short of room above the footer scrolled the column up to open at full height
(the lift, adding room under the picker), so the page scrolled, which the
user found annoying, first on Role and then on Location; the lift is gone.
A new search on an onboarding page uses `SearchDialog`. From lg the screen is one window tall
and only the left column scrolls, its scrollbar's room kept on every page.
Each new question takes focus, so a screen reader reads it out, and rises
in.

**A progress bar, not a step rail.** A thin bar at the footer's left fills
as the student moves through the track (`progress` in `steps.ts`, drawn by
`scaleX`), as Figma's does. The five-mark rail it replaced
(`components/stepper.tsx` at `lg`, KAN-259, KAN-572) named steps that each
held several pages, so a mark stood still while the student moved on.

**The footer holds the bar and the buttons (KAN-572).** The one forward
button on the right (Continue; Read Resume, Save Resume on the resume page;
Find Jobs on Contact), and a skip beside it in muted ink (`ghost`): on
a question (Not Sure Yet) or the resume (Decide Later) it clears that
page's picks and moves on; Skip Setup and
Skip Practice leave the extension track for /jobs. Where the forward button
can never turn on, the skip is the main button in its place: Skip for Now
on Add Claude until Claude is added, and Skip Setup on Extension when there
is no store listing. An error is a banner across the footer's top
(`role="alert"`), and while the forward button is off a line says why
("Pick a role to continue."), named by the button's `aria-describedby`.
It is for screen readers only (2026-11-16): on screen it read as an error
before the student had done anything, and the grey button already says it.
It shows only while an entry is open in the resume's editor, a reason that
may be scrolled out of view. Below sm the buttons fill the row under the bar.

**The right half builds the Jobs page (2026-11-16, `preview-panel.tsx`).**
Figma's shows the new file with the name just typed on its cursor; WorkIt's
shows a window titled Your Jobs: filter chips over three job cards. **The
chips are the answered ones plus the page's own** (2026-11-16): an
answered chip takes the brand tint and the answer ("Software Engineer +1",
"$35+/hr"), and the page's unanswered question is the one dashed chip, and
it pulses, so the row grows as the student answers. All six at once, five
dashed and empty, wrapped to two rows on the first page and read as a form
still to fill; showing one chip at a time was weighed and turned down,
since the row building up is how the student sees later pages shaped by
earlier answers. **The cards
follow every answer** (`preview-jobs.ts`, tested): each role on the Role
filter has three well-known employers that hire for it, with their logos
from the favicon host (`FaviconLogo`), so Data Scientist brings Meta,
Spotify and Uber, and two roles take turns. Each employer's card names
its own team ("Software Engineer, Payments" at Stripe), so one role never
shows one title three times. The job type and level change the titles
("Software Engineer Intern, Search", "Senior Software Engineer, Search",
"New Grad Software Engineer, Search"), the workplace and place the line under
them, and a minimum pay drops a posting under it, as the Jobs page would; a
new card rises in. With no role picked the list is
one line, "Pick a role to see your jobs", in a dashed box the cards'
height: grey skeleton cards read as a page still loading. A saved resume
gives the cards match scores, which pop in with their rings filling; before
it the cards have no ring (a dash on every card for five pages read as
broken). A role added
to the filter needs a row in `preview-jobs.ts`, or it shows Google,
Microsoft and Amazon. The window's corner is a profile glyph: the email's
first letter read as someone else's avatar. The resume, Authorization and
Contact pages pin a card over the window's corner: the resume's state, the
two answers, and the location with a tile per link. The postings, their
pay and the scores are made up, as the landing page's are, so the panel is
`aria-hidden`. **Every visit starts blank** (2026-11-16): a student who
saved answers before (a finished onboarding, or Settings' old Job
Preferences) found their chips and cards filled on the first page with no
reason given, so the wizard no longer opens on them (below). The extension track's right half is the
showcase (`showcase.tsx`): three scenes of what WorkIt does on one clock,
scaled to fill the half, decoration over made-up data, still under reduced
motion.

**The question speaks as the page; Scout is gone (KAN-259, KAN-732).** Scout
sat on the left half from lg (an avatar, "Your WorkIt job assistant" and a
bubble that typed a tip on every step) until KAN-732: it acted on nothing
while Scout's chat is off, and every tip repeated the step. **The resume
page asks two questions**: "Upload your resume" while the student picks a
file, and "Check what WorkIt found" once the reading is on screen
("Already Uploaded" keeps the first, with nothing to save). The second
rises in and takes focus like a new page's, and the column widens to hold
the reading. The dropzone has no heading of its own: the h1 asks for the
file. **The reading is drawn as the Experiences page draws a bank** (KAN-732):
under the file's name (no "Optional") and one note for the whole reading,
"Check that every detail from your resume is here, and make any edits you
want before you save." **No field or entry is marked for checking**: the
student looks the reading over once, not field by field (the user's call,
2026-11-08), so where the AI and the parser disagree the reading keeps the
AI's value and says nothing (`backend/app/utils/CLAUDE.md`). Then a card per section
with the bank's heading and `EntryRow`s, every entry open with its details
and bullets and no chevron, unlike the bank's closed rows, so the whole
reading is in view, and every card shows all its entries, with no Show
All and no section's list (KAN-740). Each entry's pencil opens the bank's
entry form, "Edit Project" (`EntryDialog`, KAN-740: Save, Cancel, and
Delete, which asks across the form's foot and says the entry is not saved
and the file does not change). An entry
that lacks a date or an organization warns as on Experiences. A project's
tools show and edit as on Experiences and go back in the confirm's
`reading` (KAN-738). Skills are
the bank's purple chips in their groups, and their pencil shows each ×,
with Done to end it. Save Resume waits while an entry is open, and the
footer says why.

**Nothing but the questions (2026-11-17).** "Signed in as … Not you? Sign
Out" closed the wizard under the footer from KAN-259; the user had it
removed, since it crowded the buttons and a student setting up for the first
time needs only the questions. Onboarding has no Sign Out now: sign-in
brings an unfinished applicant back here, but no seeker page is locked to
them, and every question has Not Sure Yet, so the way out is to finish (or
skip through) and use the app's account menu. As a Sign Out button at the
top right of the form (before KAN-259) it read as part of the step; don't
put it back there.

**Authorization, Sponsorship, Contact and Links ask what every application
asks (KAN-283).** Authorization to Work and Visa Sponsorship are a page
each (yes or no as dots, named by the page's question; pressing a picked
answer again clears it). Contact is where the student lives, typed as forms
ask it ("Stony Brook, NY"), and Links is LinkedIn, GitHub and Portfolio or
Website (KAN-372, `onboarding/applicant/contact-fields.tsx`); a saved
resume's header fills them first (KAN-436), and the line under the question
says so. **Their right half is an employer's application** (2026-11-17,
`application-panel.tsx`): the student's first preview job's form, its rows
these four pages' fields, filling and ticking as they answer, the page's own
rows pulsing, under "WorkIt fills these in for you". ONE GRAPHIC A STAGE:
the Jobs page for the feed's questions, the resume for the resume step, the
application for these. They drew the Jobs page mock with a card pinned
over its corner until then, two pictures at once. The
options are real forms' options (`lib/autofill-answers.ts`). They are not
filters: Find Jobs saves them to the answer bank (`PATCH
/applicants/{id}/autofill-answers`, only the changed ones), and the location
and links to the profile (`PATCH /applicants/{id}/profile`, only the
changed ones; Settings' Contact & Links edits the same fields), which auto apply fills
forms from. A link that is no web address is marked under its box and
stops Find Jobs before anything saves.

**The voluntary self-identification is not asked here (KAN-387).** Gender,
Hispanic or Latino, Race/Ethnicity, Veteran Status and Disability
(`SELF_ID_KEYS`) wait for the first form that asks one: the extension's panel
on that form asks them once, with the same options (gender's are the EEO
Male, Female and decline plus Non-Binary; Hispanic or Latino and
Race/Ethnicity are the EEO's own two questions, which every U.S. form keeps
apart; veteran status's three are the U.S. protected veteran
self-identification's, disability's three Form CC-305's words), saves them
to the same answer bank, and fills them on that form and every later one.
Asked at sign-up, they were five more questions before a student had seen a
single form; asked on the form, the student sees why. Application Info's
Voluntary Self-Identification card still shows and edits them all.

**The role questions' answers are the Jobs page's filters**, and they become
the student's first saved filter, the default (KAN-1104), named after the
first role picked, else the first typed role, else "My Filters". The Role
page says so. Every question takes
`FeedFilters` and the options in `jobs/filter-query.ts`, and Role, Location,
Start Date and Salary use All Filters' own pickers
(`components/filter-controls.tsx`), so the saved answers fill the feed's
filters with no translation. Start Date differs from All Filters
(KAN-275): it lists only seasons still ahead, with no bare year ("2027
(Season Not Stated)") and no season already under way, both dropped in
`page.tsx`. KAN-275 also asked Visa Sponsorship as two filter tiles (No
Visa Sponsorship, Sponsor Visas) on the second step; KAN-283 replaced that
step with Profile, whose sponsorship question is an application answer, not
a filter. A saved `visa` passes through unchanged, and All Filters still
sets it. They share All Filters' rules too, from
`filter-query.ts`: `payUnits` picks the salary's units from the job types,
and `statesNarrowCountries` saves United States and California as
California. A fixed choice is a `ChoiceTile`
(`components/ui/choice-tile.tsx`): a box for any-of, a dot for one-of.

**It sets larger than the app.** Each page is one question with the screen to
itself, so the question is `text-hero` (40px) from lg, and the shared pickers
take `size="lg"` (taller fields); All Filters keeps their default size. The
question column has three type sizes under the question at every width:
20px for a second question's title (Start Date, Location, Authorization's
two), 16px for every answer (tiles, chips, pills, typed text) and 14px for
every note beside one; the signed-in line at the foot is the one 12px
exception. Extension and Add Claude's lines take a 20px title, 16px text and
14px notes (KAN-572). `text-subtitle`, the answers' size, carries a 600 weight of its
own, so each answer sets its weight; without it the typed salary and search
text came out semibold.

**The resume step asks first, "Do you have a resume?"** (2026-11-16): two
answers as two cards side by side (`ChoiceCard`, `components/ui/
choice-card.tsx`, 2026-11-17): each a large duotone glyph on its own tint
(the upload violet with a file and arrow, the build green with a note
and pencil, so they read as two paths; a magic wand read as a trick), a title
and a line, and a check badge in the corner. Picked, then Continue as on
every page, with Decide Later beside it. **Yes is picked when the step
opens** (2026-11-17), so the right half starts on the scan and most
students, who have a resume, only press Continue; with nothing picked it
showed the landing tour's Resumes story, which the user found out of
place. **The pick is meant to feel like it
landed** (after Duolingo's and Linear's choice cards): under the pointer a
card lifts 2px with a shadow and its glyph tilts and grows; it squishes a
little on press; picked, its edge and wash turn violet, the badge pops in
and the glyph gives one bounce (`animate-pick`, which never fades: the
`pop` fade from nothing read as the tile blinking out). All CSS, all
`motion-safe:`. Below sm the cards stack and each glyph sits beside its
words, so both fit above a phone's footer. They were the New Resume
dialog's option rows, acting at once, then full-width `ChoiceTile` rows,
which the user found too small, alike and dull for the page's one question
(2026-11-17). **Yes, upload my resume** opens the dropzone ("Upload your
resume"; Back returns to the question). **The dropzone** (`ResumeUpload`,
`components/resume-upload.tsx`, redrawn 2026-11-17 after a modern upload
dialog) is one button: a white well with a dashed edge, a file glyph
wearing a violet upload badge and "Drag and drop your resume here or choose
a file", with the formats and the 5 MB limit under it, left and right; the
picked file is its own row (its glyph on a white tile, name, size, a ×), a
bar running under it while WorkIt reads it. **The right half on this step
follows the answer** (`onboarding/applicant/resume-panel.tsx`, 2026-11-17),
the pick counting before Continue: a sketch of a resume in Jake's layout
(`resume-sketch.tsx`): the account's name in words and every other line a
bar, as the Generate loader's page is drawn, so it reads as a cartoon of
the template, not a real resume. **The upload is scanned whole**: violet
corners frame the page and breathe, a scan crosses it, every line flashes
violet as the scan passes, and Education, Experience and Skills pop out
beside it ("Scanning your resume"), on one 3.2s beat that loops. The scan
takes turns between two looks, a beat each (`ScanLooks`): a dot matrix that
shimmers as a bright wave of dots runs down it, and a laser plane drawing a
grid behind it. Each crosses the page in the beat's middle quarter, when
the lines flash, so both read the lines they pass. A scan line running down
and back up read as a dull bar, and a diagonal band of light as out of
place. **The build is generated**: a violet
comet runs round the page's edge (one colour: violet into green read as
random), the name types itself, each line is written
in violet ink that settles to grey, and the tag, the landing tour's loader
(a ring spinning round a page), turns to a green "Resume ready" as the last
line lands. The tag names the action, never the template: "Building from
Jake's template" read as a label. No sparkle, since Generate calls no
model. The sketch writes no word but the name: the builder's answers typed on
it read as the real resume. The
Jobs page mock stood there until 2026-11-17 and said nothing about a
resume. **No, build one for me** makes the resume at once (2026-11-17,
`onboarding/applicant/make-resume.ts`): Generate (`/api/resume-generate`,
Documents' own) with `blank`, **from scratch whatever the bank holds**
(2026-11-18): the header alone (the profile's name and contact line), every
saved entry and skill hidden on it for Add Experiences, and no duplicate
check. Generated from the whole bank, a returning student's came out full or
opened the resume they already had, and the tour had nothing to add. The
question stays up, its button "Creating Resume…", while the right half's
generating sketch plays. **The
editor's Getting Started walkthrough then teaches the rest in the real
editor** (below). Three
builder pages came first ("Where do you go to school?", "What have you
worked on?", "What are your skills?"), each the bank's form, beside a
sketch that wrote the student's answers in a resume's shape: students took
the sketch for their real resume, the work page held one job or one project
only, and the forms were handed to the editor afterwards. The user chose the
tour over adding a list page to the builder (2026-11-17). **The
student then sees the resume, and can change it, inside onboarding**
(2026-11-17, `onboarding/applicant/made-review.tsx`): once the resume is made
or Save Resume finishes, the resume step turns into "Here's your resume",
full width under onboarding's own logo and footer, with no right half: the
real resume editor for a resume built there (every line, Format, Fit to One
Page, Download), read with the actions its page reads, or the uploaded
file, read-only. Its line says where the rest goes ("Add your school, jobs
and skills in Sections, and click any line to change it"). **Scout's panel
stands beside it** (`ScoutPanel`, as the app's shell draws it): the
editor's Sections and Format open in that panel, and without it onboarding's
editor had neither. **On a built resume the editor's Getting Started walkthrough opens**
(2026-11-18, `docs/editor-walkthrough.md`): one path down the page, header
first ("Check your details", Looks Right), cards of a line or two, a
pulsing ring on the control to press, each section's step open while the
student adds as many as they have, and practice examples where a new student
has nothing. The toolbar's ? runs it again, and the title renames. **An upload opens
as an editable copy** (`startFromResume`), so an uploader meets the editor
and the walkthrough too; the file alone is the fallback. **The header's
contact details** are its first step, since the header is the one part of the
resume onboarding's answers fill, and Contact and Links come after the resume
step: what the student adds there fills Contact's and Links' fields when they
get there (`fillContact`, read from the profile as the step is left, as an
upload's header does), and those pages say "WorkIt filled in what your resume
had". Below 64rem there is no tour; the phone editor's header row says to open the
panel instead. Its footer's Continue goes on to Authorization, and Back from
Authorization returns to it. The editor's phone layout covers the screen,
so its back arrow there is Continue Setup. Find Jobs on Links ends
onboarding on the Jobs page, as for every student; the editor's and the Jobs page's tours are to follow. First the
finish opened the editor's own page in the app's shell, with a "Your resume
is ready" card: the user found that it read as if onboarding were over, and
the card at the top odd. The page offered
only a dropzone until then, so a student without a resume was told to skip,
and "build" first sent them to Experiences after setup, two screens from
any job.

**The resume step (KAN-275)** is the dropzone the Resumes view had until KAN-362
(`components/resume-upload.tsx`), inside the wizard so it keeps the wizard's
Back and footer. Picking a file only holds it,
with a Remove; Read Resume is disabled until one is picked, and Decide Later
is the way on without one. **The student sees the reading before it is saved
(KAN-372, ADR 0006; `onboarding/applicant/resume-step.tsx`).** Read Resume
sends the file to `POST .../resumes/preview`, which saves nothing, and the
step shows what it found under the file's name: the review every upload
screen shows (`ReadingCards`, KAN-895; Resumes, "Every upload is checked
first"), a card per section with Experiences' rows, each entry's pencil
opening the entry form (a dialog of its own here, as onboarding is a
page), then the skills, whose edit mode shows a × on each (Remove <name>,
KAN-369). A skill taken out goes with the upload as `removed_skills`: it is
not saved, and no later reading or Tailor adds it again. The skills shown
are only those the skills catalog knows. An entry an earlier upload already holds
carries Replaces Earlier Copy, and the note above counts them. **Not Saved**
(KAN-897) is the last card, drawn by `ReadingCards`, so every upload screen's
review shows it: the resume's lines no field of the reading holds
(the preview's `not_saved`; never the name and contact lines above the first
heading, the headings, or a line of dates alone), as the resume writes them,
under one line that says to add one to an entry with its pencil before the
save, or as a new entry on Experiences after, since the step has no Add
Entry. Its mark is amber, as the editor's Cut From Resume mark is. It is the
API's list: an edit in the step takes no line off it. Without such a line
the card is not drawn. Save Resume
uploads the same file with `?replace=matching`, so the earlier copies are
replaced, not doubled, then opens Authorization; Choose Another File drops the
reading. A file already uploaded says so, and Next goes on. A file with
nothing read can still be saved. The resume saves at once, before onboarding
is done; coming back to the step shows "Saved …" over the dropzone. The
dropzone says "Reading…" only while the file is being read: it once took
the save's busy state too, so the skip read as if it had sent a file. It replaced intake
(KAN-214), whose chat asked about each section in turn, on its own page and
in another design: one upload fills most of the bank in one step, and intake
still runs on the Experiences view for what the resume missed.

**Contact's Find Jobs saves the answers, then opens /jobs.** The
Authorization answers go to the answer bank first (`PATCH
/applicants/{id}/autofill-answers`, only the ones answered here that differ
from the saved ones, KAN-283), then Contact's filled fields to the profile
the same way, then the default saved filter (`PUT
/applicants/{id}/preferences`, KAN-231, which also marks onboarding
complete; a second visit's answers replace the default's picks). It goes last because a finished seeker is never sent
back here. The button stays on Saving… until the Jobs page replaces the
wizard. A failed save or upload leaves the seeker on the page, saying why in
the API's words (a sixth upload's 409 among them), and a retry saves the
answers again harmlessly. A student who leaves before Find Jobs keeps a
saved resume but no saved filter, so sign-in brings them back to a wizard
that starts blank. Date Posted is not asked: a saved "past 24 hours" would
empty the feed within days. Sign-in sends an applicant here until they
finish (`docs/auth.md`); a finished one who opens the page again finds it
blank too. The saved answers are only the baseline Find Jobs compares with:
a question or field left blank is never sent, so it never erases a saved
answer or link, while the default saved filter's picks are replaced whole by
the new ones.
To clear a saved answer, the student uses Application Info or Settings.
**Every page has an address, `?step=<slug>`** (`PAGE_SLUGS` in `steps.ts`:
`role`, `job-type`, `level`, `where`, `pay`, `resume`, `authorization`,
`contact`, `extension`, `claude`, `practice`). The wizard replaces the
address as the student moves, never pushes it, so a reload or a shared link
opens that page while the browser's Back still leaves the wizard whole. Until
2026-11-16 the page lived only in the wizard's state and none past the first
could be opened directly. A setup page opens for anyone; Find Jobs then sends
a student to the first required answer still missing. An extension page opens
only with saved answers or a finished onboarding, or a new student would skip
setup. An unknown slug, `?step=2` among them, opens Role.

**The extension track (KAN-378, KAN-507), opened only by `?step=extension`.**
`/extension-setup`'s "I Already Have One" links it (KAN-495), through
sign-in when signed out. It needs saved answers or a finished onboarding
(`startStep`), since its pages save nothing; anyone else starts on Role.
Its own progress bar counts its three pages, and Back stops at its first.

**Its first page adds the extension (KAN-378;
`onboarding/applicant/extension-step.tsx`).** Two lines, Add WorkIt to
Chrome and Pin It to the Toolbar, each turning done (a green check and an
Added or Pinned badge) as the page sees it: the page asks the extension
(`ping`, `lib/autofill-extension.ts`'s `extensionState`) every 1.5 seconds,
so no reload is needed. **Each line holds only what the student acts on**
(KAN-1123, Brian's ask, 2026-11-16): the Add to Chrome button, and the
pin's one-line how, each gone once its badge says done; the page's line
under the title says what the extension does. Add to Chrome opens
`EXTENSION_INSTALL_URL` (`lib/autofill-extension.ts`): the Chrome Web Store
listing, as Auto Apply's notice does. Until KAN-1123 the step read only
`NEXT_PUBLIC_EXTENSION_INSTALL_URL` and, with it unset, told the student to
ask the WorkIt team for an extension the store already listed. Chrome lets no
page pin an extension, so the pin line says how (the puzzle piece, then the
pin) and the extension reports whether it is pinned
(`chrome.action.getUserSettings`); a pin is asked for, not required. Next
waits for the extension; Skip Setup opens /jobs.

**Its last page is a practice batch (KAN-378;
`onboarding/applicant/practice-step.tsx`).** Start Practice asks the
extension to open WorkIt's two practice forms (`lib/practice-form.ts`,
served at `/practice/<company>/<job>/apply`) as a batch: the student sees
the tabs fill in the background and land in the Ready and Needs you tab
groups (one asks only facts, the other a written answer), checks each and
presses the form's own Submit. Each practice job's row shows where it is
(Waiting, Filling, Ready, Needs You, Submitted, Tab Closed), from the
extension's `practice/status` every second, with Show Tab while its tab is
open; the footer's main button is Show Next Tab (a Needs You tab first),
or Start Again once the tabs were closed. Once both are submitted the step
says You're Ready and Find Jobs opens /jobs in its Best Match order. A
first real batch then fills the factual fields only: a batch tab leaves the
written answers to the student until Claude is added. Skip Practice opens
/jobs.

**The practice forms look like a hiring system, not like WorkIt**
(`lib/practice-form.ts`, served by `app/practice/[company]/[job]/[page]/route.ts`).
Each is a whole HTML page, not a React page: a made-up company's initials
and posting over a plain form in the system font, laid out as Lever's
hosted form so the Fill engine's Lever Filler fills it. Its colours are
WorkIt's tokens copied by name into the page (it loads no app stylesheet;
change both together), and a band across the top says it is WorkIt's
practice form. **Its Submit sends nothing**: the form has no action, and
the page's own script opens the job's `/thanks` page with no data once the
browser's check of the required fields passes, which the extension counts
as the submit. The extension's end-to-end test serves the same module
(`autofiller_extension/test/practice.extension.spec.ts`), so keep it free
of imports.

## Connect Claude (`/connect/claude`, KAN-377)

The connector's consent page: Claude's sign-in to WorkIt opens it with
`?request=<id>` (`docs/auth.md`, "Claude's sign-in to WorkIt"). In the auth
screens' frame (`docs/design.md`, the auth screens; KAN-935), outside both
shells, with Allow as the frame's main button and Deny as its soft grey
secondary. It names the client
("Claude wants to use your WorkIt account"), says in two lines what it may
do (read the next application's questions, posting and experience; save
answers that fill into open tabs), that it writes on the student's own
Claude plan and that WorkIt never submits, then **Allow** (primary) and
**Deny** (secondary). Either sends the browser back to Claude. A sign-in
that is over, or a company account, shows the API's message instead of the
buttons. Signed out, the page goes to `/login?next=...` first.

## Settings (`/settings`)

KAN-326. **Settings is always a modal** (KAN-364): six sections, each
with its own address, `/settings/<section>`; bare `/settings` opens
Personal Details. **From the account menu (the bar's photo) it opens over
the current page** (`(seeker)/@modal/(.)settings`, an intercepting route),
and closing goes back to that page. **A hard load or a reload of a
Settings address opens it over Home** (`(seeker)/settings/layout.tsx`
draws Home page under it), and closing goes to Home. A
full Settings page came first; the user asked for the modal on every way
in. Escape, the close button and a click outside all close. **The modal opens
before its sections have read** (KAN-368): Personal Details streams in its
own `<Suspense>` over a section-shaped skeleton, so it no longer waits for
the slowest of its reads. There is no `loading.tsx` for the modal: one drew a second
modal and backdrop over the first.

**Every section is drawn when the modal opens and stays mounted**
(`settings/sections.tsx`), hidden when not shown, so switching is instant
and an unsaved edit in one section survives a visit to another. The nav
(`settings-nav.tsx`) switches in place and moves the address with
`history.replaceState`, which Next's router follows (`usePathname`): no
navigation, and one history entry for the whole modal, so one Back leaves
it. Each item is still a real link, so a modified click opens the section
in a new tab. Each section's `page.tsx` draws nothing; it is the address
and the tab title on a hard load only. **The tab title follows the open
section** (KAN-829): the modal draws its own `<title>`, which wins over
Next's while it is open, since the nav moves the address with no
navigation and the tab kept the first section's name. **The modal opens
with the focus on itself**, not on Personal Details, the first item: on a
hard load that focus counted as keyboard focus and drew a ring beside the
current section's tint, two items that looked picked. A section's content is its `section.tsx`, and a
section that needs the query reads it in the browser, since a layout gets
none (`security/notice.tsx`). The title and the nav stay fixed and only the
section scrolls. The nav is a column beside the section from sm and a row
that scrolls sideways above it on a phone, scrolling the current section
into view: a segmented control's equal widths do not fit "Sign-In &
Security" and three other labels at 375px. The section area is its own
`@container/main`, so the sections' container queries (the name fields'
three columns) read the modal's width. Each section is cards in a column.
**The dialog's title, Settings, is the h2 and each card title an h3**
(KAN-560): the title was 16px under 20px card titles. It is `text-title`, at
700, since it stands for the Settings page. While it is open the top bar keeps
the title and h1 of the page behind (`bar-title.tsx`).

**Unsaved edits are guarded** (`settings/unsaved-changes.tsx`): a form with
unsaved changes (Personal Details' names and headline) reports them, and closing the modal asks "Discard Your Changes?" (Keep
Editing, Discard Changes); closing the tab or reloading gets the browser's
own warning. Switching sections needs no question, since nothing unmounts.
A history Back is not caught: the browser gives a page no way to hold it.
The question is a bar across the modal's foot, never a dialog over it
(KAN-563): as a nested dialog, which Base UI does not dim, it sat over the
section with no edge of its own. Keep Editing takes the focus, and Escape
or a click outside answers it.
**Save and Discard sit in a bar pinned to the foot of what scrolls**, so
a section's Save is in view however far down the student is; at the end
of Job Preferences' seven fields (the section went with KAN-1104) it sat
below the fold. The modal's scroller carries no
padding of its own for the same reason: a sticky bar stops at the
scroller's padding edge, and with 24px there the fields showed through
under it.

**A setting most visits leave alone is a row with a button, and its form
opens as a step of the modal** (the user's call, 2026-10-23, for a dialog;
a step since KAN-563, `settings/settings-step.tsx`): three empty password
fields on the page read as something to fill in. The step takes the
section's place, a card with Back beside its title and the form's buttons
on the left, primary first; Back, Cancel, Escape or the nav return to the
section with its scroll and focus. They opened as dialogs over the modal
until then, which broke "never a dialog over a dialog" (`design.md`).
The modal keeps 16px from the window at every width, and its scroller
keeps the scrollbar's room, so a section's cards are one width whether or
not it scrolls.

- **Personal Details** (`/settings/personal`): the photo (Change Photo,
  Remove Photo; it saves on pick, shows the file at once and rolls back if
  the upload fails; Remove takes the photo off at once with Undo in its
  toast and sends the DELETE once the toast closes, KAN-818), First Name, Middle Name (optional; signup no longer
  asks it, KAN-372) and Last Name, and Headline, with Save and Discard. Save sends only
  what changed; the API joins the parts into the full name every other
  screen prints (`backend/app/models/CLAUDE.md`, Names). These are edited
  here only; Home's profile card shows them and links here. Saving
  refreshes the route so the bar's name and photo follow.
- **Contact & Links**, the second card on Personal Details (2026-12-19,
  `settings/personal/contact-links.tsx`): Contact Email, Phone, Location
  (the home location onboarding asks, KAN-372, which Application Answers'
  Address falls back to) and the four links, each a labelled field with
  its glyph, always open, with Save and Discard pinned at the foot as
  Personal Details' are. **Two groups, side by side where they fit**:
  Contact (the email, the phone, the location) and Links, each a column
  under its name, as Application Answers' groups are; in one grid of
  seven, the location shared a row with LinkedIn (the user's catch). It moved here
  from My Profile, where it was a card that read first and turned into
  fields with Edit; Settings' forms are open, so it is one now. The rules
  it keeps from there:
  - **Two emails, on purpose.** The sign-in email belongs to Supabase Auth
    and is changed in Sign-In & Security. The contact email is the one
    employers see: resume headers print it and Auto Apply fills it. Empty
    means the sign-in email, which the hint under the box names. Use
    Sign-In Email, shown while another address is typed, puts the sign-in
    email in the box, and the sign-in email saves as empty (2026-10-20:
    retyping it by hand left a student unsure it was the sign-in one).
  - **Four link fields, named for what hiring systems ask:** LinkedIn,
    GitHub, Portfolio or Website, and Other Link, each a box Greenhouse or
    Lever asks for by name. A list of any number of links was weighed and
    left out: it needs a new table and a rule for which link fills which
    box.
  - **A link is a web address or nothing.** "linkedin.com/in/jake" gains
    `https://` on Save, here and in the API; anything that is not an
    http(s) address is held with "Enter a web address" under its box, and
    Save waits.
  - **Example text only where it cannot pass for a saved value**
    (`you@example.com`, "Your phone number", "City, State"); Other Link
    has none, since each site named there read as the only kind it takes.
  - Save sends only what changed; a cleared field removes the value.
    Saving refreshes the route, so Home's card follows.
- **Sign-In & Security** (`/settings/security`), signing in to WorkIt
  only: two cards of rows, Sign Out, then Delete Account:
  Sign-In (Email with Change, Password with Change Password or, for a
  Google- or LinkedIn-only account, Set Password; each opens a step),
  Sign-In Methods (Google, Connected with Disconnect, or Connect; LinkedIn
  only for an account that already has it, to disconnect it; no Disconnect
  on the last method), and Sign Out, a line and its
  button with no heading (one said "Sign Out" twice), which does what
  the menu's does (local drafts first, then the session, on every device).
  Claude moved to Integrations and Workday Sign-Up to Application Info
  (KAN-571): with Claude here, a student looking for connected apps had
  two places to look.
  The methods come from Supabase's identity list (`getSignInProviders` in
  `lib/session.ts`), so one linked a moment ago shows at once. Change Email
  sends a confirm link and says where to look; the change and a link both
  come back through the auth callback with a notice at the top
  (`?notice=email`, `email-pending`, `linked`). The rules and the
  dashboard setting Connect needs are in `../../docs/auth.md`, Settings.
  **Delete Account** sits at the foot in a red-edged card of its own, where
  students look for it (it sat under Personal Details until KAN-364): a
  red button opens a step whose Delete Account stays locked until the
  student types their sign-in email (one click on a red button is too easy
  to make by mistake), with Keep It before it, as every delete's question
  has them (`ConfirmButtons`, KAN-817; it said Keep My Account, after
  the red button); on success the action signs out and opens the
  landing page, on failure the step stays open with the error.
- **Notifications** (`/settings/notifications`): the design only. A row
  per alert the bell promises (New Matches, Employer Replies), each with a
  switch, disabled and marked Coming Soon: nothing stores or sends
  notifications yet, and the notification work (KAN-298) wires each switch
  to what it saves. Disabled, not live, because a switch that saves nothing
  is what My Profile's Autofill switch was removed for. The bell's empty
  line names only what WorkIt sends, new job matches: it promised employer
  replies until KAN-1161. Add them there when they ship.
- **Integrations** (`/settings/integrations`, KAN-413,
  `../../docs/email_tracker.md`): the apps a student connects, after
  Claude's connectors list. One row per app (Claude, Gmail, Google
  Calendar), drawn by `settings/setting-row.tsx` as Sign-In & Security's
  sign-in methods are: the app's own logo (`SparkleIcon` for Claude,
  `GmailIcon`, `GoogleCalendarIcon`), its name, one line on what it does,
  and its action. **Claude is live** (KAN-571): Connected with Disconnect,
  which revokes its tokens at once, or Add to Claude. Gmail and Google
  Calendar are the design only, as Notifications is: each Connect disabled
  and marked Coming Soon until its Google sign-in is built. Keep the page to those rows: a first version
  (Email) also listed what WorkIt reads and never does and the pilot's
  unverified-app warning, and the user found it too much text and the
  Connect button bare without the app's logo. That detail belongs in the
  step Connect opens.
- **Job Preferences went** (KAN-1104, 2026-12-19): it edited the one saved
  set of filters onboarding made, with onboarding's own controls at
  Settings' size. A student now keeps several named saved filters and
  changes them in the Jobs page's Saved Filters menu, so
  `/settings/preferences` redirects to `/jobs` (`next.config.ts`) and the
  nav has no row for it.
- **Auto Apply** (`/settings/auto-apply`, KAN-1075): how WorkIt Auto
  Apply, the Mac app, fills forms. One row, **Optional Cover Letters**,
  with a switch (`settings/profile-switch.tsx`, the one New Matches uses:
  it saves at once through the profile PATCH and rolls back on failure),
  off for every account. On, the app writes a cover letter where a form
  only offers one; off, only where a form requires one, which it always
  does. The API sends it to the app as the Fill engine's `cover_letter`
  policy (`backend/CLAUDE.md`, "WorkIt Auto Apply's profile is
  WorkIt's"). **Off by default because of cost** (KAN-774): one optional
  letter used 60,112 of a form's 86,742 tokens, three quarters of a day's
  80,000-token Usage cap, so the row's line says a letter uses a large
  part of today's AI, the window's own words for the cap. **The app's own
  Settings has the same switch**, "Write optional cover letters", under
  Applying, which reads and saves this field through the same profile
  routes (`apply-agent/docs/apply-window.md`), so the two always show one
  choice. The Chrome extension does not read it: its written answers come
  from the student's own Claude, which spends no Usage. So the section's
  line names the Mac app ("Choose what WorkIt Auto Apply, the Mac app,
  writes for you."): on the website, "Auto Apply" also names the queue the
  extension fills, and a student who uses only the extension turned the
  switch on and got no letters (the review of KAN-1075).

The company side's `/company/settings` is still a placeholder.

## Company screens

The company shell is a left panel plus a top bar under `/company/*`. /company
is the hiring dashboard; /company/jobs lists the company's real jobs;
/company/jobs/new is the composer, and /company/jobs/[jobId]/edit reopens it on
a saved job. `lib/job-actions.ts` saves a job (create, or update with the
`updated_at` it was loaded with, so a save over someone else's is a 409) and
pauses, resumes or closes it; `lib/job-queries.ts` holds the Server-Component
reads. The three pages that wait on them (the jobs list, a job's page and
its edit) each have a `loading.tsx` in their own shape, the first two in a
route group, `(list)` and `(detail)`, so neither stands in for the composer
(KAN-561). `company/error.tsx` and `company/not-found.tsx` keep the shell up
around a thrown read or a job that is not the company's, as the seeker
side's do.
reads. A job row's Pause or Resume says how it went in a toast, never in the
row: Undo when it is done, the API's reason and Retry when it fails
(KAN-562).

Each page's title is in the bar, its sections stand on the grey ground in the
seeker's 1440px column (KAN-582, `docs/design.md`, The two shells). Post a Job
and Edit Profile sit at the top right of their pages. **Edit Profile is
disabled, with a Coming Soon badge beside it**: there is nothing to save to,
and an enabled button that did nothing pretended there was. A job row's ⋯
menu opens from an `IconButton`, as Up Next's does. The composer's buttons
follow the page-form rule: left, its step's primary first. **There is no
audit log**: `/company/audit-logs` had no link in, inert Next and Export CSV
buttons and a fixed "of 1,248 entries", and was deleted in KAN-582. A log of
system activity belongs under `/admin`, built on `DataTable`, if it returns.

The two company list screens share `app/company/table.tsx` — a TanStack Table
shell over shadcn's `Table`, with sorting, filtering and row selection. **It is
TanStack v9, and every shadcn data-table example in circulation is v8**: v8's
`useReactTable` and `getCoreRowModel()` options do not exist, features and their
sort/filter functions must be registered explicitly in `tableFeatures`, and
cells render through `<table.FlexRender />`. The library ships its own guides in
`node_modules/@tanstack/react-table/skills` — read those rather than a blog
post. Select-all deliberately covers the filtered rows only; both
`getIsAllRowsSelected` and `toggleAllRowsSelected` resolve to the filtered row
model, so a filtered list cannot select rows nobody can see.
Its toolbar is the kit's: a `SearchField` and a `FieldFacet` per filter
(KAN-559), as on the seeker's Applications Tracker, so none picked shows
every row and a filter takes several picks. It drew its own 32px search and
one-pick Selects until then, beside the top bar's `SearchField`.
