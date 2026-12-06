# load_data.py: reads the CSV files in data/, cleans them using the rules in
# CLAUDE.md, and saves the clean tables into the Neon database.
# Every problem found in the data is written to the data_notes table.
# Run it with:  .\.venv\Scripts\python.exe load_data.py
# Re-running it rebuilds the data tables, but never erases Dana's own entries
# (manual_orders and settings).

import os
import re
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

from logic import DEFAULT_SETTINGS, SELLABLE_LOCATIONS, TODAY  # shared with logic.py, set in one place

SNAPSHOT_DATE = "2026-11-15"
DATA_DIR = Path(__file__).parent / "data"
LOCATION_REASONS = {"QA-HOLD": "QA hold", "DAMAGED": "damaged"}

# Dana's lead times in days. These replace the numbers in vendors.csv.
DANA_LEAD_TIMES = {"BXE": 84, "AFS": 42, "MNP": 14, "ASP": 28, "DLC": 21}


# ---------- Small helpers ----------

def add_note(notes, file, issue, rows_affected, how_handled):
    """Record one data problem so it can be saved to the data_notes table."""
    notes.append({"file": file, "issue": issue,
                  "rows_affected": int(rows_affected), "how_handled": how_handled})


def clean_code(codes):
    """Strip spaces and uppercase item codes, e.g. ' shr-1620 ' -> 'SHR-1620'."""
    return codes.str.strip().str.upper()


def parse_pack_size(text):
    """Turn free-text pack_size into pounds per case.

    Examples: "10 lb cs"=10, "4x2.5lb"=10, "10/2#"=20, "10#"=10, "5kg"=11.02.
    Returns None for items sold by the pound ("per lb", "catch wt") or blank text.
    """
    if text is None or pd.isna(text):
        return None
    t = str(text).strip().lower().replace("#", "lb")
    if t in ("per lb", "catch wt"):
        return None
    kilos = re.match(r"^([\d.]+)\s*kg", t)
    if kilos:
        return round(float(kilos[1]) * 2.2046, 2)
    packs = re.match(r"^([\d.]+)\s*[x/]\s*([\d.]+)\s*lb", t)  # "10x2lb", "5 x 2 lb", "10/2lb"
    if packs:
        return round(float(packs[1]) * float(packs[2]), 2)
    pounds = re.match(r"^([\d.]+)\s*lb", t)  # "10 lb cs", "15lb", "16.5 lb block"
    if pounds:
        return round(float(pounds[1]), 2)
    return None


def parse_dates(texts):
    """Read dates written as YYYY-MM-DD or MM/DD/YYYY. Blank stays blank.

    Returns (dates, how_many_were_MM/DD/YYYY).
    """
    iso = pd.to_datetime(texts, format="%Y-%m-%d", errors="coerce")
    us = pd.to_datetime(texts, format="%m/%d/%Y", errors="coerce")
    dates = iso.fillna(us)
    unreadable = texts.notna() & dates.isna()
    if unreadable.any():
        raise ValueError(f"Could not read these dates: {texts[unreadable].unique()[:5]}")
    return dates.dt.date, int((iso.isna() & us.notna()).sum())


# ---------- Cleaning, one function per CSV ----------

def clean_items(notes):
    """Clean items.csv: one row per item code, tidy status, work out lb_per_case."""
    raw = pd.read_csv(f"{DATA_DIR}/items.csv", dtype=str)
    raw["item_code_raw"] = raw["item_code"]
    raw["item_code"] = clean_code(raw["item_code"])

    messy = raw["item_code_raw"] != raw["item_code"]
    add_note(notes, "items.csv", "Item codes with extra spaces or lowercase letters",
             messy.sum(), "Stripped spaces and uppercased")

    dupes = raw["item_code"].duplicated()
    add_note(notes, "items.csv", "Same item listed twice once codes were cleaned: "
             + ", ".join(sorted(raw.loc[dupes, "item_code"])),
             dupes.sum(), "Kept the first (more complete) row, dropped the copy")
    items = raw[~dupes].copy()

    status = items["status"].fillna("").str.strip().str.lower()
    blank = status == ""
    add_note(notes, "items.csv", "Status left blank", blank.sum(), "Treated as Active")
    add_note(notes, "items.csv", "Status written different ways (A, active, DISC, Discontinued)",
             (~blank & ~items["status"].isin(["Active", "Discontinued"])).sum(),
             "Standardised to Active or Discontinued")
    items["status"] = status.map(lambda s: "Discontinued" if s in ("disc", "discontinued") else "Active")

    items["is_dead"] = items["item_code"].str.startswith("ZZ") | (items["status"] == "Discontinued")
    items["is_fresh"] = items["item_code"].str.startswith("FR-")
    add_note(notes, "items.csv", "Dead items (ZZ code or discontinued)", items["is_dead"].sum(),
             "Kept with is_dead = true; left out of ordering, shown as stuck stock")
    add_note(notes, "items.csv", "Fresh items (FR- code)", items["is_fresh"].sum(),
             "Kept with is_fresh = true; out of scope, left out of ordering")

    items["lb_per_case"] = items["pack_size"].map(parse_pack_size)
    missing = (items["sell_uom"] == "CS") & items["lb_per_case"].isna() & ~items["is_dead"]
    if missing.any():
        raise ValueError(f"Could not read pack_size for: {items.loc[missing, 'item_code'].tolist()}")
    add_note(notes, "items.csv", "pack_size is free text (many spellings)",
             items["lb_per_case"].notna().sum(),
             "Converted to lb_per_case (# = lb, kg x 2.2046); items sold by the pound have none")

    items["shelf_life_months"] = pd.to_numeric(items["shelf_life_months"]).astype("Int64")
    return items[["item_code", "description", "category", "pack_size", "sell_uom", "lb_per_case",
                  "vendor_code", "shelf_life_months", "status", "is_dead", "is_fresh"]]


def clean_vendors(notes):
    """Clean vendors.csv: use Dana's lead times; keep the file's number for others."""
    vendors = pd.read_csv(f"{DATA_DIR}/vendors.csv", dtype=str, encoding="utf-8")
    lead_times, sources = [], []
    for _, v in vendors.iterrows():
        file_value = v["lead_time_days"] if pd.notna(v["lead_time_days"]) else "blank"
        if v["vendor_code"] in DANA_LEAD_TIMES:
            lead_times.append(DANA_LEAD_TIMES[v["vendor_code"]])
            sources.append("Dana")
            if str(file_value) != str(DANA_LEAD_TIMES[v["vendor_code"]]):
                add_note(notes, "vendors.csv",
                         f"{v['vendor_code']} lead time in file is '{file_value}'", 1,
                         f"Used Dana's {DANA_LEAD_TIMES[v['vendor_code']]} days")
        elif str(file_value).isdigit():
            lead_times.append(int(file_value))
            sources.append("file")
            add_note(notes, "vendors.csv",
                     f"{v['vendor_code']} is not on Dana's lead time list", 1,
                     f"Used the file's {file_value} days")
        else:
            lead_times.append(None)
            sources.append(None)
            add_note(notes, "vendors.csv", f"{v['vendor_code']} has no lead time", 1,
                     "Left blank (Harbor Cold Storage is a warehouse, not a supplier)"
                     if v["vendor_code"] == "HCS" else "Left blank")
    vendors["lead_time_days"] = pd.array(lead_times, dtype="Int64")
    vendors["lead_time_source"] = sources

    odd_terms = ~vendors["payment_terms"].fillna("").str.startswith("Net")
    add_note(notes, "vendors.csv", "Payment terms look wrong (e.g. 'CAD' for AFS)",
             odd_terms.sum(), "Noted only; payments are out of scope")
    return vendors[["vendor_code", "vendor_name", "country", "lead_time_days", "lead_time_source"]]


def clean_lots(items, notes):
    """Clean inventory_on_hand.csv: latest snapshot only, mark sellable lots, convert LB to cases."""
    raw = pd.read_csv(f"{DATA_DIR}/inventory_on_hand.csv", dtype=str)
    lots = raw[raw["snapshot_date"] == SNAPSHOT_DATE].copy()
    add_note(notes, "inventory_on_hand.csv", "Older snapshot rows (not 2026-11-15)",
             len(raw) - len(lots), "Ignored; used only the 2026-11-15 snapshot")

    messy = lots["item_code"] != clean_code(lots["item_code"])
    add_note(notes, "inventory_on_hand.csv", "Item codes with extra spaces or lowercase letters",
             messy.sum(), "Stripped spaces and uppercased")
    lots["item_code"] = clean_code(lots["item_code"])
    lots["qty"] = lots["qty"].astype(float)

    zero = lots["qty"] == 0
    add_note(notes, "inventory_on_hand.csv", "Lots with qty 0", zero.sum(), "Ignored")
    lots = lots[~zero]
    add_note(notes, "inventory_on_hand.csv", "Negative stock adjustment rows (ADJ-)",
             lots["lot_no"].str.startswith("ADJ").sum(), "Kept; they reduce stock")

    lots = lots.merge(items[["item_code", "sell_uom", "lb_per_case"]], on="item_code", how="left")
    if lots["sell_uom"].isna().any():
        raise ValueError(f"Lots for unknown items: {lots.loc[lots['sell_uom'].isna(), 'item_code'].unique()}")

    same_uom = lots["uom"] == lots["sell_uom"]
    lb_to_cases = (lots["uom"] == "LB") & (lots["sell_uom"] == "CS")
    if not (same_uom | lb_to_cases).all():
        raise ValueError("Found a lot unit that can't be converted to the item's selling unit")
    lots["qty_sell_uom"] = lots["qty"].where(same_uom, lots["qty"] / lots["lb_per_case"]).round(3)
    add_note(notes, "inventory_on_hand.csv", "Lots counted in LB for items sold by the case",
             lb_to_cases.sum(), "Converted to cases using lb_per_case")

    lots["expiry_date"], _ = parse_dates(lots["expiry_date"])
    lots["received_date"], _ = parse_dates(lots["received_date"])
    expired = lots["expiry_date"].map(lambda d: pd.notna(d) and d < TODAY)
    lots["unsellable_reason"] = lots["location"].map(LOCATION_REASONS)
    lots.loc[expired & lots["unsellable_reason"].isna(), "unsellable_reason"] = "expired"
    lots["is_sellable"] = lots["location"].isin(SELLABLE_LOCATIONS) & ~expired
    add_note(notes, "inventory_on_hand.csv", "Lots in QA-HOLD or DAMAGED",
             lots["location"].isin(list(LOCATION_REASONS)).sum(), "Kept with is_sellable = false")
    add_note(notes, "inventory_on_hand.csv", "Expired lots (expiry before 2026-11-16)",
             expired.sum(), "Kept with is_sellable = false")

    lots["unit_cost"] = lots["unit_cost"].astype(float)
    return lots[["item_code", "location", "lot_no", "qty", "uom", "qty_sell_uom", "expiry_date",
                 "received_date", "unit_cost", "is_sellable", "unsellable_reason"]]


def clean_sales(notes):
    """Clean sales_lines.csv: fix dates and codes, label rows that are not real demand."""
    sales = pd.read_csv(f"{DATA_DIR}/sales_lines.csv", dtype=str)
    messy = sales["item_code"] != clean_code(sales["item_code"])
    add_note(notes, "sales_lines.csv", "Item codes with extra spaces or lowercase letters",
             messy.sum(), "Stripped spaces and uppercased")
    sales["item_code"] = clean_code(sales["item_code"])

    sales["order_date"], us_orders = parse_dates(sales["order_date"])
    sales["ship_date"], us_ships = parse_dates(sales["ship_date"])
    add_note(notes, "sales_lines.csv", "Dates written as MM/DD/YYYY instead of YYYY-MM-DD",
             us_orders + us_ships, "Read both formats")

    sales["line_no"] = sales["line_no"].astype(int)
    sales["qty"] = sales["qty"].astype(float)
    sales["unit_price"] = sales["unit_price"].astype(float)

    # The first rule that matches gives the reason. No rows are deleted.
    rules = [
        ("cancelled", sales["status"] == "CANCELLED", "Cancelled orders"),
        ("credit", sales["qty"] <= 0, "Credits / returns (qty 0 or less)"),
        ("sample", sales["unit_price"] <= 0, "Free samples (price 0 or less)"),
        ("transfer", sales["customer_code"] == "INT01", "Transfers between our warehouses (INT01)"),
        ("cruise_one_off", sales["customer_code"] == "CRU01", "One-off cruise ship order (CRU01)"),
    ]
    sales["exclude_reason"] = None
    for reason, matches, issue in rules:
        new = matches & sales["exclude_reason"].isna()
        sales.loc[new, "exclude_reason"] = reason
        add_note(notes, "sales_lines.csv", issue, new.sum(),
                 f"Kept, marked exclude_reason = '{reason}'; not counted as demand")
    add_note(notes, "sales_lines.csv", "OPEN orders (booked, not shipped yet)",
             (sales["status"] == "OPEN").sum(), "Kept; subtracted from available stock as 'booked'")

    return sales[["order_no", "line_no", "order_date", "ship_date", "customer_code", "customer_name",
                  "item_code", "qty", "uom", "unit_price", "status", "exclude_reason"]]


def clean_pos(notes):
    """Clean purchase_orders.csv: open lines only, no duplicates, work out what's still coming."""
    raw = pd.read_csv(f"{DATA_DIR}/purchase_orders.csv", dtype=str)
    pos = raw[raw["status"] == "Open"].copy()
    add_note(notes, "purchase_orders.csv", "PO lines that are not Open (received, closed, cancelled)",
             len(raw) - len(pos), "Left out")

    dupes = pos.duplicated(["po_no", "line_no"])
    add_note(notes, "purchase_orders.csv", "Duplicate PO lines (same po_no + line_no): "
             + ", ".join(pos.loc[dupes, "po_no"]), dupes.sum(), "Removed the copy")
    pos = pos[~dupes]

    pos["item_code"] = clean_code(pos["item_code"])
    pos["line_no"] = pos["line_no"].astype(int)
    for col in ["qty_ordered", "qty_received", "unit_cost"]:
        pos[col] = pos[col].astype(float)
    pos["qty_open"] = pos["qty_ordered"] - pos["qty_received"]
    pos["order_date"], _ = parse_dates(pos["order_date"])
    pos["expected_date"], _ = parse_dates(pos["expected_date"])
    pos["overdue"] = pos["expected_date"].map(lambda d: d < TODAY)
    add_note(notes, "purchase_orders.csv", "Open POs with expected date before 2026-11-16",
             pos["overdue"].sum(), "Still counted as coming; flagged overdue")

    return pos[["po_no", "line_no", "vendor_code", "item_code", "order_date", "expected_date",
                "qty_ordered", "qty_received", "qty_open", "uom", "unit_cost", "overdue"]]


# ---------- Database ----------

# Data tables: rebuilt from the CSVs on every run.
DATA_TABLES_SQL = [
    "DROP TABLE IF EXISTS items, vendors, lots, sales_lines, purchase_orders, data_notes",
    """CREATE TABLE items (
        item_code TEXT PRIMARY KEY, description TEXT, category TEXT, pack_size TEXT,
        sell_uom TEXT, lb_per_case NUMERIC, vendor_code TEXT, shelf_life_months INTEGER,
        status TEXT, is_dead BOOLEAN, is_fresh BOOLEAN)""",
    """CREATE TABLE vendors (
        vendor_code TEXT PRIMARY KEY, vendor_name TEXT, country TEXT,
        lead_time_days INTEGER, lead_time_source TEXT)""",
    """CREATE TABLE lots (
        id SERIAL PRIMARY KEY, item_code TEXT, location TEXT, lot_no TEXT, qty NUMERIC, uom TEXT,
        qty_sell_uom NUMERIC, expiry_date DATE, received_date DATE, unit_cost NUMERIC,
        is_sellable BOOLEAN, unsellable_reason TEXT)""",
    """CREATE TABLE sales_lines (
        order_no TEXT, line_no INTEGER, order_date DATE, ship_date DATE, customer_code TEXT,
        customer_name TEXT, item_code TEXT, qty NUMERIC, uom TEXT, unit_price NUMERIC,
        status TEXT, exclude_reason TEXT, PRIMARY KEY (order_no, line_no))""",
    """CREATE TABLE purchase_orders (
        po_no TEXT, line_no INTEGER, vendor_code TEXT, item_code TEXT, order_date DATE,
        expected_date DATE, qty_ordered NUMERIC, qty_received NUMERIC, qty_open NUMERIC,
        uom TEXT, unit_cost NUMERIC, overdue BOOLEAN, PRIMARY KEY (po_no, line_no))""",
    """CREATE TABLE data_notes (
        id SERIAL PRIMARY KEY, file TEXT, issue TEXT, rows_affected INTEGER, how_handled TEXT)""",
]

# Dana's tables: created once, never wiped.
DANA_TABLES_SQL = [
    """CREATE TABLE IF NOT EXISTS manual_orders (
        id SERIAL PRIMARY KEY, item_code TEXT NOT NULL, qty NUMERIC NOT NULL,
        expected_date DATE NOT NULL, note TEXT, created_on DATE)""",
    # created_on = the app's TODAY when Dana saved it (for the 14-day clear rule)
    "ALTER TABLE manual_orders ADD COLUMN IF NOT EXISTS created_on DATE",
    "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)",
]


def to_python(value):
    """Turn pandas blanks (NaN, NaT, NA) into None so the database stores NULL."""
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def write_table(cur, table, df):
    """Insert every row of a DataFrame into a database table."""
    columns = list(df.columns)
    placeholders = ", ".join(["%s"] * len(columns))
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    values = zip(*(df[c].tolist() for c in columns))
    rows = [tuple(to_python(v) for v in row) for row in values]
    cur.executemany(sql, rows)


def main():
    """Clean every CSV, then save everything to Neon in one go (all or nothing)."""
    notes = []
    items = clean_items(notes)
    tables = {
        "items": items,
        "vendors": clean_vendors(notes),
        "lots": clean_lots(items, notes),
        "sales_lines": clean_sales(notes),
        "purchase_orders": clean_pos(notes),
    }
    tables["data_notes"] = pd.DataFrame(notes)

    load_dotenv()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:  # commits at the end, or undoes everything on error
        with conn.cursor() as cur:
            for sql in DATA_TABLES_SQL + DANA_TABLES_SQL:
                cur.execute(sql)
            for name, df in tables.items():
                write_table(cur, name, df)
            for key, value in DEFAULT_SETTINGS.items():
                cur.execute("INSERT INTO settings (key, value) VALUES (%s, %s) "
                            "ON CONFLICT (key) DO NOTHING", (key, value))
            # The stock-count date, shown as "Stock counted ..." on the Monday screen.
            cur.execute("INSERT INTO settings (key, value) VALUES ('data_as_of', %s) "
                        "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (SNAPSHOT_DATE,))
            # Older versions also saved the computer's clock time here; we no longer use it.
            cur.execute("DELETE FROM settings WHERE key = 'data_loaded_at'")

    print("Loaded into Neon:")
    for name, df in tables.items():
        print(f"  {name:<16} {len(df):>6} rows")


if __name__ == "__main__":
    main()
