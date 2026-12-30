"""FBCJ ENTRY GAP REPORT of Retail Operations > FUNCTION > FINANCE (30-Dec-2026, V64150): the stores whose SAP cash journal (FBCJ) has no entry
on the report date (TD ACT = 0), with the root cause and its full details, "report and dashboard format like the VV article report".
Page /fbcj-entry-gap = the VV ARTICLE page (sopchk.Pack + its app.js): Dashboard / Table, territory / zone / cluster / store filter, report date.
The Retail Support report /rs/fbcj-entry-gap (mis_fbcj_gap_explorer.py) is a separate page and is not changed.

STORES     the active T1 / T2 stores (V_ADMIN_HIERARCHY, as the Retail Support report) + any store that billed on TD although the store master
           says inactive (HK35: open since 27-Dec, no journal, missing from the other report)
TD ACT     1 = an FBCJ posting (GOLD.FBCJ_POS) dated TD. TD = yesterday (IST), or the picked date
ROOT CAUSE of TD ACT = 0, worked out from the data, first match:
  DATA NOT LOADED        no store has a posting that day, or no store has a POS bill: the load is missing, not the entry
  SALE DONE, NOT POSTED  the store has POS bills that day (GOLD.MIS_CASHIER_RECO): the store's own miss
  STORE NOT OPENED       no sale so far
  STORE CLOSED           no bill, and BD's STORE CLOSER MASTER vacation date is TD or before
  CLOSING DOWN           no bill, vacation date after TD
  STORE SHUT THAT DAY    no bill and nobody marked present in HRMS attendance (which is loaded for that day)
  NO SALE THAT DAY       no bill, staff present or attendance not loaded
CASH STILL IN JOURNAL    the journal's closing balance at the store's last closing up to TD, of the stores with TD ACT = 0
CASH SALE NOT POSTED     POS cash sale of the days after the store's last FBCJ entry
CASHIERS   who billed on the store's last billing day, most cash first: E-code, name, designation, mobile (HRMS); AXnnnn = a login shared by
           several people, so the person is not known
"""
import os
import re
import time

from fastapi import APIRouter, HTTPException

from . import sopchk

CODE, NAME = "ro-fbcj-entry-gap", "FBCJ ENTRY GAP REPORT"
PAGE, API = "/fbcj-entry-gap", "/api/v1/fbcj-entry-gap"
FROM = "2026-06-01"   # first day of the FBCJ / cashier loads
CAUSES = ["SALE DONE, NOT POSTED", "NO SALE THAT DAY", "STORE SHUT THAT DAY", "CLOSING DOWN", "STORE CLOSED", "STORE NOT OPENED", "DATA NOT LOADED"]

_SQL = """
WITH p AS (SELECT '{td}'::DATE AS TD),
bill AS (
  SELECT UPPER(TRIM(r.STORE)) S, SUM(r.NO_OF_BILLS) BILLS, SUM(r.CASH_SALE) CASH
  FROM V2RETAIL.GOLD.MIS_CASHIER_RECO r JOIN p ON r.TRANSDATE = p.TD GROUP BY 1 HAVING SUM(r.NO_OF_BILLS) > 0
),
st AS (
  SELECT UPPER(TRIM(h.ST_CD)) S, h.ST_NM, h.TERRITORY, h.TERRITORY_HEAD, h.ZONE, h.ZONAL_NAME, h.CLUSTER, h.CM_NAME, h.IS_ACTIVE
  FROM V2RETAIL.PULSE.V_ADMIN_HIERARCHY h
  WHERE h.SITE_TYPE = 'STORE' AND ((h.IS_ACTIVE AND h.TERRITORY IN ('T1', 'T2')) OR UPPER(TRIM(h.ST_CD)) IN (SELECT S FROM bill))
),
pos AS (
  SELECT UPPER(TRIM(f.STORE)) S, MAX(IFF(f.BIZ_DATE = p.TD, 1, 0)) TD_ACT, MAX(f.BIZ_DATE) LAST_FBCJ,
         COUNT(DISTINCT IFF(f.BIZ_DATE >= DATE_TRUNC('month', p.TD), f.BIZ_DATE, NULL)) MTD_ACT
  FROM V2RETAIL.GOLD.FBCJ_POS f JOIN p ON f.BIZ_DATE <= p.TD GROUP BY 1
),
cl AS (
  SELECT UPPER(TRIM(c.STORE)) S, c.BIZ_DATE, c.CLOSING_SUM FROM V2RETAIL.GOLD.FBCJ_CLOSING c JOIN p ON c.BIZ_DATE <= p.TD
  QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(c.STORE)) ORDER BY c.BIZ_DATE DESC, c.CLOSED_AT DESC) = 1
),
sale AS (
  SELECT UPPER(TRIM(s.STORE_CODE)) S, MIN(s.SALES_DATE) FIRST_SALE, MAX(s.SALES_DATE) LAST_SALE
  FROM V2RETAIL.SILVER.FACT_SALES_STORE_DAY_NET s JOIN p ON s.SALES_DATE <= p.TD WHERE s.SALE_V_GROSS > 0 GROUP BY 1
),
clo AS (
  SELECT UPPER(TRIM(ST_CODE)) S, MAX(DATE_OF_PREMISES_VACATION) VACATE FROM V2RETAIL.GOLD.BDM_STORE_CLOSER_MASTER__DETAIL
  WHERE ST_CODE IS NOT NULL GROUP BY 1
),
att AS (   -- PRESENT, half day and MIS (one punch) = at work
  SELECT UPPER(TRIM(a."STCode")) S, COUNT(DISTINCT a."ECode") STAFF
  FROM V2RETAIL.BRONZE.HRMS_ATTENDANCE a JOIN p ON a."AttendanceDate" = p.TD
  WHERE UPPER(TRIM(a."Status")) IN ('PRESENT', 'HALF DAY ABSENT', 'MIS') GROUP BY 1
),
pend AS (
  SELECT st.S, pos.LAST_FBCJ FROM st LEFT JOIN pos ON pos.S = st.S WHERE COALESCE(pos.TD_ACT, 0) = 0
),
unp AS (   -- cash sale of the days after the last entry
  SELECT pend.S, SUM(r.CASH_SALE) CASH, COUNT(DISTINCT IFF(r.NO_OF_BILLS > 0, r.TRANSDATE, NULL)) DAYS
  FROM pend JOIN V2RETAIL.GOLD.MIS_CASHIER_RECO r ON UPPER(TRIM(r.STORE)) = pend.S CROSS JOIN p
  WHERE r.TRANSDATE <= p.TD AND r.TRANSDATE > COALESCE(pend.LAST_FBCJ, '2000-01-01'::DATE) GROUP BY 1
),
csh AS (
  SELECT pend.S, r.TRANSDATE, UPPER(TRIM(r.C_CD)) EC, MAX(r.C_NM) NM, SUM(r.CASH_SALE) CASH, SUM(r.NO_OF_BILLS) BILLS
  FROM pend JOIN V2RETAIL.GOLD.MIS_CASHIER_RECO r ON UPPER(TRIM(r.STORE)) = pend.S CROSS JOIN p
  WHERE r.TRANSDATE <= p.TD AND r.NO_OF_BILLS > 0 GROUP BY 1, 2, 3
  QUALIFY r.TRANSDATE = MAX(r.TRANSDATE) OVER (PARTITION BY pend.S)
),
emp AS (
  SELECT UPPER(TRIM(e."Ecode")) EC, MAX(e."FULL NAME") NM, MAX(d."DesignationName") DS, MAX(TRIM(e."MOBILE"::VARCHAR)) MOB
  FROM V2RETAIL.BRONZE.HRMS_EMP_MASTER e LEFT JOIN V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER d ON d."DesignationId" = e."DesignationId"
  WHERE COALESCE(e."IsDeleted", FALSE) = FALSE AND UPPER(TRIM(e."Ecode")) IN (SELECT EC FROM csh) GROUP BY 1
),
cshl AS (
  SELECT csh.S, MAX(csh.TRANSDATE) CASHIER_DATE, LISTAGG(
    CASE WHEN csh.EC IS NULL THEN 'NO CODE' WHEN STARTSWITH(csh.EC, 'AX') THEN csh.EC || ' COMMON LOGIN'
         ELSE csh.EC || ' ' || COALESCE(REGEXP_REPLACE(UPPER(TRIM(COALESCE(NULLIF(TRIM(emp.NM), ''), csh.NM))), ' +', ' '), '')
              || COALESCE(' (' || UPPER(TRIM(emp.DS)) || ')', '') || COALESCE(' ' || NULLIF(emp.MOB, ''), ' NO MOBILE') END
    || ' - CASH RS ' || TRIM(TO_CHAR(ROUND(csh.CASH), '999,999,999,990')), '; ') WITHIN GROUP (ORDER BY csh.CASH DESC, csh.EC) CASHIERS
  FROM csh LEFT JOIN emp ON emp.EC = csh.EC GROUP BY 1
)
SELECT st.S, st.ST_NM, st.TERRITORY, st.TERRITORY_HEAD, st.ZONE, st.ZONAL_NAME, st.CLUSTER, st.CM_NAME, IFF(st.IS_ACTIVE, 1, 0) ACTIVE,
       COALESCE(pos.TD_ACT, 0) TD_ACT, COALESCE(pos.MTD_ACT, 0) MTD_ACT, DAY(p.TD) MTD_BGT, p.TD::VARCHAR TD,
       pos.LAST_FBCJ::VARCHAR LAST_FBCJ, cl.CLOSING_SUM CL_AMT, cl.BIZ_DATE::VARCHAR CL_DATE,
       bill.BILLS, bill.CASH, sale.FIRST_SALE::VARCHAR FIRST_SALE, sale.LAST_SALE::VARCHAR LAST_SALE, clo.VACATE::DATE::VARCHAR VACATE,
       COALESCE(att.STAFF, 0) STAFF, unp.CASH UNP_CASH, unp.DAYS UNP_DAYS, cshl.CASHIER_DATE::VARCHAR CASHIER_DATE, cshl.CASHIERS,
       (SELECT COUNT(*) FROM pos WHERE TD_ACT = 1) N_POS, (SELECT COUNT(*) FROM bill) N_BILL, (SELECT COUNT(*) FROM att) N_ATT
FROM st CROSS JOIN p
LEFT JOIN pos ON pos.S = st.S LEFT JOIN cl ON cl.S = st.S LEFT JOIN bill ON bill.S = st.S LEFT JOIN sale ON sale.S = st.S
LEFT JOIN clo ON clo.S = st.S LEFT JOIN att ON att.S = st.S LEFT JOIN unp ON unp.S = st.S LEFT JOIN cshl ON cshl.S = st.S
ORDER BY st.TERRITORY, st.ZONE, st.CLUSTER, st.S
"""


# ---------------------------------------------------------------- one store: its figures, root cause, details and action
def _n(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _t(v):
    return " ".join(str(v or "").split()).upper()


def _day(v):
    return time.strftime("%d-%b-%Y", time.strptime(str(v)[:10], "%Y-%m-%d")).upper() if v else ""


def _rs(v):
    """1234567 -> 12,34,567 (Indian grouping)."""
    v = int(round(_n(v)))
    s = str(abs(v))
    if len(s) > 3:
        s = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", s[:-3]) + "," + s[-3:]
    return ("-" if v < 0 else "") + s


def _between(a, b):
    f = lambda x: time.mktime(time.strptime(str(x)[:10], "%Y-%m-%d"))  # noqa: E731
    return int(round((f(b) - f(a)) / 86400))


def _cause(r):
    if not _n(r["N_POS"]):
        return "DATA NOT LOADED"
    if _n(r["BILLS"]) > 0:
        return "SALE DONE, NOT POSTED"
    if not _n(r["N_BILL"]):
        return "DATA NOT LOADED"
    if not r["LAST_SALE"]:
        return "STORE NOT OPENED"
    if r["VACATE"]:
        return "STORE CLOSED" if r["VACATE"] <= r["TD"] else "CLOSING DOWN"
    # a store's staff all away only counts when the day's attendance is loaded for most stores
    if not _n(r["STAFF"]) and _n(r["N_ATT"]) > _n(r["N_BILL"]) / 2:
        return "STORE SHUT THAT DAY"
    return "NO SALE THAT DAY"


def _why(r):
    """(full details, action needed) of a store with TD ACT = 0."""
    c, td, cash, cm = r["CAUSE"], _day(r["TD"]), _n(r["IN_JOURNAL"]), _t(r["CM_NAME"]) or "NOT IN MASTER"
    last = "LAST SALE %s, LAST FBCJ ENTRY %s" % (_day(r["LAST_SALE"]) or "NONE", _day(r["LAST_FBCJ"]) or "NONE")
    held = "; RS %s STILL IN THE JOURNAL (CLOSING OF %s)" % (_rs(cash), _day(r["CL_DATE"])) if round(cash) else ""
    clear = "FINANCE: CLEAR RS %s FROM THE JOURNAL; " % _rs(cash) if round(cash) else ""
    if c == "DATA NOT LOADED":
        return "NO FBCJ POSTING OR POS BILL OF ANY STORE IS LOADED FOR %s" % td, "IT: LOAD THE SAP / POS DATA OF %s" % td
    if c == "SALE DONE, NOT POSTED":
        d = "%s BILLS, CASH SALE RS %s ON %s BUT NO FBCJ ENTRY" % (_rs(r["BILLS"]), _rs(r["CASH"]), td)
        d += "; NO ENTRY EVER SINCE THE FIRST SALE ON %s" % _day(r["FIRST_SALE"]) if not r["LAST_FBCJ"] else "; LAST ENTRY %s" % _day(r["LAST_FBCJ"])
        d += "; CASH SALE OF %d DAY(S) NOT POSTED: RS %s" % (_n(r["UNP_DAYS"]), _rs(r["UNP_CASH"])) + held
        a = "STORE: POST THE FBCJ ENTRY; CM %s TO FOLLOW UP" % cm
        return d + ("" if r["ACTIVE"] else "; MARKED INACTIVE IN THE STORE MASTER"), a + ("" if r["ACTIVE"] else "; STORE MASTER: MARK ACTIVE")
    if c == "STORE NOT OPENED":
        return "THE STORE HAS HAD NO SALE SO FAR", "NO ENTRY DUE UNTIL THE STORE OPENS"
    if c == "STORE CLOSED":
        return "STORE CLOSED, PREMISES VACATED %s; %s%s" % (_day(r["VACATE"]), last, held), clear + "STORE MASTER: MARK THE STORE INACTIVE"
    if c == "CLOSING DOWN":
        return ("SALE STOPPED, PREMISES TO BE VACATED %s; %s%s" % (_day(r["VACATE"]), last, held),
                (clear or "FINANCE: CLOSE THE JOURNAL; ") + "STORE MASTER: MARK INACTIVE AFTER VACATING")
    if c == "STORE SHUT THAT DAY":
        return "NO BILL AND NO STAFF PRESENT ON %s; %s%s" % (td, last, held), "CM %s: CONFIRM WHY THE STORE WAS SHUT" % cm
    return ("NO BILL ON %s%s; %s%s" % (td, ", %d STAFF PRESENT" % _n(r["STAFF"]) if _n(r["STAFF"]) else ", ATTENDANCE NOT LOADED", last, held),
            "CM %s: CONFIRM WHY THERE WAS NO SALE" % cm)


def _derive(r):
    r = dict(r, TD_BGT=1, PENDING=1 - int(_n(r["TD_ACT"])), STATUS="DONE" if _n(r["TD_ACT"]) else "PENDING", MASTER="ACTIVE" if _n(r["ACTIVE"]) else "INACTIVE")
    r["ACTIVE"] = bool(_n(r["ACTIVE"]))
    r["TD_AMT"] = _n(r["CL_AMT"]) if r["CL_DATE"] == r["TD"] else None
    r["CAUSE"] = r["DETAIL"] = r["ACTION"] = None
    r["IN_JOURNAL"] = r["NOT_POSTED"] = r["DAYS_PENDING"] = None
    for i, _c in enumerate(CAUSES):
        r["K%d" % i] = 0
    if r["PENDING"]:
        r["IN_JOURNAL"], r["NOT_POSTED"] = round(_n(r["CL_AMT"])), round(_n(r["UNP_CASH"]))
        r["CAUSE"] = _cause(r)
        r["K%d" % CAUSES.index(r["CAUSE"])] = 1
        since = r["LAST_FBCJ"] or r["FIRST_SALE"]
        r["DAYS_PENDING"] = _between(since, r["TD"]) + (0 if r["LAST_FBCJ"] else 1) if since else None
        r["DETAIL"], r["ACTION"] = _why(r)
    r["BILLS"], r["CASH"] = _n(r["BILLS"]), round(_n(r["CASH"]))
    return r


# ---------------------------------------------------------------- the tabs
def _c(field, name, fmt="text", groups=(), cw=None, al=None, **kw):
    d = dict({"field": field, "name": name, "fmt": fmt, "groups": list(groups)}, **kw)
    if cw:
        d["cw"] = cw
    if al:
        d["al"] = al
    if fmt == "num":
        d.setdefault("sum", True)
    return d


_TD, _MTD, _CASH, _RC = ["FBCJ ENTRY / TD"], ["FBCJ ENTRY / MTD"], ["CASH (RS)"], ["PENDING STORES BY ROOT CAUSE"]
_WHY = ["WHY THE FBCJ ENTRY IS MISSING"]


def _measures():
    return ([_c("TD_BGT", "BGT", "num", _TD), _c("TD_ACT", "ACT", "num", _TD), _c("PENDING", "PENDING", "num", _TD),
             _c("TD_PCT", "ACH %", "pct", _TD, ratio=["TD_ACT", "TD_BGT"]),
             _c("IN_JOURNAL", "CASH STILL IN JOURNAL (PENDING)", "num", _TD, cw=130), _c("NOT_POSTED", "CASH SALE NOT POSTED", "num", _TD, cw=120)]
            + [_c("K%d" % i, c, "num", _RC, cw=95) for i, c in enumerate(CAUSES)]
            + [_c("MTD_BGT", "BGT", "num", _MTD), _c("MTD_ACT", "ACT", "num", _MTD), _c("MTD_PCT", "ACH %", "pct", _MTD, ratio=["MTD_ACT", "MTD_BGT"])])


_PLACE = {"TERRITORY": [("TERRITORY", "TERRITORY"), ("TERRITORY_HEAD", "TERRITORY HEAD")], "ZONE": [("ZONE", "ZONE"), ("ZONAL_NAME", "ZONAL HEAD")],
          "CLUSTER": [("CLUSTER", "CLUSTER"), ("CM_NAME", "CM NAME")]}


def _sheet(key, sheet, kind, title, cols, **kw):
    for c in cols:
        c["col"] = c.pop("field")
    return dict({"key": key, "sheet": sheet, "kind": kind, "title": "%s - %s" % (NAME, title), "table": "", "depth": 2, "store_col": None,
                 "rows": 600, "export": True, "nolink": True, "columns": cols}, **kw)


def _spec():
    pl = lambda *ks: [_c(f, n) for k in ks for f, n in _PLACE[k]]  # noqa: E731
    gap = [_c("NO", "S.NO", "num", sum=False, cw=50, al="c"), _c("TERRITORY", "TERRITORY", al="c"), _c("ZONE", "ZONE", al="c"), _c("CLUSTER", "CLUSTER", al="c"),
           _c("CM_NAME", "CM NAME", cw=140), _c("S", "ST CD", al="c"), _c("ST_NM", "ST NM", cw=150), _c("MASTER", "STORE MASTER", cw=85, al="c"),
           _c("CAUSE", "ROOT CAUSE", "text", _WHY, cw=140), _c("DETAIL", "FULL DETAILS", "text", _WHY, cw=380), _c("ACTION", "ACTION NEEDED", "text", _WHY, cw=260),
           _c("BILLS", "BILLS ON TD", "num", _WHY, cw=75), _c("CASH", "CASH SALE ON TD", "num", _WHY, cw=95), _c("STAFF", "STAFF PRESENT ON TD", "num", _WHY, cw=95),
           _c("IN_JOURNAL", "CASH STILL IN JOURNAL", "num", _WHY, cw=100), _c("NOT_POSTED", "CASH SALE NOT POSTED", "num", _WHY, cw=100),
           _c("LAST_SALE", "LAST SALE", "date", cw=95, al="c"), _c("LAST_FBCJ", "LAST FBCJ ENTRY", "date", cw=95, al="c"),
           _c("DAYS_PENDING", "DAYS PENDING", "num", sum=False, cw=80, al="c"), _c("VACATE", "VACATING DATE", "date", cw=95, al="c"),
           _c("CASHIER_DATE", "LAST BILLING DAY", "date", cw=95, al="c"),
           _c("CASHIERS", "CASHIERS OF THE LAST BILLING DAY (E-CODE, NAME, DESIGNATION, MOBILE, CASH SALE)", cw=520)]
    st = pl("TERRITORY", "ZONE", "CLUSTER") + [_c("S", "ST CD"), _c("ST_NM", "ST NM")] + [
        _c("TD_BGT", "BGT", "num", _TD), _c("TD_ACT", "ACT", "num", _TD), _c("STATUS", "STATUS", "text", _TD), _c("CAUSE", "ROOT CAUSE", "text", _TD, cw=160),
        _c("TD_AMT", "CLOSING AMOUNT ON TD", "num", _CASH, cw=110), _c("IN_JOURNAL", "CASH STILL IN JOURNAL (PENDING)", "num", _CASH, cw=130),
        _c("NOT_POSTED", "CASH SALE NOT POSTED", "num", _CASH, cw=110),
        _c("MTD_BGT", "BGT", "num", _MTD), _c("MTD_ACT", "ACT", "num", _MTD), _c("MTD_PCT", "ACH %", "pct", _MTD, ratio=["MTD_ACT", "MTD_BGT"])]
    g = {c["field"]: i for i, c in enumerate(gap)}

    def roll(key, sheet, *ks, **kw):
        cols = pl(*ks) + _measures()
        # a click on a row opens its stores without an entry
        src = next(i for i, c in enumerate(cols) if c["field"] == ks[-1])
        return _sheet(key, sheet, "one", sheet.title(), cols, click={"row": {"sheet": "GAP", "map": {str(g[ks[-1]]): src}}}, **kw)
    return {"source": "SAP FBCJ (daily 06:00), POS bills, HRMS, BD closer master",
            "loaded_at": "", "sheets": [
                roll("TERRITORY", "TERRITORY WISE", "TERRITORY", nolink=False, link_title=NAME + " - ONE LINER", matrix="gap"),
                roll("ZONE", "ZONE", "TERRITORY", "ZONE"), roll("CLUSTER", "CLUSTER", "TERRITORY", "ZONE", "CLUSTER"),
                _sheet("ST", "ST-WISE", "one", "Store Wise", st, store_col="S",
                       click={"row": {"sheet": "GAP", "map": {str(g["S"]): 6}, "when": {"10": "PENDING"}}}),
                _sheet("GAP", "GAP - ROOT CAUSE", "detail", "Stores without an FBCJ entry (TD ACT = 0), root cause and details", gap, store_col="S",
                       sub=True, group="GAP", nolink=False, link_title=NAME, matrix="gap")]}


class FbcjPack(sopchk.Pack):
    def _asof(self, d):
        d = (d or "").strip()
        if not d:
            return None
        try:
            d = time.strftime("%Y-%m-%d", time.strptime(d, "%Y-%m-%d"))   # goes into the SQL text: only ever a real date
        except ValueError:
            raise HTTPException(422, "Bad date.")
        if d < FROM:
            raise HTTPException(404, "No FBCJ data before %s." % _day(FROM))
        if d >= time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800)):   # today (IST) is loaded tomorrow at 06:00
            raise HTTPException(404, "The FBCJ entries of %s are not loaded yet (each morning at 06:00, for the day before)." % _day(d))
        return d

    def _dates(self, uid):
        _names, raw = self._run("dates", "select distinct to_varchar(BIZ_DATE, 'YYYY-MM-DD') D from V2RETAIL.GOLD.FBCJ_POS where BIZ_DATE >= '%s'"
                                " and BIZ_DATE < convert_timezone('Asia/Kolkata', current_timestamp())::date order by 1 desc" % FROM, {},
                                [int(time.time() // sopchk.META_SECONDS)], 1000, uid)
        return [r[0] for r in raw]

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, d))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        td = "'%s'::date" % d if d else "dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date)"
        _names, raw = self._run("meta", "select %s::varchar, to_varchar(max(LOADED_AT), 'DD-Mon-YYYY HH24:MI') from V2RETAIL.GOLD.FBCJ_POS" % td, {},
                                [int(time.time() // sopchk.META_SECONDS), d or ""], 1, uid)
        day, built = str(raw[0][0])[:10], raw[0][1]
        t = time.strptime(day, "%Y-%m-%d")
        out = ({"title": "%s — %s" % (self.tag, time.strftime("%d-%b-%Y", t)), "td": time.strftime("%d-%b-%Y", t), "day": time.strftime("%a", t),
                "mtd_from": time.strftime("01-%b-%Y", t), "mtd_days": t.tm_mday, "iso": day}, built)
        sopchk.Pack._MEM[("meta", self.code, d)] = (time.time(), out)
        return out

    def _stores(self, ctx, d):
        """Every store as a dict, limited to the caller's stores (head office / no store scope: all)."""
        rep, built = self._meta(ctx.user_id, d)
        mk = ("stores", self.code, rep["iso"], built)
        hit = sopchk.Pack._MEM.get(mk)
        if not hit or time.time() - hit[0] >= sopchk.CACHE_SECONDS:
            names, raw = self._run("stores", _SQL.replace("{td}", rep["iso"]), {}, [rep["iso"], built], 5000, ctx.user_id)
            hit = (time.time(), [_derive(dict(zip(names, r))) for r in raw])
            sopchk.Pack._MEM[mk] = hit
        if ctx.scope.all or not ctx.store_count:
            return hit[1]
        sites = {str(x).strip().upper() for x in (ctx.scope.sites or [])}
        return [r for r in hit[1] if r["S"] in sites]

    def _data(self, s, key, ctx, d=None):
        rows, cols = self._stores(ctx, d), s["columns"]
        if key == "GAP":
            order = {c: i for i, c in enumerate(CAUSES)}
            rows = sorted((r for r in rows if r["PENDING"]), key=lambda r: (order[r["CAUSE"]], -abs(r["IN_JOURNAL"] or 0), r["S"]))
            rows = [dict(r, NO=i + 1) for i, r in enumerate(rows)]
        elif key == "ST":
            rows = [dict(r, MTD_PCT=_n(r["MTD_ACT"]) / _n(r["MTD_BGT"])) for r in rows]
        else:
            by = {}
            for r in rows:
                k = tuple(_t(r[f]) for f in ("TERRITORY", "ZONE", "CLUSTER")[:("TERRITORY", "ZONE", "CLUSTER").index(key) + 1])
                g = by.setdefault(k, {})
                for c in cols:
                    f = c["col"]
                    if c["fmt"] == "num":
                        g[f] = g.get(f, 0) + _n(r[f])
                    elif c["fmt"] == "text":
                        g[f] = g.get(f) or r[f]
            for g in by.values():
                g["TD_PCT"], g["MTD_PCT"] = g["TD_ACT"] / g["TD_BGT"], g["MTD_ACT"] / g["MTD_BGT"]
            rows = [by[k] for k in sorted(by)]
        body = [[(_n(r[c["col"]]) if r[c["col"]] is not None else None) if c["fmt"] in ("num", "pct") else (_t(r[c["col"]]) or None) if c["fmt"] == "text"
                 else r[c["col"]] for c in cols] for r in rows]
        return [["TOTAL"] + sopchk._subtotal(s, body)[1:]] + body if body else []


try:
    PACK = FbcjPack(CODE, API, PAGE, _spec(), {"": "/FUNCTION/FINANCE"}, [], "FBCJ Entry Gap Report")
    router = PACK.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("FBCJ ENTRY GAP REPORT not loaded")
    PACK, router = None, APIRouter()


def _local():
    """A local run works on the live database: the links are filed only by a server that has the page."""
    return (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1" or (os.environ.get("PULSE_BASE_URL") or "").startswith("http://localhost")


def seed(cur):
    """The two library entries (one liner, detailed) in Retail Operations > FUNCTION > FINANCE (the folder is ro_layout's)."""
    if not PACK or _local():
        return
    PACK.seed(cur)
    cur.execute("update rpt.report set owner_dept = 'FINANCE', owner_name = 'Retail Finance', description = %s where code like %s",
                ("Stores whose SAP cash journal (FBCJ) has no entry on the report date: root cause, full details, cash still in the journal, "
                 "cashiers. Territory, zone, cluster and store wise.", CODE + "-%"))
