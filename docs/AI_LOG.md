# AI log

## How I worked

- **I owned the product decisions.** I read the kickoff transcript, explored the data myself in a notebook, and decided what the app should do, which rules to use, and what to leave out.
- **I used Claude Code as a pair programmer.** I gave it a short brief for each step (plan first, then build), and it wrote most of the code from those briefs.
- **I reviewed every change before accepting it,** and checked the numbers against the ones I had worked out by hand in my notebook.
- **I tested every step:** automated tests (105 by the end), plus opening the pages myself.

### Moments where I made the call or caught a problem

- **The numbers.** Before any code, I traced LOB-T56 by hand and found BlueTide's on-hand mixes pounds and cases: it looks like 425 cases but is really 83. That became a rule and a test.
- **The look.** The first design looked AI-generated (pastels, gradients, rounded cards). I asked for a plain, single-colour design so it feels like a work tool.
- **Wrong group.** When the delivery-gap status was split in two, SHR-2125 ended up in the wrong group. We fixed the order of the checks so an overdue PO is always "Late delivery".
- **The computer clock.** An "Updated Tue, Dec 1" line used the real clock and clashed with the app's Monday, Nov 16. I had it removed and added a test that fails if any code reads the clock.
- **Trusting the data.** I expected seasonal demand to make 16/20 shrimp more urgent. Last year's same weeks were quieter (6.8 a day vs 7.6 now), so I kept what the data says.
- **Keeping it simple.** When the cards got long, I asked whether the site had become too complicated, then cut each card down to four numbers and one sentence.
- **One file for the rules.** I considered splitting logic.py and decided against it: one file with a map is easier to explain, and splitting caused import problems.

---

## Before building: exploring the data (by hand)

- **Goal:** Understand the exports before writing any app code.
- **What I did:** Worked through all 7 CSVs in a Jupyter notebook (`explore_kestrel_bay.ipynb`) and wrote my own notes on every problem.
- **What I found:** two nights in the on-hand file, QA-HOLD and DAMAGED stock, lots in pounds for case items, transfers/samples/credits/cruise order mixed into sales, mixed date formats, duplicate PO lines, wrong and missing lead times.
- **Traced two items end to end:** SHR-1620 (279 to sell, about 37 days) and LOB-T56 (83 cases, not 425; 15 to sell; about 4 days). My first LOB-T56 attempt added pounds and cases together; fixing it is what made unit conversion a core rule.
- **Then:** turned my notes into the project brief (`CLAUDE.md`): the rules, the data traps, and the expected numbers to test against.

## 2026-12-01 Project setup

- **Goal:** Packages, a first page, and a working database connection.
- **My brief:** FastAPI, Jinja, psycopg, pandas, pytest; a "Hello Dana" page; check the Neon connection. Plan first.
- **Built (with Claude Code):** rebuilt the environment on Python 3.12 (it was 3.11; I chose to match the brief), `requirements.txt`, `.python-version`, `main.py`, `check_db.py`.
- **Problems / my decisions:** added a `.python-version` file so Render uses the same Python; asked for real dates in these notes, not the app's "today". The first delete of the old environment failed because VS Code still had files open; stopped those and retried.
- **Checked:** Python 3.12.3; "Connected OK" to Neon; "Hello Dana" page loads.

## 2026-12-01 Loading and cleaning the data (`load_data.py`)

- **Goal:** Clean the 5 CSVs the app needs and load them into Neon (customers and price list are out of scope).
- **My brief:** the cleaning rules from my notebook notes; flag bad sales rows with a reason instead of deleting them, so the app can show what was left out.
- **Built (with Claude Code):** one cleaning function per file; every data problem saved to a `data_notes` table (32 notes); safe to re-run.
- **Problems found on review:** a note showed "nan" instead of "blank" for Austral Frío's missing lead time; fixed.
- **Checked:** 13 tests on the pack-size parser; ran it twice with the same counts; every number matched my notebook (SHR-1620: 480 sellable, 201 booked, 600 incoming).

## 2026-12-01 The rules (`logic.py`)

- **Goal:** All the calculations in one place, each a small function, plus the plain-English "why".
- **My brief:** the formulas from my brief: available = sellable − booked; daily demand; incoming; lead time + safety; status; order amount; stuck reasons.
- **Built (with Claude Code):** `logic.py` and its tests; `TODAY` set in one place.
- **Problems found on review:** sentences like "1 cases short" and "lasts about 0 days"; fixed with tests.
- **Checked:** 32 tests; read every sentence against the real data.

## 2026-12-01 Monday screen, item page, settings

- **Goal:** Dana's one screen, a "why" page per item, and a place to change lead times.
- **My decisions:** cards most urgent first; OK items folded away; "I've ordered this" on the item page; lead-time edits stored separately so a data reload can't erase them.
- **Built (with Claude Code):** the three pages, the order form, and the settings form, with input checks.
- **Problems found on review:** "-1 cases to sell" → "1 case short"; an item already out said "Runs out Mon, Nov 16" → "Out now"; the settings page showed `<built-in method items…>` instead of a count (a Jinja naming clash), renamed. My "connection refused" error was simply no server running; I now start it myself.
- **Checked:** 51 tests; bad form entries show plain messages; a test order on LOB-T56 changed its status, and removing it changed it back; a lead-time change survived a data reload.

## 2026-12-01 Design

- **Goal:** A screen Dana can read in a minute.
- **My decision:** the first pastel version looked AI-generated, so I asked for one colour (I picked teal over navy and charcoal), white background, no gradients or shadows, and status names always written out, not shown by colour alone.
- **Checked:** every page on laptop and phone, by me.

## 2026-12-01 Clarity pass

- **Goal:** Make the Monday screen clear to a first-time reader.
- **My brief:** labelled tiles; split "gap before PO" into "late delivery" vs "arrives too late"; one bold headline per card; urgency order; units on every number.
- **Problems found on review:** the first split put SHR-2125 in the wrong group (the checks ran in the wrong order); "358.9 already booked" had no unit.
- **Left for my decision:** how the order amount should work when stock runs out before a delivery (see DECISIONS.md).
- **Checked:** 65 tests; read every card.

## 2026-12-02 Stuck list, date line, links

- **My decisions:**
  - Show all 12 stuck lots on the Monday screen itself, worst first, in the item's selling unit.
  - Remove the "Updated (computer clock)" line: it clashed with the app's Monday. Show the stock-count date instead.
  - "See why →" and "I've ordered this" on every card.
- **Built (with Claude Code):** the stuck cards; the date line; a test that fails if any code reads the computer clock; the links.
- **Checked:** 76 tests; 12 lots, $117,599; every card's links open the right page.

## 2026-12-02 Seasonal demand

- **My decision:** Dana said October is slow and December/Lent are busy, so daily sales = the higher of the last 8 weeks and the same weeks last year. Last year only counts if the item is still selling now, so items nobody buys don't come back.
- **Built (with Claude Code):** the second estimate, shown on each item page with which one was used.
- **What the data showed:** I expected 16/20 shrimp to get worse; last year's weeks were quieter, so it didn't change. Lobster tails did get more urgent.
- **Checked:** 83 tests; LOB-T56 now uses last year, SHR-1620 the last 8 weeks.

## 2026-12-02 Simpler cards

- **My question:** "Has the website become more complicated?" It had (long cards, duplicate links, two demand numbers).
- **My decision:** each card shows four numbers and one sentence; the full explanation lives on the item page; one "lasts until" date instead of two day counts; whole numbers; "Plus 300 cases on hold, not counted".
- **Checked:** 95 tests; read every card.

## 2026-12-03 Item page and rules

- **My decisions:**
  - "I've ordered this" clears itself when the real PO shows up, or after 14 days, so nothing is counted twice.
  - Highlight expiry dates inside the 6-month line.
  - One Harbor rule: more than 6 months of sales at Harbor counts as stuck. No sales in the last 8 weeks also counts; this is my reading, since Dana only said "six months of supply".
  - Extra detail (weekly sales, lines left out of demand) behind "Show details".
- **Problems found on review:** the section text still said "90 days" after the rule changed to 8 weeks; snow crab said "All 220 booked" next to "Short 1 case". Both fixed.
- **Checked:** 101 tests; saved and removed a test note on LOB-T56.

## 2026-12-03 Tiles match sections

- **My decision:** each tile has the same name as its section and jumps to it ("Delivery at risk" holds both late delivery and arrives too late).
- **Checked:** 102 tests; every tile lands on its section.

## 2026-12-04 Making the rules easy to explain

- **My question:** can all the rules for one item sit in one place I can point to in the review?
- **Built (with Claude Code):** `work_out_item()`, the rules for one item in 7 numbered steps, plus a "which function answers which question" map at the top of `logic.py`. The "usual arrival" date moved out of `main.py` into `logic.py`, and `explain()` now only writes sentences, no calculations.
- **Checked:** 105 tests, all old ones unchanged; the screen reads exactly as before.

## 2026-12-05 Second opinion: split logic.py?

- **My question:** should the wording helpers move to a separate file to make `logic.py` shorter?
- **Decision:** kept one file. It already has sections and a map; splitting would create a circular import (the date helper needs `TODAY`) and one more file to explain.
- **Noted for later:** some numbers are worked out twice per page. It doesn't change results with this little data; with more data I'd calculate once and pass the result along.

## 2026-12-05 Clean-up and wording

- **My brief:** remove leftover code and unused styles; shorten the "Stuck with" description to one line; keep the header's date and show "Stock counted Sun, Nov 15" under it.
- **I questioned:** why the screen says Nov 15 when "today" is Nov 16. Nov 15 is the nightly stock count; all calculations use Nov 16. I kept it because it tells Dana how fresh the numbers are.
- **Checked:** 105 tests; read the Monday screen.

## 2026-12-05 Notes and GitHub

- **What I did:** corrected "7 CSVs" to "5" in my notes; added caches and local settings to `.gitignore`; started Git (`git init`), created a private GitHub repo, and pushed. The first push was rejected because GitHub had added a starter commit; I checked it only had GitHub's starter files, then pushed my version over it.
- **Checked:** no `.env` or `.venv` on GitHub.

## 2026-12-06 Last decision: order formula
- **My decision:** when we run out, customers wait for the delivery, so the current formula stays (LOB-T56: about 503 cases, lasts until Mon, Jan 11, 2027). The safer choice: ordering less would leave Dana short if customers do wait.
- **Built (with Claude Code):** no formula change; one test that locks the rule in (`test_order_formula_customers_wait`), a note in `suggested_qty`'s docstring, and the decision moved from "Open" to "Order quantity" in DECISIONS.md.
- **From now on:** no more code changes except bug fixes.
- **Checked:** 106 tests pass.

## 2026-12-07 Comments only in logic.py
- **My brief:** comment changes only, no code or behaviour changes: the 5 status rules in check order in `item_status`; why the f-string SQL in `read_tables` is safe (table names are fixed in code); the gap formula in `gap_cover_qty`; a note that `stuck_lots` calls `running_out()` again (fine at this size).
- **Checked:** 106 tests pass; read the diff: only comments and docstrings changed.
