# Progress

## Done
- **Setup:** Python 3.12 in `.venv`, `requirements.txt`, `.python-version`, Neon connection checked (`check_db.py`).
- **Data (`load_data.py`):** cleans the 5 CSVs we use (items, vendors, inventory_on_hand, sales_lines, purchase_orders) and loads them into Neon. 32 data issues saved in `data_notes`. Re-running never erases Dana's orders or settings. `customers.csv` and `price_list.csv` are kept but not used.
- **Rules (`logic.py`):** all calculations, with `work_out_item()` doing one item in 7 steps and a map at the top of the file. Kept as one file on purpose (see DECISIONS.md).
- **Monday screen (`/`):** stock-count date, 4 tiles that jump to their sections (Order now, Delivery at risk, Order soon, Stuck with), cards with 4 numbers and one sentence, OK items folded away, 12 stuck lots ($117,599).
- **Item page (`/item/{code}`):** the full "why", lots (6-month dates highlighted), booked orders, sales and left-out lines behind "Show details", and "I've ordered this" (clears when the PO shows up or after 14 days).
- **Settings (`/settings`):** lead times and safety stock, editable; kept across data reloads.
- **Look:** clean, one colour (teal), works on a phone.
- **Tests:** 105 passing (`.\.venv\Scripts\python.exe -m pytest`).
- **GitHub:** private repo pushed; `.env` and `.venv` not uploaded.

## Numbers to check after any change
| Item | Should show |
|---|---|
| LOB-T56 lobster tails | 83 in stock, 68 booked, 15 to sell, Order now |
| CRAB-SNW5 snow crab | 220 in stock, 221 booked, Order now |
| SHR-1620 shrimp 16/20 | 279 to sell, 600 arriving Dec 28, Arrives too late (~39 cases to cover the gap) |
| SHR-2125 shrimp 21/25 | 800 on order, was due Oct 5, Late delivery |
| Stuck with | 12 lots, $117,599 |

## Next
1. **Order quantity: decide** whether customers wait or buy elsewhere when we're out (see DECISIONS.md, "Open"). Then update the tests and this file.
2. **Deploy to Render** (Build: `pip install -r requirements.txt`; Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`; env vars `DATABASE_URL`, `PYTHON_VERSION=3.12`). Test the live link in a private window and on a phone.
3. **Clean test data in Neon:** no test notes in `manual_orders`, settings back to defaults (don't delete `data_as_of`).
4. **README:** what and why, assumptions, data issues, out of scope, next steps, how I used AI, live link.
5. Optional: a `/data-notes` page; a friendly page if the database can't be reached.
6. Submit to Ethan at least 24 hours before the review; practise the demo and two live changes.

## How to run
- App: `.\.venv\Scripts\python.exe -m uvicorn main:app --reload` → http://127.0.0.1:8000
- Tests: `.\.venv\Scripts\python.exe -m pytest`
- Reload data: `.\.venv\Scripts\python.exe load_data.py`