"""EBIDTA report (30-Dec-2026): finance's GL-WISE-MRDC-MRST-<yyyy>-<mm>_UPDATED_P&L workbook (\\\\File\\01-central- reports\\01-DAILY\\
28-FINANCE-REPORT\\09-TRAIL-BALANCE\\<FY>\\<MON-YYYY>\\) on one page, /ebidta, the shared Excel-style page (pulse/sopchk/app.js + sopchk.Pack),
with a period picker (month / quarter Q1 Apr-Jun .. Q4 Jan-Mar / YTD) and the Territory / Zone / Cluster / Store filter.

  P&L SUMMARY   the company (or picked stores') P&L: 01. SALE .. 06.ST-EBITDA, 07.HO-COST, 08.DC-COST, HUB-COST, 10.FIN COST, 09.CO-EBITDA
                (CO-SUMMARY / CO-MTH-WISE-PNL). Click a P&L head -> its GL groups; any other cell -> ZONE WISE for that head.
  GROUP GL      P&L head x group GL ("GROUP-GL-WISE)            -> click: GL ACCOUNT
  GL ACCOUNT    P&L head x group GL x GL account                 -> click: GL-WISE (the GL at every location)
  TERRITORY / ZONE / CLUSTER / STORE WISE, STATE WISE: level x P&L head (STORE-ONR-LINER / STATE-WISE); click drills
                territory -> zone -> cluster -> store -> the store's GLs
  GL-WISE       every location (stores, offices, DCs, hubs) x GL account (GL-WISE)

DATA (Rs lakh, credits negative, as the workbook):
  actuals  PULSE.EBIDTA_GL_MONTH: SAP ACDOCA by posting month x profit centre x GL (snowflake/ebidta/01_ebidta_tables.sql, nightly)
  budget   PULSE.EBIDTA_BGT: the workbook's BGT-MTH (GROUP-GL-WISE; HO / DC / HUB from ST-MTH-WISE) and the stores' monthly area
           (tools/ebidta_bgt_load.py)
Rules (the workbook's ST-MTH-WISE SHEET):
  stores    the locations in finance's budget for the FY (the workbook's store list); other store codes (closed, not listed) are left out
  GM = -(SALE + COGS); ST-EBITDA = GM - OTR INCOME - EXP; CO-EBITDA = ST-EBITDA - HO - DC - HUB - FIN COST
  HO / DC / HUB COST = the EXP booked at office / DC / hub locations (not stores, not store codes, not the plant), shared to the stores
           by their area that month (CONTR %); FIN COST = all finance cost, shared the same way. Last year's pools are shared by this
           year's area of the same month (as the workbook). Other income / COGS booked off the stores is not in the store P&L.
  PSF = value / (store area x months), Rs per sq ft per month; ACH % = ACT / BGT; GR % = ACT / LY - 1; % TO SALES = value / -SALE.
Library: Retail Operations > HO > EBIDTA, one link per tab (ro_layout.py). Gate: reports.view; a scoped user sees their own stores
(head-office costs shared to them by area)."""
import contextvars
import copy
import time
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from . import hierfilter, sopchk

PAGE = "/ebidta"
API = "/api/v1/ebidta"
ACT = "V2RETAIL.PULSE.EBIDTA_GL_MONTH"
BGT = "V2RETAIL.PULSE.EBIDTA_BGT"
FY0 = 2026   # the FY finance's budget is loaded for (2026-27)
HEADS = ("01. SALE", "02.COGS", "04.OTR INCOME", "05.EXP", "10.FIN COST")
LINES = ("01. SALE", "02.COGS", "03.G.M.", "04.OTR INCOME", "05.EXP", "06.ST-EBITDA", "07.HO-COST", "08.DC-COST", "HUB-COST",
         "10.FIN COST", "09.CO-EBITDA")
POOL = {"07.HO-COST": "HO", "08.DC-COST": "DC", "HUB-COST": "HUB", "10.FIN COST": "FIN"}
_MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_P = contextvars.ContextVar("ebidta_period", default="")
_H = contextvars.ContextVar("ebidta_pick", default="")

if "ebidta" not in sopchk.HIER_PACKS:
    sopchk.HIER_PACKS = sopchk.HIER_PACKS + ("ebidta",)


# ---- periods: "M:2026-11", "Q:2026-27:Q3", "Y:2026-27" (YTD up to the latest month with sales)
def _add(m, k):
    y, mo = divmod(m.year * 12 + m.month - 1 + k, 12)
    return date(y, mo + 1, 1)


def _ml(m):
    return "%s-%02d" % (_MON[m.month - 1], m.year % 100)


def _fy_start(m):
    return date(m.year if m.month >= 4 else m.year - 1, 4, 1)


def _today_ist():
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


def _period(code, last):
    """(label, months, last-period months, LP label) of a period code; last = the latest month with sales."""
    f0 = date(FY0, 4, 1)
    kind, _, rest = (code or "").partition(":")
    if kind == "M":
        try:
            m = date(int(rest[:4]), int(rest[5:7]), 1)
        except ValueError:
            raise HTTPException(422, "Bad period.")
        if not f0 <= m <= last:
            raise HTTPException(404, "No data for that month.")
        return _ml(m), [m], [_add(m, -1)], "LM"
    if kind == "Q":
        try:
            q = int(rest.split(":")[1][1])
        except (IndexError, ValueError):
            raise HTTPException(422, "Bad period.")
        if not 1 <= q <= 4:
            raise HTTPException(422, "Bad period.")
        q0 = _add(f0, 3 * (q - 1))
        ms = [m for m in (q0, _add(q0, 1), _add(q0, 2)) if m <= last]
        if not ms:
            raise HTTPException(404, "No data for that quarter yet.")
        lab = "Q%d %s-%s" % (q, _ml(q0)[:3], _ml(_add(q0, 2)))
        return lab + ("" if len(ms) == 3 else " (TO %s)" % _ml(ms[-1])), ms, [_add(m, -3) for m in ms], "LQ"
    if kind == "Y":   # up to the last full month (the workbook's YTLM); the running month is its own pick
        cur = date(_today_ist().year, _today_ist().month, 1)
        end = last if last < cur else _add(last, -1)
        ms, m = [], f0
        while m <= end and m < _add(f0, 12):
            ms.append(m)
            m = _add(m, 1)
        return "YTD %s TO %s" % (_ml(ms[0]), _ml(ms[-1])), ms, [], "LP"
    raise HTTPException(422, "Bad period.")


def _periods(last):
    """The picker's list: months (newest first), quarters, YTD; default = the latest full month."""
    f0, out, m = date(FY0, 4, 1), [], last
    cur = date(_today_ist().year, _today_ist().month, 1)
    while m >= f0:
        out.append(["M:%s" % m.strftime("%Y-%m"), _ml(m) + (" (MONTH TO DATE)" if m >= cur else "")])
        m = _add(m, -1)
    for q in range(4, 0, -1):
        q0 = _add(f0, 3 * (q - 1))
        if q0 <= last:
            out.append(["Q:%d-%02d:Q%d" % (FY0, (FY0 + 1) % 100, q), "Q%d (%s-%s)" % (q, _ml(q0)[:3], _ml(_add(q0, 2)))])
    out.append(["Y:%d-%02d" % (FY0, (FY0 + 1) % 100), "YTD FY %d-%02d" % (FY0, (FY0 + 1) % 100)])
    dflt = "M:%s" % (last if last < cur else _add(last, -1)).strftime("%Y-%m")
    return out, dflt


# ---- columns
def _lbl(name, **k):
    return dict({"name": name, "fmt": "text"}, **k)


def _num(name, groups=(), dp=2, **k):
    return dict({"name": name, "fmt": "num", "dp": dp, "groups": list(groups)}, **k)


def _pct(name, groups=(), **k):
    return dict({"name": name, "fmt": "pct", "dp": 1, "groups": list(groups)}, **k)


MEAS = [  # (key, column): the measures of every sheet; {PER} / {LP} / {YT} filled per period
    ("BGT", _num("BGT", ["{PER}"])), ("ACT", _num("ACT (TOT-V)", ["{PER}"])), ("ACH", _pct("ACH %", ["{PER}"])),
    ("LP", _num("{LP}", ["{PER}"])), ("LY", _num("LYSM", ["{PER}"])), ("GR", _pct("LYSP GW %", ["{PER}"])),
    ("YB", _num("YTLM BGT", ["{YT}"])), ("YA", _num("YTLM ACT", ["{YT}"])), ("LYT", _num("L-YTLM", ["{YT}"])),
    ("YAVG", _num("YTLM AVG", ["{YT}"])), ("YGR", _pct("YTLM GW %", ["{YT}"])),
    ("BPSF", _num("BGT PSF", ["PSF (RS / SQ FT / MONTH)"])), ("APSF", _num("ACT PSF", ["PSF (RS / SQ FT / MONTH)"])),
    ("LPSF", _num("LYSM PSF", ["PSF (RS / SQ FT / MONTH)"])), ("YPSF", _num("YTLM PSF", ["PSF (RS / SQ FT / MONTH)"])),
    ("PCT", _pct("% TO SALES")), ("AREA", _num("AREA (L SQ FT)", dp=4)),
]
PLACES = ("TERRITORY", "ZONE", "CLUSTER", "ST_CD")   # hidden place columns of sheets with no place of their own (the pick goes in)

# key, sheet, title, kind, labels, rows, link title
SHEETS = [
    ("PNL", "P&L SUMMARY", "P&L SUMMARY  |  {PER}  |  click a P&L head for its GL groups, a number for the zones", "one",
     [_lbl("P&L HEAD")], 20, "EBIDTA - P&L summary (company)"),
    ("GRP", "GROUP GL", "GROUP GL WISE  |  {PER}  |  click a row for its GL accounts", "one",
     [_lbl("P&L HEAD"), _lbl("GROUP GL")], 200, "EBIDTA - Group GL wise"),
    ("GL", "GL ACCOUNT", "GL ACCOUNT WISE  |  {PER}  |  click a row for the GL at every location", "detail",
     [_lbl("P&L HEAD"), _lbl("GROUP GL"), _lbl("GL CD"), _lbl("GL NM")], 1000, "EBIDTA - GL account wise"),
    ("TERRITORY", "TERRITORY WISE", "TERRITORY WISE P&L  |  {PER}  |  click a row for its zones", "one",
     [_lbl("TERRITORY"), _lbl("TERRITORY NAME"), _lbl("P&L HEAD")], 50, "EBIDTA - Territory wise"),
    ("ZONE", "ZONE WISE", "ZONE WISE P&L  |  {PER}  |  click a row for its clusters", "one",
     [_lbl("TERRITORY"), _lbl("TERRITORY NAME"), _lbl("ZONE"), _lbl("ZONE NAME"), _lbl("P&L HEAD")], 400, "EBIDTA - Zone wise"),
    ("CLUSTER", "CLUSTER WISE", "CLUSTER WISE P&L  |  {PER}  |  click a row for its stores", "one",
     [_lbl("TERRITORY"), _lbl("TERRITORY NAME"), _lbl("ZONE"), _lbl("ZONE NAME"), _lbl("CLUSTER"), _lbl("CLUSTER NAME"), _lbl("P&L HEAD")], 2000, "EBIDTA - Cluster wise"),
    ("STORE", "STORE ONE-LINER", "STORE WISE P&L (STORE-ONR-LINER)  |  {PER}  |  click a row for the store's GLs", "one",
     [_lbl("TERRITORY"), _lbl("TERRITORY NAME"), _lbl("ZONE"), _lbl("ZONE NAME"), _lbl("CLUSTER"), _lbl("CLUSTER NAME"), _lbl("ST_CD"), _lbl("ST_NM"), _lbl("STATE"), _lbl("P&L HEAD")], 6000,
     "EBIDTA - Store one-liner"),
    ("STATE", "STATE WISE", "STATE WISE P&L  |  {PER}  |  click a row for its stores", "one",
     [_lbl("STATE"), _lbl("P&L HEAD")], 400, "EBIDTA - State wise"),
    ("GLW", "GL-WISE", "GL-WISE  |  every location x GL account  |  {PER}", "detail",
     [_lbl("LOC-CD"), _lbl("LOC-NM"), _lbl("LOC TYPE"), _lbl("P&L HEAD"), _lbl("GROUP-GL"), _lbl("GL CD"), _lbl("GL NM")], 45000,
     "EBIDTA - GL-wise (every location)"),
]
_OWN_PLACES = {"TERRITORY", "ZONE", "CLUSTER", "STORE"}   # sheets whose rows carry their own place


def _spec():
    sheets, idx = [], {}
    for key, sheet, title, kind, labs, rows, link in SHEETS:
        cols = [{"col": "C001", "name": "ROW", "fmt": "text", "omit": True, "groups": []}]
        for c in labs:
            cols.append(dict(c, groups=[]))
        if key not in _OWN_PLACES:
            cols += [{"name": p, "fmt": "text", "omit": True, "groups": []} for p in PLACES]
        cols += [dict(c) for _k, c in MEAS]
        for i, c in enumerate(cols):
            c["col"] = "C%03d" % (i + 1)
        names = [c["name"] for c in cols]
        idx[key] = {n: names.index(n) for n in names}
        sc = next((c["col"] for c in cols if c["name"] == "ST_CD" and not c.get("omit")), None)
        sheets.append({"key": key, "sheet": sheet, "title": title, "link_title": link, "kind": kind, "depth": 2, "store_col": sc,
                       "columns": cols, "rows": rows, "export": True, "nosub": True})
    by = {s["key"]: s for s in sheets}
    by["GLW"]["book"] = False   # ~25k rows: its own tab's Export (CSV) only, so Download Excel stays quick

    def go(sheet, mp, when=None):
        out = {"sheet": sheet, "map": {str(idx[sheet][t]): idx_src for t, idx_src in mp.items()}}
        if when:
            out["when"] = when
        return out
    i = idx
    by["PNL"]["click"] = {"row": go("ZONE", {"P&L HEAD": i["PNL"]["P&L HEAD"]}),
                          "cols": {str(i["PNL"]["P&L HEAD"]): go("GRP", {"P&L HEAD": i["PNL"]["P&L HEAD"]})}}
    by["GRP"]["click"] = {"row": go("GL", {"P&L HEAD": i["GRP"]["P&L HEAD"], "GROUP GL": i["GRP"]["GROUP GL"]})}
    by["GL"]["click"] = {"row": go("GLW", {"GL CD": i["GL"]["GL CD"]})}
    by["TERRITORY"]["click"] = {"row": go("ZONE", {"TERRITORY": i["TERRITORY"]["TERRITORY"], "P&L HEAD": i["TERRITORY"]["P&L HEAD"]})}
    by["ZONE"]["click"] = {"row": go("CLUSTER", {"ZONE": i["ZONE"]["ZONE"], "P&L HEAD": i["ZONE"]["P&L HEAD"]})}
    by["CLUSTER"]["click"] = {"row": go("STORE", {"CLUSTER": i["CLUSTER"]["CLUSTER"], "P&L HEAD": i["CLUSTER"]["P&L HEAD"]})}
    by["STATE"]["click"] = {"row": go("STORE", {"STATE": i["STATE"]["STATE"], "P&L HEAD": i["STATE"]["P&L HEAD"]})}
    by["STORE"]["click"] = {"row": go("GLW", {"LOC-CD": i["STORE"]["ST_CD"]})}
    return {"source": "SAP ACDOCA (PULSE.EBIDTA_GL_MONTH) + finance budget (PULSE.EBIDTA_BGT); Rs lakh", "loaded_at": "",
            "xlsx": True, "sheets": sheets}, idx


SPEC, IDX = _spec()


# ---- the numbers
# The workbook's own location types (GL-WISE ST_TYP, FY 2026-27): PNL_LOC_MAP has no type for some hubs / DCs and calls FRK-HUB a DC.
# DB04 / DU02 have no type in the workbook, so their expense goes to HO there (kept, for the same figures). PLANT = left out.
LOC_CLASS = {"DH24": "DC", "DH26": "DC", "DK04": "DC", "DW01": "DC", "DD03": None, "DB04": "HO", "DU02": "HO"}
LOC_CLASS.update(dict.fromkeys(("DB03", "DB05", "DH27", "DJ01", "DJ02", "DK02", "DK05", "DL01", "DM01", "DM02", "DM03", "DN01", "DN02",
                                "DO01", "DO02", "DP01", "DR01", "DU05", "DU06", "DU07", "DU08", "DW02", "DX01"), "HUB"))


def _cls(loc, st_typ):
    """A non-store location's cost pool: HO / DC / HUB, or None (a store code outside the list, the plant)."""
    if loc in LOC_CLASS:
        return LOC_CLASS[loc]
    t = str(st_typ or "").strip().upper()
    if t in ("STORE", "PLANT") or (len(loc) == 4 and loc[0] in "HU") or loc == "-":
        return None
    if t == "DC":
        return "DC"
    if t == "HUB":
        return "HUB"
    return "HO"


def _f(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


class Model:
    """One refresh of the data for FY0: store actuals by month x head (+ last FY), the cost pools by month x GL, the budget."""

    def __init__(self, act, pool, bgt, area, names):
        self.act, self.pool, self.bgt, self.area, self.names = act, pool, bgt, area, names
        self.stores = sorted({k[0] for k in bgt} | {k[0] for k in area})
        self.atot = {}
        for (s, m), a in area.items():
            self.atot[m] = self.atot.get(m, 0.0) + a

    def share(self, s, m):
        """The store's area share of month m (a month outside FY0: the same month of FY0)."""
        f0, mm = date(FY0, 4, 1), m
        while mm < f0:
            mm = _add(mm, 12)
        while mm >= _add(f0, 12):
            mm = _add(mm, -12)
        t = self.atot.get(mm)
        return self.area.get((s, mm), 0.0) / t if t else 0.0

    def lines(self, s, months, budget=False):
        """{line: lakh} of store s over months."""
        o = dict.fromkeys(LINES, 0.0)
        for m in months:
            if budget:
                b = self.bgt.get((s, m), {})
                g = lambda h: sum(v for (hh, _g), v in b.items() if hh == h)   # noqa: E731
                for h in ("01. SALE", "02.COGS", "04.OTR INCOME", "05.EXP", "07.HO-COST", "08.DC-COST", "HUB-COST"):
                    o[h] += g(h)
                continue
            a = self.act.get((s, m), {})
            for h in ("01. SALE", "02.COGS", "04.OTR INCOME", "05.EXP"):
                o[h] += a.get(h, 0.0)
            sh = self.share(s, m)
            if sh:
                for line, p in POOL.items():
                    o[line] += sh * self.pool_total(m, p)
        o["03.G.M."] = -(o["01. SALE"] + o["02.COGS"])
        o["06.ST-EBITDA"] = o["03.G.M."] - o["04.OTR INCOME"] - o["05.EXP"]
        o["09.CO-EBITDA"] = o["06.ST-EBITDA"] - o["07.HO-COST"] - o["08.DC-COST"] - o["HUB-COST"] - o["10.FIN COST"]
        return o

    def pool_total(self, m, p):
        return sum(v for (_g, _gl, _n), v in self.pool.get((m, p), {}).items())

    def area_of(self, stores, months):
        return sum(self.area.get((s, m), 0.0) for s in stores for m in months)


def _row_vals(v, nmy):
    """The measure columns from {BGT, ACT, LP, LY, YB, YA, LYT, AREA_P, AREA_Y, SALE} (None where there is no figure)."""
    q = lambda a, b: (a / b) if a is not None and b else None   # noqa: E731
    gr = lambda a, b: (a / b - 1) if a is not None and b else None   # noqa: E731
    r = lambda x: None if x is None else round(x, 6)   # noqa: E731
    ap, ay = v.get("AREA_P") or 0.0, v.get("AREA_Y") or 0.0
    out = {"BGT": r(v.get("BGT")), "ACT": r(v["ACT"]), "ACH": q(v["ACT"], v.get("BGT")), "LP": r(v.get("LP")), "LY": r(v.get("LY")),
           "GR": gr(v["ACT"], v.get("LY")), "YB": r(v.get("YB")), "YA": r(v.get("YA")), "LYT": r(v.get("LYT")),
           "YAVG": r(v["YA"] / nmy) if v.get("YA") is not None and nmy else None, "YGR": gr(v.get("YA"), v.get("LYT")),
           "BPSF": q(v.get("BGT"), ap), "APSF": q(v["ACT"], ap), "LPSF": q(v.get("LY"), ap), "YPSF": q(v.get("YA"), ay),
           "PCT": q(v["ACT"], -v["SALE"]) if v.get("SALE") else None, "AREA": r(ap / max(1, v.get("NM") or 1)) if ap else None}
    return [out[k] for k, _c in MEAS]


class EbidtaPack(sopchk.Pack):
    _VAR = {}

    def _routes(self):
        self.router.dependencies.append(Depends(_set_ctx))
        super()._routes()

    # ---- no report dates: the period picker instead (period.js, &p=)
    def _asof(self, d):
        return None

    def _dates(self, uid):
        return []

    def _stamp(self, uid=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, "stamp"))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        cur = date(_today_ist().year, _today_ist().month, 1)
        sql = ("select to_varchar(max(MTH), 'YYYY-MM-DD') M, to_varchar(max(REFRESHED_AT), 'DD-Mon-YYYY HH24:MI') R from %s"
               " where PNL_GROUP = '01. SALE' and MTH <= '%s'" % (ACT, cur.isoformat()))
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, None)
        r = dict(zip(names, raw[0])) if raw else {}
        if not r.get("M"):
            raise HTTPException(503, "The EBIDTA data has not been built yet.")
        out = (date.fromisoformat(r["M"]), r.get("R") or "")
        sopchk.Pack._MEM[("meta", self.code, "stamp")] = (time.time(), out)
        return out

    def _per(self):
        last, _ = self._stamp()
        plist, dflt = _periods(last)
        code = _P.get() or dflt
        lab, ms, lp, lpn = _period(code, last)
        return code, lab, ms, lp, lpn, plist

    def _meta(self, uid, d=None):
        last, loaded = self._stamp()
        try:
            _c, lab, *_r = self._per()
        except HTTPException:
            lab = ""
        return {"title": "%s — %s" % (self.tag, lab), "fname": lab}, loaded

    def _extra(self, ctx, d):
        code, lab, _ms, _lp, _lpn, plist = self._per()
        return {"periods": plist, "period": code, "period_label": lab}

    def sheet(self, key):
        base = super().sheet(key)
        code, lab, ms, lp, lpn, _pl = self._per()
        hit = EbidtaPack._VAR.get((key, code))
        if hit:
            return hit
        f0 = _fy_start(ms[0])
        fill = {"{PER}": lab, "{LP}": lpn, "{YT}": "YTLM %s TO %s" % (_ml(f0), _ml(ms[-1]))}
        s = copy.deepcopy(base)
        for k, v in fill.items():
            s["title"] = s["title"].replace(k, v)
        for c in s["columns"]:
            for k, v in fill.items():
                c["name"] = c["name"].replace(k, v)
                c["groups"] = [g.replace(k, v) for g in c["groups"]]
        if len(EbidtaPack._VAR) > 200:
            EbidtaPack._VAR.clear()
        EbidtaPack._VAR[(key, code)] = s
        return s

    # ---- Snowflake
    def _model(self, uid):
        stamp = self._stamp()[1]
        hit = sopchk.Pack._MEM.get(("model", self.code, stamp))
        if hit and time.time() - hit[0] < sopchk.CACHE_SECONDS:
            return hit[1]
        f0 = date(FY0, 4, 1)
        lo, hi = _add(f0, -12).isoformat(), _add(f0, 11).isoformat()
        heads = ", ".join("'%s'" % h for h in HEADS)
        _n, raw = self._run("act", "select to_varchar(MTH, 'YYYY-MM-DD'), LOC_CD, PNL_GROUP, sum(AMT) / 1e5 from %s where MTH between '%s' and '%s'"
                            " and PNL_GROUP in (%s) and regexp_like(LOC_CD, '^[HU][A-Z0-9]{3}$') group by 1, 2, 3" % (ACT, lo, hi, heads),
                            {}, [stamp, lo], 200000, uid)
        act = {}
        for m, loc, h, v in raw:
            act.setdefault((loc, date.fromisoformat(m)), {})[h] = _f(v)
        _n, raw = self._run("pool", "select to_varchar(MTH, 'YYYY-MM-DD'), LOC_CD, max(ST_TYP), PNL_GROUP, GROUP_GL, GL_ACCOUNT, max(GL_NAME),"
                            " sum(AMT) / 1e5 from %s where MTH between '%s' and '%s' and (PNL_GROUP = '10.FIN COST' or (PNL_GROUP = '05.EXP'"
                            " and not regexp_like(LOC_CD, '^[HU][A-Z0-9]{3}$'))) group by 1, 2, 4, 5, 6" % (ACT, lo, hi),
                            {}, [stamp, lo], 200000, uid)
        pool = {}
        for m, loc, typ, h, g, gl, gn, v in raw:
            p = "FIN" if h == "10.FIN COST" else _cls(str(loc), typ)
            if p:
                k = pool.setdefault((date.fromisoformat(m), p), {})
                k[(g, gl, gn)] = k.get((g, gl, gn), 0.0) + _f(v)
        _n, raw = self._run("bgt", "select to_varchar(MTH, 'YYYY-MM-DD'), LOC_CD, PNL_GROUP, GROUP_GL, sum(BGT_LAKH) from %s where FY = '%d-%02d'"
                            " group by 1, 2, 3, 4" % (BGT, FY0, (FY0 + 1) % 100), {}, [stamp, FY0], 200000, uid)
        bgt, area = {}, {}
        for m, loc, h, g, v in raw:
            k = (loc, date.fromisoformat(m))
            if h == "00.AREA":
                area[k] = area.get(k, 0.0) + _f(v)
            else:
                b = bgt.setdefault(k, {})
                b[(h, g)] = b.get((h, g), 0.0) + _f(v)
        _n, raw = self._run("names", "select LOC_CD, max(LOC_NAME), max(ST_TYP) from %s where MTH >= '%s' group by 1" % (ACT, lo),
                            {}, [stamp], 20000, uid)
        names = {r[0]: (r[1] or "", r[2] or "") for r in raw}
        mdl = Model(act, pool, bgt, area, names)
        sopchk.Pack._MEM[("model", self.code, stamp)] = (time.time(), mdl)
        return mdl

    def _gl(self, uid, sets):
        """{(loc, head, group, gl, name): {set: lakh}} at GL level for the period's month sets (all locations)."""
        stamp = self._stamp()[1]
        months = sorted({m for ms in sets.values() for m in ms})
        if not months:
            return {}
        sums = ", ".join("sum(iff(MTH in (%s), AMT, 0)) / 1e5 %s" % (", ".join("'%s'" % m.isoformat() for m in ms) or "null", k)
                         for k, ms in sets.items() if ms)
        keys = [k for k, ms in sets.items() if ms]
        heads = ", ".join("'%s'" % h for h in HEADS)
        sql = ("select LOC_CD, PNL_GROUP, GROUP_GL, GL_ACCOUNT, max(GL_NAME), %s from %s where MTH in (%s) and PNL_GROUP in (%s)"
               " group by 1, 2, 3, 4" % (sums, ACT, ", ".join("'%s'" % m.isoformat() for m in months), heads))
        _n, raw = self._run("gl", sql, {}, [stamp, [m.isoformat() for m in months]], 200000, uid)
        out = {}
        for r in raw:
            out[(r[0], r[1], r[2], r[3], r[4] or "")] = {k: _f(v) for k, v in zip(keys, r[5:])}
        return out

    def _heads(self, uid):
        """{territory / zone / cluster code: head name} from the store master (PULSE.OPSD_STORE), as the filter's lists show them."""
        _n, raw = self._run("heads", "select TERRITORY, TERRITORY_NAME, ZONE_LABEL, ZH, CLUSTER_CODE, CLUSTER_MANAGER from V2RETAIL.PULSE.OPSD_STORE",
                            {}, [int(time.time() // 3600)], 20000, uid)
        out = {}
        for r in raw:
            for code, name in ((r[0], r[1]), (r[2], r[3]), (r[4], r[5])):
                c, n = hierfilter._n(code), hierfilter._n(name)
                if c and n:
                    out.setdefault(c, n)
        return out

    def _stores(self, mdl, ctx):
        """(the stores of the request: the FY's list, the caller's scope, the pick; their hierarchy)."""
        allst, _ = hierfilter._all_stores()
        st = set(mdl.stores)
        if not (ctx.scope.all or not ctx.store_count):
            st &= {str(x).strip().upper() for x in (ctx.scope.sites or [])}
        pick = hierfilter.parse(_H.get())
        if pick:
            ps = hierfilter.picked_stores(pick, allst)
            st &= ps
        return sorted(st), allst, pick

    def _data(self, s, key, ctx, d=None):
        code, lab, ms, lp, lpn, _pl = self._per()
        mk = sopchk.json.dumps([self.code, key, code, _H.get(), ctx.scope.all, sorted(ctx.scope.sites or [])[:2000], self._stamp()[1]],
                               default=str)
        hit = sopchk.Pack._MEM.get(mk)
        if hit and time.time() - hit[0] < sopchk.CACHE_SECONDS:
            return hit[1]
        rows = self._build(key, ctx, ms, lp)
        if len(sopchk.Pack._MEM) > 80:
            sopchk.Pack._MEM.clear()
        sopchk.Pack._MEM[mk] = (time.time(), rows)
        return rows

    def _build(self, key, ctx, ms, lp):
        mdl = self._model(ctx.user_id)
        stores, allst, pick = self._stores(mdl, ctx)
        f0 = _fy_start(ms[0])
        yt = [m for m in (_add(f0, k) for k in range(12)) if m <= ms[-1]]
        sets = {"ACT": ms, "LP": lp, "LY": [_add(m, -12) for m in ms], "YA": yt, "LYT": [_add(m, -12) for m in yt]}
        nmy = len(yt)
        # place values for sheets without places of their own: the pick, so the page's filter keeps every row
        pv = {"TERRITORY": "", "ZONE": "", "CLUSTER": "", "ST_CD": ""}
        if pick:
            k, v = pick
            pv[{"T": "TERRITORY", "Z": "ZONE", "C": "CLUSTER", "P": "ST_CD"}[k]] = v
        cols = [c["name"] for c in SPEC["sheets"][[x["key"] for x in SPEC["sheets"]].index(key)]["columns"]]

        def mk(labels, vals):
            row = [None] * len(cols)
            for n, v in labels.items():
                row[IDX[key][n]] = v
            if key not in _OWN_PLACES:
                for n, v in pv.items():
                    row[IDX[key][n]] = v
            row[len(cols) - len(MEAS):] = _row_vals(vals, nmy)   # the measures are the last columns
            return row

        if key in ("PNL", "TERRITORY", "ZONE", "CLUSTER", "STORE", "STATE"):
            per = {}
            for s in stores:
                v = {k: mdl.lines(s, m) for k, m in sets.items()}
                v["BGT"], v["YB"] = mdl.lines(s, ms, True), mdl.lines(s, yt, True)
                per[s] = v

            def hier(s):
                a = allst.get(s) or {}
                return (a.get("territory") or "NOT IN HIERARCHY", a.get("zone") or "NOT IN HIERARCHY",
                        a.get("cluster") or "NOT IN HIERARCHY", a.get("state") or "NOT IN HIERARCHY")
            lvl = {"PNL": lambda s: (), "TERRITORY": lambda s: hier(s)[:1], "ZONE": lambda s: hier(s)[:2], "CLUSTER": lambda s: hier(s)[:3],
                   "STORE": lambda s: hier(s)[:3] + (s,), "STATE": lambda s: (hier(s)[3],)}[key]
            groups = {}
            for s in stores:
                groups.setdefault(lvl(s), []).append(s)
            heads = self._heads(ctx.user_id) if key in _OWN_PLACES else {}
            out = []
            for g in sorted(groups, key=lambda t: tuple("~" if x == "NOT IN HIERARCHY" else x for x in t)):
                ss = groups[g]
                agg = {k: dict.fromkeys(LINES, 0.0) for k in ("ACT", "LP", "LY", "YA", "LYT", "BGT", "YB")}
                for s in ss:
                    for k in agg:
                        for ln, x in per[s][k].items():
                            agg[k][ln] += x
                ap, ay = mdl.area_of(ss, ms), mdl.area_of(ss, yt)
                labs, hd = {}, heads
                if key == "TERRITORY":
                    labs = {"TERRITORY": g[0]}
                elif key == "ZONE":
                    labs = {"TERRITORY": g[0], "ZONE": g[1]}
                elif key == "CLUSTER":
                    labs = {"TERRITORY": g[0], "ZONE": g[1], "CLUSTER": g[2]}
                elif key == "STORE":
                    a = allst.get(g[3]) or {}
                    labs = {"TERRITORY": g[0], "ZONE": g[1], "CLUSTER": g[2], "ST_CD": g[3],
                            "ST_NM": a.get("name") or mdl.names.get(g[3], ("",))[0], "STATE": a.get("state") or ""}
                elif key == "STATE":
                    labs = {"STATE": g[0] or "NOT IN HIERARCHY"}
                for lv in ("TERRITORY", "ZONE", "CLUSTER"):
                    if lv in labs:
                        labs[lv + " NAME"] = hd.get(labs[lv], "")
                for ln in LINES:
                    vals = {k: agg[k][ln] for k in agg}
                    if key != "PNL" and not any(abs(x) > 1e-9 for x in vals.values()):
                        continue
                    if not lp:
                        vals["LP"] = None
                    if ln == "10.FIN COST":
                        vals["BGT"] = vals["YB"] = None
                    vals.update(AREA_P=ap, AREA_Y=ay, SALE=agg["ACT"]["01. SALE"], NM=len(ms))
                    out.append(mk(dict(labs, **{"P&L HEAD": ln}), vals))
            return out

        # GL level: the stores' own GLs + the pools shared to them, budget at group level (GROUP GL)
        gl = self._gl(ctx.user_id, sets)
        sset = set(stores)
        rows = {}   # (head, group, gl, name) -> {set: lakh}

        def add(k, d):
            t = rows.setdefault(k, {})
            for kk, v in d.items():
                t[kk] = t.get(kk, 0.0) + v
        if key == "GLW":
            out = []
            for (loc, h, g, a, n), d in sorted(gl.items()):
                if not any(abs(x) > 1e-9 for x in d.values()):
                    continue
                if pick or not (ctx.scope.all or not ctx.store_count):
                    if loc not in sset:
                        continue
                nm, typ = mdl.names.get(loc, ("", ""))
                kind = "STORE" if loc in mdl.stores else (_cls(loc, typ) or ("STORE (NOT LISTED)" if loc[:1] in ("H", "U") else "OTHER"))
                vals = {"ACT": d.get("ACT", 0.0), "LP": d.get("LP") if lp else None, "LY": d.get("LY"), "YA": d.get("YA"), "LYT": d.get("LYT"),
                        "AREA_P": mdl.area_of([loc], ms), "AREA_Y": mdl.area_of([loc], yt), "NM": len(ms)}
                out.append(mk({"LOC-CD": loc, "LOC-NM": nm, "LOC TYPE": kind, "P&L HEAD": h, "GROUP-GL": g, "GL CD": a, "GL NM": n}, vals))
            return out
        for (loc, h, g, a, n), d in gl.items():
            if loc in sset and h != "10.FIN COST":
                add((h, g, a, n), d)
        for k, msx in sets.items():   # pools: each month's pool GLs x the stores' share of that month
            for m in msx:
                sh = sum(mdl.share(s, m) for s in stores)
                if not sh:
                    continue
                for line, p in POOL.items():
                    for (g, a, n), v in mdl.pool.get((m, p), {}).items():
                        add((line, g, a, n), {k: sh * v})
        sale = sum(d.get("ACT", 0.0) for (h, _g, _a, _n), d in rows.items() if h == "01. SALE")
        ap, ay = mdl.area_of(stores, ms), mdl.area_of(stores, yt)
        if key == "GL":
            out = []
            for (h, g, a, n), d in sorted(rows.items(), key=lambda x: (LINES.index(x[0][0]), x[0][1], x[0][2])):
                if not any(abs(x) > 1e-9 for x in d.values()):
                    continue
                vals = dict(d, AREA_P=ap, AREA_Y=ay, SALE=sale, NM=len(ms))
                vals.setdefault("ACT", 0.0)
                if not lp:
                    vals["LP"] = None
                out.append(mk({"P&L HEAD": h, "GROUP GL": g, "GL CD": a, "GL NM": n}, vals))
            return out
        # GRP: group GL level with the budget
        grp = {}
        for (h, g, _a, _n), d in rows.items():
            t = grp.setdefault((h, g), {})
            for kk, v in d.items():
                t[kk] = t.get(kk, 0.0) + v
        for s in stores:
            for k, msx in (("BGT", ms), ("YB", yt)):
                for m in msx:
                    for (h, g), v in mdl.bgt.get((s, m), {}).items():
                        if h in LINES:
                            t = grp.setdefault((h, g), {})
                            t[k] = t.get(k, 0.0) + v
        out = []
        for (h, g), d in sorted(grp.items(), key=lambda x: (LINES.index(x[0][0]), x[0][1])):
            if not any(abs(x) > 1e-9 for x in d.values()):
                continue
            vals = dict(d, AREA_P=ap, AREA_Y=ay, SALE=sale, NM=len(ms))
            vals.setdefault("ACT", 0.0)
            if not lp:
                vals["LP"] = None
            out.append(mk({"P&L HEAD": h, "GROUP GL": g}, vals))
        return out


async def _set_ctx(p: str = "", h: str = ""):   # async: runs in the request's own context, which the sheet routes then read
    _P.set((p or "").strip()[:20])
    _H.set((h or "").strip()[:45])


try:
    EBIDTA = EbidtaPack("ebidta", API, PAGE, SPEC, {"": "/HO/EBIDTA"}, [], "EBIDTA")
    router = EBIDTA.router
except FileNotFoundError:
    EBIDTA, router = None, APIRouter()


def seed(cur):
    if EBIDTA:
        EBIDTA.seed(cur)
