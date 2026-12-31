"""BD ROUTING SUMMARY REPORT - DETAILED as MIS Excel grids (24-Dec-2026: "exactly like this pattern", the GRC PEND PO WISE
grid, "like this excel", BD ROUTING SUMMARY.xlsb, "only the columns in the portal"): /mis/bd-routing?rpt=<sheet>, one grid per
sheet, shown inside the report's tabs by pulse/static/assets/pulse-bdrouting.js.

  site  SITE-WISE         one row per site           all   All Routing      every routing step
  rout  ROUTING-WISE      one row per routing,       lc    L Done & C wip   last done + current step of each site
                          TOTAL + a block per RM     pend  PENDING          open steps (PENDING / WIP / HOLD)
  done  Done              steps of the sites handed over to project (routing 52 done)
  wip   WIP               open steps of the sites not handed over

DATA: V2RETAIL.PULSE.V_RTG_BD_ROUTING_RPT - the routing portal only, no Excel; loaded about 09:10, 13:10, 17:10 and 20:10 IST.
COLUMNS: the headings and order of the portal's own Routing Summary Report. COLOURS and the folded [+] columns: the Excel's.
SR. NO. on the step sheets shows the number of rows on TOTAL / SUB TOTAL and tree rows.
ACCESS: like the other MIS grids; a viewer without MIS access keeps the report's own tables.
"""
import collections
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
T_DATA = f"{SCH}.V_RTG_BD_ROUTING_RPT"
API = "/api/v1/mis/bd-routing"
_read, _connect = make_reader("mis-bd-routing")

# ---- the Excel's colours
HEAD_DETAIL, HEAD_SITE, HEAD_ROUT, HEAD_BLOCK, YELLOW = "#B4C7E7", "#7C7C7C", "#203864", "#BDD7EE", "#FFFF00"
WHITE, BLACK = "#FFFFFF", "#000000"


def _one(col):
    """A number of one row (rate, area, days): never added up on TOTAL / tree rows."""
    return f"IFF(COUNT(*) = 1, MAX({col}), NULL)"


# ---- the step sheets: (view column, portal heading, kind) - t text / date, n number, p percent
DETAIL = [("MPRDO_NO", "MPRDO NO", "t"), ("STORE_CODE", "STORE CODE", "t"), ("RM_NAME", "RM NAME", "t"), ("ZONE", "ZONE", "t"),
          ("STATE", "STATE", "t"), ("DISTRICT", "DISTRICT", "t"), ("CITY", "CITY", "t"), ("CITY_POP", "CITY POP", "n"),
          ("CB_PASS", "CB PASS", "t"), ("LL_RATE", "LL RATE", "n"), ("V2_RATE", "V2 RATE", "n"), ("RANK", "RANK", "t"),
          ("SITE_TYPE", "SITE TYPE", "t"), ("MARKET_NAME", "MARKET NAME", "t"), ("ROUTING_NO", "ROUTING NO", "n"),
          ("FUNCTION", "FUNCTION", "t"), ("ROUTING_NAME", "ROUTING NAME", "t"), ("STATUS", "STATUS", "t"),
          ("BGT_START", "BGT START", "t"), ("BGT_END", "BGT END", "t"), ("ACT_START", "ACT START", "t"), ("ACT_END", "ACT END", "t"),
          ("PROCESS_AGEING", "PROCESS AGEING", "n"), ("REMARKS", "REMARKS", "t")]
AREA = [("FRONTAGE", "FRONTAGE", "n"), ("TOTAL_AREA", "TOTAL AREA", "n"), ("BSMT_PRKG", "BSMT PRKG", "n"), ("UGF", "UGF", "n"),
        ("LGF", "LGF", "n"), ("GROUND_FLOOR", "GROUND FLOOR", "n"), ("FIRST_FLOOR", "FIRST FLOOR", "n"),
        ("SECOND_FLOOR", "SECOND FLOOR", "n"), ("ON_HOLD", "HOLD", "t"), ("RM_ACTION", "RM ACTION", "t")]
EXTRA = [("VENDOR_CODE", "VENDOR CODE", "t"), ("MOU_AREA", "MOU AREA", "n"), ("FINAL_AREA", "FINAL AREA", "n"),
         ("AREA_DIFF", "AREA DIFF", "n"), ("MEASUREMENT_DATE", "MEASUREMENT DATE", "t"), ("AMT_GIVEN", "LL AMOUNT GIVEN", "n"),
         ("REFUND_AMOUNT", "REFUND AMOUNT", "n")]
COMPL = [("PCT", "COMPL %", "p"), ("SITE_PCT", "SITE COMP%", "p"), ("FUNCTION_PCT", "FUNCTION COMP%", "p")]
LEFT = {"SITE_NAME", "MARKET_NAME", "ROUTING_NAME", "REMARKS"}

# the columns folded behind [+] in the Excel, sheet by sheet
F_SITE = ["ZONE", "STATE", "CITY_POP", "CB_PASS", "MARKET_NAME", "ROUTING_NO", "UGF", "LGF"]
F_DATES = ["BGT_START", "BGT_END", "ACT_START", "ACT_END"]

STEP_LEVELS = [("RM", "RM NAME", "RM_NAME", None), ("ZONE", "ZONE", "ZONE", None), ("STATE", "STATE", "STATE", None),
               ("FUNCTION", "FUNCTION", "FUNCTION", None), ("ROUTING", "ROUTING NAME", "ROUTING_NAME", None),
               ("STATUS", "STATUS", "STATUS", None), ("SITE", "SITE", "MPRDO_NO", "SITE_NAME")]


def _steps(where, sno, cols, fold, lead=(), levels=()):
    return {"src": f"(SELECT * FROM {T_DATA} WHERE {where}) bdr", "grain": ["LINE_KEY"], "sno": sno,
            "sno_sql": f"IFF(COUNT(*) = 1, MAX({sno}), COUNT(*))", "cols": list(lead) + cols, "fold": fold, "head": HEAD_DETAIL, "fg": BLACK,
            "levels": list(levels) + STEP_LEVELS, "frozen": 4 + len(lead)}


# SITE-WISE: the portal's counts per site
_SUM = "SUM(F_DONE_TD) AS DONE_TD, SUM(F_DONE_MTD) AS DONE_MTD, SUM(F_DONE) AS DONE_TTL, SUM(F_PEND) AS PEND_TTL"
_SITE_TXT = ["MPRDO_NO", "STORE_CODE", "SITE_NAME", "ZONE", "STATE", "RM_NAME", "CUR_ROUTING", "CUR_FUNCTION", "RM_ACTION", "PROPOSAL_DATE",
             "CUR_AGEING", "LOT_AGEING", "SITE_PCT", "SNO_SITE"]
SITE_SRC = (f"(SELECT SITE_ROUTING_ID, {', '.join(f'MAX({c}) AS {c}' for c in _SITE_TXT)}, {_SUM}, SUM(F_PEND7) AS PEND_7, SUM(F_PEND30) AS PEND_30,"
            f" SUM(F_HOLD) AS HOLD_TTL, MAX(LAST_REFRESHED) AS LAST_REFRESHED FROM {T_DATA} GROUP BY SITE_ROUTING_ID) bdr")
B_CUR, B_DONE, B_PEND = "CURRENT ROUTING", "DONE -ROUTING", "PENDING- ROUTING"

SHEETS = collections.OrderedDict([
    ("site", {"title": "SITE WISE -SUMMARY REPORT", "src": SITE_SRC, "grain": ["SITE_ROUTING_ID"], "sno": "SNO_SITE",
              "sno_sql": "IFF(COUNT(*) = 1, MAX(SNO_SITE), COUNT(*))", "head": HEAD_SITE, "fg": WHITE, "fold": [], "frozen": 4,
              "cols": [("MPRDO_NO", "MPRDO NO", "t"), ("STORE_CODE", "STORE CODE", "t"), ("SITE_NAME", "SITE NAME", "t"), ("ZONE", "ZONE", "t"),
                       ("STATE", "STATE", "t"), ("RM_NAME", "RM NAME", "t"), ("CUR_ROUTING", "NAME", "t"), ("CUR_FUNCTION", "FUNCTION", "t"),
                       ("CUR_AGEING", "AGEING", "n"), ("LOT_AGEING", "LOT AGEING", "n"), ("SITE_PCT", "TTL ROUTING COMPL%", "p"),
                       ("DONE_TD", "TD", "s"), ("DONE_MTD", "MTD", "s"), ("DONE_TTL", "TTL", "s"), ("PEND_TTL", "TTL", "s"),
                       ("PEND_7", "ROUTING AGING >7 DAYS", "s"), ("PEND_30", "ROUTING AGING >30 DAYS", "s"), ("HOLD_TTL", "HOLD", "s"),
                       ("RM_ACTION", "RM ACTION", "t"), ("PROPOSAL_DATE", "PROPOSAL DATE", "t")],
              "bands": [(B_CUR, ["CUR_ROUTING", "CUR_FUNCTION", "CUR_AGEING"]), (f"TOTAL / {B_DONE}", ["DONE_TD", "DONE_MTD", "DONE_TTL"]),
                        (f"TOTAL / {B_PEND}", ["PEND_TTL", "PEND_7", "PEND_30"])],
              "levels": [("RM", "RM NAME", "RM_NAME", None), ("ZONE", "ZONE", "ZONE", None), ("STATE", "STATE", "STATE", None),
                         ("CUR_FN", "CURRENT FUNCTION", "CUR_FUNCTION", None), ("CUR_RT", "CURRENT ROUTING", "CUR_ROUTING", None),
                         ("SITE", "SITE", "MPRDO_NO", "SITE_NAME")]}),
    ("all", dict(_steps("IS_STEP = 'YES'", "SNO_ALL", DETAIL + AREA + EXTRA + COMPL, F_SITE), title="ALL ROUTING -DETAIL REPORT")),
    ("rout", {"title": "ROUTING WISE -SUMMARY RPT", "src": None, "grain": ["ROUTING_NO"], "sno": "ROUTING_NO", "sno_sql": _one("ROUTING_NO"),
              "head": HEAD_ROUT, "fg": WHITE, "fold": [], "frozen": 3, "cols": [("FUNCTION", "FUNCTION", "t"), ("ROUTING_NAME", "PROCESS ROUTING", "t")],
              "levels": [("FUNCTION", "FUNCTION", "FUNCTION", None), ("ROUTING", "PROCESS ROUTING", "ROUTING_NAME", None)]}),
    ("lc", dict(_steps("ROW_TYPE IS NOT NULL", "SNO_LC", DETAIL, F_SITE + F_DATES + ["PROCESS_AGEING", "REMARKS"], lead=[("ROW_TYPE", "ROW TYPE", "t")],
                       levels=[("ROW_TYPE", "ROW TYPE", "ROW_TYPE", None)]), title="L Done & C wip Summary")),
    ("pend", dict(_steps("IS_OPEN_STEP = 'YES'", "SNO_OPEN", DETAIL + AREA + COMPL, F_SITE + F_DATES + ["REMARKS"]), title="PENDING ROUTING -DETAIL REPORT")),
    ("done", dict(_steps("HANDED_OVER = 'YES' AND IS_STEP = 'YES'", "SNO_HO", DETAIL + AREA + COMPL, F_SITE + F_DATES + ["REMARKS"]), title="HANDOVER DONE TO PROJECT-RPT")),
    ("wip", dict(_steps("IS_OPEN_STEP = 'YES' AND HANDED_OVER = 'NO'", "SNO_WIP", DETAIL + AREA + COMPL, F_SITE + ["STATUS"] + F_DATES + ["REMARKS"]), title="WIP SUMMARY")),
])

# ROUTING-WISE: the six counts of a block (portal rules), TOTAL then one block per RM found in the data
BLOCK = [("TD", "TD", "F_DONE_TD", B_DONE), ("MTD", "MTD", "F_DONE_MTD", B_DONE), ("DONE", "TTL", "F_DONE", B_DONE),
         ("PEND", "TTL", "F_PEND", B_PEND), ("O7", "AGING >7 DAYS", "F_OPEN7", B_PEND), ("O30", "AGING >30 DAYS", "F_OPEN30", B_PEND)]
_KEY_SQL = "TRIM(REGEXP_REPLACE(UPPER(RM_NAME), '[^A-Z0-9]+', '_'), '_')"
_RMS = {"at": 0.0, "val": []}


def _rms(refresh=False):
    """[(key, name)] of the RMs with a routing, by name, UNASSIGNED last - as the portal."""
    if refresh or time.time() - _RMS["at"] > 300:
        _n, rows = _read(f"SELECT {_KEY_SQL} AS K, MIN(RM_NAME) FROM {T_DATA} WHERE IS_STEP = 'YES' GROUP BY 1")
        _RMS.update(at=time.time(), val=sorted(((k, n) for k, n in rows if re.match(r"^[A-Z0-9_]+$", k or "")), key=lambda r: (r[0] == "UNASSIGNED", r[1])))
    return _RMS["val"]


def _rout_blocks():
    """[(block heading, [(column, label, band)])], the TOTAL block first."""
    return [("TOTAL", [("TTL_" + c, lab, band) for c, lab, _f, band in BLOCK])] + [
        (name, [(f"RM_{k}_{c}", lab, band) for c, lab, _f, band in BLOCK]) for k, name in _rms()]


def _rout_src():
    sel = [f"SUM({f}) AS TTL_{c}" for c, _l, f, _b in BLOCK]
    sel += [f"SUM(IFF({_KEY_SQL} = '{k}', {f}, 0)) AS RM_{k}_{c}" for k, _name in _rms() for c, _l, f, _b in BLOCK]
    return (f"(SELECT ROUTING_NO, MAX(FUNCTION) AS FUNCTION, MAX(ROUTING_NAME) AS ROUTING_NAME, {', '.join(sel)}, MAX(LAST_REFRESHED) AS LAST_REFRESHED"
            f" FROM {T_DATA} WHERE IS_STEP = 'YES' GROUP BY ROUTING_NO) bdr")


def _cid(col, kind):
    return ("_d_" if kind == "t" else "m_") + (col if kind == "t" else col.lower())


def _make(code, sp):
    """The grid of one sheet. Also used by mis_bd_gap_explorers.py, whose sheets give the optional keys: api, key, cfg, name, stem,
    ready_sql (as-of + rows, when an empty sheet must still open), labels (headings that change with the month), heads, bands_css, dec (decimals of a number column), notice (the data line under the title)."""
    rout = code == "rout"
    src = _rout_src if rout else (lambda: sp["src"])
    cache = {"at": 0.0, "val": None}

    def columns():
        cols = list(sp["cols"])
        return cols + [(c, lab, "s") for _b, cs in _rout_blocks() for c, lab, _band in cs] if rout else cols

    def bands():
        if rout:
            out = collections.OrderedDict()
            for block, cs in _rout_blocks():
                for c, _lab, band in cs:
                    out.setdefault(f"{block} / {band}", []).append(c)
            return list(out.items())
        return sp.get("bands") or []

    def catalogue():
        band_of = {c: b for b, cs in bands() for c in cs}
        sql = {"n": _one, "s": lambda c: f"SUM({c})", "p": lambda c: f"100 * AVG({c})"}
        groups = collections.OrderedDict([("ROUTING", [{"id": "m_sno", "label": "SR. NO.", "fmt": "q", "sql": sp["sno_sql"]}])])
        for c, lab, k in columns():
            if k != "t":
                groups.setdefault(band_of.get(c, "ROUTING"), []).append({"id": _cid(c, k), "label": lab, "fmt": "p" if k == "p" else "q", "sql": sql[k](c)})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        base = {c for c, _l, _k in columns()} | {sp["sno"], "LAST_REFRESHED"} | set(sp["grain"])
        base |= {c for _k, _l, col, name in sp["levels"] for c in (col, name) if c}
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": sorted(base)}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        if rout:
            _rms(refresh)
        _n, rows = _read(sp.get("ready_sql") or f"SELECT MAX(LAST_REFRESHED), COUNT(*) FROM {src()}")
        ref, n = rows[0] if rows else (None, 0)
        ref, ready = str(ref or ""), None
        if n or (ref and sp.get("ready_sql")):
            ready = {"run_id": ref, "as_of": ref[:10], "status": "OK", "started_at": None, "finished_at": ref, "rows": int(n),
                     "requested_by": None, "build_id": f"{ref}:{int(n)}"}
        val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": catalogue() if ready else None,
               "notices": [sp.get("notice") or f"BD routing portal data only, loaded {ref} (about 09:10, 13:10, 17:10 and 20:10 IST)."] if ready else []}
        cache.update(at=time.time(), val=val)
        return val

    dims = [(c, lab) for c, lab, k in sp["cols"] if k == "t"]
    levels = collections.OrderedDict((k, (lab, col, name)) for k, lab, col, name in sp["levels"])
    lv = list(levels)
    ex = Explorer(
        key=sp.get("key") or "bdr" + code, prefix=f"{sp.get('api') or API}/{code}", name=sp.get("name") or "BD Routing - " + sp["title"], read=_read, connect=_connect, meta=meta,
        source=lambda ready: src(), source_label=sp.get("source_label") or "PULSE.V_RTG_BD_ROUTING_RPT (BD routing portal)", levels=levels,
        presets={"store": lv[:1] + lv[-1:], "product": lv[:1]}, cfg_table=sp.get("cfg") or f"{SCH}.BD_ROUTING_{code.upper()}_EXP_CONFIG",
        default_cols=["m_sno"] + [_cid(c, k) for c, _l, k in sp["cols"] if k != "t"], tile_sql={}, grain=sp["grain"], first_dims=dims,
        unique_grain=True, detail_levels=[], level_order={k: "1" for k in lv}, search=lv, rank_sql="COUNT(*)",
        sort_re=r"^m_sno$", file_stem=sp.get("stem") or "BD_ROUTING_" + code.upper())
    engine_config = ex.config

    def default_layout():
        cols = columns()
        ids = {c: _cid(c, k) for c, _l, k in cols}
        order = ["m_sno"] + [ids[c] for c, _l, _k in cols]
        fz = order[:sp["frozen"]]
        return {"order": order, "frozen": {k: 1 for k in fz}, "outline": {ids[c]: 1 for c in sp["fold"] if c in ids},
                "groups": [{"name": sp["title"], "cols": fz}] + [{"name": b, "cols": [ids[c] for c in cs]} for b, cs in bands()]}

    def default_formats():
        head = {"al": "c", "bg": sp["head"], "fc": sp["fg"], "b": 1, "wr": 1}
        blocks = {c for _b, cs in bands() for c in cs} if rout else set()
        out = {"m_sno": {"head": dict(head), "cell": {"al": "c", "bg": WHITE, "fc": BLACK}, "num": {"dec": 0, "sep": "none"}}}
        for c, _lab, k in columns():
            f = {"head": dict(head, bg=HEAD_BLOCK, fc=BLACK) if c in blocks else dict(head, bg=(sp.get("heads") or {}).get(c, sp["head"])),
                 "cell": {"al": "l" if c in LEFT else "c", "bg": WHITE, "fc": BLACK}}
            if k != "t":
                f["num"] = {"dec": (sp.get("dec") or {}).get(c, 0), "sep": "none"}
            out[_cid(c, k)] = f
        return out

    def config(refresh=False):
        """Until an admin saves, the Excel's order, blocks, folds and colours are the layout (nothing is written); after a
        save the saved keys win. The RM blocks always follow the data: a new RM's block is added after the saved ones."""
        v = dict(engine_config(refresh))
        dflt = default_layout()
        lay = dict(v.get("layout") or {})
        if not v.get("updated_by"):
            lay = dict(dflt, **lay)
            if rout:
                v["cols"] = [k for k in dflt["order"] if k.startswith("m_")]
        elif rout:
            new = [k for k in dflt["order"] if k.startswith("m_rm_") and k not in v["cols"]]
            v["cols"] = list(v["cols"]) + new
            if lay.get("order"):
                lay["order"] = list(lay["order"]) + [k for k in new if k not in lay["order"]]
            if lay.get("groups"):
                lay["groups"] = list(lay["groups"]) + [g for g in dflt["groups"] if g["cols"][0] in new]
        fm = default_formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        if sp.get("bands_css"):   # headings and block colours of the sheet, read by the page
            names = {("m_sno" if c == sp["sno"] else _cid(c, k)): lab for c, lab, k in columns()}
            v.update(bands=sp["bands_css"], labels=dict(names, **(sp["labels"]() if sp.get("labels") else {}), **(v.get("labels") or {})))
        return dict(v, layout=lay, formats=fm)

    ex.config = config
    return ex


EXPLORERS = collections.OrderedDict((code, _make(code, sp)) for code, sp in SHEETS.items())


def routers():
    return [e.router for e in EXPLORERS.values()]
