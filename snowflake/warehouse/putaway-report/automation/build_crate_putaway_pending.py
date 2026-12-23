"""PO-wise GRC vs putaway report, date wise (DH24 / DW01), from Snowflake BRONZE.ZWM_ITEM_PUTWAY.
Rule (user): bin (LGPLA) updated against a crate = crate putaway done; bin blank = pending.
Date = SCDAT (GRC scan date). Usage: python build_crate_putaway_pending.py"""
import collections
import datetime
import json
import os

import snowflake.connector
import xlsxwriter

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
OUT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RDC = {"DH24": "FRK-RDC", "DW01": "KOL-RDC"}
BUCKETS = [(0, 1, "0-1 DAYS"), (2, 3, "2-3 DAYS"), (4, 7, "4-7 DAYS"), (8, 15, "8-15 DAYS"),
           (16, 30, "16-30 DAYS"), (31, 90, "31-90 DAYS"), (91, 10**6, "90+ DAYS")]

# one row per GE doc line x crate x article (latest extract wins)
SQL = """
SELECT WERKS, SCDAT, EDOCNO, LTRIM(EBELN,'0') EBELN, XBLNR, CRATE, LTRIM(MATNR,'0') MATNR,
       TRY_TO_DECIMAL(MENGE,18,3) MENGE, TRY_TO_DECIMAL(GR_MENGE,18,3) GR_MENGE,
       LTRIM(MBLNR,'0') MBLNR, NULLIF(TRIM(LGPLA),'') LGPLA, ERNAM_RFC
FROM V2RETAIL.BRONZE.ZWM_ITEM_PUTWAY
WHERE WERKS IN ('DH24','DW01') AND NULLIF(TRIM(CRATE),'') IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY EDOCNO, POSNR, CRATE, MATNR
                           ORDER BY EXTRACT_DATE DESC, NULLIF(TRIM(LGPLA),'') DESC NULLS LAST) = 1
"""


def fetch():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    conn = snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))
    try:
        cur = conn.cursor(snowflake.connector.DictCursor)
        cur.execute(SQL)
        return cur.fetchall()
    finally:
        conn.close()


def bucket(a):
    return next(b for lo, hi, b in BUCKETS if lo <= a <= hi)


today = datetime.date.today()
lines = fetch()
for r in lines:
    r["DATE"] = datetime.datetime.strptime(r["SCDAT"], "%Y%m%d").date()
    r["MENGE"] = float(r["MENGE"] or 0)
    r["GR_MENGE"] = float(r["GR_MENGE"] or 0)

# crate status: done only if every line of the crate has a bin
crate_done = collections.defaultdict(lambda: True)
for r in lines:
    k = (r["WERKS"], r["EDOCNO"], r["CRATE"])
    crate_done[k] = crate_done[k] and r["LGPLA"] is not None


def agg(keyfn):
    g = collections.OrderedDict()
    for r in sorted(lines, key=lambda r: (r["WERKS"], r["SCDAT"], r["EBELN"], r["CRATE"])):
        a = g.setdefault(keyfn(r), dict(r, CR=set(), CRP=set(), GRQ=0.0, SQ=0.0, PQ=0.0))
        ck = (r["WERKS"], r["EDOCNO"], r["CRATE"])
        a["CR"].add(ck)
        if not crate_done[ck]:
            a["CRP"].add(ck)
        a["GRQ"] += r["GR_MENGE"]; a["SQ"] += r["MENGE"]
        if r["LGPLA"] is not None:
            a["PQ"] += r["MENGE"]
    return g


def status(a):
    return "DONE" if not a["CRP"] else ("PENDING" if len(a["CRP"]) == len(a["CR"]) else "PARTIAL")


po = agg(lambda r: (r["WERKS"], r["SCDAT"], r["EBELN"], r["EDOCNO"]))
day = agg(lambda r: (r["WERKS"], r["SCDAT"]))

out = os.path.join(OUT_DIR, f"RDC-PO-WISE-GRC-VS-PUTAWAY-{today.isoformat()}.xlsx")
wb = xlsxwriter.Workbook(out)
hd = wb.add_format({"bold": 1, "bg_color": "#1F4E78", "font_color": "white", "border": 1, "text_wrap": 1, "valign": "top"})
dt = wb.add_format({"num_format": "dd-mm-yyyy"})
num = wb.add_format({"num_format": "#,##0"})
pct = wb.add_format({"num_format": "0.0%"})
title = wb.add_format({"bold": 1, "font_size": 12})


def xdate(d):
    return datetime.datetime.combine(d, datetime.time())


def sheet(name, heads, rows, widths):
    ws = wb.add_worksheet(name)
    ws.write(0, 0, f"{name} - Snowflake BRONZE.ZWM_ITEM_PUTWAY as on {today:%d-%m-%Y} "
                   f"(crate with bin updated = putaway done)", title)
    ws.write_row(2, 0, heads, hd)
    for i, row in enumerate(rows, 3):
        for j, (v, f) in enumerate(row):
            if isinstance(v, datetime.date):
                ws.write_datetime(i, j, xdate(v), f or dt)
            elif isinstance(v, (int, float)):
                ws.write_number(i, j, v, f)
            else:
                ws.write_string(i, j, v or "")
    ws.autofilter(2, 0, 2 + len(rows), len(heads) - 1)
    ws.freeze_panes(3, 0)
    for j, w in enumerate(widths):
        ws.set_column(j, j, w)
    ws.set_row(2, 30)


common = ["CRATES SCANNED", "CRATES PUTAWAY DONE", "CRATES PENDING", "GRC QTY", "SCAN QTY",
          "PUTAWAY QTY", "PENDING QTY", "PUTAWAY %", "STATUS", "AGEING DAYS"]


def tail(a):
    pend = a["SQ"] - a["PQ"]
    return [(len(a["CR"]), num), (len(a["CR"]) - len(a["CRP"]), num), (len(a["CRP"]), num),
            (a["GRQ"], num), (a["SQ"], num), (a["PQ"], num), (pend, num),
            (a["PQ"] / a["SQ"] if a["SQ"] else 0, pct), (status(a), None),
            ((today - a["DATE"]).days if a["CRP"] else 0, num)]


sheet("DATE WISE SUMMARY", ["RDC", "PLANT", "GRC SCAN DATE", "NO. OF PO"] + common,
      [[(RDC[a["WERKS"]], None), (a["WERKS"], None), (a["DATE"], dt),
        (len({k[2] for k in po if k[0] == a["WERKS"] and k[1] == a["SCDAT"]}), num)] + tail(a)
       for a in day.values()],
      [9, 7, 12, 8] + [11] * 10)

sheet("PO WISE GRC VS PUTAWAY", ["RDC", "PLANT", "GRC SCAN DATE", "PO-NO", "GE DOC", "BILL NO.", "GRC-NO"] + common,
      [[(RDC[a["WERKS"]], None), (a["WERKS"], None), (a["DATE"], dt), (a["EBELN"], None),
        (a["EDOCNO"], None), (a["XBLNR"], None), (a["MBLNR"], None)] + tail(a)
       for a in po.values()],
      [9, 7, 12, 12, 19, 14, 12] + [11] * 10)

pend = collections.OrderedDict()
for r in sorted(lines, key=lambda r: (r["WERKS"], r["SCDAT"], r["EBELN"], r["CRATE"])):
    ck = (r["WERKS"], r["EDOCNO"], r["CRATE"])
    if crate_done[ck]:
        continue
    c = pend.setdefault(ck, dict(r, ARTS=set(), Q=0.0, GQ=0.0))
    c["ARTS"].add(r["MATNR"]); c["Q"] += r["MENGE"]; c["GQ"] += r["GR_MENGE"]
sheet("PENDING CRATES", ["RDC", "PLANT", "GRC SCAN DATE", "AGEING DAYS", "AGEING BUCKET", "PO-NO", "GE DOC",
                         "BILL NO.", "GRC-NO", "CRATE", "NO. OF ARTICLES", "SCAN QTY", "GRC QTY", "SCANNED BY"],
      [[(RDC[c["WERKS"]], None), (c["WERKS"], None), (c["DATE"], dt), ((today - c["DATE"]).days, num),
        (bucket((today - c["DATE"]).days), None), (c["EBELN"], None), (c["EDOCNO"], None), (c["XBLNR"], None),
        (c["MBLNR"], None), (c["CRATE"], None), (len(c["ARTS"]), num), (c["Q"], num), (c["GQ"], num),
        (c["ERNAM_RFC"], None)] for c in pend.values()],
      [9, 7, 12, 9, 12, 12, 19, 14, 12, 16, 9, 10, 10, 12])
wb.close()

print(out)
print("lines", len(lines), "PO rows", len(po), "date rows", len(day), "pending crates", len(pend))
for p in RDC:
    ds = [a for a in day.values() if a["WERKS"] == p]
    print(p, "dates", len(ds), "crates", sum(len(a["CR"]) for a in ds), "pending", sum(len(a["CRP"]) for a in ds),
          "scan", sum(a["SQ"] for a in ds), "put", sum(a["PQ"] for a in ds),
          "range", min(a["SCDAT"] for a in ds), max(a["SCDAT"] for a in ds))
