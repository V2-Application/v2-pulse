"""SCM > LOG-OPS > MASTERS: Freight Rate Comparison.xlsx, transporter-wise. Two table reports, 32 FT SXL and 32 FT MXL:
one row per route x transporter that quoted (the Excel has one column per transporter), with the quote's rank on the route
(L1 = lowest, ties share a rank, same rule as the Excel's L1/L2/L3), gap to L1, quote vs current rate, and filters on origin,
hub, transporter, rank and status.

Data comes straight from the Excel file, not Snowflake: scmfreight_data/Freight Rate Comparison.xlsx next to this module.
The gateway calls _rows() for these query codes (gateway.LOCAL_SOURCES). To change the rates, replace the file (same name and
sheet layout): reports show it within CACHE_SECONDS. New transporters / hubs appear in the filter drop-downs after a restart.
Note: the Excel's L1/L2/L3 Transporter formulas skip the QS, JAI MAA and TANISHA columns; this report counts every transporter."""
import json
import logging
import os
import threading
import uuid
from datetime import datetime

TREE_CODE = "SCM"            # department tree; the seed also finds an existing LOG-OPS folder in whichever dept tree holds it
PATH = ["LOG-OPS", "MASTERS"]
OLD_SUB = "Detailed"          # sub-folder an earlier version created (04-Dec-2026); the seed removes it when it holds nothing else
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "WH_OPS"]
XLSX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scmfreight_data", "Freight Rate Comparison.xlsx")
CACHE_SECONDS = 300

# report key, sheet name in the Excel, title
SHEETS = [("32FT_SXL", "32 FT SXL", "32 FT SXL"), ("32FT_MXL", "32 FT MXL", "32 FT MXL")]
NOT_TRANSPORTER = {"PER KMCOST"}

# Output columns in order: (field, heading)
COLUMNS = [("S_NO", "S. No."), ("ORIGIN", "Origin"), ("HUB_CODE", "Hub Code"), ("HUB_NAME", "Hub Name"), ("HUB_PIN", "Hub PIN"),
           ("DISTANCE_KM", "Distance (km)"), ("CURRENT_RATE", "Current Rate"), ("CURRENT_PER_KM", "Current INR / km"),
           ("TRANSPORTER", "Transporter"), ("QUOTE_RATE", "Quote (INR / trip)"), ("QUOTE_PER_KM", "Quote INR / km"),
           ("QUOTE_RANK", "Rank"), ("L1_RATE", "L1 Rate"), ("L1_TRANSPORTER", "L1 Transporter"), ("GAP_TO_L1", "Gap to L1 (INR)"),
           ("GAP_TO_L1_PCT", "Gap to L1 %"), ("VS_CURRENT", "Quote vs Current (INR)"), ("VS_CURRENT_PCT", "Quote vs Current %"),
           ("QUOTE_STATUS", "Quote Status"), ("QUOTES_ON_ROUTE", "No. of Quotes"), ("ROUTE_STATUS", "Route Status (L1 vs Current)"),
           ("LAST_REFRESHED", "LAST REFRESHED")]
LABEL = dict(COLUMNS)
FILTERS = [("ORIGIN", "select"), ("HUB_CODE", "select"), ("HUB_NAME", "select"), ("TRANSPORTER", "select"), ("QUOTE_RANK", "select"),
           ("QUOTE_STATUS", "select"), ("ROUTE_STATUS", "select"), ("L1_TRANSPORTER", "contains")]
STATUSES = ["Saving", "No change", "Increase", "No current rate"]

_lock = threading.Lock()
_cache = {"mtime": None, "data": {}}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _status(rate, cur):
    return "No current rate" if cur is None else "Saving" if rate < cur else "No change" if rate == cur else "Increase"


def _r2(v):
    return None if v is None else round(v, 2)


def _parse(path):
    """{sheet name: [row dict with field keys]} - one row per route x transporter that quoted."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    refreshed = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d-%b-%Y %H:%M")
    out = {}
    try:
        for _, sheet, _ in SHEETS:
            ws = wb[sheet]
            data = list(ws.iter_rows(min_row=4, values_only=True))
            head = [str(h).strip() if h is not None else "" for h in data[0]]
            ix = {}
            for i, h in enumerate(head):
                ix.setdefault(h, i)
            first, last = head.index("Current Rate") + 1, head.index("L1 Rate")
            tcols = [(i, head[i]) for i in range(first, last) if head[i] and head[i].upper() not in NOT_TRANSPORTER]
            rows = []
            for r in data[1:]:
                if r[ix["S. No."]] in (None, ""):
                    continue
                km, cur = _num(r[ix["Distance (km)"]]), _num(r[ix["Current Rate"]])
                quotes = [(seq, name, _num(r[i])) for seq, (i, name) in enumerate(tcols, 1) if _num(r[i]) is not None]
                if not quotes:
                    continue
                rates = sorted({x for _, _, x in quotes})
                l1 = rates[0]
                l1_names = " / ".join(n for _, n, x in quotes if x == l1)
                for seq, name, rate in quotes:
                    rank = rates.index(rate) + 1
                    rows.append({
                        "S_NO": r[ix["S. No."]], "ORIGIN": r[ix["Origin"]], "HUB_CODE": r[ix["Hub Code"]], "HUB_NAME": r[ix["Hub Name"]],
                        "HUB_PIN": None if r[ix["Hub PIN"]] is None else str(r[ix["Hub PIN"]]), "DISTANCE_KM": km,
                        "CURRENT_RATE": cur, "CURRENT_PER_KM": _r2(cur / km) if cur is not None and km else None,
                        "TRANSPORTER": name, "QUOTE_RATE": rate, "QUOTE_PER_KM": _r2(rate / km) if km else None,
                        "QUOTE_RANK": "L%d" % rank, "L1_RATE": l1, "L1_TRANSPORTER": l1_names,
                        "GAP_TO_L1": rate - l1, "GAP_TO_L1_PCT": _r2((rate / l1 - 1) * 100) if l1 else None,
                        "VS_CURRENT": None if cur is None else rate - cur,
                        "VS_CURRENT_PCT": _r2((rate - cur) / cur * 100) if cur else None,
                        "QUOTE_STATUS": _status(rate, cur), "QUOTES_ON_ROUTE": len(quotes), "ROUTE_STATUS": _status(l1, cur),
                        "LAST_REFRESHED": refreshed, "_rank": rank, "_seq": seq})
            rows.sort(key=lambda x: (x["S_NO"], x["_rank"], x["_seq"]))
            out[sheet] = rows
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


def _rows(sheet):
    def run(binds, max_rows):
        out = []
        for row in load().get(sheet, []):
            ok = True
            for i, (col, kind) in enumerate(FILTERS, 1):
                v = binds.get("f%d" % i)
                if v in (None, ""):
                    continue
                cell = "" if row[col] is None else str(row[col])
                if (kind == "select" and cell.upper() != str(v).upper()) or (kind != "select" and str(v).upper() not in cell.upper()):
                    ok = False
                    break
            if ok:
                out.append({h: row[c] for c, h in COLUMNS})
                if max_rows and len(out) >= max_rows:
                    break
        return out, None
    return run


def _choices():
    try:
        data = load()
    except Exception as e:  # noqa: BLE001
        logging.getLogger("pulse").warning("scmfreight: cannot read %s: %s", XLSX, e)
        return {}
    ch = {}
    for key, sheet, _ in SHEETS:
        rs = data.get(sheet, [])
        for col in ("ORIGIN", "HUB_CODE", "HUB_NAME"):
            ch[key + "|" + col] = sorted({str(r[col]) for r in rs if r[col] is not None})
        seen = {}
        for r in rs:
            seen.setdefault(r["TRANSPORTER"], r["_seq"])
        ch[key + "|TRANSPORTER"] = sorted(seen, key=seen.get)
        ch[key + "|QUOTE_RANK"] = ["L%d" % i for i in range(1, max([r["_rank"] for r in rs] or [0]) + 1)]
        ch[key + "|QUOTE_STATUS"] = ch[key + "|ROUTE_STATUS"] = STATUSES
    return ch


def _report(key, sheet, title, choices):
    params = {}
    for i, (col, kind) in enumerate(FILTERS, 1):
        opts = choices.get("%s|%s" % (key, col)) if kind == "select" else None
        if opts:
            params["f%d" % i] = {"type": "str", "label": LABEL[col], "required": False, "max_len": 120, "choices": opts}
        else:
            params["f%d" % i] = {"type": "str", "label": LABEL[col] + " (contains)", "required": False, "max_len": 80}
    return dict(code="scm-freight-" + key.lower().replace("_", "-"), name="Freight rate comparison — %s (transporter-wise)" % title,
                description="Freight Rate Comparison.xlsx, '%s' sheet, one row per route and transporter: quote, rank on the route "
                            "(L1 = lowest), gap to L1 and quote vs current rate. Filter by origin, hub, transporter, rank or status." % title,
                sql="-- served from Excel by pulse/modules/scmfreight.py: %s, sheet '%s'" % (os.path.basename(XLSX), sheet),
                params=params, scope=None, audience=AUDIENCE, max_rows=20000, sheet=sheet)


_CHOICES = _choices()
TABLES = [_report(k, s, t, _CHOICES) for k, s, t in SHEETS]
DATASETS, REPORTS = [], []

try:
    from ..data import gateway as _gw
    for _t in TABLES:
        _gw.LOCAL_SOURCES[_t["code"]] = _rows(_t["sheet"])
except Exception as _e:  # noqa: BLE001
    logging.getLogger("pulse").warning("scmfreight: not registered with the gateway: %s", _e)


def _child(cur, tree, name, parent):
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                " and lower(name) = lower(%s) and not is_archived", (tree, parent["id"] if parent else None, name))
    return cur.fetchone()


def _create(cur, tree, name, parent, desc):
    fid = uuid.uuid4()
    path = (parent["path"] if parent else "/") + str(fid) + "/"
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports'"
                " and parent_id is not distinct from %s", (tree, parent["id"] if parent else None))
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s,%s)"
                " returning id, path", (fid, tree, parent["id"] if parent else None, name, desc, path, cur.fetchone()["n"]))
    return cur.fetchone()


def folder_path(cur, tree, names, desc):
    f = None
    for name in names:
        f = _child(cur, tree, name, f) or _create(cur, tree, name, f, desc if name == names[-1] else "")
    return f


def _tree(cur):
    """The SCM department tree: the dept tree that already holds a top-level LOG-OPS folder (preferring one whose code
    is SCM), else the dept whose code is SCM. None = no SCM department, nothing is filed."""
    cur.execute("select tree from nav.folder where section = 'reports' and parent_id is null and not is_archived"
                " and tree like 'dept:%%' and upper(replace(name, ' ', '-')) = 'LOG-OPS'"
                " order by (upper(tree) = 'DEPT:' || %s) desc, tree limit 1", (TREE_CODE,))
    r = cur.fetchone()
    if r:
        return r["tree"]
    cur.execute("select code from iam.org_node where node_type = 'dept' and upper(code) = %s", (TREE_CODE,))
    r = cur.fetchone()
    return "dept:" + r["code"] if r else None


def seed(cur, rid):
    cur.execute("savepoint scmfreight_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint scmfreight_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint scmfreight_seed")
        logging.getLogger("pulse").warning("scmfreight seed skipped: %s", e)


def _seed(cur):
    tree = _tree(cur)
    if not tree:
        logging.getLogger("pulse").warning("scmfreight seed: no SCM department tree, reports not filed")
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
                    (t["code"], t["name"], t["description"], dept, t["code"], t["audience"], ["freight", "transporter", "LOG-OPS"]))
    f = folder_path(cur, tree, PATH, "")
    rpt_ids = []
    for t in TABLES:
        cur.execute("select id from rpt.report where code = %s", (t["code"],))
        rpt_ids.append(cur.fetchone()["id"])
    old = _child(cur, tree, OLD_SUB, f)
    if old:
        cur.execute("delete from nav.item where folder_id = %s and report_id = any(%s)", (old["id"], rpt_ids))
        cur.execute("select (select count(*) from nav.item where folder_id = %s) + (select count(*) from nav.folder"
                    " where parent_id = %s and not is_archived) n", (old["id"], old["id"]))
        if cur.fetchone()["n"] == 0:
            cur.execute("update nav.folder set is_archived = true, updated_at = now() where id = %s", (old["id"],))
    for rpt in rpt_ids:
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.item where folder_id = %s", (f["id"],))
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, cur.fetchone()["n"]))
