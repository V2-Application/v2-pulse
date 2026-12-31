"""The department tabs of KRA - ALL DEPARTMENTS (/scm-master/rs-kra-all; 30-Dec-2026, V64150: "same excel data in the report simple with
existing reports hl active"): RETAIL_SUPPORT_SUB_ACTIVITY_TRACKER_2026.xlsx, a tab per SUB DEPT, in place of the planned blocks. The three
person tabs (MOHIT SINGHAL, DINESH PRASAD, AJAY KUMAR) are off the report since 31-Dec-2026 (V64150).

Rows: rs_kra_tracker_rows.json (snowflake/scm-masters/build_rs_kra_tracker.py). HL opens the sub activity's own report in Pulse, not the
Excel's \\\\retail folder: the links, and who may open them, are HR MASTER's (hrmaster.py, the same 307 subjects), so a report linked there
shows here too; blank = no report of its own yet.

31-Dec-2026 (V64150): DEPT is RETAIL SUPPORT on every row; no LATEST FILE, LAST UPDATE, HL 2 (nor its HL 3) and FOLDER. rs_kra_tracker_map.json,
[SUB DEPT, SUB ACTIVITY, SAP T-CODE, master report], fills the two columns the Excel leaves empty:
- SAP T-CODE: matched to the sub activity by hand from the T-code masters in Snowflake (GOLD.FIN_MST_TCODE, PULSE.SCM_RDC_INV_TCODE_AUTH_MASTER,
  PULSE.TCODE_*, SCM_HUB_TCODE_FUNCTION, BM_TCODE_MASTER). An activity done outside SAP shows its application, as the Excel does for V2 PARIVAR.
- MASTER RPT: the master data report behind the sub activity (a reference as in hrmaster_rows.json), a link for who may open it. Store wise
  (user, 31-Dec-2026: "we need store wise master"): a master with a store code; where the subject has none of its own (article, consumable, carry bag,
  payment mode, counting), the general STORE MASTER, alc-store-master. Masters only, no summary, one-liner,
  tracker or gap report (user, 31-Dec-2026). No store code: broker, draft MOU sites, LDD (site name), marketing activity / AOP, UAN / ESIC.
null = nothing that fits; a value in the Excel goes before the map's."""
import json
import os
import re

from fastapi import HTTPException

from .. import db

CODE = "rs-kra-all"
with open(os.path.join(os.path.dirname(__file__), "rs_kra_tracker_rows.json"), encoding="utf-8") as _fh:
    _DOC = json.load(_fh)
ROWS, AS_OF, FILE = _DOC["rows"], _DOC["as_of"], _DOC["file"]
DEPT = "RETAIL SUPPORT"
# tab key (as in scm_masters_spec.json: ?sheet= links stay good) -> the Excel's SUB DEPT
TABS = {"HR": "RETAIL HR", "RETAIL-PLANNING": "RETAIL PLANNING", "RETAIL-FINANCE": "RETAIL FINANCE", "RETAIL-ADMIN": "RETAIL ADMIN",
        "RETAIL-I-T": "RETAIL I.T", "RETAIL-INVENTORY": "RETAIL INVENTORY", "RETAIL-ALLOCATION": "RETAIL ALLOCATION",
        "RETAIL-MARKETING": "RETAIL MARKETING", "RETAIL-LOGISTICS": "RETAIL LOGISTICS"}
# heading, place in the row (or a link: the sub activity's report / its master report), width px, alignment, hidden at first (in the Columns picker)
_HL, _MASTER = "HL", "MASTER"
_SAP = 6
COLS = [("S.NO", 0, 55, "c", 0), ("DEPT", 1, 125, "c", 0), ("SUB DEPT", 2, 130, "c", 0), ("MICRO FUNCTION", 3, 165, "l", 0),
        ("SUB ACTIVITY", 4, 330, "l", 0), ("SUPPORT T-CODE", 5, 85, "c", 0), ("SAP T-CODE", _SAP, 170, "c", 0), ("MASTER RPT", _MASTER, 85, "c", 0),
        ("GAP RPT", 8, 85, "c", 0), ("HL", _HL, 55, "c", 0), ("FREQ", 9, 95, "c", 0),
        ("OWNER", 10, 145, "l", 0), ("CO-OWNER", 11, 135, "l", 0), ("SUPER OWNER", 12, 125, "l", 0), ("HL CHECK", 14, 130, "c", 1)]
KPI = [["count", "SUB ACTIVITIES"], ["eq", "DONE", "GAP RPT", "DONE"], ["eq", "WIP", "GAP RPT", "WIP"],
       ["eq", "TO FILL", "GAP RPT", "TO FILL"], ["eq", "NOT MADE", "GAP RPT", "NOT MADE"]]


def _key(s):
    return re.sub(r"\W+", " ", str(s or "").upper()).strip()


with open(os.path.join(os.path.dirname(__file__), "rs_kra_tracker_map.json"), encoding="utf-8") as _fh:
    MAP = {(sub, _key(act)): (tcode, master) for sub, act, tcode, master in json.load(_fh)}


def apply(spec):
    """The report's spec with the department tabs on the Excel's columns; the other (person) tabs are left out."""
    out = json.loads(json.dumps(spec))
    out["source"] = FILE
    out["sheets"] = [s for s in out.get("sheets", []) if s.get("key") in TABS]
    for s in out["sheets"]:
        dept = TABS[s["key"]]
        for k in ("table", "src", "where", "filter", "order_col", "order_dir", "ref_col"):
            s.pop(k, None)
        s["columns"] = [dict({"col": "C%03d" % (i + 1), "i": i, "name": name, "groups": [], "gbg": [], "fmt": "num" if at == 0 else "text",
                              "bg": "#BDD7EE", "sqlnum": False, "cw": w, "al": al, "at": at}, **({"xhide": True} if hide else {}))
                        for i, (name, at, w, al, hide) in enumerate(COLS)]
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


def _masters(ctx):
    """{reference: address} of the master reports this user may open: the copy in Retail Support > MASTER (deploy/add_rs_master_folder_copies.sql) when there is one."""
    from . import hrmaster
    with db.tx() as cur:
        refs = {m for _t, m in MAP.values() if m}
        to = hrmaster._targets(cur, ctx, refs)
    return {x: to.get(hrmaster._copy(x), to.get(x))["url"] for x in refs if x in to or hrmaster._copy(x) in to}


def rows(s, ctx):
    links, masters, out = _links(ctx), _masters(ctx), []
    for r in ROWS:
        if r[2] != s["tracker"]:
            continue
        k = (r[2], _key(r[4]))
        tcode, master = MAP.get(k, (None, None))
        urls = links.get(k) or [None]
        row = list(r)
        row[1], row[_SAP] = DEPT, r[_SAP] or tcode
        cell = {_HL: urls[0] and "HL|" + urls[0], _MASTER: "HL|" + masters[master] if master in masters else r[7]}
        out.append([cell[c["at"]] if c["at"] in cell else row[c["at"]] for c in s["columns"]])
    return out
