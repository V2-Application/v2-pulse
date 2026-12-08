"""PO Variant Explorer (12-Nov-2026, user: "add PO variant / PO pending reports as presets"): DFS's Snowflake MIS
"PO Variant Article" and "Variant Article PO Pending" pages as a drill-down explorer (same engine as the ST-MJ Explorer -
pulse/modules/mis_explorer_engine.py).
THE NUMBERS ARE DFS'S OWN SNAPSHOTS. Snowflake builds V2RETAIL.PULSE.PO_VAR_EXP (procedure PULSE.SP_REFRESH_PO_VAR_EXP,
task PULSE.TASK_REFRESH_PO_VAR_EXP 05:00 / 07:00 / 09:00 IST, log PULSE.PO_VAR_EXP_META) from
    GOLD.VW_PO_PENDING_DAILY_SNAP   the open PO lines (pending > 0) of the newest snapshot   K = 'PO'
    GOLD.VW_GRC_DAILY_SNAP          every GRC line up to that day (reversals / returns negative) K = 'GRC'
with the product master (AKS_SILVER.SLV_PRODUCT_MASTER_SNAP) and the store master joined, and the marks the columns need:
W_TD / W_LW / W_MTD / W_YTD (the line's PO date for PO lines, GRC date for GRC lines, in the window ending on the as-of
day; YTD from 1 April), OVD (open line whose delivery date is before the as-of day) and DEL_M (delivery month, 0 = the
as-of month). As DFS: PO-raised figures cover open lines only (closed lines are not in the snapshot).
Checked 12-Nov-2026 against DFS's page: 1,18,837 open lines, pending 6,32,94,679.37 pcs / 13,07,72,05,671.88 Rs,
14,88,992 GRC lines, 41,70,98,788.64 pcs / 53,66,91,42,540.92 Rs - all equal.
"""
import collections
import logging
import threading
import time
from datetime import date

from .mis_explorer_engine import Explorer, make_reader

log = logging.getLogger("pulse.po_var_explorer")
SCH = "V2RETAIL.PULSE"
T_DATA, T_META, PROC = f"{SCH}.PO_VAR_EXP", f"{SCH}.PO_VAR_EXP_META", f"{SCH}.SP_REFRESH_PO_VAR_EXP"
_read, _connect = make_reader("mis-po-var-explorer")
WINDOWS = [("TD", "W_TD", "TD"), ("LW", "W_LW", "LW"), ("MTD", "W_MTD", "MTD"), ("YTD", "W_YTD", "YTD")]
MON3 = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
# DFS plan levels (sf_var_po.py PLAN_LEVELS) and the four plan measures in DFS's band order
PLAN_LEVELS = [("MAJ", "MAJ CAT"), ("SZ", "Size"), ("SEG", "Segment"), ("VND", "Vendor"), ("YRN", "Fabric MVGR (Yarn)"),
               ("FIT", "Fit"), ("CLR", "Colour"), ("GAC", "Gen-Art x Colour")]
PLAN_MEAS = [("PP", "INT-PR-Q"), ("PR", "AUTO-PR-Q"), ("OP", "OTB-Q"), ("OR", "AUTO-OTB-Q")]
PLAN_TAG = {"MAJ": "MJ", "SZ": "SZ", "SEG": "SEG", "VND": "VND", "YRN": "YRN", "FIT": "FIT", "CLR": "CLR", "GAC": "GEN-CLR"}

_META_CACHE = {"at": 0.0, "val": None}
_thread = {"t": None, "by": None, "at": None}


def _catalogue(cols, as_of):
    have = set(cols)
    groups = []

    def g(name, items):
        items = [{"id": i, "label": lab, "fmt": f, "sql": s} for i, lab, f, s in items]
        if items:
            groups.append({"group": name, "cols": items})
    g("Open book", [
        ("OB__PEND_Q", "PEND-Q", "q", "SUM(PEND_QTY)"), ("OB__PEND_V", "PEND-V", "v", "SUM(PEND_VAL)"),
        ("OB__OVD_Q", "OVD-Q", "q", "SUM(IFF(OVD = 1, PEND_QTY, 0))"), ("OB__OVD_V", "OVD-V", "v", "SUM(IFF(OVD = 1, PEND_VAL, 0))"),
        ("OB__PO_Q", "OPEN PO-Q", "q", "SUM(IFF(K = 'PO', PO_QTY, 0))"), ("OB__PO_V", "OPEN PO-V", "v", "SUM(IFF(K = 'PO', PO_VAL, 0))"),
        ("OB__LINES", "OPEN LINES", "q", "SUM(IFF(K = 'PO', 1, 0))")])
    for w, flag, lab in WINDOWS:
        g(f"PO raised · {w}", [
            (f"PR_{w}__PO_Q", f"{lab} PO-Q", "q", f"SUM(IFF(K = 'PO' AND {flag} = 1, PO_QTY, 0))"),
            (f"PR_{w}__PO_V", f"{lab} PO-V", "v", f"SUM(IFF(K = 'PO' AND {flag} = 1, PO_VAL, 0))"),
            (f"PR_{w}__PEND_Q", f"{lab} PEND-Q", "q", f"SUM(IFF(K = 'PO' AND {flag} = 1, PEND_QTY, 0))"),
            (f"PR_{w}__PEND_V", f"{lab} PEND-V", "v", f"SUM(IFF(K = 'PO' AND {flag} = 1, PEND_VAL, 0))")])
    for w, flag, lab in WINDOWS:
        g(f"GRC · {w}", [
            (f"GR_{w}__GRC_Q", f"{lab} GRC-Q", "q", f"SUM(IFF(K = 'GRC' AND {flag} = 1, GRC_QTY, 0))"),
            (f"GR_{w}__GRC_V", f"{lab} GRC-V", "v", f"SUM(IFF(K = 'GRC' AND {flag} = 1, GRC_VAL, 0))")])
    # pending by delivery month: CM (the as-of month) ... CM+11, the month named as DFS does ("CM+1 DEC-26")
    try:
        y, m = int(str(as_of)[:4]), int(str(as_of)[5:7])
    except (TypeError, ValueError):
        y, m = date.today().year, date.today().month
    dm = []
    for n in range(12):
        mm, yy = (m - 1 + n) % 12, y + (m - 1 + n) // 12
        tag = ("CM" if n == 0 else f"CM+{n}") + f" {MON3[mm]}-{str(yy)[2:]}"
        dm += [(f"DM_{n}__PEND_Q", f"{tag} PEND-Q", "q", f"SUM(IFF(DEL_M = {n}, PEND_QTY, 0))"),
               (f"DM_{n}__PEND_V", f"{tag} PEND-V", "v", f"SUM(IFF(DEL_M = {n}, PEND_VAL, 0))")]
    g("Pending by delivery month", dm)
    # PURCHASE PLAN (16-Nov-2026, user: "DFS PO variant article got Auto PR and PR - add them"): DFS's MONTHS-layout
    # plan columns (sf_var_po.py, 13-Nov-2026) per plan level and delivery band - INT-PR-Q (purchase plan), AUTO-PR-Q
    # (Auto PR), OTB-Q / AUTO-OTB-Q (open to buy) - built by PULSE.SP_REFRESH_PO_VAR_EXP into PLX_<lvl>_<band>__<m>.
    # The plan is per KEY (maj-cat, or maj-cat x size ...) and repeats on every line of its key, so a group adds up
    # its DISTINCT keys: PLX = key id x 1e12 + value, PLK = key id x 1e12 -> SUM(DISTINCT PLX) - SUM(DISTINCT PLK).
    # 16-Nov-2026 (user: "show it month-wise like Plan Store Live"): one group per delivery month, ids U_<yyyymm>__<lvl>_<m>
    # - the page's month columns (M1 / M2, the month picked in the heading), each measure listed once in the picker
    for n in range(12):
        mm, yy = (m - 1 + n) % 12, y + (m - 1 + n) // 12
        items = []
        for lv, _lname in PLAN_LEVELS:
            for mz, lab in PLAN_MEAS:
                c = f"PLX_{lv}_{n}__{mz}"
                if c in have and f"PLK_{lv}" in have:
                    items.append((f"U_{yy}{mm + 1:02d}__{lv}_{mz}", f"{lab} ({PLAN_TAG[lv]})", "q",
                                  f"SUM(DISTINCT {c}) - SUM(DISTINCT IFF({c} IS NULL, NULL, PLK_{lv}))"))
        g(f"Purchase plan · {MON3[mm].title()} {yy}", items)
    if "PLK_MAJ" in have:
        # DFS: "just create column, default value is 0" (AUTO-GRC-Q / -V, beside GRC-MTD)
        g("Purchase plan · Auto GRC", [("PL__AUTO_GRC_Q", "AUTO-GRC-Q", "q", "0"), ("PL__AUTO_GRC_V", "AUTO-GRC-V", "v", "0")])
    need = {"K", "PEND_QTY", "PEND_VAL", "PO_QTY", "PO_VAL", "GRC_QTY", "GRC_VAL", "OVD", "DEL_M", "W_TD"}
    if not need <= have:
        groups = []
    return {"groups": groups, "byId": {c["id"]: c for gg in groups for c in gg["cols"]}, "cols": list(cols)}


def _log(refresh=False):
    if not refresh and _META_CACHE["val"] is not None and time.time() - _META_CACHE["at"] < 60:
        return _META_CACHE["val"]
    try:
        _n, rows = _read(f"SELECT RUN_ID, AS_OF, STATUS, STARTED_AT, FINISHED_AT, ROWS_N, MSG FROM {T_META}"
                         f" ORDER BY STARTED_AT DESC NULLS LAST, RUN_ID DESC LIMIT 20")
    except Exception as e:  # noqa: BLE001
        if "does not exist" in str(e) or "not authorized" in str(e):
            rows = []
        else:
            raise
    hist = []
    for r in rows:
        h = dict(zip(["run_id", "as_of", "status", "started_at", "finished_at", "rows", "error"], r))
        for k in ("as_of", "started_at", "finished_at"):
            h[k] = h[k].isoformat() if h[k] is not None and hasattr(h[k], "isoformat") else h[k]
        h["status"] = "BUILDING" if h["status"] == "RUNNING" else h["status"]
        h["requested_by"] = None
        hist.append(h)
    _n, cols = _read("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
                     " AND TABLE_NAME = 'PO_VAR_EXP' ORDER BY ORDINAL_POSITION")
    val = {"hist": hist, "cols": [c for (c,) in cols]}
    _META_CACHE.update(at=time.time(), val=val)
    return val


def _meta(refresh=False):
    lg = _log(refresh)
    hist = lg["hist"]
    ok = next((h for h in hist if h["status"] == "OK"), None)
    latest = hist[0] if hist else None
    t = _thread["t"]
    if t is not None and t.is_alive() and (latest is None or latest["status"] != "BUILDING"):
        latest = {"status": "REQUESTED", "requested_by": _thread["by"], "as_of": None, "started_at": _thread["at"]}
    ready = dict(ok, build_id=f"{ok['run_id']}@{ok['started_at']}") if ok else None
    return {"ready": ready, "latest": latest, "history": hist[:10],
            "cat": _catalogue(lg["cols"], ok["as_of"]) if ok and lg["cols"] else None,
            "notices": ["PO-raised figures cover the open lines only, as in DFS: fully received or closed lines are not in "
                        "the pending snapshot. GRC columns count every receipt in the window against any PO (reversals "
                        "and returns negative). Delivery months are the open lines' pending by delivery date.",
                        "Purchase plan columns (INT-PR, AUTO-PR, OTB) are DFS's: one value per plan key (maj-cat, or maj-cat x "
                        "size / segment / vendor / yarn / fit / colour), shown in full on every row that has a line of that key, "
                        "and totalled over the distinct keys - so they do not add down the rows. OTB counts pending and this "
                        "month's GRC company-wide for the key."]}


def _rebuild(ctx):
    """Rebuild the table now (forced), in the background - about a minute."""
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"queued": False, "status": "BUILDING"}
    last = (_log(True)["hist"] or [None])[0]
    if last and last["status"] == "BUILDING":
        return {"queued": False, "status": "BUILDING"}

    def run():
        conn = _connect(compute=True)
        try:
            conn.cursor().execute(f"CALL {PROC}(TRUE)")
        except Exception:  # noqa: BLE001 - the procedure logs its own failure in the META table
            log.exception("PO variant explorer refresh failed")
        finally:
            conn.close()
            _META_CACHE["val"] = None
    th = threading.Thread(target=run, name="po-var-refresh", daemon=True)
    _thread.update(t=th, by=ctx.emp_code, at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    th.start()
    _META_CACHE["val"] = None
    return {"queued": True}


LEVELS = collections.OrderedDict([
    ("ZONE", ("Zone", "ZONE", None)),
    ("REG", ("Region", "REG", None)),
    ("STATE", ("State", "STATE", None)),
    ("ST", ("Store / site", "ST_CD", "ST_NM")),
    ("ST_TYP", ("Store type", "ST_TYP", None)),
    ("ST_STAT", ("Store status", "ST_STAT", None)),
    ("SEG", ("Segment", "SEG", None)),
    ("DIV", ("Division", "DIV", None)),
    ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None)),
    ("MC", ("MC", "MC_CODE", "MC_DESC")),
    ("GEN_ART", ("Generic article", "GEN_ART_NUMBER", "GEN_ART_DESC")),
    ("ART", ("Variant article", "ARTICLE_NUMBER", "ARTICLE_DESC")),
    ("COLOR", ("Colour", "NEW_COLOR_CODE", "NEW_COLOR_DESC")),
    ("SIZE", ("Size", "NEW_SIZE_DESC", None)),
    ("MRP", ("MRP", "MRP", None)),
    ("REG_SEG", ("Range segment", "REG_SEG", None)),
    ("VENDOR", ("Vendor (merged)", "MERGE_VENDOR_CODE", "MERGE_VENDOR_NAME")),
    ("VND", ("PO vendor", "VENDOR_CODE", "VENDOR_NAME")),
    ("VND_DESIGN", ("Vendor design", "VENDOR_DESIGN", None)),
    ("FIT", ("Fit", "M_FIT", None)),
    ("FAB1", ("Fabric (MVGR 1)", "M_FAB_MAIN_MVGR_1", None)),
    ("FAB2", ("Fabric (MVGR 2)", "M_FAB_MAIN_MVGR_2", None)),
    ("M_WEAVE_01", ("Weave 01", "M_WEAVE_01", None)),
    ("M_WEAVE_02", ("Weave 02", "M_WEAVE_02", None)),
    ("M_BODY_STYLE", ("Body style", "M_BODY_STYLE", None)),
    ("NATURE", ("Nature of article", "NATURE_OF_ARTICLE", None)),
    ("ART_STATUS", ("Article status", "ART_STATUS", None)),
    ("SSN", ("Season", "SSN", None)),
    ("KIND", ("PO / GRC line", "K", None)),
    ("PO", ("PO number", "PO_NUMBER", None)),
    ("PO_LINE", ("PO line", "PO_ITEM", None)),
    ("PO_DT", ("PO date", "PO_DATE", None)),
    ("DEL_DT", ("Delivery date", "DELIVERY_DATE", None)),
    ("PO_STATUS", ("PO status", "PO_STATUS", None)),
    ("PO_TYPE", ("PO type", "PO_TYPE", None)),
    ("PGR", ("Purchasing group", "PGR", None)),
    ("GRC_NO", ("GRC number", "GRC_NUMBER", None)),
    ("GRC_DT", ("GRC date", "GRC_DATE", None)),
    ("MOVEMENT", ("Movement", "MOVEMENT", None)),
])

EXP = Explorer(
    key="povar", prefix="/api/v1/mis/po-var-explorer", name="PO Variant Explorer", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: T_DATA,
    source_label="GOLD.VW_PO_PENDING_DAILY_SNAP + GOLD.VW_GRC_DAILY_SNAP (DFS PO Variant Article)", levels=LEVELS,
    presets={"store": ["ZONE", "ST", "MAJ_CAT", "GEN_ART", "ART"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT", "GEN_ART", "ART"]},
    cfg_table=f"{SCH}.PO_VAR_EXP_CONFIG",
    default_cols=["OB__PEND_Q", "OB__PEND_V", "OB__OVD_Q", "OB__OVD_V", "PR_MTD__PO_Q", "PR_MTD__PO_V", "PR_YTD__PO_Q",
                  "GR_MTD__GRC_Q", "GR_MTD__GRC_V", "GR_YTD__GRC_Q", "DM_0__PEND_Q", "DM_1__PEND_Q", "DM_2__PEND_Q"],
    tile_sql={"T_PEND_Q": "SUM(PEND_QTY)", "T_PEND_V": "SUM(PEND_VAL)", "T_OVD_Q": "SUM(IFF(OVD = 1, PEND_QTY, 0))",
              "T_GRC_MTD_Q": "SUM(IFF(K = 'GRC' AND W_MTD = 1, GRC_QTY, 0))", "T_GRC_MTD_V": "SUM(IFF(K = 'GRC' AND W_MTD = 1, GRC_VAL, 0))",
              "T_LINES": "SUM(IFF(K = 'PO', 1, 0))"},
    grain=["LINE_ID"],
    first_dims=[("K", "PO / GRC"), ("ST_CD", "Store"), ("ST_NM", "Store name"), ("PO_NUMBER", "PO number"), ("PO_ITEM", "PO line"),
                ("PO_DATE", "PO date"), ("DELIVERY_DATE", "Delivery date"), ("ARTICLE_NUMBER", "Variant article"),
                ("ARTICLE_DESC", "Article description"), ("SEG", "Segment"), ("MAJ_CAT", "Maj-cat"), ("GEN_ART_NUMBER", "Generic article"),
                ("VENDOR_CODE", "Vendor code"), ("VENDOR_NAME", "Vendor"), ("PO_STATUS", "PO status"), ("GRC_NUMBER", "GRC number"),
                ("GRC_DATE", "GRC date")],
    search=["ST", "MAJ_CAT", "GEN_ART", "ART", "VENDOR", "VND", "PO"], rank_sql="SUM(PEND_VAL)", sort_re=r"^OB__PEND_V$",
    file_stem="PO_VARIANT", rebuild=_rebuild, unique_grain=True)

router = EXP.router
