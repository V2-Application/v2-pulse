"""STAFF DRESS DETAILS (22-Dec-2026): the retail app's Staff Dress module as a Retail Ops report, page /ro-card/sdress, data
/api/v1/ro-card/sdress - the two sheets of the app's Excel STAFF_DRESS_DETAILS_<date>.xlsx with its columns and grouped headers:

  STAFF WISE DETAILS  one row per store x employee x size (size blank = nothing received yet): SUMMER / WINTER (staff) and BLAZER
                      (management: SM, ASM, FM, LP) BGT / ACT / DIFF, PROOF (receipt photo), LAST REC. DATE
  STORE SUMMARY       one row per store, summed from those rows: SUMMER / WINTER BGT / ACT / DIFF, last receipt date and the qty
                      received that day, qty received by size (SUMMER / WINTER / MNGMNT = blazer) with DIFF = BGT - ACT, PROOF
                      "View (staff rows with a photo / staff rows received)" (opens the store's photo gallery, /gallery)

Source: PULSE.V_STAFF_DRESS_LINES = the app's own report function public.sd_report_lines(), copied to Snowflake every 2 hours
(snowflake/staff-dress/02_staff_dress_module_sync.sql). Active Retail Ops stores only (the dashboard's store list), with the
Territory / Zone / Cluster / Store filter of the Retail Ops reports. Replaces the 21-Dec card report (Daily Attendance Summary
dress answers), which stays the source of the dashboard's STAFF DRESS cards (rodash "sdress")."""
import html
import time
from urllib.parse import quote

from fastapi import Depends, HTTPException
from fastapi.responses import HTMLResponse

from . import hierfilter, rodash, sopchk
from ..iam.context import Ctx
from .sopchk import Pack

TITLE = "STAFF DRESS DETAILS"
VIEW = "V2RETAIL.PULSE.V_STAFF_DRESS_LINES"
SIZES = ("S", "M", "L", "XL", "XXL")
_BG = "#FFF2CC"
OLD = ("rocard-sdress-territory", "rocard-sdress-zone", "rocard-sdress-cluster")
API = "/api/v1/ro-card/sdress"


def _t(col, name, grp=None):
    return {"col": col, "groups": [grp] if grp else [], "name": name, "fmt": "text"}


def _n(col, name, grp=None):
    return {"col": col, "groups": [grp] if grp else [], "name": name, "fmt": "num", "dp": 0}


HIER = [_t("TR", "TERRITORY"), _t("ZN", "ZONE"), _t("CL", "CLUSTER")]   # 23-Dec-2026: View TERRITORY / ZONE / CLUSTER on both sheets
STAFF_COLS = (HIER + [_t("ST", "Store Code"), _t("STN", "ST.N"), _t("EC", "E-CODE"), _t("NM", "NAME"), _t("DS", "DESG"), _t("SZ", "SIZE")] +
              [_n(c + k, k, g) for c, g in (("S", "SUMMER"), ("W", "WINTER"), ("B", "BLAZER")) for k in ("BGT", "ACT", "DIFF")] +
              [dict(_t("PF", "PROOF"), linklabel="View"), _t("LD", "LAST REC. DATE")])
STORE_COLS = (HIER + [_t("ST", "Store Code"), _t("STN", "ST.N")] +
              [_n(c + k, k, g) for c, g in (("S", "SUMMER"), ("W", "WINTER")) for k in ("BGT", "ACT", "DIFF")] +
              [_t("LD", "LAST REC DATE"), _n("LQ", "LAST REC QTY")] +
              [_n(c + z, z, g) for c, g in (("SZ", "SUMMER"), ("WZ", "WINTER"), ("MZ", "MNGMNT")) for z in SIZES + ("DIFF",)] +
              [_t("PF", "PROOF")])
for _c in STAFF_COLS[:5] + STORE_COLS[:5]:
    _c["bg"] = _BG


def _spec():
    def sh(key, name, cols, note):
        return {"key": key, "sheet": name, "kind": "one", "title": "%s · %s" % (TITLE, name), "group": "", "link_title": "%s — %s" % (TITLE, name.title()),
                "depth": 1 + max(len(c["groups"]) for c in cols), "store_col": "ST", "distinct_stores": True, "rows": 500, "export": True, "columns": cols, "note": note}
    return {"source": "Retail app · Staff Dress", "loaded_at": "", "xlsx": True,
            "sheets": [sh("STAFF", "STAFF WISE DETAILS", STAFF_COLS, ""), sh("STORE", "STORE SUMMARY", STORE_COLS, "")]}


def _i(v):
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


def _dmy(d):
    s = str(d or "")[:10]
    return "%s-%s-%s" % (s[8:10], s[5:7], s[:4]) if len(s) == 10 else ""


def _lines():
    """The app's report lines, all stores, in its order (cached by the gateway; the copy changes every 2 hours)."""
    return rodash._q("sdress-lines", "select ROW_NO, STORE_CODE, STORE_NAME, E_CODE, EMP_NAME, DESG, IS_MGMT, SIZE, SUMMER_BGT, SUMMER_ACT,"
                                     " WINTER_BGT, WINTER_ACT, BLAZER_BGT, BLAZER_ACT, PROOF_URL, to_varchar(LAST_REC_DATE) LAST_REC_DATE,"
                                     " LAST_REC_QTY, to_varchar(_LOADED_AT) L from " + VIEW + " order by ROW_NO")


def _staff_rows(lines, mine):
    out = []
    for r in lines:
        st = str(r.get("STORE_CODE") or "").strip().upper()
        if st not in mine:
            continue
        mg = bool(r.get("IS_MGMT"))
        sb, sa, wb, wa, bb, ba = (_i(r.get(k)) for k in ("SUMMER_BGT", "SUMMER_ACT", "WINTER_BGT", "WINTER_ACT", "BLAZER_BGT", "BLAZER_ACT"))
        # as the app's Excel: management rows show BLAZER only, staff rows SUMMER / WINTER only (unless the app gave them a figure)
        s3 = [sb, sa, sb - sa] if (not mg or sb or sa) else [None] * 3
        w3 = [wb, wa, wb - wa] if (not mg or wb or wa) else [None] * 3
        b3 = [bb, ba, bb - ba] if (mg or bb or ba) else [None] * 3
        h = mine[st]
        out.append([h["territory"], h["zone"], h["cluster"], st, r.get("STORE_NAME") or "", r.get("E_CODE") or "", r.get("EMP_NAME") or "", r.get("DESG") or "", r.get("SIZE") or ""]
                   + s3 + w3 + b3 + [r.get("PROOF_URL") or "", _dmy(r.get("LAST_REC_DATE"))])
    return out


def _store_rows(lines, mine):
    g = {}
    for r in lines:
        st = str(r.get("STORE_CODE") or "").strip().upper()
        if st not in mine:
            continue
        a = g.setdefault(st, {"name": r.get("STORE_NAME") or "", "f": {}, "ld": "", "lq": {}, "got": 0, "pf": 0})
        f = a["f"]
        for k in ("SUMMER_BGT", "SUMMER_ACT", "WINTER_BGT", "WINTER_ACT", "BLAZER_BGT", "BLAZER_ACT"):
            f[k] = f.get(k, 0) + _i(r.get(k))
        z = str(r.get("SIZE") or "").strip().upper()
        if z in SIZES:
            for k, c in (("SUMMER_ACT", "SZ"), ("WINTER_ACT", "WZ"), ("BLAZER_ACT", "MZ")):
                f[c + z] = f.get(c + z, 0) + _i(r.get(k))
        d = str(r.get("LAST_REC_DATE") or "")[:10]
        if d:
            a["ld"] = max(a["ld"], d)
            a["lq"][d] = a["lq"].get(d, 0) + _i(r.get("LAST_REC_QTY"))
        # PROOF, as the app's Excel: staff ROWS (an employee with two sizes counts twice) with a receipt, and of those the ones with a photo
        if _i(r.get("SUMMER_ACT")) + _i(r.get("WINTER_ACT")) + _i(r.get("BLAZER_ACT")) > 0:
            a["got"] += 1
            a["pf"] += 1 if r.get("PROOF_URL") else 0
    out = []
    for st in sorted(g):
        a = g[st]
        f = a["f"]
        sb, sa, wb, wa, bb, ba = (f.get(k, 0) for k in ("SUMMER_BGT", "SUMMER_ACT", "WINTER_BGT", "WINTER_ACT", "BLAZER_BGT", "BLAZER_ACT"))
        h = mine[st]
        row = [h["territory"], h["zone"], h["cluster"], st, a["name"], sb, sa, sb - sa, wb, wa, wb - wa, _dmy(a["ld"]), a["lq"].get(a["ld"], 0) if a["ld"] else 0]
        for c, diff in (("SZ", sb - sa), ("WZ", wb - wa), ("MZ", bb - ba)):
            row += [f.get(c + z, 0) for z in SIZES] + [diff]
        got, pf = a["got"], a["pf"]
        label = ("View (%d/%d)" % (pf, got) if pf else "No photo (0/%d)" % got) if got else ""
        row.append(("%s|%s/gallery?store=%s" % (label, API, st)) if label else "")   # the store's photo gallery (the app's Excel links its own)
        out.append(row)
    return out


class StaffDressPack(Pack):
    """The two sheets of the app's STAFF DRESS DETAILS Excel, from PULSE.V_STAFF_DRESS_LINES."""

    def __init__(self):
        self.card = {"title": TITLE, "sub": "Retail app Staff Dress module · staff wise and store summary, as the app's Excel"}
        super().__init__("rocard-sdress", API, "/ro-card/sdress", _spec(), {"": "/HO/MASTERS/STAFF DRESS"}, [], TITLE, new_folders=True)

    def seed(self, cur):
        super().seed(cur)
        # the 21-Dec card report's TERRITORY / ZONE / CLUSTER sheets are gone: their library links go (rocard-sdress-store is now STORE SUMMARY)
        cur.execute("delete from nav.item i using rpt.report r where i.report_id = r.id and r.code = any(%s)", (list(OLD),))

    def _routes(self):
        @self.router.get("/gallery", response_class=HTMLResponse)   # before the pack's /{key}
        def gallery(store: str = "", ctx: Ctx = Depends(sopchk.VIEW)):
            return HTMLResponse(_gallery(store, ctx))
        super()._routes()

    def _meta(self, uid, d=None):
        try:
            lines = _lines()
        except Exception:  # noqa: BLE001 - the page says so on the sheet itself
            lines = []
        at = max((str(r.get("L") or "") for r in lines), default="")[:16]
        note = ("Retail app Staff Dress module (copied every 2 hours, last copy %s IST), active Retail Ops stores. BGT = 2 per staff "
                "(summer + winter) or per manager (blazer: SM, ASM, FM, LP) unless the app sets another; ACT = received; DIFF = BGT - ACT. "
                "STORE SUMMARY: received qty by size; PROOF = staff rows with a receipt photo / staff rows received (click: the store's photos). View TERRITORY / ZONE / CLUSTER: the sheets summed." % (at or "-"))
        return {"title": "%s — %s" % (TITLE, at or "latest"), "td": at[:10], "note": note}, at

    def _data(self, s, key, ctx, d=None):
        try:
            lines = _lines()
        except Exception as e:  # noqa: BLE001
            raise HTTPException(503, "STAFF DRESS DETAILS: the Staff Dress copy could not be read just now (%s)." % str(e)[:160])
        mine = hierfilter.stores(ctx)
        mk = ("sdressx", key, len(lines), max((str(r.get("L") or "") for r in lines), default=""),
              None if ctx.scope.all else tuple(sorted(ctx.scope.sites or [])))
        hit = Pack._MEM.get(mk)
        if hit and time.time() - hit[0] < sopchk.CACHE_SECONDS:
            return hit[1]
        rows = _staff_rows(lines, mine) if key == "STAFF" else _store_rows(lines, mine)
        if len(Pack._MEM) > 60:
            Pack._MEM.clear()
        Pack._MEM[mk] = (time.time(), rows)
        return rows


_CSS = ("body{font-family:system-ui,Segoe UI,sans-serif;margin:0;background:#f3f4f6;color:#1f2937}.hd{background:#fff;border-bottom:1px solid #e5e7eb;"
        "padding:12px 20px}.hd h1{font-size:18px;margin:0}.hd p{margin:4px 0 0;font-size:13px;color:#6b7280}.g{display:grid;gap:14px;padding:16px 20px;"
        "grid-template-columns:repeat(auto-fill,minmax(210px,1fr))}.c{background:#fff;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden}"
        ".c img{width:100%;height:260px;object-fit:cover;display:block;background:#e5e7eb}.c div{padding:8px 10px;font-size:12px;line-height:1.5}"
        ".c b{font-size:13px}.np{display:flex;align-items:center;justify-content:center;height:260px;color:#9ca3af;background:#f9fafb}")


def _gallery(store, ctx):
    """The store's staff dress receipt photos, one card per staff row received (the app's staff-dress-gallery page, in V2Pulse)."""
    st = (store or "").strip().upper()
    mine = hierfilter.stores(ctx)
    if st not in mine:
        raise HTTPException(404, "No such store in your stores.")
    try:
        lines = _lines()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, "The Staff Dress copy could not be read just now (%s)." % str(e)[:160])
    e = html.escape
    rows = [r for r in lines if str(r.get("STORE_CODE") or "").strip().upper() == st
            and _i(r.get("SUMMER_ACT")) + _i(r.get("WINTER_ACT")) + _i(r.get("BLAZER_ACT")) > 0]
    name = next((r.get("STORE_NAME") for r in rows if r.get("STORE_NAME")), "") or mine[st].get("name", "")
    cards = []
    for r in rows:
        u = str(r.get("PROOF_URL") or "")
        got = ", ".join("%s %d" % (k, _i(r.get(c))) for k, c in (("Summer", "SUMMER_ACT"), ("Winter", "WINTER_ACT"), ("Blazer", "BLAZER_ACT")) if _i(r.get(c)))
        pic = ('<a href="%s" target="_blank" rel="noopener"><img loading="lazy" src="%s" alt="%s"></a>' % (e(u), e(u), e(str(r.get("EMP_NAME") or "")))
               if u.startswith("https://") else '<div class="np">No photo</div>')
        cards.append('<div class="c">%s<div><b>%s</b><br>%s · %s · size %s<br>Received: %s<br>Last received %s</div></div>' % (
            pic, e(str(r.get("EMP_NAME") or "")), e(str(r.get("E_CODE") or "")), e(str(r.get("DESG") or "")), e(str(r.get("SIZE") or "-")),
            e(got), e(_dmy(r.get("LAST_REC_DATE")) or "-")))
    pf = sum(1 for r in rows if r.get("PROOF_URL"))
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Staff Dress photos — %s %s</title><style>%s</style></head><body><div class="hd"><h1>Staff Dress photos — %s %s</h1>'
            '<p>%d of %d staff rows received have a photo · <a href="/ro-card/sdress?sheet=STAFF&q=%s">staff rows</a></p></div><div class="g">%s</div></body></html>'
            % (e(st), e(name), _CSS, e(st), e(name), pf, len(rows), quote(st), "".join(cards) or "<p>No staff dress received yet.</p>"))


PACK = StaffDressPack()
