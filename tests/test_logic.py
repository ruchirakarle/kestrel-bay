# test_logic.py: checks the calculations in logic.py.
# It builds the tables straight from the CSVs using load_data's cleaning,
# so it doesn't need the database. Expected numbers come from CLAUDE.md.
# Run with:  .\.venv\Scripts\python.exe -m pytest

from datetime import date

import pandas as pd
import pytest

import load_data
import logic


@pytest.fixture(scope="module")
def tables():
    """The clean tables, made from the CSVs (no database needed)."""
    notes = []
    items = load_data.clean_items(notes)
    return {
        "items": items,
        "vendors": load_data.clean_vendors(notes),
        "lots": load_data.clean_lots(items, notes),
        "sales_lines": load_data.clean_sales(notes),
        "purchase_orders": load_data.clean_pos(notes),
        "manual_orders": pd.DataFrame(columns=["id", "item_code", "qty", "expected_date", "note", "created_on"]),
        "settings": pd.DataFrame({"key": list(load_data.DEFAULT_SETTINGS),
                                  "value": list(load_data.DEFAULT_SETTINGS.values())}),
    }


@pytest.fixture(scope="module")
def running(tables):
    return logic.running_out(tables).set_index("item_code")


@pytest.fixture(scope="module")
def stuck(tables):
    return logic.stuck_lots(tables)


# ---------- Expected numbers from CLAUDE.md ----------

def test_shr_1620(running):
    r = running.loc["SHR-1620"]
    assert r["sellable"] == 480
    assert r["booked"] == 201
    assert r["available"] == 279
    assert r["daily_demand"] == pytest.approx(7.6, abs=0.1)
    assert r["demand_8w"] == pytest.approx(7.6, abs=0.1)
    assert r["demand_last_year"] == pytest.approx(6.8, abs=0.1)  # lower, so the 8 weeks are used
    assert r["demand_source"] == "8 weeks"
    assert r["demand_note"] == "based on the last 8 weeks"
    assert "You sell about 8 cases a day (based on the last 8 weeks)." in r["details"]
    assert r["days_now"] == pytest.approx(37, abs=1)
    assert r["run_out_date"] == date(2026, 12, 23)               # 5 days before the Dec 28 PO
    assert r["incoming"] == 600
    assert r["first_arrival"] == date(2026, 12, 28)
    assert r["status"] == "RUNS OUT BEFORE DELIVERY"           # was "GAP BEFORE PO"
    assert r["gap_cover_qty"] == 39                             # 7.57/day x 5.1 gap days, rounded up
    assert r["status_label"] == "Arrives too late"
    assert r["headline"].startswith("Arrives too late: runs out 5 days before delivery.")
    assert "A new order from" not in r["why"]
    assert r["action"].startswith("Ask Bien Xanh Export Co. to ship part of the order early")


def test_shr_2125_supplier_late(running):
    r = running.loc["SHR-2125"]
    assert r["status"] == "SUPPLIER LATE"
    assert r["status_label"] == "Late delivery"
    assert r["headline"].startswith("Late delivery: 42 days overdue.")
    assert r["action"] == ("Contact Bien Xanh Export Co. for a new ship date, "
                           "or find a backup supplier.")
    assert "A new order from" not in r["why"]


def test_lob_t56(running):
    r = running.loc["LOB-T56"]
    assert r["sellable"] == 83
    assert r["booked"] == 68
    assert r["available"] == 15
    # CLAUDE.md's "~4 days" is at the 8-week rate
    assert r["available"] / r["demand_8w"] == pytest.approx(4, abs=0.6)
    assert r["incoming"] == 0
    assert r["status"] == "ORDER NOW"
    # Last year Nov 17 - Dec 14 sold 9.25 a day (8 weeks: 4.2), so that's used
    assert r["demand_last_year"] == pytest.approx(9.25, abs=0.01)
    assert r["demand_source"] == "last year"
    assert r["demand_note"] == "based on last year, Nov 17 – Dec 14"
    assert r["suggested_qty"] == 503                             # was 222 at the 8-week rate
    assert r["headline"] == "Runs out in 2 days, nothing on order. Order about 503 cases today."
    assert ("You sell about 9 cases a day (based on last year, Nov 17 – Dec 14; "
            "the last 8 weeks were 4 cases a day).") in r["details"]
    assert "Your stock lasts 2 days, but you need 28" in r["details"]


def test_order_soon_states_the_margin(running):
    r = running.loc["SAL-SIDE-SK"]
    assert r["status"] == "ORDER SOON"
    assert "Your stock lasts 59 days, only 3 days more than the 56 days you need" in r["details"]
    assert "close to that" not in r["why"]


def test_work_out_item_by_hand():
    """LOB-T56 worked out from plain numbers, without any tables (the review example)."""
    r = logic.work_out_item(
        item={"item_code": "LOB-T56", "description": "LOBSTER TAIL 5-6OZ CW", "sell_uom": "CS",
              "vendor_code": "DLC", "vendor_name": "Downeast Lobster Co."},
        sellable=83, booked_qty=68, on_hold=0, incoming=0, first_arrival=None, first_source=None,
        lead_time=21, safety=7, demand_8w=4.232, demand_last_year=9.25)
    assert r["available"] == 15
    assert r["daily_demand"] == 9.25                    # the higher of the two
    assert r["need_days"] == 28
    assert r["status"] == "ORDER NOW"                   # lasts 1.6 days < 28
    assert r["run_out_date"] == date(2026, 11, 18)
    assert r["suggested_qty"] == 503                    # 9.25 x (28 + 28) - 15, rounded up
    assert r["headline"] == "Runs out in 2 days, nothing on order. Order about 503 cases today."


def test_order_formula_customers_wait(running):
    """Decision (DECISIONS.md, Order quantity): when we run out, customers WAIT for the delivery.
    So the order covers from TODAY to the target date, booked orders we can't fill are added on,
    and "lasts until" counts from TODAY (not from the delivery date)."""
    # Booked orders we can't fill (available below 0) are still owed, so they're added to the order
    assert logic.suggested_qty(demand=10, need_days=28, available=0, incoming=0) == 560
    assert logic.suggested_qty(demand=10, need_days=28, available=-5, incoming=0) == 565
    # LOB-T56: (15 to sell + 0 on order + 503 ordered) / 9.25 a day = 56 days from Nov 16
    r = running.loc["LOB-T56"]
    assert r["suggested_qty"] == 503                       # "buy elsewhere" would give about 324
    assert logic.lasts_until(r) == date(2027, 1, 11)
    assert r["order_note"] == "That lasts until about Mon, Jan 11, 2027"


def test_shr_1620_unchanged_after_tidy_up(running):
    """Same answer as before work_out_item() was pulled out of running_out()."""
    r = running.loc["SHR-1620"]
    assert (r["status"], r["run_out_date"], r["suggested_qty"]) == (
        "RUNS OUT BEFORE DELIVERY", date(2026, 12, 23), 75)


def test_usual_arrival():
    assert logic.usual_arrival(84) == date(2027, 2, 8)


def test_monday_sections_match_tiles():
    names = [name for name, _, _ in logic.MONDAY_SECTIONS]
    assert names == ["Order now", "Delivery at risk", "Order soon"]   # same order as the tiles
    statuses = [s for _, group, _ in logic.MONDAY_SECTIONS for s in group]
    # every status that needs action is in exactly one section
    assert sorted(statuses) == sorted([logic.SUPPLIER_LATE, logic.ORDER_NOW, logic.RUNS_OUT_FIRST, logic.ORDER_SOON])


def test_sort_order(running):
    order = list(running.index)
    statuses = list(running["status"])
    ranks = [logic.STATUS_ORDER[s] for s in statuses]
    assert ranks == sorted(ranks)                                # groups in urgency order
    assert order[0] == "SHR-2125"                                # supplier late is first
    assert order.index("CRAB-SNW5") < order.index("LOB-T56")    # out of stock before in stock
    soon = running[running["status"] == "ORDER SOON"]["order_by_date"].tolist()
    assert soon == sorted(soon)                                  # earliest order-by first


@pytest.mark.parametrize("code, expected", [("SHR-2630", 500), ("HAD-LOIN", 200), ("PAN-0709", 400)])
def test_incoming(running, code, expected):
    assert running.loc[code, "incoming"] == expected


# ---------- Each status rule, with made-up numbers ----------

@pytest.mark.parametrize("days_now, days_inc, need, days_to, incoming, overdue, expected", [
    (5, 10, 20, None, 0, False, "ORDER NOW"),                 # not enough even with orders
    (10, 50, 20, 30, 100, False, "RUNS OUT BEFORE DELIVERY"), # ordered, but lands after we run out
    (-1, 50, 20, 0, 100, True, "SUPPLIER LATE"),              # already out, and the PO is overdue
    (40, 60, 20, 0, 100, True, "OK"),                         # PO overdue, but plenty of stock
    (25, 25, 20, None, 0, False, "ORDER SOON"),               # within 14 days of needing to order
    (60, 60, 20, None, 0, False, "OK"),
    (None, None, 20, None, 0, False, "OK"),                   # no sales
])
def test_item_status(days_now, days_inc, need, days_to, incoming, overdue, expected):
    assert logic.item_status(days_now, days_inc, need, days_to, incoming, overdue) == expected


def test_suggested_qty_never_negative():
    assert logic.suggested_qty(demand=1, need_days=10, available=500, incoming=0) == 0


# ---------- Edge cases ----------

def test_manual_order_counts_as_incoming(tables):
    with_order = dict(tables)
    with_order["manual_orders"] = pd.DataFrame({
        "item_code": ["LOB-T56"], "qty": [300], "expected_date": [date(2026, 12, 1)], "note": ["test"],
        "created_on": [date(2026, 11, 16)]})
    running = logic.running_out(with_order).set_index("item_code")
    r = running.loc["LOB-T56"]
    assert r["incoming"] == 300
    assert r["status"] != "ORDER NOW"
    # The Monday card shows it as handled until Nov 30; other items don't
    assert r["handled_clears_on"] == date(2026, 11, 30)
    assert running.loc["SHR-1620", "handled_clears_on"] is None


def note(code, created_on, qty=100):
    return pd.DataFrame({"id": [1], "item_code": [code], "qty": [qty], "expected_date": [date(2026, 12, 20)],
                         "note": [None], "created_on": [created_on]})


def test_handled_message():
    assert logic.handled_message(date(2026, 11, 16)) == (
        "Marked as handled. Clears when the PO shows up in BlueTide, or on Mon, Nov 30, whichever comes first.")


def test_note_counts_until_it_clears(tables):
    pos = tables["purchase_orders"]
    # Saved today, no new PO: still counts
    assert len(logic.active_manual_orders(note("LOB-T56", date(2026, 11, 16)), pos)) == 1
    # Saved 14 days ago (Nov 2): clears today
    assert len(logic.active_manual_orders(note("LOB-T56", date(2026, 11, 2)), pos)) == 0
    # Saved 13 days ago: still counts
    assert len(logic.active_manual_orders(note("LOB-T56", date(2026, 11, 3)), pos)) == 1
    # SHR-1620's PO-260443 was ordered Nov 2: a note saved on or before Nov 2 is cleared by it
    assert len(logic.active_manual_orders(note("SHR-1620", date(2026, 11, 2)), pos)) == 0
    assert len(logic.active_manual_orders(note("SHR-1620", date(2026, 11, 3)), pos)) == 1


def test_cleared_note_not_counted(tables):
    with_note = dict(tables)
    with_note["manual_orders"] = note("LOB-T56", date(2026, 11, 1), qty=300)   # 15 days old
    assert logic.running_out(with_note).set_index("item_code").loc["LOB-T56", "incoming"] == 0


def test_item_page_flags_short_life_lots(tables):
    lots = logic.item_detail(tables, "SAL-POR6")["lots"].set_index("lot_no")
    assert lots.loc["L260706-02", "short_life"]                  # expires Feb 24, 2027
    assert not logic.item_detail(tables, "SHR-2125")["lots"]["short_life"].any()   # nothing to flag


def test_more_booked_than_in_stock(running):
    r = running.loc["CRAB-SNW5"]
    assert r["available"] < 0
    assert r["status"] == "ORDER NOW"
    assert r["headline"] == ("220 in stock, 221 booked. Nothing on order. "
                             "Order about 426 cases today.")  # last year's rate
    assert "You're 1 case short: 220 in stock, 221 booked." in r["details"]
    assert "0 days" not in r["why"]


def test_no_sales_item(running):
    r = running.loc["TIL-FIL"]
    assert r["days_now"] is None or pd.isna(r["days_now"])
    assert r["status"] == "OK"
    assert r["headline"] == "No sales in the last 8 weeks."
    assert r["demand_last_year"] > 0       # it sold last year...
    assert r["daily_demand"] == 0          # ...but that alone doesn't bring it back


# ---------- Display: whole numbers, one "lasts until" date, on-hold stock ----------

@pytest.mark.parametrize("qty, text", [(2221.1, "2,221"), (279.0, "279"), (0.4, "0"), (1.0, "1")])
def test_nice_qty_whole_numbers(qty, text):
    assert logic.nice_qty(qty) == text


def test_qty_unit_singular_after_rounding():
    assert logic.qty_unit(1.2, "CS") == "1 case"
    assert logic.qty_unit(358.9, "LB") == "359 lb"


@pytest.mark.parametrize("per_day, uom, text", [
    (1.0, "CS", "1 case a day"), (7.6, "CS", "8 cases a day"),
    (0.3, "CS", "less than 1 case a day"), (37.8, "LB", "38 lb a day"),
])
def test_rate_text(per_day, uom, text):
    assert logic.rate_text(per_day, uom) == text


def test_lasts_until(running):
    r = running.loc["LOB-T56"]
    # (15 to sell + 0 on order + 503 suggested) / 9.25 a day = 56 days from Nov 16
    assert logic.lasts_until(r) == date(2027, 1, 11)
    assert r["order_note"] == "That lasts until about Mon, Jan 11, 2027"
    assert "tops you up" not in r["why"]


def test_no_odd_same_number_sentence(running):
    # SHR-2125: 6.2 last year vs 5.6 recently both show as "6 cases a day"
    assert "the last 8 weeks were 6 cases a day" not in running.loc["SHR-2125", "details"]
    assert ("You sell about 6 cases a day (based on last year, Nov 17 – Feb 22)."
            in running.loc["SHR-2125", "details"])


def test_on_hold_shown_not_counted(running):
    r = running.loc["HAD-FIL"]
    assert r["on_hold"] == 300
    assert running.loc["SHR-1620", "on_hold"] == 80
    assert running.loc["SHR-1620", "sellable"] == 480    # the 80 on hold are not in here
    assert running.loc["LOB-T56", "on_hold"] == 0


# ---------- Seasonal demand (same weeks last year) ----------

def test_last_year_window():
    start, end = logic.last_year_window(28)
    assert start == date(2025, 11, 17)     # 52 weeks back: also a Monday
    assert start.weekday() == logic.TODAY.weekday()
    assert end == date(2025, 12, 15)       # 28 days later (not included)


@pytest.mark.parametrize("d8w, dly, expected", [
    (4.0, 9.0, (9.0, "last year")),        # busy season last year: use it
    (7.6, 6.8, (7.6, "8 weeks")),          # last year quieter: keep the 8 weeks
    (5.0, 5.0, (5.0, "8 weeks")),          # equal: keep the 8 weeks
    (0.0, 2.0, (0.0, "8 weeks")),          # no recent sales: last year alone doesn't count
])
def test_pick_demand(d8w, dly, expected):
    assert logic.pick_demand(d8w, dly) == expected


def test_last_year_demand_by_hand(tables):
    real = logic.real_sales(tables["sales_lines"])
    lob = real[(real["item_code"] == "LOB-T56") & (real["order_date"] >= date(2025, 11, 17))
               & (real["order_date"] < date(2025, 12, 15))]
    assert logic.last_year_demand(real, "LOB-T56", 28) == pytest.approx(lob["qty"].sum() / 28)


def test_seasonal_changes_statuses(running):
    assert running.loc["LOB-MEAT", "status"] == "ORDER NOW"    # was ORDER SOON at 1.0 a day
    assert running.loc["SHR-1215", "status"] == "ORDER NOW"    # was OK at 1.6 a day
    assert running.loc["SHR-1620", "status"] == "RUNS OUT BEFORE DELIVERY"   # unchanged


def test_dead_and_fresh_items_not_in_running_out(running):
    assert not any(code.startswith(("ZZ", "FR-")) for code in running.index)


def test_every_row_has_a_why(running, stuck):
    assert running["why"].str.len().gt(20).all()
    assert stuck["why"].str.len().gt(20).all()


# ---------- Stuck with ----------

def test_stuck_lots(stuck):
    lots = stuck.set_index("lot_no")
    assert len(stuck) == 12
    assert "discontinued item" in lots.loc["L231201-01", "reasons"]          # ZZ-SHR-0001
    big = lots.loc["L260706-02"]                                              # SAL-POR6 at Harbor
    assert big["value_at_risk"] == pytest.approx(36210, abs=1)
    assert any("Harbor" in reason for reason in big["reasons"])
    assert not stuck["item_code"].str.startswith("FR-").any()


def test_stuck_sorted_soonest_expiry_first(stuck):
    dates = pd.to_datetime(stuck["expiry_date"])
    assert dates.is_monotonic_increasing


def test_stuck_labels(stuck):
    lots = stuck.set_index("lot_no")
    assert lots.loc["L231201-01", "label"] == "Expired"                 # ZZ, expired: worst label wins
    assert "discontinued item" in lots.loc["L231201-01", "notes"]
    assert lots.loc["L260706-01", "label"] == "Under 6 months left"     # SAL-POR6 at NB
    assert lots.loc["L260706-02", "label"] == "Under 6 months left"     # SAL-POR6 at Harbor
    # SAL-POR6: 1,050 cases at Harbor > 180 x 5.36 a day (about 964)
    assert lots.loc["L260706-02", "notes"] == "1,050 cases at Harbor, more than 6 months of sales (about 964 cases)"
    assert lots.loc["L251117-01", "label"] == "Long stock at Harbor"    # SHR-6170
    assert lots.loc["L251117-01", "location_name"] == "Harbor"
    # Expired lots come first
    labels = stuck["label"].tolist()
    assert labels[:6] == ["Expired"] * 6


def test_harbor_rule_one_line(stuck):
    lots = stuck.set_index("lot_no")
    # SAL-POR8: 380 cases at Harbor < 180 x 3.16 (about 569), so no Harbor reason...
    assert "Harbor" not in lots.loc["L260720-02", "notes"]
    assert lots.loc["L260720-02", "label"] == "Under 6 months left"   # ...but still stuck for expiry
    # SHR-6170: no recent sales, so any Harbor stock is over the line
    assert lots.loc["L251117-01", "notes"] == "60 cases at Harbor, and no sales in the last 8 weeks"
    # CRAB-SNW5 has 70 cases at Harbor vs a limit of about 1,560: not stuck
    assert "CRAB-SNW5" not in set(stuck["item_code"])


def test_harbor_limit():
    assert logic.harbor_limit(5) == 900


def test_stuck_qty_in_selling_unit(stuck):
    big = stuck.set_index("lot_no").loc["L260706-02"]
    assert (big["qty"], big["uom"]) == (600, "CS")


def test_main_stuck_label():
    assert logic.main_stuck_label(["Discontinued", "Expired"]) == "Expired"
    assert logic.main_stuck_label(["Long stock at Harbor", "Under 6 months left"]) == "Under 6 months left"


@pytest.mark.parametrize("expiry, words", [
    (None, "No expiry date"),
    (date(2026, 10, 20), "Expired"),
    (date(2026, 11, 16), "Expires today"),
    (date(2026, 11, 28), "12 days left"),
    (date(2027, 2, 10), "2 months left"),    # Feb 10 is before Feb 16, so not 3 full months
    (date(2027, 2, 24), "3 months left"),
    (date(2026, 12, 20), "1 month left"),
])
def test_time_left(expiry, words):
    assert logic.time_left(expiry) == words


# ---------- Summary line ----------

def test_summary(tables):
    s = logic.summary(logic.running_out(tables), logic.stuck_lots(tables))
    assert (s["supplier_late"], s["order_now"], s["runs_out_first"], s["order_soon"], s["ok"]) == (1, 4, 1, 4, 23)  # seasonal demand: LOB-MEAT, SHR-1215 now ORDER NOW
    assert s["delivery_at_risk"] == 2
    assert s["needs_action"] == 10
    assert s["stuck_lots"] == 12
    assert s["stuck_value"] == pytest.approx(117599, abs=1)


# ---------- Item page ----------

def test_item_detail_shr_1620(tables):
    d = logic.item_detail(tables, "SHR-1620")
    assert len(d["lots"]) == 4
    assert len(d["open_orders"]) == 7
    assert d["open_orders"]["qty"].sum() == 201
    assert d["pos"]["qty_open"].sum() == 600
    assert len(d["weekly"]) == 8
    assert d["weekly"]["week_start"].iloc[0] == date(2026, 9, 21)
    assert d["weekly"]["qty"].sum() == 424          # 424 / 56 = 7.57 a day
    assert d["excluded"]["exclude_reason"].tolist() == ["cancelled"]
    assert d["status_row"].iloc[0]["status"] == "RUNS OUT BEFORE DELIVERY"


def test_item_detail_dead_item_and_unknown(tables):
    d = logic.item_detail(tables, "ZZ-SHR-0001")
    assert d["status_row"].empty                    # not reordered
    assert len(d["stuck"]) == 1
    assert logic.item_detail(tables, "NOPE") is None


@pytest.mark.parametrize("qty, day, ok", [
    (10, date(2026, 12, 1), True),
    (10, date(2026, 11, 16), True),                 # arriving today is fine
    (0, date(2026, 12, 1), False),
    (None, date(2026, 12, 1), False),
    (10, None, False),
    (10, date(2026, 11, 15), False),                # before today
])
def test_check_manual_order(qty, day, ok):
    assert (logic.check_manual_order(qty, day) is None) == ok


# ---------- Settings ----------

def with_settings(tables, extra):
    """A copy of the tables with some extra settings rows (like Dana editing /settings)."""
    changed = dict(tables)
    settings = logic.settings_dict(tables) | extra
    changed["settings"] = pd.DataFrame({"key": list(settings), "value": list(settings.values())})
    return changed


def test_lead_time_edit_changes_status(tables, running):
    assert running.loc["HAD-FIL", "status"] == "ORDER SOON"
    edited = logic.running_out(with_settings(tables, {"lead_time_MNP": "30"})).set_index("item_code")
    assert edited.loc["HAD-FIL", "lead_time"] == 30
    assert edited.loc["HAD-FIL", "need_days"] == 37
    assert edited.loc["HAD-FIL", "status"] == "ORDER NOW"


def test_safety_edit_is_used(tables):
    edited = logic.running_out(with_settings(tables, {"safety_days_import": "20"})).set_index("item_code")
    assert edited.loc["SHR-1620", "need_days"] == 84 + 20


def test_settings_rows(tables):
    rows = logic.settings_rows(with_settings(tables, {"lead_time_BXE": "90"}))
    assert [r["vendor_code"] for r in rows] == ["BXE", "AFS", "MNP", "ASP", "DLC", "OCN"]
    bxe = rows[0]
    assert (bxe["default"], bxe["current"], bxe["edited"], bxe["item_count"]) == (84, 90, True, 12)


def good_form(rows):
    form = {logic.lead_time_key(r["vendor_code"]): str(r["default"]) for r in rows}
    return form | {"safety_days_import": "14", "safety_days_other": "7"}


@pytest.mark.parametrize("key, typed", [
    ("lead_time_BXE", "0"), ("lead_time_BXE", "400"), ("lead_time_BXE", "abc"),
    ("lead_time_BXE", ""), ("safety_days_other", "-1"), ("safety_days_import", "7.5"),
])
def test_check_settings_rejects_bad_numbers(tables, key, typed):
    rows = logic.settings_rows(tables)
    problems, _ = logic.check_settings(good_form(rows) | {key: typed}, rows)
    assert len(problems) == 1


def test_settings_changes_default_removes_edit(tables):
    rows = logic.settings_rows(tables)
    problems, values = logic.check_settings(good_form(rows) | {"lead_time_MNP": "30"}, rows)
    assert problems == []
    to_save, to_remove = logic.settings_changes(values, rows)
    assert to_save["lead_time_MNP"] == "30"
    assert "lead_time_BXE" in to_remove           # typed the default, so no edit is kept
    assert to_save["safety_days_import"] == "14"


# ---------- Dates ----------

@pytest.mark.parametrize("raw, nice", [
    ("LOBSTER TAIL 5-6OZ CW", "Lobster Tail 5-6oz CW"),
    ("COD FILLET 16-32 OZ", "Cod Fillet 16-32 oz"),
    ("WHITE SHRIMP U12/15 EZ PEEL 5X2LB", "White Shrimp U12/15 EZ Peel 5x2lb"),
    ("WHITE SHRIMP 21/25 P&D TAIL-ON", "White Shrimp 21/25 P&D Tail-On"),
    ("OLD SHRIMP 16/20 HLSO (NAV)", "Old Shrimp 16/20 HLSO (NAV)"),
])
def test_nice_name(raw, nice):
    assert logic.nice_name(raw) == nice


@pytest.mark.parametrize("settings, stale", [
    ({"data_as_of": "2026-11-15"}, False),   # counted yesterday: fine
    ({"data_as_of": "2026-11-13"}, True),    # 3 days old: warn
    ({}, True),                              # unknown: warn
])
def test_data_freshness(settings, stale):
    assert logic.data_freshness(settings)["stale"] == stale


def test_freshness_uses_today_setting():
    f = logic.data_freshness({"data_as_of": "2026-11-15"})
    assert f["as_of"] == date(2026, 11, 15)
    assert f["today"] == date(2026, 11, 16)


def test_no_code_reads_the_computer_clock():
    """Only TODAY in logic.py may be 'today'. Look for clock calls in our own files."""
    from pathlib import Path
    root = Path(__file__).parent.parent
    files = [*root.glob("*.py"), *root.glob("templates/*.html")]
    clock_calls = ["datetime.now", "date.today", "datetime.today", "Timestamp.now",
                   "time.time", "utcnow", "localtime", 'to_datetime("now', "to_datetime('now"]
    for path in files:
        text = path.read_text(encoding="utf-8")
        for call in clock_calls:
            assert call not in text, f"{path.name} uses {call}"


def test_nice_date():
    assert logic.nice_date(date(2026, 11, 30)) == "Mon, Nov 30"
    assert logic.nice_date(date(2027, 2, 24)) == "Wed, Feb 24, 2027"
