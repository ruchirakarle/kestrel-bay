# main.py: the web app. It sets up the pages (routes) Dana can visit.
#   /             the Monday screen: four tiles, the "running out" groups, then "Stuck with"
#   /item/{code}  one item: why, lots, booked orders, POs, weekly sales, left-out lines,
#                 and the "I've ordered this" form (saved to manual_orders)
#   /settings     lead times and safety stock, editable (saved to the settings table)
# All the numbers come from logic.py; this file only reads/writes the database,
# calls logic.py, and fills in the templates.
# Run it with:  .\.venv\Scripts\python.exe -m uvicorn main:app --reload

import os
from datetime import date

import pandas as pd
import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import logic

load_dotenv()

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")
templates.env.filters["nice_date"] = logic.nice_date   # {{ some_date | nice_date }}
templates.env.filters["nice_qty"] = logic.nice_qty     # {{ some_qty | nice_qty }}
templates.env.filters["nice_name"] = logic.nice_name   # {{ "LOBSTER TAIL" | nice_name }}
templates.env.globals["qty_unit"] = logic.qty_unit     # {{ qty_unit(241, "CS") }} -> 241 cases
templates.env.globals["unit_word"] = logic.unit_word
templates.env.globals["rate_text"] = logic.rate_text   # {{ rate_text(7.6, "CS") }} -> 8 cases a day


def connect():
    """Open a connection to the Neon database."""
    return psycopg.connect(os.environ["DATABASE_URL"])


def load_tables():
    """Read all the tables logic.py needs."""
    with connect() as conn:
        return logic.read_tables(conn)


def as_records(df):
    """Turn a DataFrame into a list of dicts for the template, with blanks as None."""
    return [{k: (None if not isinstance(v, list) and pd.isna(v) else v) for k, v in row.items()}
            for row in df.to_dict("records")]


def to_number(text):
    """Read a number typed into the form. None if it isn't one."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def to_date(text):
    """Read a date from the form (YYYY-MM-DD). None if it isn't one."""
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


@app.get("/", response_class=HTMLResponse)
def monday(request: Request):
    """Dana's Monday screen."""
    tables = load_tables()
    running = logic.running_out(tables)
    stuck = logic.stuck_lots(tables)
    # One section per tile, same names and same order as the tiles (each tile jumps to its section)
    groups = []
    for label, statuses, description in logic.MONDAY_SECTIONS:
        cards = as_records(running[running["status"].isin(statuses)])  # already most urgent first
        if cards:
            groups.append({"id": label.lower().replace(" ", "-"), "label": label,  # e.g. #delivery-at-risk
                           "description": description, "cards": cards})
    return templates.TemplateResponse(request, "monday.html", {
        "today": logic.TODAY,
        "summary": logic.summary(running, stuck),
        "freshness": logic.data_freshness(logic.settings_dict(tables)),
        "groups": groups,
        "ok_items": as_records(running[running["status"] == logic.OK]),
        "stuck": as_records(stuck),
    })


def render_item(request, code, message=None, error=None, form=None, handled=None):
    """Build the item page (also used to show the form again with an error).
    handled = the "Marked as handled..." line, shown instead of the form just after saving."""
    detail = logic.item_detail(load_tables(), code)
    if detail is None:
        return templates.TemplateResponse(request, "item.html",
                                          {"today": logic.TODAY, "code": code, "d": None},
                                          status_code=404)
    status_rows = as_records(detail["status_row"])
    status = status_rows[0] if status_rows else None
    # The arrival date starts blank; the page shows when a new order would usually arrive.
    usual_arrival = logic.usual_arrival(status["lead_time"]) if status else None
    weekly = as_records(detail["weekly"])
    return templates.TemplateResponse(request, "item.html", {
        "today": logic.TODAY,
        "code": code,
        "d": detail,
        "item": detail["item"],
        "status": status,
        "lots": as_records(detail["lots"]),
        "open_orders": as_records(detail["open_orders"]),
        "manual_orders": as_records(detail["manual_orders"]),
        "weekly": weekly,
        "weekly_max": max([w["qty"] for w in weekly] + [1]),
        "weekly_total": sum(w["qty"] for w in weekly),
        "excluded": as_records(detail["excluded"]),
        "older_excluded": detail["older_excluded"],
        "stuck": as_records(detail["stuck"]),
        "message": message,
        "handled": handled,
        "error": error,
        "usual_arrival": usual_arrival,
        "form": form or {"qty": "", "expected_date": "", "note": ""},
    }, status_code=400 if error else 200)


@app.get("/item/{code}", response_class=HTMLResponse)
def item_page(request: Request, code: str, saved: int = 0, removed: int = 0):
    """One item's page. ?saved=1 shows the "Marked as handled" line in place of the form;
    ?removed=1 shows "Removed." at the top."""
    return render_item(request, code.strip().upper(), message="Removed." if removed else None,
                       handled=logic.handled_message(logic.TODAY) if saved else None)


@app.post("/item/{code}/order", response_class=HTMLResponse)
def save_manual_order(request: Request, code: str, qty: str = Form(""),
                      expected_date: str = Form(""), note: str = Form("")):
    """Save Dana's 'I've ordered this' entry, then go back to the item page."""
    code = code.strip().upper()
    amount, arrives = to_number(qty), to_date(expected_date)
    error = logic.check_manual_order(amount, arrives)
    if error:
        form = {"qty": qty, "expected_date": expected_date, "note": note}
        return render_item(request, code, error=error, form=form)
    with connect() as conn:
        conn.execute("INSERT INTO manual_orders (item_code, qty, expected_date, note, created_on) "
                     "VALUES (%s, %s, %s, %s, %s)",
                     (code, amount, arrives, note.strip() or None, logic.TODAY))
    return RedirectResponse(f"/item/{code}?saved=1", status_code=303)


@app.post("/item/{code}/order/{order_id}/remove")
def remove_manual_order(code: str, order_id: int):
    """Remove one of Dana's own orders (e.g. a typo), then go back to the item page."""
    code = code.strip().upper()
    with connect() as conn:
        conn.execute("DELETE FROM manual_orders WHERE id = %s AND item_code = %s", (order_id, code))
    return RedirectResponse(f"/item/{code}?removed=1", status_code=303)


def render_settings(request, tables, message=None, problems=None, typed=None):
    """Build the settings page (also used to show it again with problems)."""
    rows = logic.settings_rows(tables)
    settings = logic.settings_dict(tables)
    current = {logic.lead_time_key(r["vendor_code"]): str(r["current"]) for r in rows}
    current["safety_days_import"] = settings["safety_days_import"]
    current["safety_days_other"] = settings["safety_days_other"]
    return templates.TemplateResponse(request, "settings.html", {
        "today": logic.TODAY,
        "rows": rows,
        "lead_key": logic.lead_time_key,
        "defaults": logic.DEFAULT_SETTINGS,
        "values": typed or current,
        "message": message,
        "problems": problems or [],
        "lead_limits": logic.LEAD_TIME_LIMITS,
        "safety_limits": logic.SAFETY_LIMITS,
    }, status_code=400 if problems else 200)


@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, saved: int = 0):
    """Lead times and safety stock. ?saved=1 shows a short confirmation."""
    message = "Saved. The Monday screen now uses these numbers." if saved else None
    return render_settings(request, load_tables(), message=message)


@app.post("/settings", response_class=HTMLResponse)
async def save_settings(request: Request):
    """Check and save the numbers typed on /settings, then go back to the page."""
    typed = {key: str(value) for key, value in (await request.form()).items()}
    tables = load_tables()
    rows = logic.settings_rows(tables)
    problems, values = logic.check_settings(typed, rows)
    if problems:
        return render_settings(request, tables, problems=problems, typed=typed)
    to_save, to_remove = logic.settings_changes(values, rows)
    with connect() as conn:  # all saved together, or nothing on error
        for key, value in to_save.items():
            conn.execute("INSERT INTO settings (key, value) VALUES (%s, %s) "
                         "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (key, value))
        for key in to_remove:
            conn.execute("DELETE FROM settings WHERE key = %s", (key,))
    return RedirectResponse("/settings?saved=1", status_code=303)
