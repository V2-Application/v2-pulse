"""INSTALLED FIXTURE VS BGT FIX GAP REPORT (15-Dec-2026, V64150): the workbook
\\\\retail\\02-RETAIL-SUPPORT\\01-PAN INDIA SUPPORT\\MOHIT SINGHAL\\03-GAP-REPORTS\\GAP_REPORT\\GAP_REPORT\\5 RETAIL ALLOCATION\\ALLOCATION\\
5.7 - INSTALED FIXTURE VS BGT FIX\\INSTALED FIXTURE VS BGT FIX GAP REPORT.xlsx as it is (its 3 sheets, columns, values and remarks),
in the L-ART Tagging Report's format and structure ("only format and structure"): page /inst-fix-gap (the L-ART page), a tab per
sheet - DIVISION SUMMARY, STORE SUMMARY (one liner) and STORE-DIV DETAIL (detailed) - S.NO first, the GRAND TOTAL as the TOTAL row
on top, SUB TOTAL, search, Excel-style column filters, export.

One menu entry: Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT, Detailed · Gap section.

Data: the workbook's values, read by tools/load_instfix_xlsx.py into instfix_data.json (no Snowflake object: the Excel's sources,
its Sheet1 FRESH DISP FIX and Sheet2 FIX BGT-NEW, are not in Snowflake). To refresh: run the loader, commit, deploy.
Store scope: a store user sees only their stores on the store sheets (the TOTAL row, all stores, is left out for them)."""
import json
import os
import time

from fastapi import APIRouter

from . import sopchk

DATA = os.path.join(os.path.dirname(__file__), "instfix_data.json")


class FilePack(sopchk.Pack):
    """A pack whose sheets are a workbook snapshot in a JSON file (rows in the spec's column order) instead of Snowflake tables."""
    _FILE = {}   # mtime -> the file's content

    def _file(self):
        mt = os.path.getmtime(DATA)
        hit = FilePack._FILE.get(mt)
        if hit is None:
            with open(DATA, encoding="utf-8") as fh:
                hit = json.load(fh)
            FilePack._FILE.clear()
            FilePack._FILE[mt] = hit
        return hit

    def _meta(self, uid, d=None):
        m = self._file()["meta"]
        day = m["saved"][:11]
        try:
            dn = time.strftime("%a", time.strptime(day, "%d-%b-%Y"))
        except ValueError:
            dn = ""
        return {"title": "%s — %s" % (self.tag, day), "td": day, "day": dn}, m["saved"]

    def _data(self, s, key, ctx, d=None):
        rows = [list(r) for r in self._file()["sheets"].get(key, [])]
        sc = s.get("store_col")
        if not sc or ctx.scope.all or not ctx.store_count:   # head office / all stores: the sheet as it is
            return rows
        i = next(n for n, c in enumerate(s["columns"]) if c["col"] == sc)
        sites = {str(x).strip().upper() for x in (ctx.scope.sites or [])}
        return [r for r in rows if str(r[i] or "").strip().upper() in sites]


try:
    INSTFIX = FilePack("instfix", "/api/v1/inst-fix-gap", "/inst-fix-gap", "instfix_spec.json", {"MAIN": "/01-PAN INDIA SUPPORT/GAP REPORT"},
                       [], "Installed Fixture vs BGT Fix Gap", tree="custom:retailsupport", owner=sopchk.TREE_CODE)
    router = INSTFIX.router
except FileNotFoundError:
    INSTFIX, router = None, APIRouter()
