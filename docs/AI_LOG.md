# AI log

## 2026-12-01 Project setup
- **Task:** Set up the project: packages, requirements.txt, Hello Dana page, Neon connection check.
- **What I asked:** Install fastapi, uvicorn, jinja2, psycopg[binary], pandas, python-dotenv and pytest into .venv; create requirements.txt; make main.py show "Hello Dana" with a Jinja template; check the Neon connection using DATABASE_URL from .env. Plan first.
- **What Claude did:**
  - Noticed .venv was Python 3.11 but CLAUDE.md says 3.12; asked, and I chose to rebuild on 3.12.
  - Rebuilt .venv, installed the packages (plus ipykernel and matplotlib for the notebook).
  - Created requirements.txt, .python-version, templates/hello.html, main.py, check_db.py, and these docs notes.
- **What went wrong / I corrected:**
  - I asked for: a reminder to close the notebook before deleting .venv; a .python-version file; real dates in the docs (not the app's TODAY of 2026-11-16); and to treat pytest's "no tests ran" as expected.
  - Even after I closed the notebook, VS Code kept the Jupyter kernel and the Black formatter running from .venv, so the first delete failed halfway. Claude stopped those processes (with my OK) and finished the delete.
- **How we checked it:**
  - `python --version` → 3.12.3
  - `check_db.py` → "Connected OK", PostgreSQL 18.7
  - Started uvicorn and loaded "/" → status 200, page shows "Hello Dana"
  - `pytest` → "no tests ran" (expected, exit code 5)

## 2026-12-01 load_data.py
- **Task:** Clean the 7 CSVs with the CLAUDE.md rules and load them into Neon.
- **What I asked:** "plan load_data.py", then OK'd the plan.
- **What Claude did:**
  - Profiled every CSV first and listed every problem found (messy codes, duplicate items, 6 status spellings, wrong lead times, two snapshots, LB lots for case items, mixed dates, duplicate PO lines).
  - Wrote `load_data.py` (one small function per CSV, everything saved in one transaction), `tests/test_load_data.py`, and `pytest.ini`.
  - Did not load `customers.csv` or `price_list.csv` (not needed / out of scope).
- **What went wrong / I corrected:**
  - Nothing I had to correct. Claude fixed one note that showed "nan" instead of "blank" for AFS's missing lead time.
- **How we checked it:**
  - `pytest` → 13 passed (pack_size examples from CLAUDE.md)
  - Ran `load_data.py` twice (re-running is safe) → same row counts
  - Queried Neon: every expected number in CLAUDE.md matched (see PROGRESS.md)

## 2026-12-01 logic.py
- **Task:** All the Monday-screen calculations, the "why" sentences, and tests.
- **What I asked:** "plan logic.py", then OK'd the plan.
- **What Claude did:**
  - Prototyped the CLAUDE.md formulas on the real data first; found edge cases (more booked than in stock, overdue POs, items with no sales).
  - Wrote `logic.py` (small functions: sellable, booked, demand, incoming, status, suggested qty, why; stuck reasons) and `tests/test_logic.py`.
  - Moved `TODAY` into `logic.py` so it's set in one place; `load_data.py` now imports it and finds `data/` from any folder.
- **What went wrong / I corrected:**
  - Nothing I had to correct. Reading the sentences, Claude caught "1 cases short" and "lasts about 0 days" and fixed both (with tests).
  - "Austral Fr�o" in the terminal is only PowerShell's display; the database has "Frío" correctly.
- **How we checked it:**
  - `pytest` → 32 passed
  - Ran both tabs against the real Neon data and read every sentence

## 2026-12-01 Monday screen
- **Task:** Replace "Hello Dana" with the Monday screen (summary line + two tabs).
- **What I asked:** "plan monday screen", then OK'd the plan.
- **What Claude did:**
  - Added `logic.summary()`, rewrote `main.py`'s `/` route, added `base.html`, `monday.html`, `static/style.css`; deleted `hello.html`.
  - Tabs are plain links; OK items fold away with an HTML `<details>` box (no JavaScript).
- **What went wrong / I corrected:**
  - I got ERR_CONNECTION_REFUSED opening http://127.0.0.1:8000: no server was running (Claude only starts one briefly to test). Fix: run uvicorn myself and keep that terminal open.
  - Claude caught on the cards: "-1 cases to sell" → "1 case short", "Runs out Mon, Nov 16" for an item already out → "Out now", and stuck cards repeating the qty/lot → reasons only.
- **How we checked it:**
  - `pytest` → 33 passed
  - Started the app on port 8001, loaded `/` and `/?tab=stuck` → status 200, right summary, order and wording

## 2026-12-01 Item page
- **Task:** `/item/{code}` with the why sentence, details behind the numbers, and "I've ordered this".
- **What I asked:** "plan item page", then OK'd the plan.
- **What Claude did:**
  - Added `logic.item_detail`, `weekly_sales`, `excluded_lines`, `check_manual_order` (+ 8 tests).
  - Added the item routes to `main.py` (show page, save order, remove order), `templates/item.html`, CSS; linked Monday cards.
  - Installed `python-multipart` and added it to `requirements.txt`.
  - Made `stuck_lots` safe when nothing is stuck.
- **What went wrong / I corrected:**
  - Nothing I had to correct. Claude fixed "1 lots" / "1 lines" wording.
- **How we checked it:**
  - `pytest` → 41 passed
  - On port 8001: SHR-1620, ZZ-SHR-0001, lowercase code, unknown code (404) all load correctly
  - Bad form entries (qty 0, past date, "abc") → plain error message, typed values kept
  - Saved a test order (LOB-T56, 300 cases): status went ORDER NOW → GAP BEFORE PO on both pages; removed it → back to ORDER NOW; `manual_orders` left empty

## 2026-12-01 Settings page
- **Task:** `/settings` to edit lead times and safety stock.
- **What I asked:** "plan setting", then OK'd the plan.
- **What Claude did:**
  - Kept Dana's lead-time edits in the `settings` table (`lead_time_BXE` etc.) so a data reload can't erase them; `vendors` keeps the defaults.
  - Added `lead_time_for`, `settings_rows`, `check_settings`, `settings_changes` to `logic.py` (+ 10 tests); moved `DEFAULT_SETTINGS` into `logic.py`.
  - Added the `/settings` routes, `templates/settings.html`, a header link, CSS.
- **What went wrong / I corrected:**
  - Nothing I had to correct. Claude caught the item count showing as `<built-in method items…>` (Jinja found the dict's `.items()` method before the `"items"` key) and renamed it `item_count`.
- **How we checked it:**
  - `pytest` → 51 passed
  - On port 8001: bad numbers → nothing saved, plain messages; MNP 30 days → HAD-FIL became ORDER NOW; ran `load_data.py` → 30 still there; set back to 14 → edit removed, settings table exactly as before

## 2026-12-01 Pastel restyle
- **Task:** Make the site "a little more aesthetic and pastel", and arrange things more readably.
- **What I asked:** That, then OK'd the plan (palette + layout mockup).
- **What Claude did:**
  - Rewrote `static/style.css` (cream page, soft rounded cards, pastel status colours with dark text, pastel header).
  - Monday screen: summary line → 4 tiles; pill tabs; key facts in a labelled grid; why sentence in a tinted box.
  - Item and settings pages: same style, a coloured top card on the item page.
  - Added `logic.nice_name` ("LOBSTER TAIL 5-6OZ CW" → "Lobster Tail 5-6oz CW") + 5 tests.
- **What went wrong / I corrected:**
  - I said the pastel version "looks AI generated" and asked for clean, one colour. Claude agreed the gradients, rainbow pastels, pills and shadows caused it.
  - Redone (same day): only `static/style.css` rewritten. One accent colour, teal #0f6e6e (I picked it over navy and charcoal); white background, grey lines; no gradients, shadows or pastel fills; statuses told apart by solid fill (ORDER NOW, GAP) vs outline (SOON) vs grey (OK), always written out.
- **How we checked it:**
  - `pytest` → 56 passed
  - Loaded all pages on port 8001 → all 200 (unknown item 404), no errors or stray None/nan text
  - Checked the CSS: only teal + greys/white, 0 gradients or shadows
  - Claude can't see the page visually; I review the look myself

## 2026-12-01 Clarity pass (wording, grouping, order)
- **Task:** Make the Monday screen understandable for a first-time reader without changing the calculations.
- **What I asked:** A detailed brief: labelled tiles, split "Gap before PO", bold headline + details, explain order quantities (ask before changing), urgency sort, small fixes.
- **What Claude did:**
  - Tiles: Order now / Delivery at risk / Order soon / Stock at risk ($ across 12 lots), each with a one-line description; they replace the tab row.
  - "Stuck with" relabelled "Stock at risk" (it's expired/expiring/discontinued/slow-at-Harbor lots, not overstock).
  - `item_status` split: SUPPLIER LATE (first delivery overdue) vs RUNS OUT BEFORE DELIVERY; same gap rule as before.
  - `explain()` gives headline, details, next step, order note; gap cover qty = gap days x daily sales, rounded up (SHR-1620: 39 cases).
  - `sort_by_urgency`: Supplier late → Order now → Runs out before delivery → Order soon → OK; out-of-stock first (most short), then earliest order-by date.
  - "Updated ..." line from `data_as_of` / `data_loaded_at` saved by `load_data.py`; warning if the stock count is >1 day older than TODAY.
  - Units on every quantity; shared `_card.html`; late-PO note on OK items (PAN-0709, CAL-RING).
- **What went wrong / I corrected:**
  - I stopped Claude's first read-only investigation and re-sent the brief; Claude then built it directly.
  - Claude's first split put SHR-2125 in the wrong group (checked "runs out first" before "late"); fixed by keeping the original gap rule and only choosing which kind.
  - "358.9 of them already booked" had no unit → now "358.9 lb already booked".
- **Order quantity check (not changed, waiting for my decision):** the formula tops total stock up to need_days + 28 days, so how many days the order itself covers depends on what's already in stock (Snow Crab 49, Haddock 23, Coho 17). No supplier minimums exist in the data.
- **How we checked it:** `pytest` → 65 passed; reloaded data; printed every Monday card from the live app; all pages 200 (unknown item 404).

## 2026-12-02 Stuck with list on the Monday screen (brief prompt 1)
- **Task:** Show the 12 stuck lots on the Monday screen itself, below the running-out sections.
- **What I asked:** One card per lot with reason, item, lot, location (Harbor highlighted), qty in the selling unit, expiry + months left, value; worst first. Plan first, then "ok".
- **What Claude did:**
  - `logic.py`: `stuck_reasons` now gives (label, sentence) pairs; new `main_stuck_label`, `time_left`; `stuck_lots` uses `qty_sell_uom` and adds label, notes, time left, location name.
  - New `stuck_card` macro in `_card.html`, used on the Monday screen and the item page. Separate stock view removed; `?view=stock` / `?tab=stuck` redirect to `/#stuck-with`. Tile renamed "Stuck with".
- **What went wrong / I corrected:**
  - I thought the lots were never listed; they were, but only behind the tile in a separate view.
  - I didn't answer whether to rename the tile; Claude went with its recommendation ("Stuck with").
  - The old list used the lot's own unit, not the selling unit (no visible effect today, all 12 are cases). Fixed.
  - Claude fixed "0 days left" → "Expires today" and "expires ... (Expired)" → "expired ...".
- **How we checked it:** `pytest` → 75 passed; on port 8001 printed the section: 12 lots, 6 Expired first, SHR-6170 last, $117,599; old links redirect; item pages 200.

## 2026-12-02 Date line (brief prompt 2)
- **Task:** Replace "Updated Tue, Dec 1, 12:04 PM" (computer clock) with "Stock counted Sun, Nov 15 · Today: Mon, Nov 16".
- **What I asked:** That, using TODAY and the snapshot date only, and check nothing else uses the real date.
- **What Claude did:**
  - `load_data.py` no longer saves the clock time (and deletes the old `data_loaded_at` row); removed `nice_datetime` and `loaded_at` from `logic.py`, the filter from `main.py`; new line in `monday.html`.
  - New test `test_no_code_reads_the_computer_clock` scans our .py files and templates for clock calls.
- **What went wrong / I corrected:**
  - The earlier clarity pass added the "Updated" time on purpose as a label for people; I decided the clash with TODAY was more confusing than helpful.
- **How we checked it:** `pytest` → 76 passed; reloaded data; on port 8001 the line reads "Stock counted Sun, Nov 15 · Today: Mon, Nov 16"; no "Updated" or Dec dates on `/`, item pages or `/settings`.

## 2026-12-02 "See why" and "I've ordered this" on every card (brief prompt 3)
- **Task:** Every Monday card links to its detail page and to the manual order form.
- **What I asked:** That; plan first if the page or form didn't exist (both already did).
- **What Claude did:** Added the two links at the bottom of the card macro (`_card.html`), `id="order"` on the form section (`item.html`) so `/item/{code}#order` jumps to it, button style in `style.css`. Hidden on the item page's own top card.
- **What went wrong / I corrected:** Nothing.
- **How we checked it:** `pytest` → 76 passed; on port 8001 all 33 cards (incl. OK fold-out) have both links; every linked item page has the form.

## 2026-12-02 Seasonal demand (brief prompt 4)
- **Task:** Second demand estimate from the same weeks last year; use the higher one for status and order qty.
- **What I asked:** That (window = today to today + lead time + safety, last year), keep the 8-week function, say on the card which was used, add tests, and tell me how SHR-1620's gap changes. Plan first.
- **What Claude did:**
  - First simulated it on the data without saving: sales go back to Oct 29 2025, so every window is covered; checked last December has no data hole.
  - `logic.py`: `last_year_window`, `last_year_demand`, `pick_demand`, `demand_note`; `running_out` now has `demand_8w`, `demand_last_year`, `demand_source`, `demand_note`. All other formulas unchanged.
  - Card shows "Based on last year's sales, Nov 17 – Dec 14" / "Based on the last 8 weeks"; item page shows both numbers.
  - 7 new tests; updated 4 old ones (LOB-T56, CRAB-SNW5, status counts, SAL-POR6 Harbor days).
- **What went wrong / I corrected:**
  - I said "ok" without choosing A or B for items with no recent sales; Claude used its recommendation B (last year only counts if the item sold in the last 8 weeks), so TIL-FIL, SHR-6170, PAN-1012 stay OK.
  - The brief expected December to make SHR-1620 worse; it doesn't: last year's same weeks were 6.8 a day (7.1 up to Dec 28) vs 7.6 now, so the gap is unchanged (runs out Dec 23, PO Dec 28, ~39 cases).
- **How we checked it:** `pytest` → 83 passed; on port 8001 tiles read Order now 4 / Delivery at risk 2 / Order soon 4; LOB-T56 and LOB-MEAT cards say "last year's sales", SHR-1620 "last 8 weeks"; no nan/None.

## 2026-12-02 Consistent names (brief prompt 5)
- **Task:** Make the "Delivery at risk" tile and its two sections match.
- **What I asked:** Keep "Delivery at risk" on the tile; rename the sections "Late delivery" and "Arrives too late"; update matching card text.
- **What Claude did:** Changed the labels in `logic.STATUS_INFO` (section headings + badges), the two headlines in `explain()` ("Late delivery: 42 days overdue..." / "Arrives too late: runs out 5 days before delivery..."), section anchors (`#late-delivery`, `#arrives-too-late`) in `main.py` and the tile link. Internal status names (SUPPLIER LATE etc.) and CSS classes unchanged.
- **What went wrong / I corrected:** Nothing.
- **How we checked it:** `pytest` → 83 passed; on port 8001 sections read Late delivery / Order now / Arrives too late / Order soon / Stuck with, badges and headlines match, tile jumps to `#late-delivery`, old words gone.

## 2026-12-02 Shorter cards, one date, polish (brief prompts 6, 7, 8)
- **Task:** Cards Dana can scan in a minute; one "lasts until" date; whole numbers, on-hold line, "all booked" wording.
- **What I asked:** I asked "had the website become more complicated?". Claude said yes in places (long cards, duplicate links, two demand numbers). Then I said "complete all prompts but keep it simple".
- **What Claude did:**
  - 6: `_card.html` shows badge, name, 4 numbers, one bold sentence; demand note + details + next step moved into a `<details>` "Why?" toggle (shown open on the item page). Item name is plain text; "See why →" is the one link.
  - 7: new `logic.lasts_until` = (to sell + on order + suggested) ÷ daily sales, from TODAY; card says "That lasts until about Mon, Jan 11, 2027". Removed "Covers about N days" and "tops you up to N days".
  - 8: `nice_qty` rounds to whole numbers; `qty_unit` picks "case" after rounding; new `rate_text` ("1 case a day", "less than 1 case a day"); `on_hold_qty` adds "Plus 300 cases on hold, not counted" (QA-HOLD only); "All 220 cases are booked. None left to sell" when stock exists but is all booked.
  - 12 new tests. No calculation changed: status, run-out, order qty are the same as after prompt 4.
- **What went wrong / I corrected:**
  - After rounding, SHR-2125 read "6 cases a day ... the last 8 weeks were 6 cases a day"; Claude now only mentions the 8-week number when it looks different.
- **How we checked it (prompts 6-8):** `pytest` → 95 passed; on port 8001 printed all urgent cards: 33 cards with a Why? toggle, no name links, no decimals, no "Covers about"/"tops you up"; HAD-FIL and SHR-1620 show the on-hold line; item pages and `/settings` 200.

## 2026-12-03 Item page brief: handled notes, 6-month flag, Harbor rule, small fixes
- **Task:** Clear rule + message for "I've ordered this"; highlight lots inside 6 months; one-line Harbor overstock rule; fix the arrival date; remove repeats; fold extra detail.
- **What I asked:** A pasted brief, "get these done and modify everything".
- **What Claude did:**
  - Notes: new `created_on` column (the app's TODAY, never the clock); `logic.active_manual_orders` drops a note when a PO for the item ordered on/after that day appears, or 14 days after saving. Message after saving: "Marked as handled. Clears when the PO shows up in BlueTide, or on Mon, Nov 30, whichever comes first." Notes listed in the form section (Remove kept for typos).
  - Lots table: rows before 2027-05-16 highlighted with "under 6 months" (SAL-POR6: 3; SHR-2125: none).
  - Harbor: one rule, item's Harbor stock > 180 × daily sales (replaces "> 180 days of cover" and "no sales in 90 days"). SAL-POR8 lost its Harbor reason but both its lots stay stuck for expiry; still 12 lots, $117,599.
  - Arrival date starts blank, with "A new order usually arrives about Mon, Feb 8, 2027" beside it.
  - Removed "None left to sell", the On order table (the PO number is now on the card) and "We use the higher one."; weekly sales + left-out lines behind "Show details".
  - Updated CLAUDE.md (demand, note rule, status names, Harbor rule, screens, LOB-T56 note).
- **What went wrong / I corrected:**
  - "BlueTide" isn't in our files; Claude assumed it's the system the PO CSV comes from.
  - The browser draws the date box in its own format; Claude can't make it say "Mon, Feb 8, 2027", so that wording is shown next to it.
- **How we checked it (item page brief):** `pytest` → 101 passed; ran `load_data.py` (adds the column); on port 8001 saved a test note on LOB-T56 (message + note row + Monday "On order 300 cases") and removed it; SHR-2125 page: blank date, no repeats, PO on card, Show details fold.

## 2026-12-03 Item page: sales sentence, expiry highlight, message in place of the form
- **Task:** Three small item-page changes, no new libraries.
- **What I asked:** Fold the "Based on last year's sales..." line into the sales sentence; drop the Sellable? column and highlight only expiry dates inside 6 months; after Save, show the "Marked as handled..." message in place of the form.
- **What Claude did:** `logic.demand_note` now returns "based on last year, Nov 17 – Feb 22" / "based on the last 8 weeks", used inside the sentence in `logic.explain`; standalone line removed from `_card.html` (so also from the Monday "Why?"). `item.html` lot table: no Sellable? column, date wrapped in a highlight when `short_life`. `main.item_page` / `render_item` pass `handled`; `item.html` shows it instead of the form. Auto-clear rule (`logic.active_manual_orders`) was already in place.
- **What went wrong / I corrected:** Nothing. Note: without the Sellable? column, held/damaged lots are still recognisable by their "Where" (QA-HOLD, DAMAGED), and expired lots by the highlighted date.
- **How we checked it:** `pytest` → 101 passed; on port 8001 SHR-2125 reads "You sell about 6 cases a day (based on last year, Nov 17 – Feb 22).", no Sellable? column, 0 highlights (SAL-POR6: 3); saved a test note → message shown, form hidden; removed it → form back.

## 2026-12-03 Reviewer fixes on the Monday screen
- **Task:** Fix things a reviewer may notice.
- **What I asked:** One "no sales" period everywhere; show the handled state on Monday cards; drop the double Harbor tag; keep only "See why →"; fix the Snow Crab sentence.
- **What Claude did:**
  - Stuck description now says "more than 6 months of sales (or no sales in the last 8 weeks)", matching the cards (the 90-day rule was already gone from the code; only the text was left).
  - `logic.running_out` adds `handled_clears_on`; a marked card shows "Handled · clears when PO shows in BlueTide or Mon, Nov 30" instead of the "I've ordered this" button.
  - Stuck card: no Harbor tag when the label is "Long stock at Harbor".
  - Removed the "Why?" toggle; "See why →" opens the full explanation on the item page.
  - Snow Crab headline: "220 in stock, 221 booked. Nothing on order. Order about 426 cases today."
  - CLAUDE.md: noted the "no sales" reading is ours, and the new card wording.
- **What went wrong / I corrected:** The 90 days vs 8 weeks mismatch was left over from the earlier Harbor change: Claude updated the cards but not the section description. "All 220 cases are booked" next to "Short 1 case" didn't add up.
- **How we checked it:** `pytest` → 101 passed; on port 8001 saved a test note on LOB-T56 → its card shows "Handled ...", other cards keep the button; no Why? toggles, no "90 days", no "None left to sell"; removed the note → button back.

## 2026-12-03 Tiles = sections
- **Task:** Tiles work as a menu, and each tile's name matches its section.
- **What I asked:** Tiles jump to their section; tile name = section name (one "Delivery at risk" section, or note it on the tile).
- **What Claude did:** The tiles already jumped. New `logic.MONDAY_SECTIONS` (Order now / Delivery at risk / Order soon) used by `main.monday`; "Late delivery" and "Arrives too late" now sit together under "Delivery at risk" (late first), each card keeping its own badge. Sections follow the tile order; the tile links to `#delivery-at-risk`. One new test.
- **What went wrong / I corrected:** In the earlier rename (prompt 5) the names matched the badges but not the tile; this fixes it.
- **How we checked it:** `pytest` → 102 passed; on port 8001 tiles and sections read Order now 4 / Delivery at risk 2 / Order soon 4 / Stuck with (12 lots), every tile link lands on a section.

## 2026-12-04 Tidy-up for the review: one function per item
- **Task:** Make every rule easy to point to in the live review.
- **What I asked:** Whether all rules should be in one place ("a single function that takes an item and returns its status, run-out date, and order amount"), then "ok" to Claude's suggestion.
- **What Claude did:**
  - New `logic.work_out_item()`: the rules for ONE item in 7 numbered steps (stock, on order, need days, daily sales, dates, status + order amount, sentences). It takes plain numbers, so it can be tested without tables.
  - `running_out()` now only looks things up and calls it; two tiny helpers `first_delivery`, `handled_until`.
  - Moved the "usually arrives" date from `main.py` into `logic.usual_arrival()`.
  - A "where each question is answered" map at the top of `logic.py`.
  - 3 new tests (LOB-T56 worked out by hand from plain numbers, SHR-1620 unchanged, usual_arrival).
- **What went wrong / I corrected:** Claude's check command cut a test script off early (exit 255); it then checked the database: no leftover test note.
- **How we checked it:** `pytest` → 105 passed (all old tests unchanged); on port 8001 tiles, sections and the SHR-2125 page read exactly as before.

## 2026-12-04 Small fix: explain() no longer changes numbers
- **Task:** Make the code easier to follow for the review.
- **What I asked:** "are all my files with the codes easy?", then "okay fix it" for the one problem Claude found.
- **What Claude did:** `explain()` (which writes Dana's sentences) was quietly working out `gap_cover_qty` for "Arrives too late" items. Moved that calculation into `work_out_item()` step 6, next to the other order amounts; `explain()` now only reads `gap_cover_qty` and `gap_days`.
- **What went wrong / I corrected:** Nothing.
- **How we checked it:** `pytest` → 105 passed, including the SHR-1620 test that checks the gap amount (39).

## 2026-12-05 Clean-up of leftovers
- **Task:** Remove old code and shorten text on the Monday screen.
- **What I asked:** Remove the old-link redirect in `monday()`; remove unused styles `.tabs`, `.tile.active`, `.money`, `.late`, `.no`; freshness line just "Stock counted Sun, Nov 15"; shorter Stuck with description; tidy indentation in `monday.html`.
- **What Claude did:** All of the above. Checked first that no template uses those classes. Also kept `.count` (still used) with its own comment and fixed the tiles comment in `style.css` ("switch between the two views" was out of date).
- **What went wrong / I corrected:** Nothing.
- **How we checked it:** `pytest` → 105 passed; on port 8001 the page shows "Stock counted Sun, Nov 15", the new description, and the header still shows "Monday, Nov 16"; old `/?view=stock` link now just opens the Monday screen.
