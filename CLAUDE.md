# Kestrel Bay inventory app — project guide for Claude Code

## About me and how to work with me
- I'm a student and my coding is still developing. Explain what you do in simple words.
- Work in SMALL steps. One file or one feature at a time. Plan first, wait for my OK, then build.
- After each change, tell me how to run and test it.
- Add a short plain-English comment at the top of every code file explaining what it does.
- Keep code simple and readable. No clever tricks, no extra features I didn't ask for.

## The customer and the goal
Kestrel Bay Seafood is a frozen seafood distributor. Dana (VP Purchasing) needs ONE Monday screen
that answers two questions:
1. What will run out before a new order could get here? (count open POs, use real lead times)
2. What are we stuck with? (lots inside the 6-month expiry line, long stock at Harbor Cold Storage)
Only sellable stock and real demand. Dana can click any item to see WHY. She can record
"I've already ordered this." Dana is non-technical: plain words, readable dates, works on a phone.
Out of scope: fresh items (FR-), Marco's requests (prices, routes, emails), logins, auto data sync.

**TODAY = 2026-11-16** (Monday). Never use the computer's clock.

## Stack
- Python 3.12, FastAPI, Jinja2 templates (server-rendered HTML + simple CSS), psycopg, pandas, pytest
- PostgreSQL on Neon. DATABASE_URL comes from .env (never commit .env)
- Hosting: Render
- Files: load_data.py (clean + load CSVs once), logic.py (ALL calculations), main.py (routes),
  templates/, tests/test_logic.py, docs/

## Data cleaning rules (applied in load_data.py)
- Item codes: strip spaces + uppercase everywhere. One row per cleaned code in items.
- Dead items: code starts with ZZ, or status DISC/Discontinued. Fresh: code starts with FR-. Exclude both from ordering.
- pack_size is free text → lb_per_case: "10 lb cs"=10, "4x2.5lb"=10, "5 x 2 lb"=10, "10x2lb"=20,
  "10/2#"=20, "10#"=10 (# = lb), "5kg"=11.02 (kg × 2.2046). "catch wt" items are sold in LB already.
- Lead times (Dana's, not the file's): BXE Vietnam 84, AFS Chile 42, MNP Canada 14, ASP Alaska 28, DLC Maine 21.
- Inventory: use ONLY snapshot_date 2026-11-15. Sellable locations: NB, PVD, HCS.
  QA-HOLD and DAMAGED are not sellable (keep rows, is_sellable=false). Expired lots are not sellable.
  Convert LB lots to the item's sell_uom using lb_per_case. Include negative ADJ- rows. Ignore qty 0.
- Sales: dates are mixed YYYY-MM-DD and MM/DD/YYYY. Real demand = status INVOICED, qty > 0,
  unit_price > 0, customer not INT01 (transfers) and not CRU01 (one-off cruise order).
  Do NOT delete other rows: set exclude_reason (transfer, sample, credit, cancelled, cruise_one_off).
  status OPEN = booked but not shipped → subtract from available stock.
- POs: only status Open. Remove exact duplicate lines (same po_no + line_no). Incoming = qty_ordered − qty_received.
  expected_date before TODAY → still coming, flag as overdue.
- Record every issue found in a data_notes table (file, issue, rows_affected, how_handled).

## Calculations (logic.py) — keep each step a small function with a docstring
- available = sellable_on_hand − open_customer_orders
- daily_demand = the higher of (real sales in last 56 days ÷ 56) and (real sales in the same weeks
  last year: TODAY − 364 days, for need_days days, ÷ need_days). Last year only counts if the item
  sold in the last 56 days. Cards say which one was used.
- incoming = open PO remaining + Dana's manual orders that are still active. A manual order clears
  itself when a PO for that item with order_date ≥ the day it was saved shows up (BlueTide), or
  14 days after it was saved, whichever comes first.
- need_days = lead_time + safety (14 days for BXE/AFS imports, 7 for others)
- days_now = available ÷ daily_demand ; days_with_incoming = (available + incoming) ÷ daily_demand
- run_out_date = TODAY + days_now ; order_by_date = TODAY + days_with_incoming − need_days
- Status: ORDER NOW if days_with_incoming < need_days;
          GAP BEFORE PO if days_now < days until the PO arrives (but enough is ordered),
            shown as "Late delivery" if that PO is overdue, else "Arrives too late"
            (both = the "Delivery at risk" tile);
          ORDER SOON if days_with_incoming < need_days + 14; else OK
- suggested_qty = ceil(daily_demand × (need_days + 28) − (available + incoming)), min 0
- Stuck lots: expired; expiry before TODAY + 6 months (2027-05-16); Harbor (HCS) stock of the item
  > 180 × daily_demand (one rule, no other levels; with no sales in the last 8 weeks any Harbor
  stock counts, which is our reading of "long stock sitting at Harbor"); ZZ stock. value_at_risk = qty × unit_cost.
- Every result must carry a plain-English "why" sentence for Dana.

## Expected numbers (use in tests)
- SHR-1620: sellable 480, booked 201, available 279, ~7.6/day, ~37 days, incoming 600 (Dec 28)
- LOB-T56: sellable 83 (45 CS + 220 LB + 160 LB at 10 lb/cs), booked 68, available 15, ~4 days at the
  8-week rate (~2 days at last year's 9.25/day, which is used), incoming 0 → ORDER NOW
- SHR-2630 incoming 500 (not 1000). HAD-LOIN incoming 200 (not 400). PAN-0709 incoming 400.

## Database tables
items, vendors (lead_time_days, lead_time_source), lots (is_sellable, qty_sell_uom),
sales_lines (exclude_reason), purchase_orders (open only, qty_open, overdue),
manual_orders (item_code, qty, expected_date, note, created_on), settings (key, value), data_notes

## Screens
- / : Monday screen. Date line, 4 tiles (Order now, Delivery at risk, Order soon, Stuck with) that
  jump to the sections with the same names, in the same order; OK items folded. Short cards: 4 numbers + one sentence, "See why →" for the rest; a card Dana
  marked shows "Handled · clears when PO shows in BlueTide or [date]".
- /item/{code} : the card with the why open, "I've ordered this" form (after saving: "Marked as
  handled. Clears when the PO shows up in BlueTide, or on [date], whichever comes first."),
  lots by location (under-6-month lots highlighted), open orders; weekly sales and excluded lines
  behind "Show details".
- /settings : lead times and safety stock, editable.
Use Dana's words: cases, on order, booked, Harbor. Dates like "Mon, Nov 30".

## Notes rules (after every task)
Update in docs/:
1. PROGRESS.md — what's done, what's next, open problems (under 40 lines).
2. AI_LOG.md — append: date, task, what I asked, what you did, what you got wrong / I corrected, how we checked it.
3. DECISIONS.md — append any decision or assumption, why, and the alternative considered.