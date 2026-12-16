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
import time

from fastapi import HTTPException

from .sopchk import CACHE_SECONDS, Pack

MAX_ROWS = 20000

# blanks and placeholders a sheet groups on: always after the real values
_PLACEHOLDERS = ("NOT GIVEN", "NO TERRITORY", "NOT IN HIERARCHY", "-", "NA", "N/A")


def nat(c):
    """ORDER BY terms for a code or name column in natural order (16-Dec-2026, V64150: rows "not in organised order"): T2-Z7 before
    T2-Z10, T1-Z6-C4 before T1-Z6-C12, names A-Z, blanks / NOT GIVEN / NO TERRITORY last. c = a column or SQL expression."""
    ph = ", ".join("'%s'" % p for p in _PLACEHOLDERS)
    return ("IFF(NULLIF(TRIM({c}), '') IS NULL OR UPPER(TRIM({c})) IN ({ph}), 1, 0), REGEXP_REPLACE(UPPER(TRIM({c})), '[0-9]+', '#'), "
            "TRY_TO_NUMBER(REGEXP_SUBSTR({c}, '[0-9]+', 1, 1)), TRY_TO_NUMBER(REGEXP_SUBSTR({c}, '[0-9]+', 1, 2)), "
            "TRY_TO_NUMBER(REGEXP_SUBSTR({c}, '[0-9]+', 1, 3)), {c}").format(c=c, ph=ph)


def _cell(v):
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.date):
        return v.isoformat()
    return v


class LivePack(Pack):
    def __init__(self, code, api, page, spec, tag, read, sheet_sql, meta_sql, tree="custom:retailsupport"):
        self._read, self._sheet_sql, self._meta_sql = read, sheet_sql, meta_sql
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
