# My plan for the Kestrel Bay app

I read the kickoff call, explored all the CSVs in my notebook (`explore_kestrel_bay.ipynb`),
and worked out the key numbers by hand. This file is the map I made from that.
Please follow it for every task.

## What I'm building
Kestrel Bay sells frozen seafood. Dana buys the stock. Every Monday she needs ONE screen that answers:
1. **What will run out before a new order could get here?**
2. **What am I stuck with?** (expired, close to expiry, discontinued, or too much sitting at Harbor)

She must be able to click any item and see **why**, and tell the app **"I've ordered this."**
She isn't technical: plain words, readable dates, works on her phone.

**"Today" is always Mon, Nov 16, 2026.** Never use the computer's clock.

Not doing: fresh fish (FR- items), Marco's requests (prices, routes, emails), logins, auto-sync.

## How I want us to work
- Small steps. Plan first, wait for my OK, then build.
- Explain things simply. I'm still learning.
- Short plain-English comment at the top of every file.
- All maths in `logic.py`. `main.py` and the templates only show results.
- Add tests for every rule. Check the numbers against the ones I worked out (below).

## Tools
Python 3.12, FastAPI, Jinja templates, pandas, psycopg, pytest.
Database: Postgres on Neon (`DATABASE_URL` in `.env`, never committed). Hosting: Render.

| File | Job |
|---|---|
| `load_data.py` | Clean the CSVs and load them once |
| `logic.py` | Every rule and calculation |
| `main.py` | The web pages |
| `templates/`, `static/style.css` | How the pages look |
| `tests/` | Check the numbers |
| `docs/` | My notes |

## What I found in the data, and what to do about it

**items.csv**
- Some codes have spaces or lowercase (`COD-LOIN `, `Sal-Por6`, `shr-1620 `). Trim and uppercase them; keep one row per item.
- Dead items: codes starting with `ZZ`, or status `DISC` / `Discontinued`. Don't reorder them.
- Fresh items start with `FR-`. Out of scope.
- Pack size is typed text. Turn it into pounds per case:
  "10 lb cs" = 10, "4x2.5lb" = 10, "5 x 2 lb" = 10, "10x2lb" = 20, "10/2#" = 20, "10#" = 10 (# means lb),
  "5kg" = 11.02. "catch wt" items are already sold by the pound.

**vendors.csv**
Use Dana's lead times, not the file's:
Vietnam (BXE) 84 days, Chile (AFS) 42, Canada (MNP) 14, Alaska (ASP) 28, Maine (DLC) 21.

**inventory_on_hand.csv**
- Two nights in one file. Use only **Nov 15**.
- Sellable only in NB, PVD and HCS (Harbor). QA-HOLD and DAMAGED don't count (keep the rows, mark them not sellable). Expired lots don't count.
- Some case items have lots in pounds. Convert them to cases using pounds per case.
- Negative `ADJ-` rows are corrections: subtract them. Ignore lots with 0.

**sales_lines.csv**
- Dates come in two formats (YYYY-MM-DD and MM/DD/YYYY). Read both.
- Real sales = INVOICED, quantity above 0, price above 0, not the transfer customer (INT01), not the cruise one-off (CRU01).
- Don't delete the rest. Give each a reason: transfer, sample, credit, cancelled, cruise_one_off.
- OPEN lines are booked but not shipped. That stock is already promised.

**purchase_orders.csv**
- Only `Open` POs are still coming.
- Remove duplicate lines (same PO number and line number).
- Still coming = ordered − received.
- If the expected date has passed, it's still coming, just late. Flag it.

Write every problem into a `data_notes` table (file, issue, rows affected, how handled).

## How to work out the numbers (one item, step by step)
Example: lobster tails (LOB-T56).

1. **Available** = sellable − booked → 83 − 68 = **15**
2. **Daily sales** = the higher of:
   - the last 8 weeks: real sales in the 56 days before today ÷ 56 (about 4.2)
   - the same weeks last year: from today − 364 days, for "need days" days (9.25)

   Only use last year if the item sold in the last 8 weeks. Lobster tails uses **9.25**. Say on the screen which one was used.
3. **On order** = open POs + Dana's "I've ordered this" notes that still count
4. **Need days** = lead time + safety stock (14 for Vietnam and Chile, 7 for the rest) → 21 + 7 = **28**
5. **Days left now** = available ÷ daily sales → **about 1.6**
   **Days left with orders** = (available + on order) ÷ daily sales
6. **Runs out on** = today + days left now. **Order by** = today + days left with orders − need days
7. **Status**, checked in this order:
   - no sales → OK
   - days left with orders < need days → **ORDER NOW**
   - something's on order but stock runs out before it arrives → **Late delivery** (if the PO is overdue) or **Arrives too late** (if not). Both go under the "Delivery at risk" tile.
   - days left with orders < need days + 14 → **ORDER SOON**
   - otherwise → OK
8. **Order about** = daily sales × (need days + 28) − (available + on order), rounded up, never below 0
   → 9.25 × 56 − 15 = **503**
9. A plain-English **"why"** sentence for every item.

## What counts as "stuck"
A lot is stuck if it's:
- expired (before today),
- expires before **May 16, 2027** (6 months from today),
- from a discontinued (ZZ) item, or
- at Harbor, and the item's Harbor stock is more than **180 days of sales**. If it hasn't sold in 8 weeks, any Harbor stock counts. (That's my reading; Dana only said "six months".)

Show the money at risk: quantity × unit cost.

## "I've ordered this"
Dana enters quantity, arrival date and a note. It counts as on order until a new PO for that item
shows up (ordered on or after that day), or 14 days pass, whichever comes first.

## Numbers I worked out by hand (tests should match)
- **SHR-1620** (16/20 shrimp): 480 sellable, 201 booked, 279 available, about 7.6 a day, about 37 days, 600 coming Dec 28
- **LOB-T56** (lobster tails): 83 sellable (45 cases + 220 lb + 160 lb at 10 lb a case), 68 booked, 15 available → ORDER NOW, order about 503
- **SHR-2630** incoming 500, not 1,000 (duplicate line). **HAD-LOIN** 200, not 400. **PAN-0709** 400 (1,000 − 600)

## Database tables
items · vendors (lead time + where it came from) · lots (sellable?, qty in selling unit) ·
sales_lines (exclude reason) · purchase_orders (open only, still coming, overdue) ·
manual_orders (Dana's notes, with the day saved) · settings (her lead times, safety stock) · data_notes

Dana's `manual_orders` and `settings` must survive a data reload.

## Screens
- **Monday screen (`/`)**: "Stock counted Sun, Nov 15", four tiles (Order now, Delivery at risk, Order soon, Stuck with) that jump to matching sections, short cards (4 numbers + one sentence + "See why →"), OK items folded away.
- **Item page (`/item/CODE`)**: the full why, the "I've ordered this" form, lots (6-month dates highlighted), booked orders, and weekly sales plus lines left out behind "Show details".
- **Settings (`/settings`)**: lead times and safety stock, editable.

Use Dana's words: cases, on order, booked, Harbor. Dates like "Mon, Nov 30".

## After every task
Update these in `docs/`:
1. `PROGRESS.md`: what's done, what's next (short)
2. `AI_LOG.md`: what I asked, what was built, what I caught or changed, how we checked it
3. `DECISIONS.md`: any decision, why, and what else we considered