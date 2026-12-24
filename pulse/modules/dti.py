"""DISCOUNT TABLE IMPLEMENTATION (24-Dec-2026): Retail Operations > HO > REPORT FORMAT > DISCOUNT TABLE, the retail app's Karma checklist
"DISCOUNT TABLE IMPLEMENTATION" in V2Pulse. Retail app (Supabase) -> Snowflake every 2 hours (KARMA_FEED.SP_DISCOUNT_TABLE_SYNC,
snowflake/discount-table/01_discount_table_sync.sql) -> PULSE.V_DISCOUNT_TABLE_SUBS / V_DISCOUNT_TABLE_STORES -> this page.

The page and its Download Excel are the app's Karma > Reports > Download Reports, Summarized Report, group-wise
("DISCOUNT TABLE IMPLEMENTATION_groupwise_<from>_to_<to>.xlsx", Summary sheet), as the app builds it (KarmaReports.tsx + karmaFloorTable.ts):
  - three header rows: Date .. Completion %, HIERARCHY (Territory / Zone / Cluster), EMPLOYEE DETAILS (E-CODE / EMP NAME / EMP DESIGNATION /
    Attendance Status), FLR, then per discount table question its options (30% / 50% / 70%) x divisions (LADIES / MENS / KIDS / GM_W),
    Proof, Submitted By, Submitted DateTime;
  - one row per floor picked in a submission (the floors of both tables, natural order, values not under a floor first), every other
    column repeated on each floor row; cell = the number entered for that option / division on that floor;
  - then a "Not Filled" row for each store the checklist is assigned to with no submission in the period (Date = From).
Filters: From / To (IST submission date; TD / MTD), the shared Territory / Zone / Cluster / Store filter (V2Pulse hierarchy, by store code).
Stores: head office sees every row (as the app's admin); others their own stores."""
import io
import json
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import hierfilter

VIEW = require("reports.view")
SUBS, STORES = "V2RETAIL.PULSE.V_DISCOUNT_TABLE_SUBS", "V2RETAIL.PULSE.V_DISCOUNT_TABLE_STORES"
PAGE, API = "/discount-table-report", "/api/v1/discount-table"
PROCESS = "DISCOUNT TABLE IMPLEMENTATION"
FOLDER = ["HO", "REPORT FORMAT", "DISCOUNT TABLE"]
TREE = "dept:RETAIL_OPS"
FIRST_DAY = date(2026, 12, 22)   # the checklist started
CACHE_SECONDS = 600
GALLERY = "https://retailapi.v2kart.in/functions/v1/karma-evidence-gallery?sid=%s"
# The two "per floor, per division" questions as the checklist sets them (24-Dec-2026): group title = the sub-section name,
# options with the admin's allowed divisions in its order. Divisions found in the data but not listed are added after (as the app).
TABLES = [
    ("TEMP", "TEMPORARY DISCOUNT TABLE (GND TABLE)", [("30%", ["LADIES", "MENS", "KIDS", "GM_W"]), ("50%", ["MENS", "LADIES", "KIDS", "GM_W"]),
                                                      ("70%", ["MENS", "LADIES", "KIDS", "GM_W"])]),
    ("PERM", "PERMANENT DISCOUNT TABLE", [("30%", ["LADIES", "MENS", "KIDS", "GM_W"]), ("50%", ["MENS", "LADIES", "KIDS", "GM_W"]),
                                          ("70%", ["MENS", "LADIES", "KIDS", "GM_W"])]),
]
LEAD = ["Date", "Ref No", "Store Code", "Coverage"]
HIER = ["Territory", "Zone", "Cluster"]
SCORE = ["Status", "Earned Score", "Deducted Score", "Total Available Score", "QuestionsAttempted", "TotalQuestions", "Completion Percentage(%)"]
EMP = ["E-CODE", "EMP NAME", "EMP DESIGNATION", "Attendance Status"]
TAIL = ["Proof", "Submitted By", "Submitted DateTime"]
N_QUESTIONS = 5

router = APIRouter(prefix=API)


def _today_ist():
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


def _range(frm, to):
    """(from, to): default today (TD), within the checklist's days and not after today (IST)."""
    today = _today_ist()
    try:
        t = date.fromisoformat(to) if to else today
        f = date.fromisoformat(frm) if frm else t
    except ValueError:
        raise HTTPException(422, "Bad date.")
    t = min(t, today)
    f = max(f, FIRST_DAY)
    if f > t:
        raise HTTPException(422, "From is after To.")
    return f, t


def _q(key, sql, params, bind, uid, max_rows=100000):
    try:
        res = gateway.run_sql(key, sql, params, bind, uid, cache_seconds=CACHE_SECONDS, max_rows=max_rows, bucket="bi", limit=900)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e)) from e
    names = [str(c).upper() for c in res["columns"]]
    return [dict(zip(names, r)) for r in res["rows"]]


def _subs(f, t, uid):
    sql = ("select SUBMISSION_ID, REF_NO, to_varchar(SUBMIT_DATE, 'DD-MM-YYYY') D, to_varchar(SUBMITTED_AT, 'DD-MM-YYYY HH12:MI AM') DT,"
           " STORE_CODE, STORE_NAME, TERRITORY, ZONE, CLUSTER, ECODE, EMP_NAME, EMP_DESIG, ATTENDANCE, ANSWERED, TOTAL_QUESTIONS, PROOFS,"
           " TEMP_OPTIONS, PERM_OPTIONS, SUBMITTED_BY from %s where SUBMIT_DATE between %%(f)s and %%(t)s order by SUBMITTED_AT, SUBMISSION_ID" % SUBS)
    return _q("dti:subs", sql, {"f": f.isoformat(), "t": t.isoformat()}, [f.isoformat(), t.isoformat()], uid)


def _stores(uid):
    sql = "select STORE_CODE, STORE_NAME, TERRITORY, ZONE, CLUSTER from %s order by STORE_CODE" % STORES
    return _q("dti:stores", sql, {}, [int(datetime.now().timestamp() // CACHE_SECONDS)], uid, max_rows=5000)


def _loaded(uid):
    try:
        r = _q("dti:loaded", "select to_varchar(max(_LOADED_AT), 'DD-Mon-YYYY HH24:MI') L from %s" % STORES, {},
               [int(datetime.now().timestamp() // CACHE_SECONDS)], uid, max_rows=1)
        return (r[0].get("L") if r else "") or ""
    except HTTPException:
        return ""


def _keep(ctx, h):
    """Store codes the caller may see within the pick (None = all)."""
    pick = hierfilter.parse(h)
    keep = None
    if not ctx.scope.all:
        keep = set(hierfilter.stores(ctx))
    if pick:
        ps = hierfilter.picked_stores(pick)
        keep = ps if keep is None else keep & ps
    return keep


def _opts(raw):
    try:
        v = json.loads(raw or "[]")
        return v if isinstance(v, list) else []
    except ValueError:
        return []


def _nat(vals):
    def k(v):
        try:
            return (0, float(v), "")
        except ValueError:
            return (1, 0.0, v)
    return sorted(vals, key=k)


def _layout(subs):
    """[(table key, group title, [(option, [divisions])])] with divisions seen in the data added after the allowed ones."""
    out = []
    for key, title, options in TABLES:
        seen = {}
        for s in subs:
            for d in s["_od"][key]:
                for it in d.get("items") or []:
                    seen.setdefault(d.get("option"), set()).add(it.get("value") or "")
        opts = []
        for o, divs in options:
            extra = _nat([v for v in seen.get(o, set()) if v not in divs])
            opts.append((o, divs + extra))
        out.append((key, title, opts))
    return out


def _cell(details, option, division, floor):
    for d in details:
        if d.get("option") != option:
            continue
        for it in d.get("items") or []:
            if it.get("value") == division and (it.get("parent") or "") == floor:
                t = str(it.get("text") or "").strip()
                if t == "":
                    return ""
                try:
                    n = float(t)
                    if n != n or n in (float("inf"), float("-inf")):
                        return t
                    return int(n) if n.is_integer() else n
                except ValueError:
                    return t
        return ""
    return ""


def _floors(s):
    fl = set()
    for key, _, _ in TABLES:
        for d in s["_od"][key]:
            for it in d.get("items") or []:
                fl.add(it.get("parent") or "")
    out = _nat([f for f in fl if f != ""])
    return ([""] + out) if "" in fl else out


def _header(layout):
    """Header rows as [[{t, cs, rs}]] (3 rows) + flat column count."""
    r1, r2, r3 = [], [], []
    one = lambda t: r1.append({"t": t, "cs": 1, "rs": 3})
    for t in LEAD:
        one(t)
    r1.append({"t": "HIERARCHY", "cs": len(HIER), "rs": 1})
    for t in HIER:
        r2.append({"t": t, "cs": 1, "rs": 2})
    for t in SCORE:
        one(t)
    r1.append({"t": "EMPLOYEE DETAILS", "cs": len(EMP), "rs": 1})
    for t in EMP:
        r2.append({"t": t, "cs": 1, "rs": 2})
    one("FLR")
    for _, title, opts in layout:
        r1.append({"t": title, "cs": sum(len(d) for _, d in opts), "rs": 1})
        for o, divs in opts:
            r2.append({"t": o, "cs": len(divs), "rs": 1})
            for d in divs:
                r3.append({"t": d, "cs": 1, "rs": 1})
    for t in TAIL:
        one(t)
    rows = [r1, r2, r3]
    # leaf cells (the ones over a single data column) get "c" = the column index and "name" = the full label, for the grid filters
    occ, above = set(), {}
    for r, hrow in enumerate(rows):
        c = 0
        for cell in hrow:
            while (r, c) in occ:
                c += 1
            for rr in range(r, r + cell["rs"]):
                for cc in range(c, c + cell["cs"]):
                    occ.add((rr, cc))
                    above.setdefault(cc, []).append(cell["t"])
            if cell["cs"] == 1 and r + cell["rs"] == 3:
                cell["c"] = c
            c += cell["cs"]
    for hrow in rows:
        for cell in hrow:
            if "c" in cell:
                seen = []
                for t in above[cell["c"]]:
                    if t not in seen and t not in ("HIERARCHY", "EMPLOYEE DETAILS"):
                        seen.append(t)
                cell["name"] = " · ".join(seen)
    return rows


def _key(v):
    """A cell's value as the grid filter compares it (as the page's JavaScript String())."""
    if v is None or v == "":
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _grid(rows, links, f, s):
    """The page's grid filters (f = JSON {column: [values]}) and sort (s = "column:a|d") applied to rows / links."""
    try:
        flt = {int(k): set(map(str, v)) for k, v in (json.loads(f) if f else {}).items() if isinstance(v, list)}
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(422, "Bad grid filter.")
    pairs = [(r, u) for r, u in zip(rows, links) if all(0 <= c < len(r) and _key(r[c]) in vs for c, vs in flt.items())]
    if s:
        try:
            c, d = s.split(":")
            c = int(c)
        except ValueError:
            raise HTTPException(422, "Bad sort.")
        if d in ("a", "d") and pairs and 0 <= c < len(pairs[0][0]):
            def k(p):
                v = p[0][c]
                return (1, 0, "") if v in ("", None) else ((0, v, "") if isinstance(v, (int, float)) else (0, float("inf"), str(v).lower()))
            blanks = [p for p in pairs if p[0][c] in ("", None)]
            full = sorted([p for p in pairs if p[0][c] not in ("", None)], key=k, reverse=(d == "d"))
            pairs = full + blanks
    return [p[0] for p in pairs], [p[1] for p in pairs]


def _build(ctx, frm, to, h):
    f, t = _range(frm, to)
    keep = _keep(ctx, h)
    subs = [s for s in _subs(f, t, ctx.user_id) if keep is None or (s.get("STORE_CODE") or "").upper() in keep]
    for s in subs:
        s["_od"] = {"TEMP": _opts(s.get("TEMP_OPTIONS")), "PERM": _opts(s.get("PERM_OPTIONS"))}
    stores = [r for r in _stores(ctx.user_id) if keep is None or (r.get("STORE_CODE") or "").upper() in keep]
    layout = _layout(subs)
    cells = [(key, o, d) for key, _, opts in layout for o, divs in opts for d in divs]
    rows, links = [], []   # links[i] = (submission id, proofs) for the Proof cell of row i
    for s in subs:
        n_ans = int(s.get("ANSWERED") or 0)
        tq = int(s.get("TOTAL_QUESTIONS") or N_QUESTIONS)
        proofs = int(s.get("PROOFS") or 0)
        for fl in (_floors(s) or [""]):
            flr = fl
            try:
                flr = int(fl) if fl != "" else ""
            except ValueError:
                pass
            rows.append([s.get("D"), s.get("REF_NO"), s.get("STORE_CODE") or "", s.get("STORE_NAME") or "",
                         s.get("TERRITORY") or "", s.get("ZONE") or "", s.get("CLUSTER") or "",
                         "Filled", 0, 0, 0, n_ans, tq, round(n_ans * 100 / tq) if tq else 0,
                         s.get("ECODE") or "", s.get("EMP_NAME") or "", s.get("EMP_DESIG") or "", s.get("ATTENDANCE") or "",
                         flr] + [_cell(s["_od"][k], o, d, fl) for k, o, d in cells] +
                        ["View %d Proof(s)" % proofs if proofs else "", s.get("SUBMITTED_BY") or "", s.get("DT") or ""])
            links.append(GALLERY % s["SUBMISSION_ID"] if proofs else "")
    filled = {(s.get("STORE_CODE") or "").upper() for s in subs}
    fd = f.strftime("%d-%m-%Y")
    nf = 0
    for st in stores:
        code = st.get("STORE_CODE") or ""
        if code.upper() in filled:
            continue
        nf += 1
        rows.append([fd, "—", code, st.get("STORE_NAME") or code, st.get("TERRITORY") or "", st.get("ZONE") or "", st.get("CLUSTER") or "",
                     "Not Filled", 0, 0, 0, 0, N_QUESTIONS, 0, "", "", "", "", ""] + [""] * len(cells) + ["", code, "—"])
        links.append("")
    summary = {"assigned": len(stores), "filled_stores": len({c for c in filled if c}), "not_filled": nf, "submissions": len(subs),
               "floor_rows": len(rows) - nf}
    return f, t, layout, rows, links, summary


@router.get("/meta")
def meta(ctx: Ctx = Depends(VIEW)):
    return {"title": PROCESS, "first_day": FIRST_DAY.isoformat(), "today": _today_ist().isoformat(), "loaded_at": _loaded(ctx.user_id)}


@router.get("/data")
def data(frm: str = "", to: str = "", h: str = "", ctx: Ctx = Depends(VIEW)):
    f, t, layout, rows, links, summary = _build(ctx, frm, to, h)
    return {"from": f.isoformat(), "to": t.isoformat(), "header": _header(layout), "rows": rows, "links": links, "summary": summary,
            "num_from": len(LEAD) + len(HIER) + 1, "flr_at": len(LEAD) + len(HIER) + len(SCORE) + len(EMP)}


@router.get("/export")
def export(frm: str = "", to: str = "", h: str = "", f: str = "", s: str = "", ctx: Ctx = Depends(VIEW)):
    """The app's group-wise Summarized Report: one Summary sheet, three merged header rows, Proof as a gallery link.
    f / s = the page's grid filters and sort (the rows shown)."""
    import openpyxl
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    gf, gs = f, s
    f, t, layout, rows, links, _ = _build(ctx, frm, to, h)
    rows, links = _grid(rows, links, gf, gs)
    if not rows:
        raise HTTPException(404, "No rows to download (check the grid filters).")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    head = Font(bold=True)
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
    occupied = set()
    for r, hrow in enumerate(_header(layout), start=1):
        c = 1
        for cell in hrow:
            while (r, c) in occupied:
                c += 1
            x = ws.cell(row=r, column=c, value=cell["t"])
            x.font, x.alignment = head, centre
            if cell["cs"] > 1 or cell["rs"] > 1:
                ws.merge_cells(start_row=r, start_column=c, end_row=r + cell["rs"] - 1, end_column=c + cell["cs"] - 1)
            for rr in range(r, r + cell["rs"]):
                for cc in range(c, c + cell["cs"]):
                    occupied.add((rr, cc))
            c += cell["cs"]
    link = Font(color="0563C1", underline="single")
    proof_col = len(rows[0]) - 2
    for i, (vals, url) in enumerate(zip(rows, links), start=4):
        for j, v in enumerate(vals, start=1):
            ws.cell(row=i, column=j, value=v)
        if url:
            x = ws.cell(row=i, column=proof_col)
            x.hyperlink, x.font = url, link
    for j in range(1, len(rows[0]) + 1):
        ws.column_dimensions[get_column_letter(j)].width = 13
    ws.freeze_panes = "E4"
    buf = io.BytesIO()
    wb.save(buf)
    name = "%s_groupwise_%s_to_%s.xlsx" % (PROCESS, f.strftime("%d-%m-%Y"), t.strftime("%d-%m-%Y"))
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % name})


def seed(cur):
    """The library link in Retail Operations > HO > REPORT FORMAT > DISCOUNT TABLE (idempotent)."""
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
    desc = ("Retail app Karma checklist DISCOUNT TABLE IMPLEMENTATION in the app's group-wise Summarized Report format: one row per floor "
            "with the temporary / permanent discount table numbers by option and division, employee and attendance, Not Filled stores; "
            "From / To (TD / MTD), Territory / Zone / Cluster / Store filter, Download Excel. Copied from the retail app every 2 hours.")
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department','RETAIL_OPS','Data Platform','link',%s,%s,'report_detail') on conflict (code) do update"
                " set name = excluded.name, description = excluded.description, url = excluded.url returning id",
                ("dti-summary", PROCESS, desc, PAGE, ["DISCOUNT TABLE", "Karma", "Excel"]))
    rpt = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,100)", (f["id"], rpt))
