"""SCM > LOG-OPS > MASTERS: INWARD TRANSPORTER VEND MASTER.xlsx, shown as it is in the Excel. One table report from the only
visible sheet, INWARD RATES OTHER VENDORS (title "INWARD TRANSPORT VENDOR MASTER"). Same columns, headings and row order as the
sheet; every row is shown (rows the Excel's filter hides included); use the report's filters instead.
The workbook's hidden sheets (Vendor Contact Details, ACTIVE INWARD RATE MASTER, comparisons, Sheet1-3) are not shown.

Data comes straight from the Excel file, not Snowflake: scminward_data/INWARD TRANSPORTER VEND MASTER.xlsx next to this module.
The gateway calls _rows() for these query codes (gateway.LOCAL_SOURCES). To change the data, replace the file (same name and sheet
names, headings in the same row): reports show it within CACHE_SECONDS. New values appear in the filter drop-downs after a restart.
Cells that hold a link to the quotation folder on the Kolkata share (HL column) show as 'HL': the path does not open from the web."""
import json
import logging
import os
import threading
from datetime import date, datetime

from .scmfreight import AUDIENCE, PATH, _tree, folder_path

XLSX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scminward_data", "INWARD TRANSPORTER VEND MASTER.xlsx")
CACHE_SECONDS = 300
NAME = "Inward transporter vendor master"

# report key, sheet name in the Excel, heading row, title (None = report name only), filter columns (Excel headings)
SHEETS = [
    ("master", "INWARD RATES OTHER VENDORS", 3, None,
     ["TPT-NM", "FROM", "TO", "RATE TYPE (PER KG/ BOX)", "APPROVAL STATUS", "STATUS"]),
]
# one report per sheet, hidden sheets included, built 07-Dec-2026 by mistake; the seed deletes them
OLD_CODES = ["scm-inward-tpt-contacts", "scm-inward-tpt-active-rates", "scm-inward-tpt-other-rates"]
REFRESHED = "LAST REFRESHED"

_lock = threading.Lock()
_cache = {"mtime": None, "data": {}}


def _cell(v):
    if isinstance(v, datetime) or isinstance(v, date):
        return v.strftime("%d-%m-%Y")
    if isinstance(v, str):
        v = v.strip()
        if v.startswith("../") or v.startswith("\\\\") or "%20" in v:   # link to the quotation folder
            return "HL"
        return v or None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _parse(path):
    """{sheet: (headings, [row dicts keyed by heading])}, rows as in the Excel, in sheet order."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    refreshed = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d-%b-%Y %H:%M")
    out = {}
    try:
        for _, sheet, hrow, _, _ in SHEETS:
            data = list(wb[sheet].iter_rows(min_row=hrow, values_only=True))
            raw = [str(h).strip() if h is not None else "" for h in data[0]]
            last = max(i for i, h in enumerate(raw) if h)
            heads = [h or "COL %d" % (i + 1) for i, h in enumerate(raw[:last + 1])]
            name_ix = next(i for i, h in enumerate(heads) if "TPT" in h.upper())
            rows = []
            for r in data[1:]:
                r = (list(r) + [None] * len(heads))[:len(heads)]
                if r[name_ix] in (None, "") or str(r[name_ix]).strip() == "":
                    continue                      # blank rows and stray cells far below the table
                row = {h: _cell(v) for h, v in zip(heads, r)}
                for h in heads:                   # phone numbers as text, not 9,644,630,214
                    if "CONTACT NO" in h.upper() or "PHONE" in h.upper():
                        row[h] = None if row[h] is None else str(row[h])
                row[REFRESHED] = refreshed
                rows.append(row)
            out[sheet] = (heads + [REFRESHED], rows)
    finally:
        wb.close()
    return out


def load():
    """Parsed Excel, re-read only when the file changes."""
    mtime = os.path.getmtime(XLSX)
    with _lock:
        if _cache["mtime"] != mtime:
            _cache["data"], _cache["mtime"] = _parse(XLSX), mtime
        return _cache["data"]


def _rows(sheet, filters):
    def run(binds, max_rows):
        heads, rows = load().get(sheet, ([], []))
        out = []
        for row in rows:
            ok = True
            for i, col in enumerate(filters, 1):
                v = binds.get("f%d" % i)
                if v in (None, ""):
                    continue
                if str(row.get(col) if row.get(col) is not None else "").upper() != str(v).upper():
                    ok = False
                    break
            if ok:
                out.append({h: row.get(h) for h in heads})
                if max_rows and len(out) >= max_rows:
                    break
        return out, None
    return run


def _report(key, sheet, title, filters, data):
    rows = data.get(sheet, ([], []))[1]
    params = {}
    for i, col in enumerate(filters, 1):
        opts = []
        for r in rows:
            v = r.get(col)
            if v is not None and str(v) not in opts:
                opts.append(str(v))
        params["f%d" % i] = {"type": "str", "label": col, "required": False, "max_len": 120}
        if opts:
            params["f%d" % i]["choices"] = sorted(opts)
    return dict(code="scm-inward-tpt-" + key, name=NAME if not title else "%s — %s" % (NAME, title),
                description="INWARD TRANSPORTER VEND MASTER.xlsx, '%s' sheet, as in the Excel. Filter by %s."
                            % (sheet.strip(), ", ".join(c.lower() for c in filters)),
                sql="-- served from Excel by pulse/modules/scminward.py: %s, sheet '%s'" % (os.path.basename(XLSX), sheet.strip()),
                params=params, scope=None, audience=AUDIENCE, max_rows=20000, sheet=sheet, filters=filters)


try:
    _DATA = load()
except Exception as _e:  # noqa: BLE001
    logging.getLogger("pulse").warning("scminward: cannot read %s: %s", XLSX, _e)
    _DATA = {}
TABLES = [_report(k, s, t, f, _DATA) for k, s, _, t, f in SHEETS]
DATASETS, REPORTS = [], []

try:
    from ..data import gateway as _gw
    for _t in TABLES:
        _gw.LOCAL_SOURCES[_t["code"]] = _rows(_t["sheet"], _t["filters"])
except Exception as _e:  # noqa: BLE001
    logging.getLogger("pulse").warning("scminward: not registered with the gateway: %s", _e)


def seed(cur, rid):
    cur.execute("savepoint scminward_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint scminward_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint scminward_seed")
        logging.getLogger("pulse").warning("scminward seed skipped: %s", e)


def _seed(cur):
    import uuid
    tree = _tree(cur)
    if not tree:
        logging.getLogger("pulse").warning("scminward seed: no SCM department tree, reports not filed")
        return
    dept = tree.split(":", 1)[1]
    cur.execute("select id from rpt.report where code = any(%s)", (OLD_CODES,))
    old = [r["id"] for r in cur.fetchall()]
    if old:
        cur.execute("delete from nav.item where report_id = any(%s)", (old,))
        cur.execute("delete from rpt.report where id = any(%s)", (old,))
    cur.execute("delete from data.query_def q where q.code = any(%s) and not exists"
                " (select 1 from rpt.report r where r.query_code = q.code)", (OLD_CODES,))
    for t in TABLES:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',%s,%s) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column,"
                    " cache_seconds = excluded.cache_seconds, max_rows = excluded.max_rows",
                    (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"], CACHE_SECONDS, t["max_rows"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                    " description = excluded.description",
                    (t["code"], t["name"], t["description"], dept, t["code"], t["audience"], ["inward", "transporter", "vendor", "LOG-OPS"]))
    f = folder_path(cur, tree, PATH, "")
    for t in TABLES:
        cur.execute("select id from rpt.report where code = %s", (t["code"],))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.item where folder_id = %s", (f["id"],))
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, cur.fetchone()["n"]))
