# Decisions and assumptions

Each entry: what we decided, why, and what we considered instead.
"Today" in the app is always Mon, Nov 16, 2026 (from the assignment), never the computer's clock.

## Tools and structure

- **Python 3.12 + FastAPI + Jinja pages + Postgres on Neon, hosted on Render.**
  Why: one language I know, one project, one deploy; Dana needs clear pages, not a complex app.
  Instead: React frontend (more code, a second project, slower live changes); MongoDB (the data is relational: items link to stock, sales and POs, and the numbers come from joining and summing).
- **All rules in one file, `logic.py`, with a map at the top.** `main.py` and the templates only show results.
  Why: one place to point at in the review; the tests check logic.py directly.
  Instead: split wording helpers into `wording.py`. Rejected: circular import (nice_date needs TODAY), more files to explain, small gain.
- **Load the CSVs once with `load_data.py`; flag bad rows instead of deleting them.**
  Why: the item page can show Dana exactly what was left out and why; changing a rule is one line, not a reload.
  Instead: delete bad rows during cleaning (simpler, but no "why").
- **Dana's orders and settings live in their own tables that a data reload never wipes.**

## Data rules

- **Stock = the Nov 15 snapshot only** (the file has two nights; using both doubles every number).
- **Sellable = New Bedford, Providence and Harbor**, not expired. QA-HOLD and DAMAGED are not counted; QA-HOLD is shown as "on hold, not counted" because it can come back.
- **Pounds converted to cases** using the pack size parsed from text ("4x2.5lb" = 10 lb, "5kg" = 11.02 lb, "#" = lb). LOB-T56 is 83 cases, not 425.
- **Real demand** = invoiced, quantity above 0, price above 0, not the TRANSFER customer, not the one-off cruise order. Cancelled lines are out too.
- **Booked (open) customer orders are subtracted** from stock: that stock is already promised.
- **On order = open POs only**, duplicates removed, ordered minus received. A PO past its date is still coming and is flagged as late (Dana: "still on the water").
- **Not used:** `customers.csv` and `price_list.csv` (prices are Marco's request, out of scope). Fresh items (FR-) and ZZ/discontinued items are not reordered.

## Lead times and safety stock

- **Lead times from Dana, not BlueTide:** Vietnam 84 days (the safe end of 10-12 weeks), Chile 42, Canada 14, Alaska 28, Maine 21 ("2-3 wks", safe end). Editable on /settings.
  Why the safe end: running out hurts Dana more than holding a little extra.
- **Safety stock:** 14 days for imports (Vietnam, Chile; Dana: "about two weeks"), 7 days for everyone else (Dana: "Canada, less"; 7 is our assumption). Editable.

## Demand

- **Daily sales = the higher of the last 8 weeks and the same weeks last year** (today to today + lead time + safety, one year back).
  Why: Dana said October is slow and December/Lent are busy; the higher number avoids last December's stockout.
  Last year only counts if the item sold in the last 8 weeks, so items nobody buys now don't come back.
  Instead: last 8 weeks only (misses seasons); a forecasting model (Dana couldn't check it by hand).
- **Known limit:** sales history hides demand during a stockout (16/20 shrimp looks low in Dec 2025 because they ran out).

## Statuses (most urgent first)

- **Late delivery:** a PO is overdue and stock is already short.
- **Order now:** stock plus everything on order won't last lead time + safety stock.
- **Arrives too late:** enough is ordered, but it lands after stock runs out. The card suggests covering the gap (gap days x daily sales).
- **Order soon:** within 14 days of needing to order.
- "Late delivery" and "Arrives too late" sit together under the "Delivery at risk" tile.

## Order quantity

- **Suggested order = daily sales x (lead time + safety + 28 days) - (to sell + on order)**, rounded up, never below 0. "Lasts until" = (to sell + on order + order) / daily sales, from today.
  Not rounded to pallets or containers (no minimums in the data; a next step).
- **When we run out, customers wait for the delivery** (decided 2026-12-06). So the order covers from today to the target date, booked orders we can't fill are added on, and "lasts until" counts from today. LOB-T56: order about 503 cases, lasts until Mon, Jan 11, 2027.
  Why: this is the safer choice for Dana. If customers really wait, a smaller order would leave her short again right after the delivery, and running out hurts her more than holding a little extra (same reason as the safe-end lead times). It is also the simpler formula to explain.
  Instead: customers buy elsewhere (Marco would rather argue price than tell a chef "we're out"). Then the order covers safety + 4 weeks after it arrives, plus booked orders we can't fill, and "lasts until" counts from the arrival date. LOB-T56 would drop to about 324 cases. Rejected: it orders less, so if customers do wait, Dana runs short. Checked by `test_order_formula_customers_wait`.

## Stuck with

- **A lot is stuck if** it is expired, expires before May 16, 2027 (inside the 6-month line), belongs to a discontinued item, or sits at Harbor when the item's Harbor stock is more than 180 days of sales.
- **No sales in the last 8 weeks counts as "too much at Harbor".** This is our reading; Dana only said "six months of supply".
- **Value at risk** = quantity x unit cost, so Walt sees the money.

## "I've ordered this"

- **A note counts as on order until a PO for that item shows up in BlueTide (ordered on or after the note's date), or 14 days pass.** Dana can also remove it.
  Why: stops double counting once the real PO appears. "BlueTide" is assumed to be where the PO file comes from.

## Screen

- **One Monday screen:** 4 tiles that jump to sections with the same names; cards with 4 numbers and one sentence; full "why" on the item page.
- **"Stock counted Sun, Nov 15"** under the header: the nightly count date, so Dana knows how fresh the numbers are. All calculations use Nov 16.
- **Short "Stuck with" description;** each card gives its own reason.
- **One colour (teal), no pastels or gradients:** the first design looked AI-generated.
- **Optional, not built yet:** a /data-notes page (the data issues are in the README and on each item page).

## Repo

https://github.com/ruchirakarle/kestrel-bay
