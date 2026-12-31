"""The department tabs of KRA - ALL DEPARTMENTS (/scm-master/rs-kra-all; 30-Dec-2026, V64150: "same excel data in the report simple with
existing reports hl active"): RETAIL_SUPPORT_SUB_ACTIVITY_TRACKER_2026.xlsx, a tab per SUB DEPT, in place of the planned blocks. The three
person tabs still read PULSE.RS_KRA_TABS.

Rows: rs_kra_tracker_rows.json (snowflake/scm-masters/build_rs_kra_tracker.py). HL opens the sub activity's own report in Pulse, not the
Excel's \\\\retail folder: the links, and who may open them, are HR MASTER's (hrmaster.py, the same 307 subjects), so a report linked there
shows here too. A sub activity with more than one report has the others in HL 2, HL 3; blank = no report of its own yet."""
import json
import os
import re

from fastapi import HTTPException

CODE = "rs-kra-all"
with open(os.path.join(os.path.dirname(__file__), "rs_kra_tracker_rows.json"), encoding="utf-8") as _fh:
    _DOC = json.load(_fh)
ROWS, AS_OF, FILE = _DOC["rows"], _DOC["as_of"], _DOC["file"]
# tab key (as in scm_masters_spec.json: ?sheet= links stay good) -> the Excel's SUB DEPT
TABS = {"HR": "RETAIL HR", "RETAIL-PLANNING": "RETAIL PLANNING", "RETAIL-FINANCE": "RETAIL FINANCE", "RETAIL-ADMIN": "RETAIL ADMIN",
        "RETAIL-I-T": "RETAIL I.T", "RETAIL-INVENTORY": "RETAIL INVENTORY", "RETAIL-ALLOCATION": "RETAIL ALLOCATION",
        "RETAIL-MARKETING": "RETAIL MARKETING", "RETAIL-LOGISTICS": "RETAIL LOGISTICS"}
# heading, place in the row (or the n-th report link), width px, alignment, hidden at first (in the Columns picker)
_L0, _L1, _L2 = "L0", "L1", "L2"
COLS = [("S.NO", 0, 55, "c", 0), ("DEPT", 1, 75, "c", 0), ("SUB DEPT", 2, 130, "c", 0), ("MICRO FUNCTION", 3, 165, "l", 0),
        ("SUB ACTIVITY", 4, 330, "l", 0), ("SUPPORT T-CODE", 5, 85, "c", 0), ("SAP T-CODE", 6, 105, "c", 0), ("MASTER RPT", 7, 85, "c", 0),
        ("GAP RPT", 8, 85, "c", 0), ("HL", _L0, 55, "c", 0), ("HL 2", _L1, 55, "c", 0), ("HL 3", _L2, 55, "c", 0), ("FREQ", 9, 95, "c", 0),
        ("OWNER", 10, 145, "l", 0), ("CO-OWNER", 11, 135, "l", 0), ("SUPER OWNER", 12, 125, "l", 0), ("LATEST FILE", 15, 290, "l", 0),
        ("LAST UPDATE", 16, 125, "c", 0), ("FOLDER (BASE PATH KE ANDAR)", 13, 420, "l", 1), ("HL CHECK", 14, 130, "c", 1)]
KPI = [["count", "SUB ACTIVITIES"], ["eq", "DONE", "GAP RPT", "DONE"], ["eq", "WIP", "GAP RPT", "WIP"],
       ["eq", "TO FILL", "GAP RPT", "TO FILL"], ["eq", "NOT MADE", "GAP RPT", "NOT MADE"]]


def _key(s):
    return re.sub(r"\W+", " ", str(s or "").upper()).strip()


def _most_links(dept):
    from . import hrmaster
    return max([len(r[-1]) for r in hrmaster.ROWS if r[3] == dept] + [1])


def apply(spec):
    """The report's spec with the department tabs on the Excel's columns (the person tabs as they are)."""
    out = json.loads(json.dumps(spec))
    out["source"] = FILE + " · person tabs: Snowflake PULSE.RS_KRA_TABS"
    for s in out.get("sheets", []):
        dept = TABS.get(s.get("key"))
        if not dept:
            continue
        for k in ("table", "src", "where", "filter", "order_col", "order_dir", "ref_col"):
            s.pop(k, None)
        n = _most_links(dept)
        cols = [c for c in COLS if c[1] not in (_L1, _L2) or int(c[1][1]) < n]
        s["columns"] = [dict({"col": "C%03d" % (i + 1), "i": i, "name": name, "groups": [], "gbg": [], "fmt": "num" if at == 0 else "text",
                              "bg": "#BDD7EE", "sqlnum": False, "cw": w, "al": al, "at": at}, **({"xhide": True} if hide else {}))
                        for i, (name, at, w, al, hide) in enumerate(cols)]
        s["kpi"] = [list(k) for k in KPI]
        s["tracker"], s["rows"] = dept, sum(1 for r in ROWS if r[2] == dept)
    return out


def _links(ctx):
    from . import hrmaster
    try:
        rows = hrmaster.sheet_rows(ctx)["rows"]
    except HTTPException:   # a user without the Retail Support tree: the list without links
        return {}
    return {(r["sub"], _key(r["subject"])): [x["url"] for x in r["links"]] for r in rows}


def rows(s, ctx):
    links, out = _links(ctx), []
    for r in ROWS:
        if r[2] != s["tracker"]:
            continue
        urls = links.get((r[2], _key(r[4])), [])
        out.append([("HL|" + urls[int(c["at"][1])] if int(c["at"][1]) < len(urls) else None) if isinstance(c["at"], str) else r[c["at"]]
                    for c in s["columns"]])
    return out
