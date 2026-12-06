# Progress
(Full history is in AI_LOG.md.)

## Done
- 2026-12-01 Setup: `.venv` Python 3.12.3, pinned `requirements.txt`, `.python-version`, Neon connects
- 2026-12-01 `load_data.py`: cleans 7 CSVs into Neon (items 45, lots 105, sales 15,750, POs 14,
  data_notes 32). `manual_orders` + `settings` never wiped. All CLAUDE.md numbers checked
- 2026-12-01 `logic.py`: all calculations + plain-English why; `main.py` routes
- 2026-12-01 Pages: Monday `/`, item `/item/{code}` (with "I've ordered this"), `/settings`.
  Flat teal design (pastel tried and dropped)
- 2026-12-02 Brief (8 prompts), all done:
  1. "Stuck with" list on `/`: 12 lot cards, worst first, Harbor tag, months left, $117,599
  2. Date line "Stock counted Sun, Nov 15 · Today: Mon, Nov 16"; no code reads the clock (tested)
  3. Every card: "See why →" + "I've ordered this" (jumps to the form)
  4. Seasonal demand: higher of last 8 weeks and same weeks last year (only if sold recently).
     Order now 2 → 4; LOB-T56 order 222 → 503; SHR-1620 unchanged
  5. Names: "Delivery at risk" = "Late delivery" + "Arrives too late"
  6. Short cards: 4 numbers + one sentence; the rest behind "Why?"; name no longer a 2nd link
  7. One date: "That lasts until about Mon, Jan 11, 2027" replaces "covers N days" / "tops you up"
  8. Whole numbers, "1 case", "Plus 300 cases on hold, not counted", "All 220 cases are booked"
- 2026-12-03 Brief 2: "I've ordered this" notes clear themselves (new PO in BlueTide, or 14 days)
  with a "Marked as handled..." line; under-6-month lots highlighted; Harbor rule = one line
  (> 180 × daily sales); blank arrival date; repeats removed; "Show details" fold. CLAUDE.md updated
- 2026-12-03 Reviewer fixes (8 weeks everywhere, "Handled" on cards, Snow Crab text); tiles = sections
- 2026-12-04 Tidy-up: `logic.work_out_item()` = all rules for one item; question → function map
  at the top of `logic.py`; `explain()` only writes words (gap amount moved to step 6)
- 2026-12-05 Clean-up: old-link redirect and unused styles removed; date line "Stock counted Sun, Nov 15"
- Tests: 105 pass (`.\.venv\Scripts\python.exe -m pytest`)

## Today's Monday screen
- Late delivery 1 (SHR-2125) · Order now 4 · Arrives too late 1 (SHR-1620) · Order soon 4 · OK 23
- Stuck with 12 lots, $117,599

## Next
- Decide on the order-quantity questions (AI_LOG 2026-12-01 clarity pass; see also prompt 7 note).
- Deploy to Render.

## Open problems
- No friendly error page if Neon is down (FastAPI's default error shows).
- Remember to pick the new `.venv` kernel for `explore_kestrel_bay.ipynb`.
