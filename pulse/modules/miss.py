"""MERCHANDISE ISSUES (23-Dec-2026): the Karma issues that went to B&M SUPPORT, out of Central > KARMA > All Issues (kiss pack,
PULSE.KISS_ISSUES over KARMA.ISSUE_REPORT, Karma copy daily ~04:00 IST). No Snowflake object of its own: the page reads
PULSE.KISS_ISSUES filtered to CATEGORY (C006) = 'B&M SUPPORT' (in Karma, CATEGORY is the team the issue went to; DEPARTMENT, C005,
is the raising side: DC OPS / HELPDESK / AUDIT ...).

One page (/merch-issues-report), two library links:
- Retail Operations > HO > ISSUE TRACKER > MERCHANDISE ISSUES (view=HO): roll-ups territory / zone / cluster / store + the issues.
- Retail Operations > STORE > ISSUE TRACKER (view=STORE): store rows + the issues.
From / To on the day the issue was created (TD = the copy's latest day, MTD, ALL = every issue: totals then equal All Issues' CATEGORY
WISE row for B&M SUPPORT), Territory / Zone / Cluster / Store filter, tiles as All Issues (TOTAL, PENDING = to do, IN PROGRESS,
COMPLETED = done, OVERAGED (>2 DAYS) = open and older than 2 days, DONE %, AVG AGE (OPEN)), Download Excel.

Stores: issues are placed by the raising store code (C004) on the active stores (hierfilter, V_BI_MRST_ONE_LINER). An issue raised by a
code that is not an active store (an employee code, a closed store) is NON-STORE: counted with no filter, left out under a pick.
Head office sees every issue; others their own stores only."""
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
SRC = "V2RETAIL.PULSE.KISS_ISSUES"
CATEGORY = "B&M SUPPORT"
PAGE, API = "/merch-issues-report", "/api/v1/merch-issues"
TREE = "dept:RETAIL_OPS"
CACHE_SECONDS = 600
NON_STORE = "NON-STORE"
VIEWS = {"HO": ["HO", "ISSUE TRACKER", "MERCHANDISE ISSUES"], "STORE": ["STORE", "ISSUE TRACKER"]}
LEVELS = {"HO": ["TERRITORY", "ZONE", "CLUSTER", "STORE"], "STORE": ["STORE"]}
OPEN = ("Pending", "In Progress")
STATS = [("PENDING", "Pending", "Pending"), ("IN PROGRESS", "In Progress", "In Progress"), ("COMPLETED", "Completed", "Completed")]

# (header, KISS_ISSUES column, kind): the All Issues detail sheet's columns in its order, repeated names spelled out; the store's
# name and place are added after STORE
COLS = [("ISSUE #", "C001", "text"), ("CREATED", "C002", "text"), ("STATUS", "C003", "text"), ("STORE", "C004", "text"),
        ("STORE NAME", "_STN", "text"), ("TERRITORY", "_TER", "text"), ("ZONE", "_ZN", "text"), ("CLUSTER", "_CL", "text"),
        ("DEPARTMENT", "C005", "text"), ("CATEGORY", "C006", "text"), ("CATEGORY EMAIL", "C007", "text"), ("CLAIMED BY E CODE", "C008", "text"),
        ("CLAIMED BY NAME", "C009", "text"), ("GROUP", "C010", "text"), ("SUB CAT", "C011", "text"), ("ISSUE TYPE", "C012", "text"),
        ("TITLE", "C013", "text"), ("DESCRIPTION", "C014", "text"), ("BGT QTY", "C015", "num"), ("QUOTE 1", "C016", "text"),
        ("QUOTE 2", "C017", "text"), ("WIP QTY", "C018", "num"), ("AGE (DAYS)", "C019", "num"), ("ASSIGNED BY NAME", "C020", "text"),
        ("ASSIGNED BY ECODE", "C021", "text"), ("ASSIGNED BY EMAIL", "C022", "text"), ("CONTACT 1", "C023", "text"),
        ("ACTION DATE", "C024", "text"), ("COMPLETED DATE", "C025", "text"), ("REMARKS", "C026", "text"), ("LATEST REMARK", "C027", "text"),
        ("REMARK DATE", "C028", "text"), ("LATEST COMMENT", "C029", "text"), ("COMMENT DATE", "C030", "text"), ("BARCODE", "C031", "text"),
        ("ARTICLE NUMBER", "C032", "text"), ("ARTICLE DESCRIPTION", "C033", "text"), ("DIVISION", "C034", "text"), ("MC", "C035", "text"),
        ("VENDOR", "C036", "text")]
_SRC_COLS = [c for _, c, _ in COLS if c.startswith("C")]

router = APIRouter(prefix=API)


def _today_ist():
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


def _q(tag, sql, binds, key, uid, max_rows=100000):
    try:
        res = gateway.run_sql("miss:" + tag, sql, binds, key, uid, cache_seconds=CACHE_SECONDS, max_rows=max_rows, bucket="bi", limit=900)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e)) from e
    names = [str(c).upper() for c in res["columns"]]
    return [dict(zip(names, r)) for r in res["rows"]]


def _bounds(uid):
    """(first day, last day) of the B&M SUPPORT issues and when the Karma copy was built (KISS_META)."""
    tick = int(datetime.now().timestamp() // CACHE_SECONDS)
    r = _q("bounds", "select to_varchar(min(D)) F, to_varchar(max(D)) L, (select to_varchar(max(BUILT_AT), 'DD-Mon-YYYY HH24:MI')"
                     " from V2RETAIL.PULSE.KISS_META) B from (select try_to_date(C002, 'DD-Mon-YYYY') D from %s where C006 = %%(c)s)" % SRC,
           {"c": CATEGORY}, [tick], uid, 1)
    r = r[0] if r else {}
    t = _today_ist().isoformat()
    return (r.get("F") or t), (r.get("L") or t), (r.get("B") or "")


def _range(frm, to, uid):
    """(from, to): default every issue (first to latest day of the copy)."""
    first, last, _ = _bounds(uid)
    try:
        f = date.fromisoformat(frm) if frm else date.fromisoformat(first)
        t = date.fromisoformat(to) if to else date.fromisoformat(last)
    except ValueError:
        raise HTTPException(422, "Bad date.")
    if f > t:
        raise HTTPException(422, "From is after To.")
    return f, t


def _rows(f, t, uid):
    """Every B&M SUPPORT issue created between f and t, newest first, as dicts (+ CDATE)."""
    sql = ("select %s, to_varchar(try_to_date(C002, 'DD-Mon-YYYY')) CDATE from %s where C006 = %%(c)s"
           " and try_to_date(C002, 'DD-Mon-YYYY') between %%(f)s and %%(t)s order by ROW_NO" % (", ".join(_SRC_COLS), SRC))
    return _q("rows", sql, {"c": CATEGORY, "f": f.isoformat(), "t": t.isoformat()}, [f.isoformat(), t.isoformat()], uid)


def _place(rows, st):
    """Store name / territory / zone / cluster from the active stores; any other raising code is NON-STORE."""
    for r in rows:
        a = st.get(hierfilter._n(r.get("C004")))
        if a:
            r["_ST"], r["_STN"], r["_TER"], r["_ZN"], r["_CL"] = a["code"], a["name"], a["territory"], a["zone"], a["cluster"]
        else:
            r["_ST"], r["_STN"], r["_TER"], r["_ZN"], r["_CL"] = None, "", NON_STORE, NON_STORE, NON_STORE
    return rows


def _scoped(rows, ctx, h):
    """The caller's issues (head office: all, NON-STORE included), cut to the Territory / Zone / Cluster / Store pick."""
    pick = hierfilter.parse(h)
    st, _ = hierfilter._all_stores()
    rows = _place(rows, st)
    keep = None
    if not ctx.scope.all:
        keep = set(hierfilter.stores(ctx))
    if pick:
        ps = hierfilter.picked_stores(pick, st)
        keep = ps if keep is None else keep & ps
    if keep is None:
        return rows
    return [r for r in rows if r["_ST"] in keep]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _subcat(r):
    return " ".join(str(r.get("C011") or "").split()).upper() or "(BLANK)"


def _subcats(rows):
    """The SUB CAT values of these issues, most issues first (the SUB CAT columns, in this order)."""
    n = {}
    for r in rows:
        k = _subcat(r)
        n[k] = n.get(k, 0) + 1
    return sorted(n, key=lambda k: (-n[k], k))


def _stats(rows):
    """All Issues' figures: TOTAL, PENDING, IN PROGRESS, COMPLETED, OVERAGED (>2 DAYS), DONE %, AVG AGE (OPEN)."""
    c = {"TOTAL": len(rows), "PENDING": 0, "IN PROGRESS": 0, "COMPLETED": 0, "OVERAGED": 0}
    ages = []
    for r in rows:
        s = r.get("C003")
        for k, v, _ in STATS:
            if s == v:
                c[k] += 1
        if s in OPEN:
            a = _num(r.get("C019"))
            if a is not None:
                ages.append(a)
                if a > 2:
                    c["OVERAGED"] += 1
    c["DONE %"] = (c["COMPLETED"] / c["TOTAL"]) if c["TOTAL"] else None
    sc = {}   # 23-Dec-2026 (user): issues per SUB CAT (C011)
    for r in rows:
        k = _subcat(r)
        sc[k] = sc.get(k, 0) + 1
    c["SC"] = sc
    c["AVG AGE (OPEN)"] = round(sum(ages) / len(ages), 1) if ages else None
    return c


def _by(rows, lvl):
    """Figures by place: lvl TERRITORY / ZONE / CLUSTER / STORE (NON-STORE last)."""
    g = {}
    for r in rows:
        if lvl == "STORE":
            k = (r["_ST"] or NON_STORE, r["_STN"], r["_TER"], r["_ZN"], r["_CL"]) if r["_ST"] else (NON_STORE, "", "", "", "")
        else:
            k = ({"TERRITORY": r["_TER"], "ZONE": r["_ZN"], "CLUSTER": r["_CL"]}[lvl] or NON_STORE,)
        g.setdefault(k, []).append(r)
    out = [{"key": list(k), "stats": _stats(v)} for k, v in g.items()]
    out.sort(key=lambda x: (x["key"][0] == NON_STORE, -x["stats"]["TOTAL"], x["key"]))
    return out


def _view(v):
    v = (v or "HO").upper()
    if v not in VIEWS:
        raise HTTPException(422, "Bad view.")
    return v


def _get(frm, to, h, ctx):
    f, t = _range(frm, to, ctx.user_id)
    return f, t, _scoped(_rows(f, t, ctx.user_id), ctx, h)


FIGS = ["TOTAL", "PENDING", "IN PROGRESS", "COMPLETED", "OVERAGED", "DONE %", "AVG AGE (OPEN)"]
FIG_LABEL = {"OVERAGED": "OVERAGED (>2 DAYS)"}


@router.get("/meta")
def meta(view: str = "HO", ctx: Ctx = Depends(VIEW)):
    v = _view(view)
    first, last, built = _bounds(ctx.user_id)
    return {"view": v, "levels": LEVELS[v], "first_day": first, "last_day": last, "today": _today_ist().isoformat(), "loaded_at": built,
            "figures": [{"key": k, "label": FIG_LABEL.get(k, k)} for k in FIGS], "columns": [{"name": n, "kind": k} for n, _, k in COLS]}


@router.get("/data")
def data(view: str = "HO", frm: str = "", to: str = "", h: str = "", lvl: str = "", ctx: Ctx = Depends(VIEW)):
    v = _view(view)
    lvl = lvl.upper() if lvl.upper() in LEVELS[v] else LEVELS[v][0]
    f, t, rows = _get(frm, to, h, ctx)
    return {"view": v, "from": f.isoformat(), "to": t.isoformat(), "level": lvl, "stats": _stats(rows), "by": _by(rows, lvl),
            "subcats": _subcats(rows),
            "rows": [[r.get(c) for _, c, _ in COLS] for r in rows]}


@router.get("/export")
def export(view: str = "HO", frm: str = "", to: str = "", h: str = "", ctx: Ctx = Depends(VIEW)):
    """MERCHANDISE ISSUES sheet (the issues, All Issues' columns + store place) + a summary sheet per level of the view."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    v = _view(view)
    f, t, rows = _get(frm, to, h, ctx)
    if not rows:
        raise HTTPException(404, "No B&M SUPPORT issues in this period.")
    wb = openpyxl.Workbook()
    bold, fill = Font(bold=True), PatternFill("solid", fgColor="E8EDF3")
    first = True
    scs = _subcats(rows)
    for lvl in LEVELS[v]:
        ws = wb.active if first else wb.create_sheet()
        first = False
        ws.title = "%s WISE" % lvl
        ws.append(["MERCHANDISE ISSUES (B&M SUPPORT) - %s wise" % lvl.lower(), "%s to %s" % (f.isoformat(), t.isoformat())])
        ws.append([])
        keys = ["STORE", "STORE NAME", "TERRITORY", "ZONE", "CLUSTER"] if lvl == "STORE" else [lvl]
        ws.append(keys + [FIG_LABEL.get(k, k) for k in FIGS] + scs)
        for c in ws[3]:
            c.font, c.fill = bold, fill
        s = _stats(rows)
        ws.append(["TOTAL"] + [""] * (len(keys) - 1) + [s[k] for k in FIGS] + [s["SC"].get(k, 0) for k in scs])
        for c in ws[4]:
            c.font = bold
        for b in _by(rows, lvl):
            ws.append(b["key"] + [b["stats"][k] for k in FIGS] + [b["stats"]["SC"].get(k) or None for k in scs])
        ws.freeze_panes = "B4"
    ws = wb.create_sheet("ISSUES")
    ws.append([n for n, _, _ in COLS])
    for c in ws[1]:
        c.font, c.fill = bold, fill
    for r in rows:
        ws.append([("" if r.get(c) is None else (_num(r.get(c)) if k == "num" and _num(r.get(c)) is not None else r.get(c))) for _, c, k in COLS])
    ws.freeze_panes = "B2"
    for j, (name, _, _) in enumerate(COLS, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(j)].width = max(10, min(30, len(name) + 2))
    buf = io.BytesIO()
    wb.save(buf)
    name = "Merchandise_Issues_%s_%s_to_%s.xlsx" % (v, f.isoformat(), t.isoformat())
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % name})


def _folder(cur, names):
    """The live folder at names under the Retail Ops tree; the last one is made when missing (the others come from ro_layout)."""
    f = None
    for part in names:
        cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                    " and lower(name) = lower(%s) and not is_archived order by created_at limit 1", (TREE, f["id"] if f else None, part))
        nxt = cur.fetchone()
        if not nxt:
            if part != names[-1]:
                return None
            fid = uuid.uuid4()
            cur.execute("insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order) values (%s,%s,'reports',%s,%s,'',%s,"
                        " (select coalesce(max(sort_order), 0) + 10 from nav.folder where section = 'reports' and tree = %s"
                        " and parent_id is not distinct from %s)) returning id, path",
                        (fid, TREE, f["id"], part, f["path"] + str(fid) + "/", TREE, f["id"]))
            nxt = cur.fetchone()
        f = nxt
    return f


def seed(cur):
    """miss-ho in HO > ISSUE TRACKER > MERCHANDISE ISSUES, miss-store in STORE > ISSUE TRACKER (idempotent)."""
    for v, names in VIEWS.items():
        code = "miss-%s" % v.lower()
        what = ("territory / zone / cluster / store wise and the issues" if v == "HO" else "store wise and the issues")
        desc = ("Karma issues that went to B&M SUPPORT (Central > KARMA > All Issues, CATEGORY = B&M SUPPORT): total, pending, in progress, "
                "completed, overaged (>2 days), done %%, avg age of open issues, %s; TD / MTD / From-To, Territory / Zone / Cluster / Store "
                "filter, Download Excel. Karma copy daily ~04:00 IST." % what)
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s,%s,%s,'department','RETAIL_OPS','Data Platform','link',%s,%s,'report_detail') on conflict (code) do update"
                    " set name = excluded.name, description = excluded.description, url = excluded.url returning id",
                    (code, "MERCHANDISE ISSUES - %s" % ("HO" if v == "HO" else "STORE WISE"), desc, "%s?view=%s" % (PAGE, v),
                     ["MERCHANDISE ISSUES", "B&M SUPPORT", "Karma", "Excel"]))
        rpt = cur.fetchone()["id"]
        f = _folder(cur, names)
        if not f:
            continue   # the HO / STORE folders come from the Retail Ops layout (a new database: ro_layout files it by code)
        # 23-Dec-2026: a start-up with an older ro_layout (no MERCHANDISE ISSUES place) took the folder for a re-made copy and filed the
        # link in OTHER. The link a seed filed elsewhere in the tree (updated_by null: not placed by a person) comes back here; left there,
        # ro_layout's tidy would keep that older copy and drop this one.
        cur.execute("delete from nav.item i using nav.folder g where g.id = i.folder_id and g.tree = %s and i.report_id = %s"
                    " and i.folder_id <> %s and i.updated_by is null", (TREE, rpt, f["id"]))
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,100)", (f["id"], rpt))
