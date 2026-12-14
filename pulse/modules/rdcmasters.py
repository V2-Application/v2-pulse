"""SCM > RDC-OPS > 10 COMMANDMENTS > MASTERS: DC-OPS MASTER DATA.xlsx (sheet title DC-OPS-MASTER-DATA-2026-08-24), shown as it is in
the Excel. One table report: one row per master report of each DC (location, sub departments, subject, master report, current status,
data source, auto / manual, path, frequency, makers, function owners and super owner). Same headings and row order as the sheet.

The sheet has two heading rows (row 3, and row 4 under MASTER REPORTS): each column takes the row 4 heading, else the row 3 one.
A heading that comes twice gets "(2)" (the second SR.NO. is the sub department's number; the second AUTO/SEMI AUTO/MANUAL is
empty in the file). Every column of the sheet is shown. RPT.S.NO is shown with two decimals (1.01, 2.10), as in the Excel.

Data comes straight from the Excel file, not Snowflake: rdcmasters_data/DC-OPS MASTER DATA.xlsx next to this module (first sheet).
The gateway calls _rows() for this query code (gateway.LOCAL_SOURCES). To change the data, replace the file (same name, headings in
the same rows): the report shows it within CACHE_SECONDS. New values appear in the filter drop-downs after a restart.
PATH is the folder on the file share, shown as text: it does not open from the web."""
import json
import logging
import os
import threading
from datetime import date, datetime

from .scmfreight import AUDIENCE, _tree, folder_path

XLSX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rdcmasters_data", "DC-OPS MASTER DATA.xlsx")
CACHE_SECONDS = 300
CODE = "scm-rdc-ops-master-data"
NAME = "DC-OPS master data"
PATH = ["RDC-OPS", "10 COMMANDMENTS", "MASTERS"]
FOLDER_ID = "2a9701c4-25e4-4daa-8e84-3fd4aa1e5d4b"   # SCM > RDC-OPS > 10 COMMANDMENTS > MASTERS (11-Dec-2026); PATH is used if it is gone
HROWS = (3, 4)                  # the two heading rows
KEY = "MASTER REPORT"           # a row is a data row when this column is filled
FILTERS = ["LOC", "SUB DEPT-1", "SUB-DEPT-2", "SUBJECT", "CURRENT STATUS", "DATA SOURCE", "AUTO/SEMI AUTO/MANUAL", "FREQ",
           "FUNCTION OWNER-1", "SUPEROWNER"]
REFRESHED = "LAST REFRESHED"

_lock = threading.Lock()
_cache = {"mtime": None, "data": ([], [])}


def _head(v):
    return " ".join(str(v).split()) if v is not None else ""


def _cell(v):
    if isinstance(v, datetime) or isinstance(v, date):
        return v.strftime("%d-%m-%Y")
    if isinstance(v, str):
        return v.strip() or None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _parse(path):
    """(headings, [row dicts keyed by heading]), rows as in the Excel, in sheet order."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    refreshed = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d-%b-%Y %H:%M")
    try:
        data = list(wb.worksheets[0].iter_rows(min_row=HROWS[0], values_only=True))
    finally:
        wb.close()
    top, sub = data[0], data[HROWS[1] - HROWS[0]]
    width = max(len(top), len(sub))
    top, sub = list(top) + [None] * (width - len(top)), list(sub) + [None] * (width - len(sub))
    heads = []
    for a, b in zip(top, sub):
        h, n = _head(b) or _head(a), 2
        base = h
        while h and h in heads:
            h = "%s (%d)" % (base, n)
            n += 1
        heads.append(h)
    key_ix = heads.index(KEY)
    rows = []
    for r in data[HROWS[1] - HROWS[0] + 1:]:
        r = (list(r) + [None] * width)[:width]
        if r[key_ix] in (None, "") or str(r[key_ix]).strip() == "":
            continue                              # blank rows and the stray cells between the headings and the data
        row = {h: _cell(v) for h, v in zip(heads, r) if h}
        v = row.get("RPT.S.NO")
        if isinstance(v, (int, float)):           # 2.0099999999999998 in the file is 2.01 on the sheet
            row["RPT.S.NO"] = "%.2f" % v
        rows.append(row)
    heads = [h for h in heads if h]               # every column of the sheet, the ones with no values included
    for row in rows:
        row[REFRESHED] = refreshed
    return heads + [REFRESHED], rows


def load():
    """Parsed Excel, re-read only when the file changes."""
    mtime = os.path.getmtime(XLSX)
    with _lock:
        if _cache["mtime"] != mtime:
            _cache["data"], _cache["mtime"] = _parse(XLSX), mtime
        return _cache["data"]


def _rows(filters):
    def run(binds, max_rows):
        heads, rows = load()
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


def _report(data):
    heads, rows = data
    filters = [c for c in FILTERS if c in heads] if heads else list(FILTERS)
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
    return dict(code=CODE, name=NAME,
                description="DC-OPS MASTER DATA.xlsx as in the Excel: the master reports of each DC with status, data source, path, "
                            "frequency, makers and owners. Filter by %s." % ", ".join(c.lower() for c in filters),
                sql="-- served from Excel by pulse/modules/rdcmasters.py: %s" % os.path.basename(XLSX),
                params=params, scope=None, audience=AUDIENCE, max_rows=20000, filters=filters)


try:
    _DATA = load()
except Exception as _e:  # noqa: BLE001
    logging.getLogger("pulse").warning("rdcmasters: cannot read %s: %s", XLSX, _e)
    _DATA = ([], [])
TABLES = [_report(_DATA)]
DATASETS, REPORTS = [], []

try:
    from ..data import gateway as _gw
    for _t in TABLES:
        _gw.LOCAL_SOURCES[_t["code"]] = _rows(_t["filters"])
except Exception as _e:  # noqa: BLE001
    logging.getLogger("pulse").warning("rdcmasters: not registered with the gateway: %s", _e)


def seed(cur, rid):
    cur.execute("savepoint rdcmasters_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint rdcmasters_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint rdcmasters_seed")
        logging.getLogger("pulse").warning("rdcmasters seed skipped: %s", e)


def _seed(cur):
    import uuid
    cur.execute("select id, tree from nav.folder where id = %s and section = 'reports' and not is_archived", (FOLDER_ID,))
    f = cur.fetchone()
    tree = f["tree"] if f else _tree(cur)
    if not tree:
        logging.getLogger("pulse").warning("rdcmasters seed: no SCM department tree, report not filed")
        return
    dept = tree.split(":", 1)[1]
    for t in TABLES:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',%s,%s) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column,"
                    " cache_seconds = excluded.cache_seconds, max_rows = excluded.max_rows",
                    (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"], CACHE_SECONDS, t["max_rows"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                    " description = excluded.description",
                    (t["code"], t["name"], t["description"], dept, t["code"], t["audience"], ["masters", "10 commandments", "RDC-OPS"]))
    if not f:
        f = folder_path(cur, tree, PATH, "")
    for t in TABLES:
        cur.execute("select id from rpt.report where code = %s", (t["code"],))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.item where folder_id = %s", (f["id"],))
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, cur.fetchone()["n"]))
