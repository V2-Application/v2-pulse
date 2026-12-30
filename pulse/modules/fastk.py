"""MR-ST-MJ-FA-STK-REPORT (29-Dec-2026, V64150: the Excel MR-ST-MJ-FA-STK-REPORT-<date>.xlsb "in V2Pulse in Planning > FA, all datas are
available in Snowflake, one detailed and one one-liner report"): fixed-asset (FA / FA_CO) stock of every store by SLOC, day opening vs
day closing vs MBQ. One page /fa-stk-report, a tab per sheet of the workbook, the Excel's own columns, live from Snowflake.

  SUMMARY       site type x SLOC description, in pcs / Rs: feeds the ONE LINER dashboard (?view=oneliner)
  00-ST-ALL-SLOC   store x SLOC                                     quantities in thousands, values in lakh (as the Excel)
  01-ST-MJ-VERTICAL store x MAJ_CAT x SLOC                          quantities in thousands, values in lakh (as the Excel)
  02-ST-REF-ART    store x MC x reference article x SLOC            pcs / Rs (its TOTAL row in thousands / lakh, as the Excel)
  02-ST-ART-VERT   store x article x SLOC                           pcs / Rs (its TOTAL row in thousands / lakh, as the Excel)

DATA (read only; nothing is built or scheduled here):
  stock   V2RETAIL.BRONZE.MIS_VERT_INV_ART, SEG NT, DIV FA / FA_CO, one AS_OF_DATE (the scheduler adds yesterday every morning)
  stores  V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER; stores with ST_STAT IN-ACT are left out, as in the Excel
  article V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP: MC, SSN, REF-ART, vendor, descriptions (REF-DESC = the reference article's own)
  MBQ     V2RETAIL.BRONZE.BUDGET_STORE_NT_BGT_ST_MBQ by store + reference article (the current upload; it keeps no history)

RULES decoded from the workbook's formulas:
  MAP = max(value, 0) / max(qty, 0), 0 when it cannot be worked out. AS PER FI = the AS PER MM value.
  MBQ (P) = the store's MBQ of the reference article, on EVERY SLOC row of it except SLOC 13 (0). SH/EX = DAY-CL STK_Q - MBQ.
  So the Excel's MBQ total counts one MBQ once per SLOC. The columns under MBQ COUNTED ONCE put it on one row only (the first SLOC
  that is not 13), so they add up at any level and under any filter: the one-liner's cards use these.
  The Excel's 02-ST-REF-ART total also counts stock more than once (blank / repeated REF-ART rows); here each stock row counts once.
  VND on 02-ST-REF-ART = the vendor of the row's own articles, MIX VENDOR when they have several (the Excel picks one of them)."""
import time

from fastapi import APIRouter, HTTPException

from . import sopchk
from .itrk import _c, _number

PAGE = "/fa-stk-report"
API = "/api/v1/fa-stk-report"
NAVY, WHITE = "#1F4E78", "#FFFFFF"
STOCK = "V2RETAIL.BRONZE.MIS_VERT_INV_ART"
LOG = "V2RETAIL.BRONZE.MIS_VERT_INV_ART_LOG"
STORES = "V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER"
ARTS = "V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP"
MBQ = "V2RETAIL.BRONZE.BUDGET_STORE_NT_BGT_ST_MBQ"
ONCE = "MBQ COUNTED ONCE"
SHEX = [["lt", 0, "bad"], ["gt", 0, "warn"]]
# the workbook's Sheet2 list; a SLOC that is not here shows its own code
SLOCS = {"1": "DISP-AREA", "2": "ST-RECV", "3": "SH/EX", "4": "CUST-RETURN", "5": "ST-GRT", "6": "C-ART", "7": "OLD-SEST", "8": "NA",
         "9": "DAMAGE", "13": "NEW-SEST", "14": "INSTALLED-GANDOLA", "31": "NWM-PRD", "32": "ST-GRT", "33": "SEST LOCATION",
         "35": "SEASONAL", "36": "ST-GRT-NT", "41": "FA CONSUMABLE", "42": "OLD GRT", "44": "SEST LOCATION", "99": "ST-TO-DC",
         "V01": "ST-RECV", "V02": "ST-MSA"}


def _h(name, fmt="text", group=None, cw=None, al=None, **kw):
    return _c(name, fmt, [group] if group else [], bg=NAVY, cw=cw, al=al, **dict({"fg": WHITE}, **kw))


# ---------------------------------------------------------------- columns: (heading, column of the row query, width, alignment)
_ST = [("ST CD", "ST_CD", 65, "c"), ("ST NM", "ST_NM", 170, None), ("ST-OP DT", "OP_DT", 95, "c"), ("ST STATUS", "ST_STAT", 75, "c"),
       ("SITE TYPE", "SITE", 75, "c")]
_MJ = [("SEG", "SEG", 50, "c"), ("DIV", "DIV", 65, "c"), ("SUB DIV", "SUB_DIV", 150, None), ("MAJ_CAT", "MJ", 160, None)]
_MC = [("MC-CD", "MC", 90, "c"), ("MC-DESC", "MC_DESC", 160, None), ("SSN", "SSN", 60, "c")]
_REF = [("REF-ART", "REF", 100, "c"), ("REF-DESC", "REF_DESC", 200, None)]
_ART = [("ART", "ART", 100, "c"), ("ART-DESC", "ART_DESC", 220, None)]
_VND = [("VND CD", "VND", 75, "c"), ("VND NM", "VND_NM", 200, None)]
_RVND = [("VND CD", "RVND", 75, "c"), ("VND NM", "RVND_NM", 200, None)]   # 02-ST-REF-ART: the vendor of the row's articles, MIX VENDOR when several
_SL = [("SLOC", "SL", 90, "c"), ("S.LOC DESC", "SL_DESC", 130, None)]
# key -> text columns, the Excel's units (thousands / lakh or pcs / Rs), DAY OP MAP shown, MBQ worked out
LAYOUT = {"ALLSLOC": (_ST + _SL, True, True, True), "MJ": (_ST + _MJ + _SL, True, True, True),
          "REFART": (_ST + _MJ + _MC + _REF + _RVND + _SL, False, False, True),
          "ARTVERT": (_ST + _MJ + _MC + _ART + _REF + _VND + _SL, False, False, False)}


def _measures(key):
    """[(heading, band, value over the row query's sums, format extras, total)] in the Excel's order. total: "sum", "map" or None."""
    _t, kl, opmap, mbq = LAYOUT[key]
    q, v = ("/1000", "/100000") if kl else ("", "")
    m = [("DAY-OP STK_Q", "D-2-Q", "OP_Q" + q, "sum"),
         ("MBQ (P)", None, ("MBQ" + q) if mbq else "NULL", "sum" if mbq else None),
         ("DAY-CL STK_Q", "D-1-Q", "CL_Q" + q, "sum")]
    if opmap:
        m.append(("DAY OP MAP", None, _map("OP"), "map"))
    m += [("DAY CL MAP", None, _map("CL"), "map"),
          ("DAY-OP STK_V AS PER MM", "D-2-V", "OP_V" + v, "sum"), ("DAY-CL STK_V AS PER MM", "D-1-V", "CL_V" + v, "sum"),
          ("DAY-OP STK_V AS PER FI", "D-2-V", "OP_V" + v, "sum"), ("DAY-CL STK_V AS PER FI", "D-1-V", "CL_V" + v, "sum"),
          ("NEG_CL STK_Q", "D-1-Q (ONLY-NEGETIVE STK)", "NEG_Q" + q, "sum"), ("NEG_CL STK_V", "D-1-V (ONLY-NEGETIVE STK)", "NEG_V" + v, "sum"),
          ("SH/EX", None, "(CL_Q - MBQ)" + q if mbq else "0", None)]
    if mbq:
        m += [("MBQ", ONCE, "MBQ1" + q, "sum"), ("SH/EX", ONCE, "(CL_Q - MBQ1)" + q, "sum")]
    return m


def _map(p):
    return "COALESCE(GREATEST({0}_V, 0) / NULLIF(GREATEST({0}_Q, 0), 0), 0)".format(p)


def _cols(key):
    txt, kl, _o, _m = LAYOUT[key]
    cols = [_h("S.NO.", cw=60, al="c")] + [_h(n, cw=w, al=a) for n, _x, w, a in txt]
    for name, band, _x, tot in _measures(key):
        kw = {"rules": SHEX} if name == "SH/EX" else {}
        if tot == "sum":
            kw["sum"] = True
        else:
            kw["nosum"] = True
        cols.append(_h(name, "num", band, cw=105, dp=2 if tot == "map" or not kl else 3, **kw))
    cols = _number(cols)
    at = {(c["name"], (c["groups"] or [None])[0]): c["col"] for c in cols}
    for c in cols:   # a MAP is worked out again from the rows' summed value and quantity
        if c["name"] in ("DAY OP MAP", "DAY CL MAP"):
            p, d = ("DAY-OP", "D-2") if "OP" in c["name"] else ("DAY-CL", "D-1")
            c.pop("nosum")
            c["calc"] = "max(%s, 0) * %d / max(%s, 0)" % (at[(p + " STK_V AS PER MM", d + "-V")], 100 if kl else 1, at[(p + " STK_Q", d + "-Q")])
    return cols


# ---------------------------------------------------------------- the row queries
def _case_sloc():
    return "DECODE(SL, %s, SL)" % ", ".join("'%s', '%s'" % kv for kv in SLOCS.items())


_KEYS = {"ALLSLOC": [], "MJ": ["SEG", "DIV", "SUB_DIV", "MJ"],
         "REFART": ["SEG", "DIV", "SUB_DIV", "MJ", "MC", "MC_DESC", "SSN", "REF", "REF_DESC"]}
_STK = ["ST_CD", "ST_NM", "OP_DT", "ST_STAT", "SITE"]
_SUMS = ", ".join("SUM(%s) AS %s" % (c, c) for c in ("OP_Q", "CL_Q", "OP_V", "CL_V", "NEG_Q", "NEG_V"))


def _day(d):
    """d is checked by _asof (YYYY-MM-DD); none = the last day the scheduler loaded."""
    return "'%s'::date" % d if d else "(SELECT MAX(AS_OF_DATE) FROM %s)" % LOG


def _drop(arts):
    return " AND LTRIM(TRIM(ART), '0') NOT IN (%s)" % ", ".join("'%s'" % a for a in arts) if arts else ""


def _base(d, divs, drop=()):
    """divs = the report's divisions, e.g. ("FA", "FA_CO"); drop = articles its workbook leaves out. a = one row per store + article + SLOC, with its names (02-ST-ART-VERT)."""
    z = "NULLIF(LTRIM(TRIM(%s), '0'), '')"
    return f"""
p AS (
  SELECT {z % 'ARTICLE_NUMBER'} AS ART, ARTICLE_DESCRIPTION AS ART_DESC, {z % 'REF_ART'} AS REF, {z % 'VENDOR_CODE'} AS VND,
         VENDOR_NAME AS VND_NM, {z % 'MERCHANDISE_CATEGORY_CODE'} AS MC, MERCHANDISE_CATEGORY_DESCRIPTION AS MC_DESC, SSN
  FROM {ARTS} QUALIFY ROW_NUMBER() OVER (PARTITION BY ART ORDER BY ART_DESC) = 1),
s AS (
  SELECT TRIM(ST_CD) AS ST_CD, TRIM(ST_NM) AS ST_NM, TO_VARCHAR(ST_OP_DT, 'DD-Mon-YYYY') AS OP_DT, TRIM(ST_STAT) AS ST_STAT, TRIM(ST_TYP) AS SITE
  FROM {STORES} QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY ST_STAT) = 1),
v AS (
  SELECT ST_CD, SEG, DIV, SUB_DIV, MJ, {z % 'ART'} AS ART, COALESCE(TO_VARCHAR(TRY_TO_NUMBER(SLOC)), SLOC) AS SL,
         COALESCE(SUM(OP_Q), 0) AS OP_Q, COALESCE(SUM(CL_Q), 0) AS CL_Q, COALESCE(SUM(OP_V), 0) AS OP_V, COALESCE(SUM(CL_V), 0) AS CL_V,
         COALESCE(SUM(NEG_Q), 0) AS NEG_Q, COALESCE(SUM(NEG_V), 0) AS NEG_V
  FROM {STOCK} WHERE AS_OF_DATE = {_day(d)} AND SEG = 'NT' AND DIV IN ({", ".join("'%s'" % x for x in divs)}){_drop(drop)} GROUP BY 1, 2, 3, 4, 5, 6, 7),
a AS (
  SELECT v.*, {_case_sloc()} AS SL_DESC, COALESCE(s.ST_NM, 'NA') AS ST_NM, COALESCE(s.OP_DT, 'NA') AS OP_DT,
         COALESCE(s.ST_STAT, 'NA') AS ST_STAT, COALESCE(s.SITE, 'NA') AS SITE, p.ART_DESC, p.REF, COALESCE(r.ART_DESC, 'NA') AS REF_DESC,
         p.VND, COALESCE(NULLIF(TRIM(p.VND_NM), ''), 'NA') AS VND_NM, p.MC, p.MC_DESC, p.SSN
  FROM v LEFT JOIN s ON s.ST_CD = v.ST_CD LEFT JOIN p ON p.ART = v.ART LEFT JOIN p r ON r.ART = p.REF
  WHERE COALESCE(s.ST_STAT, '') <> 'IN-ACT')"""


def _rows(key, d, divs, drop=()):
    """WITH ... giving g: the tab's rows with their sums, MBQ (the Excel's, on every SLOC but 13) and MBQ1 (counted once)."""
    if key == "ARTVERT":
        return _base(d, divs, drop) + ", g AS (SELECT a.*, 0 AS MBQ, 0 AS MBQ1 FROM a)"
    ref = _STK + _KEYS["REFART"] + ["SL", "SL_DESC"]
    sql = _base(d, divs, drop) + f""",
m AS (SELECT TRIM("ST-CD") AS ST_CD, TO_VARCHAR("ART-CD"::NUMBER(18, 0)) AS REF, SUM(ST_MBQ) AS Q FROM {MBQ} WHERE "ART-CD" IS NOT NULL GROUP BY 1, 2),
f0 AS (SELECT {", ".join(ref)}, {_SUMS}, IFF(COUNT(DISTINCT COALESCE(VND, '')) > 1, 'MIX', ANY_VALUE(VND)) AS RVND,
              IFF(COUNT(DISTINCT COALESCE(VND, '')) > 1, 'MIX VENDOR', ANY_VALUE(VND_NM)) AS RVND_NM FROM a GROUP BY {", ".join(ref)}),
f AS (
  SELECT f0.*, IFF(f0.SL = '13', 0, COALESCE(m.Q, 0)) AS MBQ,
         IFF(ROW_NUMBER() OVER (PARTITION BY f0.ST_CD, f0.REF ORDER BY IFF(f0.SL = '13', 1, 0), TRY_TO_NUMBER(f0.SL) NULLS LAST, f0.SL, f0.MC, f0.MJ, f0.SSN) = 1,
             IFF(f0.SL = '13', 0, COALESCE(m.Q, 0)), 0) AS MBQ1
  FROM f0 LEFT JOIN m ON m.ST_CD = f0.ST_CD AND m.REF = f0.REF)"""
    if key == "REFART":
        return sql + ", g AS (SELECT * FROM f)"
    by = _STK + _KEYS[key] + ["SL", "SL_DESC"]
    return sql + ", g AS (SELECT %s, %s, SUM(MBQ) AS MBQ, SUM(MBQ1) AS MBQ1 FROM f GROUP BY %s)" % (", ".join(by), _SUMS, ", ".join(by))


def _sheet_sql(key, d, divs=("FA", "FA_CO"), drop=()):
    """The Pack's subquery ROW_NO, C001.. of a tab. The big tabs' figures are text (the Pack sorts and filters them as text / number)
    and carry the TOTAL row; the small tab's TOTAL is added in _data, over the user's own stores."""
    txt, kl, _o, _m = LAYOUT[key]
    big = key != "ALLSLOC"
    num = (lambda x: "TO_VARCHAR(ROUND(%s, 5)::DOUBLE)" % x) if big else (lambda x: "ROUND(%s, 5)::DOUBLE" % x)
    ms = _measures(key)
    names = ["C%03d" % (i + 2) for i in range(len(txt) + len(ms))]
    ex = ["NULLIF(TRIM(%s), '')" % x for _n, x, _w, _a in txt] + ["NULL::VARCHAR" if x == "NULL" else num(x) for _n, _b, x, _t in ms]
    order = ", ".join(["ST_CD"] + [k for k in ("DIV", "SUB_DIV", "MJ", "MC", "REF", "ART", "VND", "SSN") if k in [x for _n, x, _w, _a in txt]] +
                      ["TRY_TO_NUMBER(SL) NULLS LAST", "SL"])
    q = ("SELECT ROW_NO, TO_VARCHAR(ROW_NO) AS C001, %s FROM (SELECT g.*, ROW_NUMBER() OVER (ORDER BY %s) AS ROW_NO FROM g)"
         % (", ".join("%s AS %s" % z for z in zip(ex, names)), order))
    if big:
        sums = "SELECT SUM(OP_Q) OP_Q, SUM(CL_Q) CL_Q, SUM(OP_V) OP_V, SUM(CL_V) CL_V, SUM(NEG_Q) NEG_Q, SUM(NEG_V) NEG_V, SUM(MBQ) MBQ, SUM(MBQ1) MBQ1 FROM g"
        tot = ["NULL"] * len(txt)
        for _n, band, x, t in ms:
            if t is None:
                tot.append("NULL")
                continue
            if t == "sum" and not kl:   # the Excel's totals of the pcs / Rs tabs are in thousands / lakh
                x = "(%s)/%s" % (x, "100000" if "_V" in x else "1000")
            tot.append(num(x))
        q += " UNION ALL SELECT 0, 'TOTAL', %s FROM (%s)" % (", ".join(tot), sums)
    return "(WITH %s %s) fa" % (_rows(key, d, divs, drop), q)


# ---------------------------------------------------------------- SUMMARY (one liner): added up from 00-ST-ALL-SLOC, in pcs / Rs
_SUM = [("DAY-OP STK QTY", ("DAY-OP STK_Q", "D-2-Q"), 1000, "Day opening stock · Qty"),
        ("DAY-CL STK QTY", ("DAY-CL STK_Q", "D-1-Q"), 1000, "Day closing stock · Qty"),
        ("MBQ QTY", ("MBQ", ONCE), 1000, "MBQ (counted once) · Qty"),
        ("SH/EX QTY", ("SH/EX", ONCE), 1000, "SH/EX vs MBQ · Qty"),
        ("DAY-OP STK VALUE", ("DAY-OP STK_V AS PER MM", "D-2-V"), 100000, "Day opening stock · Rs"),
        ("DAY-CL STK VALUE", ("DAY-CL STK_V AS PER MM", "D-1-V"), 100000, "Day closing stock · Rs"),
        ("NEG CL STK QTY", ("NEG_CL STK_Q", "D-1-Q (ONLY-NEGETIVE STK)"), 1000, "Negative closing stock · Qty"),
        ("NEG CL STK VALUE", ("NEG_CL STK_V", "D-1-V (ONLY-NEGETIVE STK)"), 100000, "Negative closing stock · Rs")]


def _sum_cols():
    cols = [_h("S.NO.", cw=60, al="c"), _h("SITE TYPE", cw=110), _h("S.LOC DESC", cw=170)]
    cols += [_h(n, "num", cw=130, dp=0, tile=t, sum=True, **({"rules": SHEX} if n == "SH/EX QTY" else {})) for n, _k, _x, t in _SUM]
    cols.append(_h("DAY CL MAP", "num", cw=100, dp=2, calc="max(C009, 0) / max(C005, 0)"))
    return _number(cols)


NAME = "MR-ST-MJ-FA-STK-REPORT"


def _sheet(key, sheet, title, rows, **kw):
    return dict({"key": key, "sheet": sheet, "kind": "detail", "title": title, "table": "", "depth": 2, "store_col": "C002", "rows": rows,
                 "export": True, "nolink": True, "columns": _cols(key)}, **kw)


def spec(name, fam, divs, sizes):
    """The Pack spec of one of these workbooks: fam = "FA" / "CO" in the titles, sizes = about how many rows the three big tabs have."""
    return {
        "source": "Stock BRONZE.MIS_VERT_INV_ART (NT, %s), store and product masters, MBQ BRONZE.BUDGET_STORE_NT_BGT_ST_MBQ via Snowflake, live" % " / ".join(divs),
        "loaded_at": "",
        "sheets": [
            {"key": "SUMMARY", "sheet": "SUMMARY", "kind": "one", "link_title": name + " - ONE LINER", "link_q": "detail=ALLSLOC&view=oneliner",
             "title": fam + " stock by site type and SLOC - day opening, day closing, MBQ, short / excess (qty in pcs, value in Rs)", "table": "",
             "depth": 1, "store_col": None, "rows": 100, "export": True, "nosub": True, "columns": _sum_cols()},
            # rows > sopchk.BIG: paged, searched and filtered in Snowflake
            _sheet("ALLSLOC", "00-ST-ALL-SLOC", fam + " stock store x SLOC (qty in thousands, value in lakh)", 5000, sub=True, nolink=False,
                   link_title=name),
            _sheet("MJ", "01-ST-MJ-VERTICAL", fam + " stock store x MAJ_CAT x SLOC (qty in thousands, value in lakh)", sizes[0]),
            _sheet("REFART", "02-ST-REF-ART", fam + " stock store x reference article x SLOC (pcs / Rs; TOTAL and SUB TOTAL in thousands / lakh)", sizes[1]),
            _sheet("ARTVERT", "02-ST-ART-VERT", fam + " stock store x article x SLOC (pcs / Rs; TOTAL and SUB TOTAL in thousands / lakh)", sizes[2]),
        ],
    }


SPEC = spec(NAME, "FA", ("FA", "FA_CO"), (68000, 90000, 105000))


class FaPack(sopchk.Pack):
    """sopchk.Pack over live queries (no PULSE tables), with the feed's days in the date picker."""
    divs, drop_arts = ("FA", "FA_CO"), ()   # costk.py (CO) has its own

    def _asof(self, d):
        d = (d or "").strip()
        if not d:
            return None
        try:
            return time.strftime("%Y-%m-%d", time.strptime(d, "%Y-%m-%d"))   # goes into the SQL text: only ever a real date
        except ValueError:
            raise HTTPException(422, "Bad date.")

    def _dates(self, uid):
        _n, raw = self._run("dates", "select distinct to_varchar(AS_OF_DATE, 'YYYY-MM-DD') D from %s order by 1 desc" % LOG, {},
                            [int(time.time() // sopchk.META_SECONDS)], 1000, uid)
        return [r[0] for r in raw]

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, d))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(AS_OF_DATE, 'DD-Mon-YYYY') TD, to_varchar(BUILT_AT, 'DD-Mon-YYYY HH24:MI') BUILT from %s"
               " where AS_OF_DATE = %s order by BUILT_AT desc limit 1" % (LOG, _day(d)))
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS), d or ""], 1, uid)
        if not raw:
            raise HTTPException(404 if d else 503, "No stock for that date." if d else "The stock feed has not been loaded yet.")
        r = dict(zip(names, raw[0]))
        out = ({"title": "%s · closing stock of %s" % (self.tag, r["TD"]), "td": r["TD"]}, "%s (built %s)" % (r["TD"], r["BUILT"]))
        sopchk.Pack._MEM[("meta", self.code, d)] = (time.time(), out)
        return out

    def _scope(self, s, ctx, binds, d=None, totals=False):
        where, key = super()._scope(s, ctx, binds, None, totals)   # the date is inside _src, there is no AS_OF column
        return where, key + ([d] if d else [])

    def _src(self, s, d):
        return _sheet_sql(s["key"], d, self.divs, self.drop_arts)

    def _data(self, s, key, ctx, d=None):
        """The small tabs: the TOTAL row over the rows this user may see; SUMMARY added up from the same 00-ST-ALL-SLOC rows."""
        if key == "SUMMARY":
            body = _summary(self.by_key["ALLSLOC"], super()._data(self.by_key["ALLSLOC"], "ALLSLOC", ctx, d))
        else:
            body = [[i + 1] + list(r[1:]) for i, r in enumerate(super()._data(s, key, ctx, d))]
        if not body:
            return []
        return [["TOTAL"] + sopchk._subtotal(s, body)[1:]] + body

    def _sql_page(self, s, key, ctx, q, flt, offset, srt=None, d=None, pick=None):
        """A big tab's page + the Excel's SUBTOTAL row (row 9) over the filtered rows, on the first page."""
        rows, total, note = super()._sql_page(s, key, ctx, q, flt, offset, srt, d, pick)
        if srt:   # sorted: the TOTAL row is not left among the figures, the SUB TOTAL on top says the same
            rows = [r for r in rows if not sopchk._is_total(r)]
        if rows and not offset and (q.strip() or flt or srt or not _is_all(ctx)):
            rows = [r for r in rows if not sopchk._is_total(r)]
            binds = {}
            where, parts = self._where(s, ctx, q, flt, binds, d=d)
            sc = [c for c in s["columns"] if c.get("sum")]
            names, raw = self._run(key, "select %s from %s where %s" % (
                ", ".join("sum(try_to_double(%s)) %s" % (c["col"], c["col"]) for c in sc), self._src(s, d), " and ".join(where + ["ROW_NO > 0"])),
                binds, [key, "subtotal"] + parts, 1, ctx.user_id)
            one = dict(zip(names, raw[0])) if raw else {}
            sub = ["SUB TOTAL"] + [None] * (len(s["columns"]) - 1)
            vals = {c["col"]: float(one.get(c["col"]) or 0) for c in sc}
            kl = LAYOUT[key][1]
            for i, c in enumerate(s["columns"]):
                if c.get("sum"):
                    sub[i] = vals[c["col"]] / (1 if kl else 100000 if "STK_V" in c["name"] else 1000)
                elif c.get("calc"):
                    sub[i] = sopchk._calc(c["calc"], vals)
            rows = [sub] + rows
        return rows, total, note


def _is_all(ctx):
    return ctx.scope.all or not ctx.store_count


def _summary(src, rows):
    at = {(c["name"], (c["groups"] or [None])[0]): i for i, c in enumerate(src["columns"])}
    site, sl, desc = at[("SITE TYPE", None)], at[("SLOC", None)], at[("S.LOC DESC", None)]
    by = {}
    for r in rows:
        g = by.setdefault((r[site], r[desc]), {"sl": [], "v": [0.0] * len(_SUM)})
        g["sl"].append((0, int(r[sl]), "") if str(r[sl]).isdigit() else (1, 0, str(r[sl])))
        for n, (_n, k, x, _t) in enumerate(_SUM):
            g["v"][n] += float(r[at[k]] or 0) * x
    first = {"STORE": 0, "HUB": 1, "DC": 2}
    out = []
    for (st, de), g in sorted(by.items(), key=lambda z: (first.get(z[0][0], 9), str(z[0][0]), min(z[1]["sl"]))):
        v = [round(x, 2) for x in g["v"]]
        out.append([len(out) + 1, st, de] + v + [max(v[5], 0) / v[1] if v[1] > 0 else 0])
    return out


try:
    FASTK = FaPack("fastk", API, PAGE, SPEC, {"": "/FA"}, [], NAME, tree="MERCH")   # Planning > FA (an existing top-level folder)
    router = FASTK.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("MR-ST-MJ-FA-STK-REPORT not loaded")
    FASTK, router = None, APIRouter()


def seed(cur):
    if FASTK:
        FASTK.seed(cur)
