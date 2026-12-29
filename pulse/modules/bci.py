"""BARCODE ISSUE (22-Dec-2026): Retail Operations > HO > ISSUE TRACKER > BARCODE ISSUE, the retail app's Barcode Issue module
(/facility/barcode-issue) in V2Pulse. Retail app (Supabase) -> Snowflake every 2 hours (KARMA_FEED.SP_BARCODE_ISSUE_SYNC,
snowflake/barcode-issue/01_barcode_issue_sync.sql) -> PULSE.V_BARCODE_ISSUE -> this page.

One page (/barcode-issue-report), a tab per issue type: NON BARCODE (NBC) = missing, WRONG BARCODE (WBC) = wrong,
POS NOT SCAN ARTICLE (BILLING) = unregistered, + ALL (every issue type, as the app's Reports page totals).
As the app's Reports page ("Status of every request, by step"): From / To on the IST date the request was raised (default the
last 30 days), Territory / Zone / Cluster / Store filter, a tile per step (Total, To review by SM/ASM, To approve Audit,
Barcode pasting, Stock update Inventory, Closed, Sent back to store, Rejected) and Download Excel (the app's columns + the hours each
step took + photo links). Below the tiles: the steps by store (or territory / zone / cluster) and the requests themselves.

Stores: head office sees every request (as the app's admin, so totals equal the app's); others their own stores. The filter cuts
to the stores of the pick (hierfilter, active stores of V_BI_MRST_ONE_LINER). Old reports (before the workflow) are left out."""
import io
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import hierfilter

VIEW = require("reports.view")
SRC = "V2RETAIL.PULSE.V_BARCODE_ISSUE"
PAGE, API = "/barcode-issue-report", "/api/v1/barcode-issue"
FOLDER = ["HO", "ISSUE TRACKER", "BARCODE ISSUE"]   # 23-Dec-2026 (user): from HO > REPORT FORMAT
TREE = "dept:RETAIL_OPS"
FIRST_DAY = date(2026, 10, 30)   # the step workflow started
CACHE_SECONDS = 600
TABS = [("NBC", "missing", "NON BARCODE (NBC)"), ("WBC", "wrong", "WRONG BARCODE (WBC)"),
        ("BILLING", "unregistered", "POS NOT SCAN ARTICLE (BILLING)"), ("ALL", None, "ALL ISSUE TYPES")]
TAB = {t[0]: t for t in TABS}
# 29-Dec-2026 (user): step names as in the retail app and the dashboard cards - Waiting SM/ASM -> To review by SM/ASM,
# Waiting Audit -> To approve Audit, Waiting Inventory -> Stock update Inventory; Waiting LP removed (no LP step, 0 requests).
# The view's STAGE_LABEL (Status column) is renamed the same way in _SEL below; no Snowflake change.
STAGES = [("SM_PENDING", "To review by SM/ASM"), ("AUDIT_PENDING", "To approve Audit"), ("PASTING", "Barcode pasting"),
          ("INVENTORY_PENDING", "Stock update Inventory"), ("CLOSED", "Closed"), ("RETURNED", "Sent back to store"), ("REJECTED", "Rejected")]

# (Excel / table header, view column, kind) - the app's Download Excel columns in its order, then the hours of every step, then photos
COLS = [
    ("Request #", "CASE_NO", "int"), ("Store", "STORE_CODE", "text"), ("Store Name", "STORE_NAME", "text"),
    ("Territory", "TERRITORY", "text"), ("Zone", "ZONE", "text"), ("Cluster", "CLUSTER", "text"),
    ("Issue Type", "ISSUE_LABEL", "text"), ("Qty Label", "QTY_LABEL", "text"), ("Status", "STAGE_LABEL", "text"), ("SSN", "SSN", "text"),
    ("Div-NM", "DIV_NM", "text"), ("Sub Div", "SUB_DIV", "text"), ("Maj Cat", "MAJ_CAT", "text"), ("MRP", "MRP", "num"),
    ("Issue Qty", "ISSUE_QTY", "int"), ("Scanned Barcode", "SCANNED_BARCODE", "text"), ("Scanned Article", "SCANNED_ARTICLE_NUMBER", "text"),
    ("Scanned Maj Cat", "SCANNED_MAJ_CAT", "text"), ("Scanned Div-NM", "SCANNED_DIV_NM", "text"), ("Scanned Sub Div", "SCANNED_SUB_DIV", "text"),
    ("Scanned MRP", "SCANNED_MRP", "num"), ("Raised By", "RAISED_BY", "text"), ("Raised At", "RAISED_AT", "time"),
    ("SM/ASM", "SM_BY", "text"), ("SM/ASM At", "SM_AT", "time"), ("SM/ASM Remark", "SM_REMARK", "text"),
    ("LP", "LP_BY", "text"), ("LP At", "LP_AT", "time"), ("LP Remark", "LP_REMARK", "text"),
    ("Audit Status", "AUDIT_STATUS", "text"), ("Audit By", "AUDIT_BY", "text"), ("Audit At", "AUDIT_AT", "time"),
    ("Audit Remark", "AUDIT_REMARK", "text"), ("Article Number", "ARTICLE_NUMBER", "text"), ("Correct Barcode", "CORRECT_BARCODE", "text"),
    ("Barcode Pasting Qty", "PASTED_QTY", "int"), ("Pasting Status", "PASTE_STATUS", "text"), ("Pasted At", "PASTED_AT", "time"),
    ("Inventory By", "INVENTORY_BY", "text"), ("Inventory At", "INVENTORY_AT", "time"), ("Inventory Remark", "INVENTORY_REMARK", "text"),
    ("Actual Qty", "ACTUAL_QTY", "int"), ("Difference Qty", "DIFFERENCE_QTY", "int"), ("Closure Status", "CLOSURE_STATUS", "text"),
    ("Closed At", "CLOSED_AT", "time"),
    ("Hours to SM/ASM", "HRS_TO_SM", "hrs"), ("Hours SM/ASM to LP", "HRS_SM_TO_LP", "hrs"), ("Hours to Audit", "HRS_TO_AUDIT", "hrs"),
    ("Hours Audit to Pasting", "HRS_AUDIT_TO_PASTING", "hrs"), ("Hours Pasting to Inventory", "HRS_PASTING_TO_INVENTORY", "hrs"),
    ("Hours to Close", "HRS_TO_CLOSE", "hrs"),
    ("Before photos", "BEFORE_PHOTO", "photo"),
]
_SEL = ", ".join("decode(STAGE, 'SM_PENDING', 'To review by SM/ASM', 'AUDIT_PENDING', 'To approve Audit', 'INVENTORY_PENDING', 'Stock update Inventory', STAGE_LABEL) STAGE_LABEL" if c == "STAGE_LABEL" else c for _, c, _ in COLS) + ", ISSUE_TYPE, STAGE, to_varchar(RAISED_DATE, 'YYYY-MM-DD') RAISED_DATE, to_varchar(AFTER_PHOTOS) AFTER_PHOTOS," \
    " to_varchar(_LOADED_AT, 'DD-Mon-YYYY HH24:MI') LOADED_AT"

router = APIRouter(prefix=API)


def _today_ist():
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


def _range(frm, to):
    """(from, to) dates: default the last 30 days (as the app), within the workflow's days and not after today (IST)."""
    today = _today_ist()
    try:
        t = date.fromisoformat(to) if to else today
        f = date.fromisoformat(frm) if frm else t - timedelta(days=30)
    except ValueError:
        raise HTTPException(422, "Bad date.")
    t = min(t, today)
    f = max(f, FIRST_DAY)
    if f > t:
        raise HTTPException(422, "From is after To.")
    return f, t


def _rows(f, t, uid):
    """Every request raised between f and t (IST), as dicts; cached for a few minutes (the copy runs every 2 hours)."""
    sql = "select %s from %s where RAISED_DATE between %%(f)s and %%(t)s order by CASE_NO desc" % (_SEL, SRC)
    try:
        res = gateway.run_sql("bci:rows", sql, {"f": f.isoformat(), "t": t.isoformat()}, [f.isoformat(), t.isoformat()], uid,
                              cache_seconds=CACHE_SECONDS, max_rows=100000, bucket="bi", limit=900)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e)) from e
    names = [str(c).upper() for c in res["columns"]]
    return [dict(zip(names, r)) for r in res["rows"]]


def _loaded(uid):
    sql = "select to_varchar(max(_LOADED_AT), 'DD-Mon-YYYY HH24:MI') L from %s" % SRC
    try:
        res = gateway.run_sql("bci:loaded", sql, {}, [int(datetime.now().timestamp() // CACHE_SECONDS)], uid,
                              cache_seconds=CACHE_SECONDS, max_rows=1, bucket="bi", limit=900)
        return (res["rows"][0][0] if res["rows"] else "") or ""
    except gateway.GatewayError:
        return ""


def _scoped(rows, ctx, h):
    """The caller's requests (head office: all), cut to the Territory / Zone / Cluster / Store pick."""
    pick = hierfilter.parse(h)
    keep = None
    if not ctx.scope.all:
        keep = set(hierfilter.stores(ctx))
    if pick:
        ps = hierfilter.picked_stores(pick)
        keep = ps if keep is None else keep & ps
    if keep is None:
        return rows
    return [r for r in rows if (r.get("STORE_CODE") or "").upper() in keep]


def _tab(rows, tab):
    it = TAB[tab][1]
    return rows if it is None else [r for r in rows if r.get("ISSUE_TYPE") == it]


def _counts(rows):
    c = {s: 0 for s, _ in STAGES}
    for r in rows:
        c[r.get("STAGE")] = c.get(r.get("STAGE"), 0) + 1
    return c


def _by(rows, lvl):
    """Steps by place: lvl TERRITORY / ZONE / CLUSTER / STORE."""
    out = {}
    for r in rows:
        if lvl == "STORE":
            k = (r.get("STORE_CODE") or "", r.get("STORE_NAME") or "", r.get("TERRITORY") or "", r.get("ZONE") or "", r.get("CLUSTER") or "")
        else:
            k = (r.get(lvl) or "NOT IN HIERARCHY",)
        o = out.setdefault(k, {s: 0 for s, _ in STAGES})
        o[r.get("STAGE")] = o.get(r.get("STAGE"), 0) + 1
    res = []
    for k, c in out.items():
        res.append({"key": list(k), "total": sum(c.values()), "stages": c})
    res.sort(key=lambda x: (-x["total"], x["key"]))
    return res


def _after(r):
    import json
    try:
        v = json.loads(r.get("AFTER_PHOTOS") or "[]")
        return [u for u in v if u] if isinstance(v, list) else []
    except ValueError:
        return []


def _get(tab, frm, to, h, ctx):
    tab = (tab or "NBC").upper()
    if tab not in TAB:
        raise HTTPException(422, "Bad tab.")
    f, t = _range(frm, to)
    rows = _tab(_scoped(_rows(f, t, ctx.user_id), ctx, h), tab)
    return tab, f, t, rows


@router.get("/meta")
def meta(ctx: Ctx = Depends(VIEW)):
    t = _today_ist()
    return {"tabs": [{"key": k, "label": lbl} for k, _, lbl in TABS], "stages": [{"key": s, "label": l} for s, l in STAGES],
            "first_day": FIRST_DAY.isoformat(), "today": t.isoformat(), "default_from": (t - timedelta(days=30)).isoformat(),
            "loaded_at": _loaded(ctx.user_id), "columns": [{"name": n, "kind": k} for n, _, k in COLS] + [{"name": "After photos", "kind": "photos"}]}


@router.get("/data")
def data(tab: str = "NBC", frm: str = "", to: str = "", h: str = "", lvl: str = "STORE", ctx: Ctx = Depends(VIEW)):
    tab, f, t, rows = _get(tab, frm, to, h, ctx)
    lvl = lvl.upper() if lvl.upper() in ("TERRITORY", "ZONE", "CLUSTER", "STORE") else "STORE"
    c = _counts(rows)
    return {"tab": tab, "from": f.isoformat(), "to": t.isoformat(), "total": len(rows), "stages": c, "level": lvl, "by": _by(rows, lvl),
            "rows": [[r.get(col) for _, col, _ in COLS] + [_after(r)] for r in rows]}


@router.get("/export")
def export(tab: str = "NBC", frm: str = "", to: str = "", h: str = "", ctx: Ctx = Depends(VIEW)):
    """The app's Download Excel ("Barcode Requests" sheet: its columns + every step's hours, photo links) + a STEP SUMMARY sheet."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    tab, f, t, rows = _get(tab, frm, to, h, ctx)
    if not rows:
        raise HTTPException(404, "No requests of this issue type in this period.")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Barcode Requests"
    n_after = max([1] + [len(_after(r)) for r in rows])
    after = ["After photos" if i == 0 else "After photos %d" % (i + 1) for i in range(n_after)]
    head = [n for n, _, _ in COLS] + after
    ws.append(head)
    bold, fill, link = Font(bold=True), PatternFill("solid", fgColor="E8EDF3"), Font(color="1F4FD1", underline="single")
    for c in ws[1]:
        c.font, c.fill = bold, fill
    for i, r in enumerate(rows, start=2):
        vals = []
        for _, col, kind in COLS:
            v = r.get(col)
            if kind == "time" and v:
                v = str(v).replace("T", " ")[:19]
            if kind == "photo":
                v = None
            vals.append("" if v is None else v)
        ws.append(vals + [""] * n_after)
        urls = [r.get("BEFORE_PHOTO")] + _after(r)
        for j, u in enumerate(urls):
            if u:
                cell = ws.cell(row=i, column=len(COLS) + j)
                cell.value, cell.hyperlink, cell.font = "View photo", u, link
    ws.freeze_panes = "B2"
    for j, name in enumerate(head, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(j)].width = max(10, min(30, len(name) + 2))
    sm = wb.create_sheet("Step Summary")
    sm.append(["Barcode Issue - %s" % TAB[tab][2], "%s to %s" % (f.isoformat(), t.isoformat())])
    sm.append([])
    sm.append(["Store", "Store Name", "Territory", "Zone", "Cluster", "Total"] + [l for _, l in STAGES])
    for c in sm[3]:
        c.font, c.fill = bold, fill
    tot = _counts(rows)
    sm.append(["TOTAL", "", "", "", "", len(rows)] + [tot.get(s, 0) for s, _ in STAGES])
    for c in sm[4]:
        c.font = bold
    for b in _by(rows, "STORE"):
        sm.append(b["key"] + [b["total"]] + [b["stages"].get(s, 0) for s, _ in STAGES])
    buf = io.BytesIO()
    wb.save(buf)
    name = "Barcode_Requests_%s_%s_to_%s.xlsx" % (tab, f.isoformat(), t.isoformat())
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % name})


def seed(cur):
    """One library link per tab (NBC / WBC / BILLING) in Retail Operations > HO > ISSUE TRACKER > BARCODE ISSUE (idempotent)."""
    f = None
    for part in FOLDER:
        cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                    " and lower(name) = lower(%s) and not is_archived order by created_at limit 1", (TREE, f["id"] if f else None, part))
        nxt = cur.fetchone()
        if not nxt:
            if part != FOLDER[-1]:
                return   # the HO / REPORT FORMAT folders come from the Retail Ops layout
            fid = uuid.uuid4()
            cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,'',%s,"
                        " (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = 'reports' and tree = %s"
                        " and parent_id is not distinct from %s)) returning id, path",
                        (fid, TREE, f["id"], part, f["path"] + str(fid) + "/", TREE, f["id"]))
            nxt = cur.fetchone()
        f = nxt
    for n, (key, _, label) in enumerate(TABS[:3]):
        code = "bci-%s" % key.lower()
        desc = ("Retail app Barcode Issue requests, %s: status of every request by step (tiles), steps by store and the requests with the "
                "hours each step took and photo links; From / To, Territory / Zone / Cluster / Store filter, Download Excel. "
                "Copied from the retail app every 2 hours." % label)
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s,%s,%s,'department','RETAIL_OPS','Data Platform','link',%s,%s,'report_detail') on conflict (code) do update"
                    " set name = excluded.name, description = excluded.description, url = excluded.url returning id",
                    (code, "BARCODE ISSUE - %s" % label, desc, "%s?tab=%s" % (PAGE, key), ["BARCODE ISSUE", "Excel"]))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], rpt, 100 + n))
