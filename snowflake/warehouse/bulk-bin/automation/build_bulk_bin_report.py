"""Build the RDC bulk-bin movement report (DH24 + DW01) from Snowflake into the xlsb template.

Bulk bins = LAGP.KOBER (picking area) BLK (BULK BIN) / BLF (MSA FLOOR BINS), every storage type.
Content = WM stock (LQUA) + HUs on pallets parked in those bins (ZCLA_PALETTE -> ZCLA_HU -> VEKP/VEPO).
Usage: python build_bulk_bin_report.py [--sf]   (--sf = Snowflake tables only, no live SAP lookups; files end -SF)
"""
import collections
import datetime as dt
import json
import os
import shutil
import sys
import time
import urllib.request
from decimal import Decimal

import win32com.client

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect, col_letter  # noqa: E402  (shared key-pair Snowflake login)

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.dirname(HERE)
TEMPLATE = os.path.join(REPORT_DIR, "RDC-BULK-BIN-MVMT-REPORT-2026-09-29.xlsb")
SHEET = "BULK BIN-HU-ART-WISE"
FIRST_ROW = 11          # row 10 = template helper-formula row, rows 8/9 = SUM/SUBTOTAL totals
CHUNK = 50000           # rows per COM write
NCOLS = 45              # template A..AP + AQ CURRENT HU STATUS, AR STATUS DATE, AS HU DEST
PLANTS = {"DH24": "FRK", "DW01": "KOL"}
TEXT_COLS = range(1, 16)  # A..O (incl. HU NO)
EXCEL_EPOCH = dt.date(1899, 12, 30)


def cell(v):
    if v is None:
        return ""
    if isinstance(v, Decimal):
        f = float(v)
        return int(f) if f.is_integer() else f
    if isinstance(v, dt.date):
        return (v - EXCEL_EPOCH).days
    return v


def to_row(d):
    """SQL row as dict (bulk_bin_mvmt.sql column names) -> 45 report columns A..AS."""
    vals = [d["RDC_CD"], d["RDC_NM"], d["LOB"], d["LGORT"], d["FLR"], d["SEC"], d["ROW_NO"], d["GND"],
            d["LGTYP"], d["LGPLA"], d["BIN_STATUS"], d["STATUS_GF"], d["PLT"], d["HU_NO"], d["HU_TYPE"],
            d["DIV"], d["MAJ_CAT"], d["ART_NO"], d["ARTICLE_DESC"], d["LAST_MOV"], d["AGING"], d["HU_QTY"],
            d["OP_QTY"], d["OP_VAL"], d["CL_QTY"], d["CL_VAL"], d["TD_IN"], d["TD_OUT"], d["MTD_IN"], d["MTD_OUT"],
            d["TTL_QTY"], d["BIN_TYPE"], None,
            d["PEND_QTY"], 0, 0, d["PEND_QTY"],          # V04 / V05 / V06 / TTL pick pending
            None, None, None, None,
            {"HU": "HU ON PALLET", "PAL": "PALLET (NO HU)"}.get(d["SRC"], "WM STOCK"),
            d["HU_STATUS"], d["STATUS_DATE"], d["HU_DEST"]]
    return tuple(cell(v) for v in vals)


def summary(recs):
    """Bin-level counts/qty per (plant, LOB) for the SUMMARY sheet."""
    bins = {}
    for d in recs:
        k = (d["RDC_CD"], d["LGTYP"], d["LGPLA"])
        b = bins.setdefault(k, {"lob": d["LOB"], "gf": d["STATUS_GF"], "qty": 0.0, "arts": set(), "last": None})
        q = float(d["CL_QTY"])
        b["qty"] += q
        if q > 0:
            b["arts"].add(d["ART_NO"])
        if d["LAST_MOV"] is not None and (b["last"] is None or d["LAST_MOV"] > b["last"]):
            b["last"] = d["LAST_MOV"]
    cl_d = recs[0]["CL_DATE"]
    out = collections.defaultdict(lambda: [0, 0.0])

    def add(label, werks, lob, q):
        out[(label, werks, lob)][0] += 1
        out[(label, werks, lob)][1] += q

    for (werks, _, _), b in bins.items():
        q, lob = b["qty"], b["lob"]
        full = q > 0
        add("TTL BIN", werks, lob, q)
        add("FULL" if full else "EMPTY", werks, lob, q)
        if full and q < 5:
            add("< 5", werks, lob, q)
        if full and q < 10:
            add("< 10", werks, lob, q)
        if full and b["last"]:
            age = (cl_d - dt.datetime.strptime(str(int(b["last"])), "%Y%m%d").date()).days
            for d in (30, 60, 90, 120):
                if age > d:
                    add(f"AGE{d}", werks, lob, q)
        if b["gf"] == "F1":
            add("F1", werks, lob, q)
        if b["gf"] == "G1":
            add("G1", werks, lob, q)
        if full:
            add("SINGLE" if len(b["arts"]) == 1 else "MIX", werks, lob, q)
    return out


EXT_LABELS_SQL = """
SELECT DISTINCT h.SAP_HU
FROM   V2RETAIL.BRONZE.ZCLA_HU h
JOIN   V2RETAIL.BRONZE.ZCLA_PALETTE z ON z.PALETTE = h.PALETTE
WHERE  z.LGPLA IN (SELECT LGPLA FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND KOBER IN ('BLK', 'BLF'))
  AND  NOT EXISTS (SELECT 1 FROM V2RETAIL.BRONZE.VEKP k WHERE k.EXIDV = h.SAP_HU)
"""


SF_ONLY = "--sf" in sys.argv   # build from Snowflake tables only (no live SAP lookups)
# SAP-assisted runs persist the two SAP lookups in GOLD so the GOLD views (create_gold_views.py) can use them;
# --sf runs only use session temp tables and never touch the GOLD copies.
EXTMAP = "V2RETAIL.MIS_REPORTS.TMP_BULK_EXT_HU" if SF_ONLY else "V2RETAIL.GOLD.BULK_BIN_SAP_EXREF"
VIAHUB = "V2RETAIL.MIS_REPORTS.TMP_BULK_VIA_HUB" if SF_ONLY else "V2RETAIL.GOLD.BULK_BIN_SAP_VIA_HUB"
GOLD_ROLE = "PROGRAMMER_DEV_ROLE"


def load_ext_map(conn):
    """HU labels on bulk pallets that are not SAP HUs are external box labels: resolve them via SAP ZWM_EXREF
    (not replicated to Snowflake) and stage the map in a session temp table."""
    cur = conn.cursor()
    if SF_ONLY:   # Snowflake copy of ZWM_EXREF (sparse)
        cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {EXTMAP} AS SELECT EXIDV AS EXT_HU, SAP_HU, CURRENT_TIMESTAMP() AS LOADED_AT "
                    f"FROM V2RETAIL.BRONZE.ZWM_EXREF WHERE NULLIF(SAP_HU, '') IS NOT NULL")
        print(f"external HU labels: Snowflake ZWM_EXREF only, {cur.execute(f'SELECT COUNT(*) FROM {EXTMAP}').fetchone()[0]} mappings", flush=True)
        return
    labels = [r[0] for r in conn.cursor().execute(EXT_LABELS_SQL) if r[0] and "'" not in r[0]]
    pairs = []
    for i in range(0, len(labels), 150):
        w = "EXIDV IN (" + ",".join(f"'{x}'" for x in labels[i:i + 150]) + ")"
        res = sap_call("sap_read_table", {"table": "ZWM_EXREF", "env": "prod", "fields": ["EXIDV", "SAP_HU"],
                                           "where": w, "limit": 5000})
        pairs += [(r["EXIDV"], r["SAP_HU"]) for r in res["rows"] if r["SAP_HU"]]
    cur = conn.cursor()
    # cumulative map (a label -> SAP HU pairing never changes): stage, then merge into the GOLD table
    cur.execute(f"CREATE TABLE IF NOT EXISTS {EXTMAP} (EXT_HU VARCHAR, SAP_HU VARCHAR, LOADED_AT TIMESTAMP_LTZ)")
    cur.execute("CREATE OR REPLACE TEMPORARY TABLE V2RETAIL.MIS_REPORTS.TMP_BULK_EXT_STAGE (EXT_HU VARCHAR, SAP_HU VARCHAR)")
    if pairs:
        cur.executemany("INSERT INTO V2RETAIL.MIS_REPORTS.TMP_BULK_EXT_STAGE VALUES (%s, %s)", pairs)
    cur.execute(f"""MERGE INTO {EXTMAP} t
        USING (SELECT EXT_HU, MAX(SAP_HU) AS SAP_HU FROM V2RETAIL.MIS_REPORTS.TMP_BULK_EXT_STAGE GROUP BY 1) s
        ON t.EXT_HU = s.EXT_HU
        WHEN MATCHED AND t.SAP_HU <> s.SAP_HU THEN UPDATE SET SAP_HU = s.SAP_HU, LOADED_AT = CURRENT_TIMESTAMP()
        WHEN NOT MATCHED THEN INSERT VALUES (s.EXT_HU, s.SAP_HU, CURRENT_TIMESTAMP())""")
    print(f"external HU labels: {len(labels)}, resolved in SAP: {len(pairs)}", flush=True)


VIA_HU_SQL = f"""
WITH pal AS (SELECT PALETTE FROM V2RETAIL.BRONZE.ZCLA_PALETTE
             WHERE LGPLA IN (SELECT LGPLA FROM V2RETAIL.BRONZE.LAGP WHERE LGNUM = 'V2R' AND KOBER IN ('BLK', 'BLF'))),
h AS (SELECT DISTINCT COALESCE(x.SAP_HU, z.SAP_HU) AS EXIDV FROM V2RETAIL.BRONZE.ZCLA_HU z
      JOIN pal ON pal.PALETTE = z.PALETTE LEFT JOIN {EXTMAP} x ON x.EXT_HU = z.SAP_HU)
SELECT DISTINCT EXIDV FROM (   -- HUs that left the bin: loaded, or original delivery goods-issued
    SELECT EXIDV FROM V2RETAIL.BRONZE.ZWM_HU_PGI WHERE EXIDV IN (SELECT EXIDV FROM h)
    UNION
    SELECT k.EXIDV FROM V2RETAIL.BRONZE.VEKP k JOIN V2RETAIL.BRONZE.LIKP l ON l.VBELN = k.VPOBJKEY
    WHERE  k.EXIDV IN (SELECT EXIDV FROM h) AND l.WBSTK = 'C')
"""
VIA_FIELDS = ["EXIDV", "DELIVERY", "STORE_WERKS", "STORE_VBELN"]


def load_via_hub(conn):
    """Hub -> store leg for HUs PGI'd to a hub: SAP live ZWM_VIA_HUB (the Snowflake copies lack the STORE_* fields)."""
    if SF_ONLY:   # Snowflake copies: ZWM_VIA_HUB (STORE_* filled, stops 2026-07-10) + ZWM_VIA_HUB_OD (current)
        conn.cursor().execute(f"""CREATE OR REPLACE TEMPORARY TABLE {VIAHUB} AS
            SELECT EXIDV, DELIVERY, STORE_WERKS, STORE_VBELN, CURRENT_TIMESTAMP() AS LOADED_AT FROM V2RETAIL.BRONZE.ZWM_VIA_HUB
            UNION ALL
            SELECT HU_ID, DELIV_NO, STORE_WERKS, STORE_DELIV, CURRENT_TIMESTAMP() FROM V2RETAIL.BRONZE.ZWM_VIA_HUB_OD""")
        print("hub journey: Snowflake ZWM_VIA_HUB + ZWM_VIA_HUB_OD", flush=True)
        return
    hus = [r[0] for r in conn.cursor().execute(VIA_HU_SQL)]
    rows = []
    for i in range(0, len(hus), 150):
        w = "EXIDV IN (" + ",".join(f"'{x}'" for x in hus[i:i + 150]) + ")"
        res = sap_call("sap_read_table", {"table": "ZWM_VIA_HUB", "env": "prod", "fields": VIA_FIELDS,
                                           "where": w, "limit": 5000})
        rows += [tuple(r[f] for f in VIA_FIELDS) for r in res["rows"]]
    cur = conn.cursor()
    cur.execute(f"CREATE TABLE IF NOT EXISTS {VIAHUB} (EXIDV VARCHAR, DELIVERY VARCHAR, STORE_WERKS VARCHAR, "
                f"STORE_VBELN VARCHAR, LOADED_AT TIMESTAMP_LTZ)")
    cur.execute("BEGIN")
    cur.execute(f"DELETE FROM {VIAHUB}")
    if rows:
        cur.executemany(f"INSERT INTO {VIAHUB} VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP())", rows)
    cur.execute("COMMIT")
    print(f"HUs that left the bins: {len(hus)}, ZWM_VIA_HUB rows: {len(rows)}", flush=True)


_rpc_id = 0


def sap_call(tool, args):
    """Call a v2-universal-mcp tool over HTTP with the key configured for Claude Code."""
    global _rpc_id
    _rpc_id += 1
    cfg = json.load(open(os.path.expanduser("~/.claude.json")))["mcpServers"]["v2-universal-mcp"]
    body = json.dumps({"jsonrpc": "2.0", "id": _rpc_id, "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}).encode()
    req = urllib.request.Request(cfg["url"], body, {**cfg["headers"], "Content-Type": "application/json",
                                                    "Accept": "application/json, text/event-stream",
                                                    "User-Agent": "bulk-bin-report/1.0"})
    raw = urllib.request.urlopen(req, timeout=300).read().decode()
    if "data:" in raw:
        raw = [ln[5:] for ln in raw.splitlines() if ln.startswith("data:")][-1]
    res = json.loads(raw)
    if "error" in res:
        raise RuntimeError(res["error"])
    return json.loads(res["result"]["content"][0]["text"])


def main():
    t0 = time.time()
    conn = connect()
    if not SF_ONLY:   # GOLD lookup tables are owned by PROGRAMMER_DEV_ROLE (DATA_PLATFORM_ADMIN cannot create in GOLD)
        conn.cursor().execute(f"USE ROLE {GOLD_ROLE}")
    load_ext_map(conn)
    load_via_hub(conn)
    sql = (open(os.path.join(HERE, "bulk_bin_mvmt.sql")).read()
           .replace("@@EXTMAP@@", EXTMAP).replace("@@VIAHUB@@", VIAHUB))
    cur = conn.cursor().execute(sql)
    cols = [c[0] for c in cur.description]
    recs = [dict(zip(cols, r)) for r in cur]
    conn.close()
    print(f"fetched {len(recs)} rows in {time.time()-t0:.0f}s", flush=True)
    for werks, short in PLANTS.items():
        write_report(werks, short, [d for d in recs if d["RDC_CD"] == werks])
    print(f"done in {time.time()-t0:.0f}s")


SUM_KEYS = ["RDC_CD", "LOB", "LGTYP", "BIN_TYPE", "SRC", "HU_STATUS", "DIV", "MAJ_CAT"]
SUM_LABELS = ["RDC CD", "LOB", "TYP", "BIN TYPE", "CONTENT", "CURRENT HU STATUS", "DIV", "MAJ CAT"]
SUM_MEASURES = (["NO OF BINS", "FULL BINS", "NO OF PALLETS", "NO OF HUs", "NO OF ARTICLES",
             "OP-STK QTY", "CL-STK QTY", "CL-STK VAL", "TD IN", "TD OUT", "MTD IN", "MTD OUT",
             "PICK PEND QTY", "HU QTY"])
SRC_NAME = {"WM": "WM STOCK", "HU": "HU ON PALLET", "PAL": "PALLET (NO HU)"}


def bulk_summary(recs, nkeys):
    """Article/bin/pallet/HU-free roll-up over the first nkeys of SUM_KEYS: counts of those plus quantity totals."""
    groups = {}
    for d in recs:
        k = tuple(d[c] or "" for c in SUM_KEYS)
        k = (k[:4] + (SRC_NAME[d["SRC"]], k[5] or ("-" if d["SRC"] == "WM" else "")) + k[6:])[:nkeys]
        g = groups.setdefault(k, {"bins": set(), "full": set(), "pal": set(), "hu": set(), "art": set(),
                                  "num": [0.0] * 9})
        b = (d["LGTYP"], d["LGPLA"])
        g["bins"].add(b)
        if d["BIN_STATUS"] == "Full":
            g["full"].add(b)
        if d["SRC"] in ("HU", "PAL") and d["PLT"]:
            g["pal"].add(d["PLT"])
        if d["HU_NO"]:
            g["hu"].add(d["HU_NO"])
        if d["ART_NO"] is not None:
            g["art"].add(d["ART_NO"])
        for i, c in enumerate(("OP_QTY", "CL_QTY", "CL_VAL", "TD_IN", "TD_OUT", "MTD_IN", "MTD_OUT", "PEND_QTY", "HU_QTY")):
            g["num"][i] += float(d[c] or 0)
    out = []
    for k in sorted(groups):
        g = groups[k]
        out.append(list(k) + [len(g["bins"]), len(g["full"]), len(g["pal"]), len(g["hu"]), len(g["art"])]
                   + [round(x, 2) for x in g["num"]])
    return out


BIN_KEYS = ["RDC_CD", "LOB", "LGORT", "FLR", "SEC", "ROW_NO", "GND", "LGTYP", "LGPLA", "BIN_STATUS", "STATUS_GF",
            "BIN_TYPE"]
BIN_LABELS = ["RDC CD", "LOB", "SLOC", "FLR", "SEC", "ROW", "GND", "TYP", "BIN", "BIN STATUS", "STATUS GF", "BIN TYPE"]
BIN_MEASURES = ["NO OF PALLETS", "PALLETS", "HUs IN PALLET", "HUs LEFT BIN", "NO OF ARTICLES", "NO OF DIV",
                "SINGLE / MIX", "LAST MOV", "AGING (DAYS)", "WM STK QTY", "HU-IN-PALLET QTY", "OP-STK QTY",
                "CL-STK QTY", "CL-STK VAL", "TD IN", "TD OUT", "MTD IN", "MTD OUT", "PICK PEND QTY"]


def bin_summary(recs):
    """One line per bulk bin: pallets/HUs/articles parked in it and its stock/movement totals."""
    bins = {}
    for d in recs:
        b = bins.setdefault((d["RDC_CD"], d["LGTYP"], d["LGPLA"]),
                            {"key": [d[c] or "" for c in BIN_KEYS], "pal": set(), "hu_in": set(), "hu_out": set(),
                             "art": set(), "div": set(), "last": None, "age": None, "num": [0.0] * 11})
        if d["SRC"] in ("HU", "PAL") and d["PLT"]:
            b["pal"].add(d["PLT"])
        in_bin = d["SRC"] == "WM" or d["HU_STATUS"] == "RDC-IN PALLET"
        if d["HU_NO"]:
            (b["hu_in"] if in_bin else b["hu_out"]).add(d["HU_NO"])
        if in_bin and float(d["CL_QTY"] or 0) > 0 and d["ART_NO"] is not None:
            b["art"].add(d["ART_NO"])
            if d["DIV"]:
                b["div"].add(d["DIV"])
        if in_bin and d["LAST_MOV"] is not None and (b["last"] is None or d["LAST_MOV"] > b["last"]):
            b["last"], b["age"] = d["LAST_MOV"], d["AGING"]
        cl = float(d["CL_QTY"] or 0)
        n = b["num"]
        n[0 if d["SRC"] == "WM" else 1] += cl
        for i, c in enumerate(("OP_QTY", "CL_QTY", "CL_VAL", "TD_IN", "TD_OUT", "MTD_IN", "MTD_OUT", "PEND_QTY"), 2):
            n[i] += float(d[c] or 0)
    out = []
    for k in sorted(bins):
        b = bins[k]
        na = len(b["art"])
        out.append(b["key"] + [len(b["pal"]), ", ".join(sorted(b["pal"])), len(b["hu_in"]), len(b["hu_out"]), na,
                               len(b["div"]), "SINGLE" if na == 1 else "MIX" if na > 1 else "",
                               cell(b["last"]), cell(b["age"])] + [round(x, 2) for x in b["num"]])
    return out


def write_bulk_summary(wb, ws_after, rows, cl_date, short, nkeys, name, head=None, title=None, note=None):
    head = head or SUM_LABELS[:nkeys] + SUM_MEASURES
    kl = col_letter(nkeys)
    sh = wb.Worksheets.Add(None, ws_after)   # positional: (Before, After)
    sh.Name = name
    nc = len(head)
    lc = col_letter(nc)
    sh.Range("A1").Value = f"{short}-RDC " + (title or "BULK BIN SUMMARY") + f" - closing {cl_date:%d-%m-%Y}" + (
        "" if title else " (no article / bin / pallet / HU detail)")
    sh.Range("A1").Font.Bold = True
    sh.Range("A1").Font.Size = 13
    sh.Range("A2").Value = note or ("Counts are distinct within each line. CL-STK = bin stock (WM + HUs still in pallet); "
                                    "HU QTY = pieces in the HUs whatever their current status.")
    sh.Range(f"A4:{lc}4").Value = [head]
    n = len(rows)
    last = 4 + n
    sh.Range(f"A5:{kl}{last}").NumberFormat = "@"
    sh.Range(f"A5:{lc}{last}").Value = rows
    # total row above the header (SUBTOTAL follows the filter)
    sh.Range(f"{kl}3").Value = "TOTAL (filtered)"
    for c in range(nkeys + 1, nc + 1):
        L = col_letter(c)
        sh.Range(f"{L}3").Formula = f"=SUBTOTAL(109,{L}5:{L}{last})"
    hdr = sh.Range(f"A3:{lc}4")
    hdr.Font.Bold = True
    sh.Range(f"A4:{lc}4").Interior.Color = 0x7F3F1F   # dark blue (BGR)
    sh.Range(f"A4:{lc}4").Font.Color = 0xFFFFFF
    sh.Range(f"A4:{lc}4").WrapText = True
    sh.Range(f"A3:{lc}3").Interior.Color = 0xDDEBF7 & 0xFFFFFF
    sh.Range(f"{col_letter(nkeys + 1)}3:{lc}{last}").NumberFormat = "#,##0"
    val = col_letter(head.index("CL-STK VAL") + 1)
    sh.Range(f"{val}3:{val}{last}").NumberFormat = "#,##0.00"
    sh.Range(f"A4:{lc}{last}").Borders.LineStyle = 1
    sh.Range(f"A4:{lc}{last}").AutoFilter()
    for t in ("LAST MOV", "AGING (DAYS)", "SINGLE / MIX"):   # non-quantity columns: plain format
        if t in head:
            c = col_letter(head.index(t) + 1)
            sh.Range(f"{c}5:{c}{last}").NumberFormat = "0" if t != "SINGLE / MIX" else "@"
            sh.Range(f"{c}3").Formula = None
    if "PALLETS" in head:
        c = col_letter(head.index("PALLETS") + 1)
        sh.Range(f"{c}3").Formula = None
        sh.Range(f"{c}5:{c}{last}").NumberFormat = "@"
    sh.Columns(f"A:{lc}").AutoFit()
    if "PALLETS" in head:
        sh.Columns(col_letter(head.index("PALLETS") + 1)).ColumnWidth = 30
    if "CURRENT HU STATUS" in head:
        sh.Columns(col_letter(head.index("CURRENT HU STATUS") + 1)).ColumnWidth = 26
    sh.Rows(4).RowHeight = 30
    sh.Activate()
    sh.Range("A5").Select()
    wb.Application.ActiveWindow.FreezePanes = True
    return n


def write_report(werks, short, raw):
    t0 = time.time()
    cl_date = raw[0]["CL_DATE"]
    rows = [to_row(d) for d in raw]
    n = len(rows)
    if n + FIRST_ROW - 1 > 1048576:
        sys.exit(f"{werks}: too many rows for one sheet")
    name = f"{short}-RDC-BULK-BIN-MVMT-REPORT-{cl_date:%Y-%m-%d}" + ("-SF" if SF_ONLY else "")
    out = os.path.join(REPORT_DIR, f"{name}.xlsb")
    v = 1
    while True:  # if the file is open in Excel, write a -v2/-v3 copy instead
        try:
            shutil.copyfile(TEMPLATE, out)
            break
        except PermissionError:
            v += 1
            out = os.path.join(REPORT_DIR, f"{name}-v{v}.xlsb")

    xl = win32com.client.DispatchEx("Excel.Application")
    xl.Visible = False
    xl.DisplayAlerts = False
    xl.ScreenUpdating = False
    xl.EnableEvents = False
    try:
        wb = xl.Workbooks.Open(out, UpdateLinks=0)
        xl.Calculation = -4135  # manual
        ws = wb.Worksheets(SHEET)
        lc = col_letter(NCOLS)
        last_old = ws.UsedRange.Row + ws.UsedRange.Rows.Count - 1
        last = FIRST_ROW + n - 1

        if ws.AutoFilterMode:
            ws.AutoFilterMode = False
        ws.Range(f"A{FIRST_ROW}:{lc}{max(last_old, FIRST_ROW)}").ClearContents()
        if last_old > last:
            ws.Range(f"A{last + 1}:A{last_old}").EntireRow.Delete()
        for c in TEXT_COLS:
            ws.Range(f"{col_letter(c)}{FIRST_ROW}:{col_letter(c)}{last}").NumberFormat = "@"
        ws.Range(f"R{FIRST_ROW}:R{last}").NumberFormat = "0"
        ws.Range(f"AQ{FIRST_ROW}:AS{last}").NumberFormat = "@"
        ws.Range(f"AR{FIRST_ROW}:AR{last}").NumberFormat = "0"
        # new columns: HU QTY in the unused V column, status columns after AP (header format copied from AP)
        ws.Range("AP3:AP10").Copy()
        ws.Range("AQ3:AS10").PasteSpecial(-4122)
        xl.CutCopyMode = False
        for c, h in (("V", "HU QTY"), ("AQ", "CURRENT HU\nSTATUS"), ("AR", "STATUS\nDATE"),
                     ("AS", "HU DEST\n(RCV > STORE)")):
            ws.Range(f"{c}5").Value = h
        ws.Range("V8").Formula = "=SUM(V11:V1048576)/10^3"
        ws.Range("V9").Formula = "=SUBTOTAL(109,V11:V1048576)/10^3"
        ws.Range("AQ:AQ").ColumnWidth = 24
        ws.Range("AS:AS").ColumnWidth = 16
        for i in range(0, n, CHUNK):  # one COM call for 500K+ rows runs Excel out of memory
            part = rows[i:i + CHUNK]
            ws.Range(f"A{FIRST_ROW + i}:{lc}{FIRST_ROW + i + len(part) - 1}").Value = part

        ws.Range("B1").Value = (cl_date - EXCEL_EPOCH).days
        ws.Range("B1").NumberFormat = f'"{short}-RDC-BULK-BIN-MVT-REPORT-"yyyy-mm-dd'
        ws.Range("B2").Value = (
            f"Closing {cl_date:%d-%m-%Y} | bins = LAGP picking area BLK (BULK BIN) / BLF (MSA FLOOR BINS), all storage types | "
            f"WM STOCK = LQUA_SNAPSHOT, IN/OUT = LTAP, PICK PEND = ZWM_PICKING_PEN_PRD_RFC | HU ON PALLET = ZCLA_PALETTE -> "
            f"ZCLA_HU -> VEKP/VEPO, every HU tagged to the pallet with CURRENT HU STATUS (only RDC-IN PALLET counts in CL-STK) | PALLET (NO HU) = pallet mapped to bin, no HU on it | REMARKS = bin type / content source")
        ws.Range(f"A10:{lc}{last}").AutoFilter()

        # ROUGH: bulk-bin list (RDC-CD, RDC-BIN, ST-BIN, BIN STATUS) from LAGP picking area
        rough = wb.Worksheets("ROUGH")
        if rough.AutoFilterMode:
            rough.AutoFilterMode = False
        rough.Range("A2:D1048576").ClearContents()
        seen = list(dict.fromkeys((r[0], r[9], r[31]) for r in rows))  # plant, bin, bin type
        rough.Range(f"A2:D{len(seen) + 1}").NumberFormat = "@"
        rough.Range(f"A2:D{len(seen) + 1}").Value = [(w, b, w + b, t) for w, b, t in seen]
        rough.Range(f"A1:D{len(seen) + 1}").AutoFilter()

        # SUMMARY: static bin-level figures (template formulas were all #REF!)
        s = wb.Worksheets("SUMMARY")
        agg = summary(raw)
        lines = {8: "TTL BIN", 9: "EMPTY", 10: "FULL", 12: "< 5", 13: "< 10", 15: "AGE30", 16: "AGE60",
                 17: "AGE90", 18: "AGE120", 22: "F1", 23: "G1", 27: "SINGLE", 28: "MIX"}
        blocks = {"TRADING": {"DW01": 3, "DH24": 5}, "NT": {"DW01": 9, "DH24": 11}}
        s.Range("H27").Value = "SINGLE-ART-BIN"
        s.Range("H28").Value = "MIX-ART-BIN"
        for row_i, label in lines.items():
            for lob, cols in blocks.items():
                for plant, c in cols.items():
                    cnt, qty = agg.get((label, plant, lob), (0, 0.0))
                    s.Cells(row_i, c).Value = cnt
                    s.Cells(row_i, c + 1).Value = round(qty)
        s.Range("A1").Value = f"RDC BULK BIN SUMMARY - closing {cl_date:%d-%m-%Y} (bin level)"

        n1 = write_bulk_summary(wb, ws, bulk_summary(raw, 6), cl_date, short, 6, "BULK-SUMMARY")
        n2 = write_bulk_summary(wb, wb.Worksheets("BULK-SUMMARY"), bulk_summary(raw, 8), cl_date, short, 8,
                                "BULK-SUMMARY-DIV")
        n3 = write_bulk_summary(wb, wb.Worksheets("BULK-SUMMARY-DIV"), bin_summary(raw), cl_date, short,
                                len(BIN_KEYS), "BIN-WISE-SUMMARY", head=BIN_LABELS + BIN_MEASURES,
                                title="BULK BIN-WISE SUMMARY",
                                note=("One line per bulk bin. HUs IN PALLET / ARTICLES / LAST MOV count only stock still in the bin "
                                      "(WM stock + HUs with status RDC-IN PALLET); HUs LEFT BIN = HUs tagged to the bin's pallets "
                                      "that have since been loaded/dispatched. CL-STK = WM STK + HU-IN-PALLET."))
        print(f"{werks}: BULK-SUMMARY {n1} lines, BULK-SUMMARY-DIV {n2} lines, BIN-WISE-SUMMARY {n3} bins", flush=True)
        ws.Activate()

        xl.Calculation = -4105  # automatic
        wb.Save()
        wb.Close(False)
    finally:
        xl.Quit()

    # read the saved file back to confirm the bulk write landed in the right columns
    from pyxlsb import open_workbook
    with open_workbook(out) as chk, chk.get_sheet(SHEET) as sh:
        got = [[c.v for c in r] for i, r in enumerate(sh.rows()) if i >= FIRST_ROW - 1 and r[0].v]
    cl_sum = sum(r[24] or 0 for r in got)
    want = sum(float(d["CL_QTY"]) for d in raw)
    print(f"read back {len(got)} rows (expected {n}), CL qty {cl_sum:,.0f} (expected {want:,.0f})")
    st = collections.Counter(r[42] for r in got if len(r) > 42 and r[42])
    print(f"{werks}: HU status rows {dict(st)}")
    print(f"saved {out} in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
