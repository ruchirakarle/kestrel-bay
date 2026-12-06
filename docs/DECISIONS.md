# Decisions

## 2026-12-01 Rebuild .venv on Python 3.12
- **Decision:** Deleted the old .venv (Python 3.11.4) and made a new one with Python 3.12.3.
- **Why:** CLAUDE.md says Python 3.12, and Render should run the same version as my PC.
- **Alternative considered:** Keep 3.11. It was quicker and all packages work on it, but it wouldn't match the plan or the server.

## 2026-12-01 Add .python-version
- **Decision:** Added a `.python-version` file containing `3.12`.
- **Why:** Render reads this file to choose the Python version, so the server matches my PC.
- **Alternative considered:** Setting a PYTHON_VERSION environment variable in Render's dashboard. That's easy to forget and isn't saved with the code.

## 2026-12-01 Keep notebook packages out of requirements.txt
- **Decision:** ipykernel and matplotlib are installed in .venv but not listed in requirements.txt.
- **Why:** Only the notebook uses them. Render doesn't need them, and leaving them out keeps the deploy smaller.
- **Alternative considered:** A separate requirements-dev.txt. Not needed yet.

## 2026-12-01 Pin exact package versions
- **Decision:** requirements.txt uses exact versions (e.g. `fastapi==0.165.0`).
- **Why:** Render installs exactly what I tested with, so no surprise upgrades.
- **Alternative considered:** Unpinned names. Simpler, but a new release could break the app.

## 2026-12-01 Blank item status means Active
- **Decision:** Items with no status (LOB-MEAT, PAN-PORT4, SHR-6170) are treated as Active.
- **Why:** They are normal items with real sales; a blank looks like missing data, not a discontinued item.
- **Alternative considered:** Treat blank as discontinued. That would hide real items from Dana.

## 2026-12-01 OPEN sales lines get no exclude_reason
- **Decision:** exclude_reason is only for rows that are not real demand (cancelled, credit, sample, transfer, cruise_one_off). Real demand = status INVOICED and no exclude_reason. Booked = status OPEN.
- **Why:** Keeps the reason list exactly as in CLAUDE.md; OPEN lines aren't "bad" rows, just not shipped yet.
- **Alternative considered:** A sixth reason "open_order". Not needed, since status already says OPEN.

## 2026-12-01 Duplicate items: keep the first row
- **Decision:** When cleaned codes collide (COD-LOIN, SAL-POR6, SHR-1620), keep the first row and drop the copy.
- **Why:** The first row is the complete one (has UPC, bin, shelf life); the copies were sloppy re-entries.
- **Alternative considered:** Merging fields from both rows. More work for no gain here.

## 2026-12-01 Lead times for vendors not on Dana's list
- **Decision:** OCN (45 days) and BBD (1 day) keep the file's number, lead_time_source = 'file'. HCS gets none.
- **Why:** Dana only gave five vendors. HCS is Harbor Cold Storage, a warehouse, not a supplier.
- **Alternative considered:** Leaving OCN blank. But TIL-FIL is still active and needs a lead time.

## 2026-12-01 Reload keeps Dana's data
- **Decision:** `load_data.py` drops and rebuilds the data tables, but only creates `manual_orders` and `settings` if missing.
- **Why:** Re-running the load must never erase "I've ordered this" entries or Dana's settings.
- **Alternative considered:** Rebuild everything. Simpler, but would lose Dana's input.

## 2026-12-01 Not loading customers.csv and price_list.csv
- **Decision:** Skipped both files.
- **Why:** Prices are out of scope, and customer code + name are already on every sales line.
- **Alternative considered:** Load them anyway "just in case". CLAUDE.md says no extra features.

## 2026-12-01 Overdue POs count as arriving today
- **Decision:** An open PO past its expected date still counts as incoming; for the gap check it's treated as arriving today. The sentence says how many days late it is.
- **Why:** CLAUDE.md says overdue POs are "still coming". Treating it as arriving today is the most hopeful case, and the "late" wording warns Dana.
- **Alternative considered:** Ignoring overdue POs. Would make SHR-2125 look like it needs a new 800-case order.

## 2026-12-01 Items with no recent sales are OK
- **Decision:** No real sales in 56 days → status OK, days blank, sentence says "No real sales in the last 8 weeks". Their stock can still appear on "Stuck with".
- **Why:** Nothing to run out of; CLAUDE.md lists only four statuses.
- **Alternative considered:** A new "NO SALES" status. Not in CLAUDE.md.

## 2026-12-01 Negative available is allowed
- **Decision:** If more is booked than in stock (CRAB-SNW5, SHR-2125), available goes negative and the sentence says "already 1 case short".
- **Why:** It's the truth Dana needs to see; hiding it at 0 would hide a real shortage.
- **Alternative considered:** Clamping to 0.

## 2026-12-01 "Stuck with" order: soonest expiry first
- **Decision:** Stuck lots are sorted by expiry date (expired first), then by value.
- **Why:** "Most urgent first": time running out is the most urgent thing.
- **Alternative considered:** Biggest $ value first.

## 2026-12-01 Stuck lots: only real warehouse lots
- **Decision:** QA-HOLD/DAMAGED lots, fresh (FR-) lots and negative adjustments are left off "Stuck with".
- **Why:** CLAUDE.md's stuck rules don't include them; fresh is out of scope.
- **Alternative considered:** Showing damaged stock as stuck too.

## 2026-12-01 Tests use the CSVs, not the database
- **Decision:** `tests/test_logic.py` builds tables with `load_data`'s cleaning functions instead of reading Neon.
- **Why:** Tests run fast, offline, and on exactly the same cleaned data.
- **Alternative considered:** Reading Neon in tests. Slower and fails without internet.

## 2026-12-01 Tabs as links, OK items folded away
- **Decision:** The two tabs are links (`/` and `/?tab=stuck`); OK items sit in a folded `<details>` box under the urgent ones.
- **Why:** Works on any phone with no JavaScript; Dana sees only what needs action first, but nothing is hidden.
- **Alternative considered:** JavaScript tabs, or hiding OK items completely.

## 2026-12-01 Read Neon on every page load (no caching)
- **Decision:** `/` reads all tables from Neon each time (~1–2 s).
- **Why:** Simple, and always shows the latest "I've ordered this" entries. Fast enough for a once-a-week screen.
- **Alternative considered:** Caching the results. Faster but can show stale numbers.

## 2026-12-01 Item names not links yet
- **Decision:** Cards don't link to `/item/{code}` until that page exists.
- **Why:** A link that leads to "Not Found" would confuse Dana.
- **Alternative considered:** Adding links now.
- **Update (same day):** Item page built; all cards (both tabs) now link to it.

## 2026-12-01 Item page shows the same 8 weeks as daily demand
- **Decision:** Weekly sales and left-out lines cover Mon Sep 21 to Sun Nov 15 only; older left-out lines are just counted.
- **Why:** The weekly total then matches the "about 7.6 a day" exactly, so Dana can check the number. All lines (up to 74) would swamp the page.
- **Alternative considered:** Showing a full year, which belongs with the later seasonality (v2) step.

## 2026-12-01 "I've ordered this" form rules
- **Decision:** Qty must be more than 0 and the date can't be before TODAY. The date starts at TODAY + lead time; the qty box starts empty with the suggestion shown beside it. Each of Dana's orders has a Remove button.
- **Why:** Dana types what she really ordered; Remove lets her fix a typo without touching the database.
- **Alternative considered:** Pre-filling the suggested qty (too easy to save a number she didn't order); no Remove (mistakes stuck forever).

## 2026-12-01 Dana's lead-time edits go in the settings table
- **Decision:** `/settings` saves lead times as `lead_time_<vendor>` rows in `settings`; `vendors.lead_time_days` stays the default. `logic.lead_time_for` uses the edit if there is one.
- **Why:** `load_data.py` rebuilds `vendors` on every run, but never wipes `settings`, so edits survive a reload. (This replaces the earlier note that a reload resets lead times.)
- **Alternative considered:** Editing `vendors` directly and making `load_data.py` copy old values across. More code, easy to get wrong.

## 2026-12-01 Settings rules
- **Decision:** Only the 6 vendors that supply reordered items are shown (not BBD fresh-only, not HCS warehouse). Lead time 1–365 whole days, safety 0–90. Typing the default back removes the edit. Any bad number → nothing saved. The import list (BXE, AFS) stays fixed in the code.
- **Why:** Keeps the page short and safe; the "changed from" mark only appears when it really differs.
- **Alternative considered:** Editable import list, change history. Not asked for.

## 2026-12-01 One accent colour, flat design (replaces the pastel style)
- **Decision:** Teal #0f6e6e is the only colour, on white with grey lines and dark grey text. No gradients, shadows or coloured fills. Status labels: solid teal (ORDER NOW, GAP BEFORE PO), teal outline (ORDER SOON), grey (OK); ORDER NOW cards also get a teal line on the left. System fonts.
- **Why:** The pastel version (rose/peach/butter/mint/lavender, gradients, shadows) looked generic and "AI generated". One colour looks cleaner and more professional; written status names mean nothing depends on colour.
- **Alternative considered:** Navy or charcoal-only (I picked teal); keeping a different colour per status (busier).

## 2026-12-01 Readable item names
- **Decision:** Item names are shown in normal case via `logic.nice_name`; sizes (16/20, U10), units (6oz) and trade codes (IQF, P&D) kept as they are. The item code is always shown next to it.
- **Why:** ALL-CAPS names are hard to read; the code keeps it exact.
- **Alternative considered:** Jinja's `title` filter, which gives "5-6Oz Cw" and "10X2Lb".

## 2026-12-01 Split "GAP BEFORE PO" into two statuses
- **Decision:** Same rule as CLAUDE.md's GAP (on order, but stock runs out before the first delivery). If that delivery is already overdue → SUPPLIER LATE (most urgent on the page); otherwise → RUNS OUT BEFORE DELIVERY.
- **Why:** They need different actions: chase a late supplier vs. pull part of a future delivery forward. The brief asked for it.
- **Alternative considered:** Treating any overdue PO as SUPPLIER LATE. PAN-0709 and CAL-RING have late POs but plenty of stock, so they stay OK with a "PO is N days late" note.

## 2026-12-01 "Stuck with" shown as "Stock at risk"
- **Decision:** The tile and view say "Stock at risk" with a one-line description.
- **Why:** The lots are expired, expiring within 6 months, discontinued, or slow at Harbor, so it isn't "overstock". "Stuck with" was never explained on the page.
- **Alternative considered:** "Overstock" (inaccurate); keeping "Stuck with" (Dana's own phrase in CLAUDE.md, but unclear to a first-time reader).

## 2026-12-01 Tiles replace the tab row
- **Decision:** The four tiles show the counts and switch views (first three → reorder list, Stock at risk → `?view=stock`). Old `?tab=stuck` links still work.
- **Why:** The counts were shown twice; one row is clearer.
- **Alternative considered:** Tiles and tabs both (the duplication the brief asked to remove).

## 2026-12-01 "Updated" line and stale warning
- **Decision:** `load_data.py` saves `data_as_of` (stock count date) and `data_loaded_at` (real clock time) in `settings`. The page shows both; the warning fires if the stock count is more than 1 day older than TODAY.
- **Why:** Calculations still never use the clock. The load time is only a label for people.
- **Alternative considered:** Comparing with the real clock. TODAY is fixed at Nov 16, so the warning would always show.

## 2026-12-02 "Stuck with" on the Monday screen, one label per lot
- **Decision:** The stuck lots sit at the bottom of `/` (not a separate view). Each lot shows its worst label in the order Expired > Under 6 months left > Long stock at Harbor > Discontinued; the other non-date reasons appear as a short line. "Long stock at Harbor" covers both Harbor rules (>180 days of stock, or no sales in 90 days). Tile renamed from "Stock at risk" to "Stuck with" so the names match.
- **Why:** Dana sees everything on one scroll; one label keeps the card short; the expiry line already shows the date, so the date reason isn't repeated.
- **Alternative considered:** Showing every reason as a badge (busier); keeping the separate view (the brief said the lots looked missing).

## 2026-12-02 Stuck lot qty in the selling unit, value from the lot's own unit
- **Decision:** Qty shown = `qty_sell_uom` in the item's `sell_uom`; value at risk = lot qty × unit_cost (cost is per the lot's own unit).
- **Why:** Dana thinks in cases; the cost is recorded per the lot's unit, so the $ total stays the same ($117,599).
- **Alternative considered:** Converting the cost too. More steps, same answer.

## 2026-12-02 No computer clock anywhere (replaces "Updated line and stale warning")
- **Decision:** The Monday line is "Stock counted [snapshot date] · Today: [TODAY]". `load_data.py` no longer saves `data_loaded_at`. The stale warning still compares the stock-count date with TODAY. A test fails if any of our files calls the clock.
- **Why:** A real "Dec 1" next to the app's "Mon, Nov 16" looked like a mistake to Dana. CLAUDE.md says never use the computer's clock.
- **Alternative considered:** Keeping the load time as a label only. It was the source of the confusion.
- **Note:** The phone/browser date picker on the "I've ordered this" form highlights the device's real today; we can't change that, but the earliest date it allows is TODAY.

## 2026-12-02 "I've ordered this" on the card is a link, not a form
- **Decision:** The card button opens the item page at the form (`#order`) instead of saving from the Monday screen.
- **Why:** Dana should type the real qty and date, and she sees the why and suggestion next to the form. One form, one place for its checks.
- **Alternative considered:** A small form on every card: 33 forms, a much longer page.

## 2026-12-02 Seasonal demand: higher of 8 weeks and same weeks last year
- **Decision:** Last-year window starts 364 days before TODAY (Mon Nov 17 2025, same weekday) and runs for need_days (lead time + safety) days; demand = its real sales ÷ need_days. Daily demand = the higher of that and the 8-week number, used for days, status, run-out date, order qty and the Harbor 180-day rule.
- **Why:** The last 8 weeks are mostly slow October; December and Lent sell more. 364 days keeps Mondays lined up with Mondays.
- **Alternative considered:** Exactly one year back (365 days, weekdays shift); a weighted mix of both (harder to explain to Dana).

## 2026-12-02 Last year only counts if the item sold recently
- **Decision:** If an item has no real sales in the last 8 weeks, demand stays 0 even if it sold last year (option B).
- **Why:** TIL-FIL (no sale since April) and SHR-6170 (since March) are on the Stuck with list; option A would have told Dana to order 140 cases of SHR-6170.
- **Alternative considered:** A: always use the higher number (PAN-1012 and SHR-6170 would become ORDER NOW). I didn't choose; Claude used its recommendation.

## 2026-12-02 Window matched by week, not by Lent
- **Decision:** "Same weeks last year" is by calendar week. Lent moves each year (Ash Wednesday Feb 18 2026, Feb 10 2027).
- **Why:** Simple and explainable; only the 98-day import windows reach Lent at all.
- **Alternative considered:** Aligning to Easter dates. More code for a small effect now.

## 2026-12-02 Dana's names vs code names
- **Decision:** Dana sees "Late delivery" and "Arrives too late" (labels in `STATUS_INFO`); the code keeps SUPPLIER LATE / RUNS OUT BEFORE DELIVERY as internal names.
- **Why:** Only the words change, so tests, CSS and sorting stay as they were; one place to rename again later.
- **Alternative considered:** Renaming the code constants too: more edits, no difference for Dana.

## 2026-12-02 Short cards with a "Why?" toggle
- **Decision:** Monday cards show only status, name, 4 numbers, one sentence, and the two links; everything else (which demand was used, stock/booked, lead time + safety, late-PO note, next step) is in an HTML `<details>` "Why?". The item page shows it open. The item name is no longer a link ("See why →" goes to the same page).
- **Why:** Dana should scan the screen in a minute; the explanation is one tap away. No JavaScript needed.
- **Alternative considered:** Hiding the explanation from the Monday screen completely (then Dana must open each item).

## 2026-12-02 "That lasts until about [date]"
- **Decision:** lasts_until = TODAY + (to sell + on order + suggested order) ÷ daily sales. It replaces "Covers about N days" and "tops you up to N days".
- **Why:** One date is easier than two different day counts. With the current order formula it always lands at TODAY + need days + 28.
- **Alternative considered:** Counting from the day the order arrives and treating sales missed while out of stock as lost (LOB-T56 would show a later date). More correct for items that run out first, but harder to explain; same open question as the order-quantity formula.

## 2026-12-02 Whole numbers on screen only
- **Decision:** All quantities and daily rates are shown rounded to whole numbers ("less than 1 case a day" below 0.5). Calculations still use the exact numbers.
- **Why:** The brief asked for it; "2,221.1 lb" is false precision for Dana.
- **Alternative considered:** One decimal for lb items only.

## 2026-12-02 On-hold line = QA-HOLD only
- **Decision:** "Plus N on hold, not counted" counts QA-HOLD lots; DAMAGED lots are not mentioned on the card (they're on the item page).
- **Why:** QA-hold stock may come back as sellable; damaged stock won't.
- **Alternative considered:** Including damaged stock in the line.

## 2026-12-03 "I've ordered this" clears itself
- **Decision:** Each note stores `created_on` = the app's TODAY. It stops counting (and disappears) when a PO for that item with order_date ≥ created_on is in the data, or on created_on + 14 days. Rows stay in the database; they're just ignored. Remove stays for typos.
- **Why:** The brief's rule; Dana never has to tidy up. Using TODAY (not the clock) keeps CLAUDE.md's rule. Because TODAY is fixed at Nov 16, notes saved now never reach their 14 days in this demo.
- **Alternative considered:** Deleting rows from the table when they clear (loses history); matching POs by qty (Dana's qty may differ from the PO's).

## 2026-12-03 Harbor overstock: one rule
- **Decision:** Flag an item's Harbor lots when its Harbor stock > 180 × daily sales. With no recent sales the limit is 0, so any Harbor stock is flagged. The "no sales in 90 days" rule is gone.
- **Why:** Dana has no other levels; one rule also covers slow items.
- **Alternative considered:** Keeping both rules (what CLAUDE.md had).

## 2026-12-03 Arrival date starts blank
- **Decision:** The date box is empty and required; "A new order usually arrives about [TODAY + lead time]" is shown beside it in Dana's date format.
- **Why:** A pre-filled date months away was easy to save by mistake; the browser's date box can't be reformatted.
- **Alternative considered:** Pre-filling TODAY + lead time (what we had); a plain text date box (easy to mistype).

## 2026-12-03 One place for what's on order
- **Decision:** The item page's On order table is gone; the card shows total, PO number and date. Every item has at most one PO line today.
- **Why:** It repeated the card.
- **Alternative considered:** Keeping the table for items with several POs. Add it back if that ever happens.

## 2026-12-03 Which demand was used goes inside the sales sentence
- **Decision:** "You sell about 6 cases a day (based on last year, Nov 17 – Feb 22)." Items on the 8-week number say "(based on the last 8 weeks)". If the two numbers look different, the 8-week one is added after a semicolon.
- **Why:** One sentence instead of a separate line; the brief asked for it. The card macro is shared, so the Monday "Why?" reads the same.
- **Alternative considered:** Only changing the item page (two wordings of the same fact).

## 2026-12-03 Message replaces the form after saving
- **Decision:** Just after Save, the "I've ordered this" section shows only the "Marked as handled..." line (and Dana's notes below it); the form comes back on the next visit.
- **Why:** Clear confirmation, no chance of saving the same order twice by accident.
- **Alternative considered:** Message above the form (what we had).

## 2026-12-03 "No sales" at Harbor = no sales in the last 8 weeks (our reading)
- **Decision:** One period everywhere: 8 weeks (the same window as daily demand). An item with no sales in it has a six-month limit of 0, so any Harbor stock is flagged.
- **Why:** Dana only said "six months of supply". With zero sales, any stock is more than six months of supply, so this follows from her rule rather than adding a new level. It is still our interpretation of "long stock sitting at Harbor", and we say so.
- **Alternative considered:** 90 days (an extra number Dana never gave); not flagging items with no sales (SHR-6170 would vanish from the list).

## 2026-12-03 Handled shown on the Monday card; no "Why?" toggle
- **Decision:** A card with an active note shows "Handled · clears when PO shows in BlueTide or [date]" in place of the "I've ordered this" button. The "Why?" toggle is gone; "See why →" is the one way to the explanation.
- **Why:** Dana can see what she's already dealt with without opening each item; "Why?" and "See why" said the same thing.
- **Alternative considered:** Keeping the toggle (two ways to the same text).

## 2026-12-03 One section per tile
- **Decision:** Sections are exactly the tiles, in the same order: Order now, Delivery at risk, Order soon, Stuck with. "Delivery at risk" holds both kinds; the card badge says "Late delivery" or "Arrives too late".
- **Why:** Tile name = section name, so the tiles work as a menu. Inside the section, late deliveries still come first.
- **Alternative considered:** Keeping two sections and writing "covers Late delivery + Arrives too late" on the tile (more words on the tile). Side effect: the late delivery (SHR-2125) now appears after the Order now items instead of at the very top.

## 2026-12-04 One function per item, small steps inside it
- **Decision:** `work_out_item()` holds the rules for one item in numbered steps and calls the existing small functions (`item_status`, `suggested_qty`, `explain` ...). `running_out()` only does the table lookups. All rules stay in `logic.py`; `main.py` and templates only show results.
- **Why:** In the review every question has one place to point to (see the map at the top of `logic.py`), and the per-item rules can be tested with plain numbers.
- **Alternative considered:** One big function with everything inside (harder to read and test; CLAUDE.md asks for small functions); splitting `logic.py` into several files (more places to look).

## 2026-12-01 Added python-multipart
- **Decision:** New package `python-multipart` in `requirements.txt`.
- **Why:** FastAPI needs it to read HTML form posts.
- **Alternative considered:** None that's simpler; sending the form with GET would let a link or a refresh save an order.

## 2026-12-04 Numbers are worked out before the sentences
- **Decision:** `work_out_item()` works out every number (including `gap_cover_qty`); `explain()` only turns numbers into words and never changes them.
- **Why:** In the review, "where does this number come from?" always has the answer `work_out_item()`.
- **Alternative considered:** Leaving it inside `explain()` (works, but hides a calculation in the sentence code).

## 2026-12-05 Old Monday links no longer redirect
- **Decision:** Removed the redirect for `/?view=stock` and `/?tab=stuck`. Those links now just open the Monday screen at the top.
- **Why:** The tabs they came from are gone, so it was leftover code; fewer lines to explain.
- **Alternative considered:** Keeping it in case Dana bookmarked an old link (unlikely; the app isn't deployed yet).
