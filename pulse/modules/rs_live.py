"""Retail Support reports in the Retail Operations report design (15-Dec-2026, user: Retail Support reports "as a Retail Operations reports
design and UI"): the base of a page like HR Dashboard One Liner (sopchk.Pack + /sop-checklist/app.js - Dashboard / Table views, a tab
per sheet, Excel-coloured grouped headers, Excel-style column filters, TOTAL / SUB TOTAL, export) whose sheets are read LIVE from
Snowflake through an MIS explorer's own reader (PULSE_MIS_ROLE: the Retail Support sources join GOLD / RETAIL_HUB tables that the portal's
gateway role, PULSE schema only, cannot read). Nothing is copied into Snowflake.

LivePack(code, api, page, spec, tag, read, sheet_sql, meta_sql, tree): spec = {"source", "sheets": [...]} as a pack's JSON spec, every
column's "col" = a column of that sheet's SQL; sheet_sql = {sheet key: SQL} (rows in display order, a TOTAL row first where the sheet has
one); meta_sql = one row, the source's last refresh as text. Pages: rs_manpower.py, rs_recruit.py."""
import datetime
import json
import re
import time

from fastapi import HTTPException

from .sopchk import CACHE_SECONDS, Pack

MAX_ROWS = 20000

# blanks and placeholders a sheet groups on: always after the real values
_PLACEHOLDERS = ("NOT GIVEN", "NO TERRITORY", "NOT IN HIERARCHY", "NOT MAPPED", "NON STORE", "-", "NA", "N/A")


def nat(c):
    """ORDER BY terms for a code or name column in natural order (16-Dec-2026, V64150: rows "not in organised order"): T2-Z7 before
    T2-Z10, T1-Z6-C4 before T1-Z6-C12, names A-Z, blanks / NOT GIVEN / NO TERRITORY last. c = a column or SQL expression."""
    ph = ", ".join("'%s'" % p for p in _PLACEHOLDERS)
    return ("IFF(NULLIF(TRIM({c}), '') IS NULL OR UPPER(TRIM({c})) IN ({ph}), 1, 0), REGEXP_REPLACE(UPPER(TRIM({c})), '[0-9]+', '#'), "
            "TRY_TO_NUMBER(REGEXP_SUBSTR({c}, '[0-9]+', 1, 1)), TRY_TO_NUMBER(REGEXP_SUBSTR({c}, '[0-9]+', 1, 2)), "
            "TRY_TO_NUMBER(REGEXP_SUBSTR({c}, '[0-9]+', 1, 3)), {c}").format(c=c, ph=ph)


# ---- SUMMARY tab (16-Dec-2026, V64150: "for all gap reports add a summary tab which contains the summary dashboard for each" - decided:
# KPI tiles + a Territory > Zone table). The tab comes first: TOTAL, then each territory (ZONE = TERRITORY TOTAL) with its zones under
# it, the report's own measure columns; the page shows the columns marked "tile" as KPI tiles over the table (rsmp/rs-grid.js, from the
# TOTAL row). No SUB TOTAL row ("nosub"): the territory and zone rows would be counted twice.
SUMMARY = "SUMMARY"
TERR_TOTAL = "TERRITORY TOTAL"
_LABEL_BG = "#FFF2CC"


def summary_sql(src, terr, zone, sel, terr_rows=True):
    """src: "(SELECT ...) alias" or a table; terr / zone: its territory and zone expressions; sel: ["<aggregate> AS <col>", ...].
    terr_rows=False: no TERRITORY TOTAL rows, only TOTAL and the zones (18-Dec-2026, V64150, the Retail Support gap reports:
    "the row subtotal ... not needed, remove it")."""
    sets = "(), ({t}), ({t}, {z})" if terr_rows else "(), ({t}, {z})"
    return ("SELECT * FROM (SELECT IFF(GROUPING({t}) = 1, 'TOTAL', TO_VARCHAR({t})) AS S_TERR, "
            "IFF(GROUPING({t}) = 1, NULL, IFF(GROUPING({z}) = 1, '{tt}', TO_VARCHAR({z}))) AS S_ZONE, "
            "GROUPING({t}) AS S_GT, GROUPING({z}) AS S_GZ, {sel} FROM {src} GROUP BY GROUPING SETS (" + sets + ")) "
            "ORDER BY S_GT DESC, {nt}, S_GZ DESC, {nz}").format(t=terr, z=zone, tt=TERR_TOTAL, sel=", ".join(sel), src=src,
                                                                  nt=nat("S_TERR"), nz=nat("S_ZONE"))


def summary_sheet(title, measures):
    """The SUMMARY sheet spec: TERRITORY, ZONE + the measure columns (their SUB TOTAL / ratio keys dropped: no SUB TOTAL here)."""
    cols = [{"col": "S_TERR", "groups": [], "name": "TERRITORY", "fmt": "text", "bg": _LABEL_BG},
            {"col": "S_ZONE", "groups": [], "name": "ZONE", "fmt": "text", "bg": _LABEL_BG}]
    cols += [{k: v for k, v in c.items() if k not in ("sum", "calc", "nosum", "ratio") and not k.startswith("_")} for c in measures]
    return {"key": SUMMARY, "sheet": SUMMARY, "kind": "one", "title": title, "depth": 1 + max([len(c.get("groups") or []) for c in cols] + [0]),
            "store_col": None, "rows": 1000, "export": True, "nosub": True, "columns": cols}


def _cell(v):
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.date):
        return v.isoformat()
    return v


# 16-Dec-2026 (V64150: "the positive value cell colour green and negative cell colour red for all retail support reports" - decided:
# gap columns only): a number column headed EXCESS / SH/EX / DIFF / GAP / SHORT (or red-below-0 already) is green above 0, red below
_GAP = re.compile(r"(^|[^A-Z])(EXCESS|SH\s*/\s*EX|SH-EX|DIFF|GAP|SHORT)([^A-Z]|$)|SEAT BGT - NEW BGT", re.I)
_SIGN = [["gt", 0, "good"], ["lt", 0, "bad"]]


def _sign_rules(spec):
    for s in spec.get("sheets", []):
        for c in s.get("columns", []):
            if c.get("fmt") not in ("num", "pct") or c.get("omit"):
                continue
            if (not c.get("rules") or c.get("rules") == [["lt", 0, "bad"]]) and _GAP.search(str(c.get("name") or "")):
                c["rules"] = _SIGN


class LivePack(Pack):
    def __init__(self, code, api, page, spec, tag, read, sheet_sql, meta_sql, tree="custom:retailsupport"):
        self._read, self._sheet_sql, self._meta_sql = read, sheet_sql, meta_sql
        if isinstance(spec, dict):
            _sign_rules(spec)
        super().__init__(code, api, page, spec, {}, [], tag, tree=tree)

    def _levels(self, s):
        return False   # every level a sheet of its own

    def _run(self, key, sql, binds, parts, max_rows, uid):
        try:
            names, rows = self._read(sql, binds or None)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, "%s could not be read from Snowflake: %s" % (self.tag, str(e)[:300])) from e
        return [str(n).upper() for n in names], [list(r) for r in rows[:max_rows]]

    def _meta(self, uid, d=None):
        hit = Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < 300:
            return hit[1]
        _names, raw = self._run("meta", self._meta_sql, {}, [], 1, uid)
        ref = str((raw[0][0] if raw else "") or "").strip()
        out = ({"title": self.tag}, ref or "-")
        Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _sql(self, key):
        v = self._sheet_sql[key]
        return v() if callable(v) else v

    def _data(self, s, key, ctx, d=None):
        mk = json.dumps([self.code, key, self._meta(ctx.user_id)[1]])
        hit = Pack._MEM.get(mk)
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
        names, raw = self._run(key, self._sql(key), {}, [key], MAX_ROWS, ctx.user_id)
        idx = [names.index(c["col"]) for c in s["columns"]] if raw else []
        rows = [[_cell(r[i]) for i in idx] for r in raw]
        if len(Pack._MEM) > 60:
            Pack._MEM.clear()
        Pack._MEM[mk] = (time.time(), rows)
        return rows
