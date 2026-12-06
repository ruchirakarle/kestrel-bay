# Kestrel Bay: Dana's Monday screen

**Live app:** https://kestrel-bay-xsxs.onrender.com

## What this is
Every Monday, Dana spends half a day in Excel figuring out what to order. This app gives her one screen that answers her two questions:

1. **What's going to run out before a new order can get here?**
2. **What am I stuck with?** (expired, expiring soon, discontinued, or sitting too long at Harbor)

Don't trust a number? Click the item and it shows you why. Already ordered by phone? Hit "I've ordered this." Lead times changed? Fix them in Settings.

Built with Python, FastAPI, Jinja, Postgres (Neon), and hosted on Render.

## What was messy in the data
The stock file had two nights in it (so everything counted twice), hold and damaged stock counted as on hand, and some case items received in pounds (lobster tails look like 425 cases but are really 83). Sales included transfers between buildings, free samples, returns and a one-off cruise order. Two PO lines were duplicated, and the system's Vietnam lead time was 8 weeks instead of 10–12. Each problem is cleaned or flagged in `load_data.py`; nothing is silently deleted. `customers.csv` and `price_list.csv` aren't used (prices are Marco's request, out of scope).

## Assumptions I made
- "Today" is Mon, Nov 16, 2026. Stock comes from the Nov 15 count.
- Stuff on hold, damaged, expired, or from old ZZ items doesn't count as stock. Pounds get converted to cases.
- Transfers, free samples, returns, cancelled orders, and the one-time cruise order don't count as real sales.
- Daily sales = whichever is higher: the last 8 weeks, or the same weeks last year (so Christmas and Lent aren't missed).
- I used Dana's lead times, not the system's: Vietnam 12 weeks, Chile 6, Canada 2, Alaska 4, Maine 3. Plus 2 weeks of safety stock on imports, 1 week on everything else. All editable.
- A PO that's past its date is still coming, just late.
- "Too much at Harbor" = more than 6 months of sales, or nothing sold in 8 weeks. (That's my call; Dana only said "six months.")
- Suggested orders assume customers wait if we run out.

The full list is in `docs/DECISIONS.md`.

## What I left out
Fresh fish, Marco's wishlist (prices, availability checks, routes, emails), logins, auto-syncing from BlueTide, and rounding to pallets or containers.

## What I'd add next
Marco's "can I promise 40 cases for Thursday?" check, Harbor storage cost in dollars, a daily data sync, Monday morning alert emails, and order amounts rounded to supplier minimums.

## How I used AI
I dug into the data myself first (`explore_kestrel_bay.ipynb`) and made the calls on what to build. Then I used Claude Code like a pair programmer: I gave it one small task at a time, read every change, and checked the numbers against what I'd worked out by hand. There are 105 tests backing it up. The full story, including the stuff I caught along the way, is in `docs/AI_LOG.md`.

## Running it yourself
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# put DATABASE_URL=... in a .env file
.\.venv\Scripts\python.exe load_data.py
.\.venv\Scripts\python.exe -m uvicorn main:app --reload    # then open http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m pytest
```
