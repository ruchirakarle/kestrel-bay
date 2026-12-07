# logic.py: ALL the calculations for Dana's Monday screen.
# Give it the clean tables (from Neon, or straight from load_data's cleaning)
# and it works out, for every item: what can be sold, how fast it sells,
# what's on order, how many days it lasts, a status, and a plain-English
# "why" sentence. It also finds the lots we're stuck with.
# Daily demand is the higher of two estimates: the last 8 weeks, and the same
# weeks last year (so a busy December or Lent isn't missed).
# It never writes to the database and never reads the computer's clock.
#
# WHERE EACH QUESTION IS ANSWERED (for the review):
#   "What status does this item get, and why?"   work_out_item()  (calls item_status, explain)
#   "When does it run out?"                      work_out_item() step 5 (days_of_stock)
#   "How fast does it sell?"                     daily_demand, last_year_demand, pick_demand
#   "How much should I order?"                   suggested_qty     ("lasts until": lasts_until)
#   "How much covers the gap before the PO?"     gap_cover_qty
#   "What counts as on order?"                   incoming_orders, active_manual_orders
#   "When does 'I've ordered this' clear?"       active_manual_orders, note_clears_on
#   "Lead time and safety stock?"                lead_time_for, safety_days
#   "Why is this lot stuck?"                     stuck_reasons     (Harbor: harbor_limit)
#   "Which section is it in? Most urgent first?" MONDAY_SECTIONS, sort_by_urgency
#   "When would a new order arrive?"             usual_arrival
#   All numbers and words for the screens come from here; main.py and templates only show them.

import math
from datetime import date, timedelta

import pandas as pd

TODAY = date(2026, 11, 16)  # The app's "today" (a Monday). Never use the computer's clock.
SELLABLE_LOCATIONS = ["NB", "PVD", "HCS"]
DEMAND_DAYS = 56                     # look back 8 weeks for real sales
LAST_YEAR_DAYS_BACK = 364            # "same weeks last year" = 52 weeks back (same weekday)
IMPORT_VENDORS = ["BXE", "AFS"]      # these get the longer "import" safety stock
SOON_EXTRA_DAYS = 14                 # ORDER SOON = within 14 days of needing to order
TARGET_EXTRA_DAYS = 28               # suggested order covers need_days + 4 more weeks
EXPIRY_LINE = date(2027, 5, 16)      # TODAY + 6 months
HARBOR_MAX_DAYS = 180                # Harbor stock over 180 days (6 months) of sales = stuck
NOTE_DAYS = 14                       # "I've ordered this" clears itself after 14 days (or when the PO shows up)

DEFAULT_SETTINGS = {"safety_days_import": "14", "safety_days_other": "7"}
LEAD_TIME_LIMITS = (1, 365)          # allowed lead times on /settings (days)
SAFETY_LIMITS = (0, 90)              # allowed safety stock on /settings (days)

# Statuses, most urgent first. "Delivery at risk" = SUPPLIER LATE + RUNS OUT BEFORE DELIVERY.
# Dana sees the labels in STATUS_INFO ("Late delivery", "Arrives too late"), not these code names.
SUPPLIER_LATE = "SUPPLIER LATE"
ORDER_NOW = "ORDER NOW"
RUNS_OUT_FIRST = "RUNS OUT BEFORE DELIVERY"
ORDER_SOON = "ORDER SOON"
OK = "OK"
STATUS_ORDER = {SUPPLIER_LATE: 0, ORDER_NOW: 1, RUNS_OUT_FIRST: 2, ORDER_SOON: 3, OK: 4}
STATUS_INFO = {  # (group heading, one-line description) shown on the Monday screen
    SUPPLIER_LATE: ("Late delivery", "Already ordered, but the delivery is overdue and you're short."),
    ORDER_NOW: ("Order now", "Will run out before a new order could arrive."),
    RUNS_OUT_FIRST: ("Arrives too late", "Already ordered, but it arrives after you run out."),
    ORDER_SOON: ("Order soon", "Fine today, but order within the next 2 weeks."),
    OK: ("OK", "Enough stock and orders. No action needed."),
}
# Stuck-with labels, worst first. A lot can have several; the first one is shown as its label.
EXPIRED = "Expired"
SHORT_LIFE = "Under 6 months left"
LONG_AT_HARBOR = "Long stock at Harbor"
DISCONTINUED = "Discontinued"
STUCK_LABEL_ORDER = [EXPIRED, SHORT_LIFE, LONG_AT_HARBOR, DISCONTINUED]
# Monday screen sections = the tiles: (name, statuses in it, one-line description).
# "Delivery at risk" holds both kinds; each card's badge says which (Late delivery / Arrives too late).
MONDAY_SECTIONS = [
    ("Order now", [ORDER_NOW], "Will run out before a new order could arrive."),
    ("Delivery at risk", [SUPPLIER_LATE, RUNS_OUT_FIRST],
     "Already ordered, but the delivery is late or arrives after you run out."),
    ("Order soon", [ORDER_SOON], "Fine today, but order within the next 2 weeks."),
]
FRESH_DATA_DAYS = 1                # stock count older than this (vs TODAY) shows a warning
LOCATION_NAMES = {"HCS": "Harbor"}
TABLE_NAMES = ["items", "vendors", "lots", "sales_lines", "purchase_orders",
               "manual_orders", "settings"]


# ---------- Reading and wording helpers ----------

def read_tables(conn):
    """Read every table the calculations need from Neon into pandas DataFrames."""
    tables = {}
    for name in TABLE_NAMES:
        # The table names come from TABLE_NAMES (fixed in this file, never typed by a user),
        # so putting them into the SQL with an f-string is safe.
        cur = conn.execute(f"SELECT * FROM {name}")
        columns = [col.name for col in cur.description]
        df = pd.DataFrame(cur.fetchall(), columns=columns)
        for col in df.columns:  # the database gives NUMERIC as Decimal; use plain floats
            if df[col].map(lambda v: type(v).__name__ == "Decimal").any():
                df[col] = df[col].astype(float)
        tables[name] = df
    return tables


def nice_date(d):
    """Format a date the way Dana reads it: 'Mon, Nov 30' (adds the year if not 2026)."""
    if d is None or pd.isna(d):
        return ""
    text = f"{d:%a, %b} {d.day}"
    if d.year != TODAY.year:
        text += f", {d.year}"
    return text


KEEP_UPPER = {"IQF", "PBO", "CK", "CW", "EZ", "EZP", "PUD", "HLSO", "NAV"}
UNIT_WORDS = {"OZ", "LB", "KG"}


def nice_name(text):
    """Make an all-caps item name easier to read.

    'LOBSTER TAIL 5-6OZ CW' -> 'Lobster Tail 5-6oz CW'. Sizes like 16/20 and U10,
    and trade abbreviations (IQF, P&D, T/ON), are left as they are.
    """
    if not text:
        return ""
    words = []
    for word in str(text).split():
        core = word.strip("()")
        if any(ch.isdigit() for ch in core):
            new = core if core.startswith("U") else core.lower()     # 6OZ -> 6oz, U10 stays
        elif core.upper() in UNIT_WORDS:
            new = core.lower()                                          # 16-32 OZ -> 16-32 oz
        elif core in KEEP_UPPER or len(core) == 1 or "/" in core or "&" in core:
            new = core                                                  # IQF, D, T/ON, P&D
        else:
            new = "-".join(part.capitalize() for part in core.split("-"))  # TAIL-ON -> Tail-On
        words.append(word.replace(core, new))
    return " ".join(words)


def nice_qty(qty):
    """A whole number for Dana: 2221.1 -> '2,221'. (Only the display is rounded.)"""
    return f"{round(qty):,}"


def unit_word(uom, qty=2):
    """Dana's word for the unit: 'cases' (or 'case' for one), or 'lb'."""
    if uom == "LB":
        return "lb"
    return "case" if qty == 1 else "cases"


def days_word(days):
    """'1 day' or '37 days'."""
    return "1 day" if days == 1 else f"{days} days"


def qty_unit(qty, uom):
    """A quantity with its unit next to it: '241 cases', '1 case', '952 lb'."""
    return f"{nice_qty(qty)} {unit_word(uom, round(qty))}"


def rate_text(per_day, uom):
    """Daily sales in words: '8 cases a day', '1 case a day', 'less than 1 case a day'."""
    whole = round(per_day)
    if whole == 0:
        return f"less than 1 {unit_word(uom, 1)} a day"
    return f"{whole:,} {unit_word(uom, whole)} a day"


# ---------- Running out: one small step per function ----------

def sellable_on_hand(lots):
    """Sellable stock per item, in the item's selling unit (cases or lb)."""
    return lots[lots["is_sellable"]].groupby("item_code")["qty_sell_uom"].sum()


def booked(sales):
    """Qty on OPEN customer orders per item: booked, but not shipped yet."""
    open_lines = sales[sales["status"] == "OPEN"]
    return open_lines.groupby("item_code")["qty"].sum()


def real_sales(sales):
    """Only real demand: invoiced lines with no exclude_reason."""
    return sales[(sales["status"] == "INVOICED") & sales["exclude_reason"].isna()]


def daily_demand(sales):
    """Real sales in the 56 days before TODAY, divided by 56, per item."""
    start = TODAY - timedelta(days=DEMAND_DAYS)
    real = real_sales(sales)
    window = real[(real["order_date"] >= start) & (real["order_date"] < TODAY)]
    return window.groupby("item_code")["qty"].sum() / DEMAND_DAYS


def last_year_window(need_days):
    """The same weeks last year: from TODAY minus 52 weeks (same weekday) for need_days days.
    Returns (first day, day after the last day)."""
    start = TODAY - timedelta(days=LAST_YEAR_DAYS_BACK)
    return start, start + timedelta(days=need_days)


def last_year_demand(real, code, need_days):
    """Real sales per day for one item in the same weeks last year (today to today + need_days).
    real = real_sales(sales), worked out once by the caller."""
    start, end = last_year_window(need_days)
    window = real[(real["item_code"] == code) & (real["order_date"] >= start) & (real["order_date"] < end)]
    return float(window["qty"].sum()) / need_days


def pick_demand(demand_8w, demand_last_year):
    """Use the higher of the two estimates, so busy seasons aren't missed.

    Returns (demand, source) where source is "8 weeks" or "last year".
    An item with no sales in the last 8 weeks keeps 0: last year's sales alone
    don't bring back an item nobody is buying now.
    """
    if demand_8w > 0 and demand_last_year > demand_8w:
        return demand_last_year, "last year"
    return demand_8w, "8 weeks"


def demand_note(source, need_days):
    """Which demand estimate was used, for the end of the sales sentence:
    'based on last year, Nov 17 – Feb 22' or 'based on the last 8 weeks'."""
    if source == "last year":
        start, end = last_year_window(need_days)
        last = end - timedelta(days=1)
        return f"based on last year, {start:%b} {start.day} – {last:%b} {last.day}"
    return "based on the last 8 weeks"


def note_clears_on(created_on):
    """The day one of Dana's 'I've ordered this' notes clears itself (saved + 14 days)."""
    return created_on + timedelta(days=NOTE_DAYS)


def handled_message(created_on):
    """The one line Dana sees after saving a note."""
    return (f"Marked as handled. Clears when the PO shows up in BlueTide, "
            f"or on {nice_date(note_clears_on(created_on))}, whichever comes first.")


def active_manual_orders(manual, pos):
    """Dana's notes that still count. A note clears itself (no need to remove it) when
    - a PO for that item was ordered on or after the day she saved it (it shows up in BlueTide), or
    - TODAY reaches 14 days after she saved it."""
    if len(manual) == 0:
        return manual
    keep = []
    for note in manual.to_dict("records"):
        created = note.get("created_on")
        created = TODAY if created is None or pd.isna(created) else created
        new_po = pos[(pos["item_code"] == note["item_code"]) & (pos["order_date"] >= created)]
        keep.append(len(new_po) == 0 and TODAY < note_clears_on(created))
    return manual[keep]


def incoming_orders(pos, manual):
    """Everything on the way: open PO lines plus Dana's 'I've ordered this' entries."""
    parts = []
    if len(pos):
        parts.append(pd.DataFrame({"item_code": pos["item_code"], "qty": pos["qty_open"],
                                   "expected_date": pos["expected_date"], "source": pos["po_no"]}))
    if len(manual):
        parts.append(pd.DataFrame({"item_code": manual["item_code"], "qty": manual["qty"].astype(float),
                                   "expected_date": manual["expected_date"], "source": "Your order"}))
    if not parts:
        return pd.DataFrame(columns=["item_code", "qty", "expected_date", "source"])
    return pd.concat(parts, ignore_index=True)


def lead_time_key(vendor_code):
    """The settings key where Dana's edited lead time is kept, e.g. 'lead_time_BXE'."""
    return f"lead_time_{vendor_code}"


def lead_time_for(vendor_code, vendors, settings):
    """Dana's edited lead time if she set one on /settings, otherwise the default.

    Returns (days, edited) where edited is True if Dana changed it.
    """
    key = lead_time_key(vendor_code)
    if key in settings:
        return int(settings[key]), True
    default = vendors.loc[vendor_code, "lead_time_days"]
    if pd.isna(default):
        raise ValueError(f"{vendor_code} has no lead time")
    return int(default), False


def usual_arrival(lead_time):
    """When a new order placed today would usually arrive: TODAY + lead time."""
    return TODAY + timedelta(days=lead_time)


def safety_days(vendor_code, settings):
    """Extra days of cover: 14 for imports (BXE, AFS), 7 for everyone else."""
    if vendor_code in IMPORT_VENDORS:
        return int(settings["safety_days_import"])
    return int(settings["safety_days_other"])


def days_of_stock(qty, demand):
    """How many days qty lasts at this daily demand. None if it doesn't sell."""
    if demand <= 0:
        return None
    return qty / demand


def item_status(days_now, days_with_incoming, need_days, days_to_arrival, incoming,
                arrival_overdue=False):
    """Pick the status. The rules are checked in this order; the first one that fits wins:

    1. No sales                                         -> OK
    2. Stock + orders last less than need_days          -> ORDER NOW
    3. Something is on order, but stock runs out before it lands
                                                        -> SUPPLIER LATE if that PO is overdue,
                                                           else RUNS OUT BEFORE DELIVERY
    4. Stock + orders last less than need_days + 14     -> ORDER SOON
    5. Otherwise                                        -> OK
    """
    if days_now is None:  # no real sales, so nothing to run out of
        return OK
    if days_with_incoming < need_days:
        return ORDER_NOW
    if incoming > 0 and days_now < days_to_arrival:  # runs out before the first delivery lands
        return SUPPLIER_LATE if arrival_overdue else RUNS_OUT_FIRST
    if days_with_incoming < need_days + SOON_EXTRA_DAYS:
        return ORDER_SOON
    return OK


def suggested_qty(demand, need_days, available, incoming):
    """How much to order: enough for need_days + 4 weeks, minus what we have. Never below 0.
    Assumes customers WAIT when we run out (decided, see DECISIONS.md): counted from TODAY,
    and booked orders we can't fill (available below 0) are added on."""
    if demand <= 0:
        return 0
    shortfall = demand * (need_days + TARGET_EXTRA_DAYS) - (available + incoming)
    return max(0, math.ceil(round(shortfall, 6)))


def gap_cover_qty(demand, days_now, days_to_arrival):
    """For RUNS OUT BEFORE DELIVERY.
    gap days = days until the PO lands - days the stock lasts;
    amount = gap days x daily sales, rounded up."""
    gap_days = days_to_arrival - max(0, days_now)
    return max(0, math.ceil(round(demand * gap_days, 6))), gap_days


def lasts_until(r):
    """When stock runs out if Dana places the suggested order:
    (to sell + on order + suggested order) / daily sales, counted from TODAY."""
    days = (r["available"] + r["incoming"] + r["suggested_qty"]) / r["daily_demand"]
    return TODAY + timedelta(days=round(days))


def on_hold_qty(lots):
    """Stock on QA hold per item (not sellable, so not counted), in the selling unit."""
    held = lots[lots["location"] == "QA-HOLD"]
    return held.groupby("item_code")["qty_sell_uom"].sum()


def explain(r):
    """Plain-English explanation for one item, in three parts.

    headline: one bold line with the problem and the action
    details:  short supporting sentences (not repeating the card's To sell / Runs out / On order)
    action:   the suggested next step (Delivery at risk cards), or None
    Also order_note, a short "That lasts until about ..." line for the suggested order.
    """
    status, vendor = r["status"], r["vendor_name"]
    order = qty_unit(r["suggested_qty"], r["sell_uom"])
    details, action, order_note = [], None, None

    # Stock: what's in the warehouse vs already promised to customers
    if r["available"] < 0:
        details.append(f"You're {qty_unit(-r['available'], r['sell_uom'])} short: "
                       f"{nice_qty(r['sellable'])} in stock, {nice_qty(r['booked'])} booked.")
    elif r["booked"] > 0:
        details.append(f"{qty_unit(r['sellable'], r['sell_uom'])} in stock, "
                       f"{qty_unit(r['booked'], r['sell_uom'])} already booked.")

    if r["days_now"] is None:
        return {"headline": "No sales in the last 8 weeks.",
                "details": " ".join(details + ["Nothing to reorder."]),
                "action": None, "order_note": None}

    uom = r["sell_uom"]
    used, recent = rate_text(r["daily_demand"], uom), rate_text(r["demand_8w"], uom)
    # e.g. "You sell about 6 cases a day (based on last year, Nov 17 – Feb 22)."
    if r["demand_source"] == "last year" and used != recent:  # only worth saying if it looks different
        details.append(f"You sell about {used} ({r['demand_note']}; the last 8 weeks were {recent}).")
    else:
        details.append(f"You sell about {used} ({r['demand_note']}).")
    lasts = days_word(round(r["days_with_incoming"]))
    what_lasts = "Your stock and orders last" if r["incoming"] > 0 else "Your stock lasts"
    need = (f"{r['lead_time']} days for a new order to arrive, "
            f"plus {r['safety_days']} days of safety stock")

    if status == SUPPLIER_LATE:
        late = (TODAY - r["first_arrival"]).days
        headline = f"Late delivery: {days_word(late)} overdue. Chase {vendor} today."
        action = f"Contact {vendor} for a new ship date, or find a backup supplier."

    elif status == RUNS_OUT_FIRST:
        gap = max(1, round(r["gap_days"]))   # worked out in work_out_item() step 6
        cover = qty_unit(r["gap_cover_qty"], r["sell_uom"])
        headline = f"Arrives too late: runs out {days_word(gap)} before delivery. Get about {cover} sooner."
        action = (f"Ask {vendor} to ship part of the order early, or buy about {cover} "
                  f"from a backup supplier to cover the {gap}-day gap.")

    elif status == ORDER_NOW:
        if r["available"] <= 0 and r["sellable"] > 0:  # stock exists, but customers have it all
            problem = (f"{nice_qty(r['sellable'])} in stock, {nice_qty(r['booked'])} booked. "
                       + ("Nothing on order." if r["incoming"] <= 0 else "Not enough on order."))
        elif r["available"] <= 0:
            problem = "Out now, nothing on order." if r["incoming"] <= 0 else "Out now, and not enough on order."
        else:
            runs_out = f"Runs out in {days_word(round(r['days_now']))}"
            problem = f"{runs_out}, nothing on order." if r["incoming"] <= 0 else f"{runs_out}, and not enough on order."
        headline = f"{problem} Order about {order} today."
        if r["days_with_incoming"] < 1:
            details.append(f"You need {r['need_days']} days of stock: {need}.")
        else:
            details.append(f"{what_lasts} {lasts}, but you need {r['need_days']}: {need}.")

    elif status == ORDER_SOON:
        headline = f"Order about {order} by {nice_date(r['order_by_date'])}."
        margin = max(1, round(r["days_with_incoming"] - r["need_days"]))
        details.append(f"{what_lasts} {lasts}, only {days_word(margin)} more than "
                       f"the {r['need_days']} days you need ({need}).")

    else:
        headline = "No action needed."
        details.append(f"{what_lasts} {lasts}, well over the {r['need_days']} days you need.")

    if status in (ORDER_NOW, ORDER_SOON) and r["suggested_qty"] > 0:
        order_note = f"That lasts until about {nice_date(lasts_until(r))}"

    # A late PO on an item that isn't flagged SUPPLIER LATE is still worth knowing about
    if status != SUPPLIER_LATE and r["first_arrival"] is not None and r["first_arrival"] < TODAY:
        late = (TODAY - r["first_arrival"]).days
        details.append(f"{r['first_source']} was due {nice_date(r['first_arrival'])} "
                       f"and is {days_word(late)} late.")

    return {"headline": headline, "details": " ".join(details), "action": action, "order_note": order_note}


def work_out_item(item, sellable, booked_qty, on_hold, incoming, first_arrival, first_source,
                  lead_time, safety, demand_8w, demand_last_year, handled_clears_on=None):
    """THE rules for one item, in order. Every number on a Monday card comes from here.

    item: dict with item_code, description, sell_uom, vendor_code, vendor_name.
    Everything else is a plain number or date that running_out() looked up for this item:
      sellable, booked_qty, on_hold      stock in the item's selling unit
      incoming, first_arrival, first_source   what's on order and the first delivery
      lead_time, safety                  days (Dana's edits already applied)
      demand_8w, demand_last_year        the two daily-sales estimates
      handled_clears_on                  when Dana's "I've ordered this" note clears (or None)
    Returns one dict: status, run-out date, order-by date, order amount, sentences, ...
    """
    r = dict(item)

    # 1. Stock: what we can sell = sellable - booked (on hold is shown, not counted)
    r["sellable"], r["booked"], r["on_hold"] = sellable, booked_qty, on_hold
    r["available"] = sellable - booked_qty

    # 2. On order: open POs + Dana's active notes; the first delivery decides the gap
    r["incoming"], r["first_arrival"], r["first_source"] = incoming, first_arrival, first_source
    r["days_to_arrival"] = max(0, (first_arrival - TODAY).days) if first_arrival else None
    r["arrival_overdue"] = first_arrival is not None and first_arrival < TODAY
    r["handled_clears_on"] = handled_clears_on

    # 3. Days we must cover = lead time + safety stock
    r["lead_time"], r["safety_days"] = lead_time, safety
    r["need_days"] = lead_time + safety

    # 4. Daily sales: the higher of the last 8 weeks and the same weeks last year
    r["demand_8w"], r["demand_last_year"] = demand_8w, demand_last_year
    r["daily_demand"], r["demand_source"] = pick_demand(demand_8w, demand_last_year)
    r["demand_note"] = demand_note(r["demand_source"], r["need_days"]) if r["daily_demand"] > 0 else None

    # 5. How long it lasts, and the dates
    r["days_now"] = days_of_stock(r["available"], r["daily_demand"])
    r["days_with_incoming"] = days_of_stock(r["available"] + incoming, r["daily_demand"])
    if r["days_now"] is None:
        r["run_out_date"] = r["order_by_date"] = None
    else:
        r["run_out_date"] = TODAY + timedelta(days=max(0, round(r["days_now"])))
        r["order_by_date"] = TODAY + timedelta(days=round(r["days_with_incoming"] - r["need_days"]))

    # 6. Status and how much to order
    r["status"] = item_status(r["days_now"], r["days_with_incoming"], r["need_days"],
                              r["days_to_arrival"], incoming, r["arrival_overdue"])
    r["status_label"] = STATUS_INFO[r["status"]][0]
    r["suggested_qty"] = suggested_qty(r["daily_demand"], r["need_days"], r["available"], incoming)
    # "Arrives too late": how many days we're empty before the PO, and how much covers that gap
    r["gap_cover_qty"] = r["gap_days"] = None
    if r["status"] == RUNS_OUT_FIRST:
        r["gap_cover_qty"], r["gap_days"] = gap_cover_qty(r["daily_demand"], r["days_now"],
                                                          r["days_to_arrival"])

    # 7. The plain-English sentences for Dana
    r.update(explain(r))
    r["why"] = " ".join(part for part in [r["headline"], r["details"], r["action"]] if part)
    return r


def first_delivery(its_orders):
    """Total on order for one item, plus the date and source (PO number or 'Your order')
    of the earliest delivery. Returns (incoming, first_arrival, first_source)."""
    if len(its_orders) == 0:
        return 0.0, None, None
    first = its_orders.sort_values("expected_date").iloc[0]
    return float(its_orders["qty"].sum()), first["expected_date"], first["source"]


def handled_until(its_notes):
    """The day the latest of Dana's active notes for one item clears itself, or None."""
    if len(its_notes) == 0:
        return None
    return max(note_clears_on(TODAY if d is None or pd.isna(d) else d) for d in its_notes["created_on"])


def running_out(tables):
    """One row per item we order (not dead, not fresh), most urgent first.
    This only looks things up in the tables; the rules are in work_out_item()."""
    settings = settings_dict(tables)
    items = tables["items"]
    items = items[~items["is_dead"] & ~items["is_fresh"]]
    vendors = tables["vendors"].set_index("vendor_code")
    on_hand = sellable_on_hand(tables["lots"])
    held = on_hold_qty(tables["lots"])
    booked_qty = booked(tables["sales_lines"])
    demand = daily_demand(tables["sales_lines"])
    real = real_sales(tables["sales_lines"])
    notes = active_manual_orders(tables["manual_orders"], tables["purchase_orders"])
    orders = incoming_orders(tables["purchase_orders"], notes)

    rows = []
    for item in items.itertuples():
        code = item.item_code
        lead_time, _ = lead_time_for(item.vendor_code, vendors, settings)
        safety = safety_days(item.vendor_code, settings)
        incoming, first_arrival, first_source = first_delivery(orders[orders["item_code"] == code])
        its_notes = notes[notes["item_code"] == code] if len(notes) else notes
        rows.append(work_out_item(
            item={"item_code": code, "description": item.description, "sell_uom": item.sell_uom,
                  "vendor_code": item.vendor_code,
                  "vendor_name": vendors.loc[item.vendor_code, "vendor_name"]},
            sellable=float(on_hand.get(code, 0)),
            booked_qty=float(booked_qty.get(code, 0)),
            on_hold=float(held.get(code, 0)),
            incoming=incoming, first_arrival=first_arrival, first_source=first_source,
            lead_time=lead_time, safety=safety,
            demand_8w=float(demand.get(code, 0)),
            demand_last_year=last_year_demand(real, code, lead_time + safety),
            handled_clears_on=handled_until(its_notes)))

    return sort_by_urgency(pd.DataFrame(rows))


def sort_by_urgency(result):
    """Most urgent first.

    Groups: SUPPLIER LATE, ORDER NOW, RUNS OUT BEFORE DELIVERY, ORDER SOON, OK.
    Inside a group: items already out first (most short first), then earliest order-by date.
    """
    result = result.copy()
    result["status_rank"] = result["status"].map(STATUS_ORDER)
    result["in_stock"] = result["available"] > 0               # False (= out) sorts first
    result["short_key"] = result["available"].where(~result["in_stock"], 0)
    result["order_by_key"] = pd.to_datetime(result["order_by_date"])
    result = result.sort_values(["status_rank", "in_stock", "short_key", "order_by_key"],
                                na_position="last")
    return result.drop(columns=["status_rank", "in_stock", "short_key", "order_by_key"]).reset_index(drop=True)


# ---------- Stuck with ----------

def harbor_stock(lots):
    """Sellable stock at Harbor (HCS) per item, in the selling unit."""
    harbor = lots[(lots["location"] == "HCS") & lots["is_sellable"]]
    return harbor.groupby("item_code")["qty_sell_uom"].sum()


def harbor_limit(demand):
    """Six months of sales: 180 x daily sales. Harbor stock above this is overstock."""
    return HARBOR_MAX_DAYS * demand


def stuck_reasons(lot, is_dead, harbor_qty, demand, uom="CS"):
    """List every reason a lot counts as stuck, as (label, sentence) pairs.
    An empty list means the lot is not stuck.
    Harbor rule (one line, Dana's only level): the item's Harbor stock is more than
    six months of sales. harbor_qty = that item's Harbor stock; demand = daily sales."""
    reasons = []
    if is_dead:
        reasons.append((DISCONTINUED, "discontinued item"))
    expiry = lot["expiry_date"]
    if expiry is not None and not pd.isna(expiry):
        if expiry < TODAY:
            reasons.append((EXPIRED, f"expired {nice_date(expiry)}"))
        elif expiry < EXPIRY_LINE:
            reasons.append((SHORT_LIFE, f"expires {nice_date(expiry)}, inside the 6-month line"))
    # With no sales in the last 8 weeks the limit is 0, so any Harbor stock counts.
    # (Dana only said "six months of supply"; treating "no recent sales" as over it is our reading.)
    if lot["location"] == "HCS" and not is_dead and harbor_qty > harbor_limit(demand):
        if demand > 0:
            reasons.append((LONG_AT_HARBOR, f"{qty_unit(harbor_qty, uom)} at Harbor, more than 6 months "
                                            f"of sales (about {qty_unit(harbor_limit(demand), uom)})"))
        else:
            reasons.append((LONG_AT_HARBOR, f"{qty_unit(harbor_qty, uom)} at Harbor, and no sales "
                                            f"in the last 8 weeks"))
    return reasons


def main_stuck_label(labels):
    """The worst label of a lot (Expired beats Under 6 months, etc.)."""
    return min(labels, key=STUCK_LABEL_ORDER.index)


def time_left(expiry):
    """How long until a lot expires, in words: '3 months left', '12 days left', 'Expired'."""
    if expiry is None or pd.isna(expiry):
        return "No expiry date"
    if expiry < TODAY:
        return "Expired"
    days = (expiry - TODAY).days
    if days == 0:
        return "Expires today"
    if days < 31:
        return f"{days_word(days)} left"
    months = (expiry.year - TODAY.year) * 12 + expiry.month - TODAY.month
    if expiry.day < TODAY.day:
        months -= 1  # not a full month yet
    return f"{months} {'month' if months == 1 else 'months'} left"


def why_stuck(r):
    """Build the plain-English sentence for a stuck lot."""
    reasons = "; ".join(r["reasons"])
    return (f"{qty_unit(r['qty'], r['uom'])} at {r['location_name']} (lot {r['lot_no']}), worth about "
            f"${r['value_at_risk']:,.0f}: {reasons}.")


def stuck_lots(tables):
    """One row per stuck lot, worst first: expired lots at the top, then by expiry date
    (lots with no expiry date last). Quantity is in the item's selling unit."""
    items = tables["items"].set_index("item_code")
    # This calls running_out() again just to get each item's daily sales. Fine at this size;
    # with more data, work it out once and pass it in.
    demand = running_out(tables).set_index("item_code")["daily_demand"]
    at_harbor = harbor_stock(tables["lots"])

    lots = tables["lots"]
    lots = lots[(lots["qty"] > 0) & lots["location"].isin(SELLABLE_LOCATIONS)]
    rows = []
    for lot in lots.to_dict("records"):
        item = items.loc[lot["item_code"]]
        if item["is_fresh"]:
            continue  # fresh items are out of scope
        code = lot["item_code"]
        pairs = stuck_reasons(lot, item["is_dead"], float(at_harbor.get(code, 0)),
                              float(demand.get(code, 0)), item["sell_uom"])
        if not pairs:
            continue
        labels = [label for label, _ in pairs]
        # The expiry line on the card already shows the date, so the notes only
        # carry the other reasons (Harbor, discontinued).
        notes = [text for label, text in pairs if label in (LONG_AT_HARBOR, DISCONTINUED)]
        r = {"item_code": lot["item_code"], "description": item["description"],
             "location": lot["location"], "location_name": LOCATION_NAMES.get(lot["location"], lot["location"]),
             "lot_no": lot["lot_no"],
             "qty": lot["qty_sell_uom"], "uom": item["sell_uom"],   # in the item's selling unit
             "expiry_date": lot["expiry_date"], "time_left": time_left(lot["expiry_date"]),
             "value_at_risk": lot["qty"] * (lot["unit_cost"] or 0),  # cost is per the lot's own unit
             "label": main_stuck_label(labels),
             "reasons": [text for _, text in pairs],
             "notes": "; ".join(notes)}
        r["why"] = why_stuck(r)
        rows.append(r)

    if not rows:
        return pd.DataFrame(columns=["item_code", "description", "location", "location_name", "lot_no",
                                     "qty", "uom", "expiry_date", "time_left", "value_at_risk",
                                     "label", "reasons", "notes", "why"])
    result = pd.DataFrame(rows)
    result["expiry_sort"] = pd.to_datetime(result["expiry_date"])
    result = result.sort_values(["expiry_sort", "value_at_risk"], ascending=[True, False],
                                na_position="last")
    return result.drop(columns="expiry_sort").reset_index(drop=True)


# ---------- Item page ----------

def weekly_sales(sales, code):
    """Real sales per week for the 8 weeks behind daily demand (Mon Sep 21 - Sun Nov 15)."""
    real = real_sales(sales)
    real = real[real["item_code"] == code]
    first_monday = TODAY - timedelta(days=DEMAND_DAYS)
    weeks = []
    for i in range(DEMAND_DAYS // 7):
        start = first_monday + timedelta(days=7 * i)
        in_week = (real["order_date"] >= start) & (real["order_date"] < start + timedelta(days=7))
        weeks.append({"week_start": start, "qty": float(real.loc[in_week, "qty"].sum())})
    return pd.DataFrame(weeks)


def excluded_lines(sales, code):
    """Lines left out of demand in the same 8 weeks, newest first, plus how many older ones exist."""
    left_out = sales[(sales["item_code"] == code) & sales["exclude_reason"].notna()]
    recent = left_out["order_date"] >= TODAY - timedelta(days=DEMAND_DAYS)
    newest_first = left_out[recent].sort_values(["order_date", "order_no"], ascending=False)
    return newest_first, int((~recent).sum())


def item_detail(tables, code):
    """Everything the item page shows for one item. None if there's no such item."""
    items = tables["items"]
    if code not in set(items["item_code"]):
        return None
    item = items[items["item_code"] == code].iloc[0].to_dict()

    running = running_out(tables)
    lots = tables["lots"][tables["lots"]["item_code"] == code].copy()
    lots["location_name"] = lots["location"].map(lambda loc: LOCATION_NAMES.get(loc, loc))
    lots["location_rank"] = lots["location"].map(
        lambda loc: SELLABLE_LOCATIONS.index(loc) if loc in SELLABLE_LOCATIONS else 99)
    lots = lots.sort_values(["location_rank", "expiry_date"]).drop(columns="location_rank")

    sales = tables["sales_lines"]
    open_orders = sales[(sales["item_code"] == code) & (sales["status"] == "OPEN")]
    excluded, older_excluded = excluded_lines(sales, code)
    stuck = stuck_lots(tables)
    manual = active_manual_orders(tables["manual_orders"], tables["purchase_orders"]).copy()
    if len(manual):
        manual["clears_on"] = manual["created_on"].map(
            lambda d: note_clears_on(TODAY if d is None or pd.isna(d) else d))
    # Highlight lots inside the 6-month expiry line (on the item page's lot table)
    lots["short_life"] = lots["expiry_date"].map(lambda d: d is not None and not pd.isna(d) and d < EXPIRY_LINE)

    return {
        "item": item,
        "status_row": running[running["item_code"] == code],
        "lots": lots,
        "open_orders": open_orders.sort_values(["ship_date", "order_no"]),
        "pos": tables["purchase_orders"][tables["purchase_orders"]["item_code"] == code]
               .sort_values("expected_date"),
        "manual_orders": manual[manual["item_code"] == code].sort_values("expected_date"),
        "weekly": weekly_sales(sales, code),
        "excluded": excluded,
        "older_excluded": older_excluded,
        "stuck": stuck[stuck["item_code"] == code] if len(stuck) else stuck,
    }


def check_manual_order(qty, expected_date):
    """Check Dana's 'I've ordered this' entry. Returns a plain-English problem, or None if fine."""
    if qty is None or qty <= 0:
        return "Please enter how many you ordered (more than 0)."
    if expected_date is None:
        return "Please pick the date it should arrive."
    if expected_date < TODAY:
        return f"The arrival date can't be before today ({nice_date(TODAY)})."
    return None


# ---------- Settings page ----------

def settings_dict(tables):
    """The settings table as a plain {key: value} dict."""
    return dict(zip(tables["settings"]["key"], tables["settings"]["value"]))


def settings_rows(tables):
    """One row per vendor that supplies items we reorder, with default and current lead time."""
    settings = settings_dict(tables)
    items = tables["items"]
    ordered = items[~items["is_dead"] & ~items["is_fresh"]]
    item_counts = ordered.groupby("vendor_code").size()
    vendors = tables["vendors"].set_index("vendor_code")
    rows = []
    for code in vendors.index:
        if code not in item_counts.index:
            continue  # e.g. BBD (fresh only) and HCS (Harbor is a warehouse)
        current, edited = lead_time_for(code, vendors, settings)
        rows.append({"vendor_code": code, "vendor_name": vendors.loc[code, "vendor_name"],
                     "country": vendors.loc[code, "country"], "item_count": int(item_counts[code]),
                     "default": int(vendors.loc[code, "lead_time_days"]),
                     "default_source": vendors.loc[code, "lead_time_source"],
                     "current": current, "edited": edited, "is_import": code in IMPORT_VENDORS})
    return rows


def whole_number(text, low, high):
    """Read a whole number typed on /settings. None if it isn't one, or is out of range."""
    text = (text or "").strip()
    if not text.isdigit():
        return None
    number = int(text)
    return number if low <= number <= high else None


def check_settings(form, rows):
    """Check everything typed on /settings.

    Returns (problems, values): a list of plain-English problems (empty if all fine)
    and the cleaned whole numbers by settings key.
    """
    problems, values = [], {}
    for row in rows:
        key = lead_time_key(row["vendor_code"])
        number = whole_number(form.get(key), *LEAD_TIME_LIMITS)
        if number is None:
            problems.append(f"Lead time for {row['vendor_name']} must be a whole number of days, "
                            f"{LEAD_TIME_LIMITS[0]} to {LEAD_TIME_LIMITS[1]}.")
        values[key] = number
    for key, label in [("safety_days_import", "Safety stock for imports"),
                       ("safety_days_other", "Safety stock for everyone else")]:
        number = whole_number(form.get(key), *SAFETY_LIMITS)
        if number is None:
            problems.append(f"{label} must be a whole number of days, "
                            f"{SAFETY_LIMITS[0]} to {SAFETY_LIMITS[1]}.")
        values[key] = number
    return problems, values


def settings_changes(values, rows):
    """Work out what to save and what to remove.

    A lead time equal to the default is removed (so it's no longer marked as changed).
    Safety stock is always saved.
    Returns (to_save {key: value}, to_remove [keys]).
    """
    to_save, to_remove = {}, []
    for row in rows:
        key = lead_time_key(row["vendor_code"])
        if values[key] == row["default"]:
            to_remove.append(key)
        else:
            to_save[key] = str(values[key])
    for key in ["safety_days_import", "safety_days_other"]:
        to_save[key] = str(values[key])
    return to_save, to_remove


# ---------- Summary line ----------

def summary(running, stuck):
    """Counts and totals for the summary line at the top of the Monday screen."""
    counts = running["status"].value_counts()
    late = int(counts.get(SUPPLIER_LATE, 0))
    runs_out_first = int(counts.get(RUNS_OUT_FIRST, 0))
    return {
        "supplier_late": late,
        "order_now": int(counts.get(ORDER_NOW, 0)),
        "runs_out_first": runs_out_first,
        "delivery_at_risk": late + runs_out_first,
        "order_soon": int(counts.get(ORDER_SOON, 0)),
        "ok": int(counts.get(OK, 0)),
        "needs_action": int((running["status"] != OK).sum()),
        "stuck_lots": len(stuck),
        "stuck_value": float(stuck["value_at_risk"].sum()) if len(stuck) else 0.0,
    }


def data_freshness(settings):
    """How fresh the data is. Uses the stock-count date saved by load_data.py, compared with TODAY.

    Returns as_of (stock count date), today (the app's TODAY) and stale
    (True if the stock count is more than a day older than TODAY, or unknown).
    Never reads the computer's clock.
    """
    as_of = date.fromisoformat(settings["data_as_of"]) if settings.get("data_as_of") else None
    stale = as_of is None or (TODAY - as_of).days > FRESH_DATA_DAYS
    return {"as_of": as_of, "today": TODAY, "stale": stale,
            "age_days": (TODAY - as_of).days if as_of else None}
