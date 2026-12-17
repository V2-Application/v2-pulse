"""Hub PRD report (HU x article + hierarchy) from BRONZE.ZWM_PRD_HUB latest snapshot.
Usage: python build_hub_prd.py [HUB|ALL]   (default ALL)"""
import os, sys, datetime as dt
from collections import defaultdict
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
import xlsxwriter

HUB = (sys.argv[1] if len(sys.argv) > 1 else "ALL").upper()
HERE = os.path.dirname(os.path.abspath(__file__))
sql = open(os.path.join(HERE, "hub_prd.sql")).read().replace("@@HUB@@", HUB)
cur = connect().cursor()
cur.execute(sql)
cols = [d[0] for d in cur.description]
rows = [list(r) for r in cur.fetchall()]
if not rows:
    sys.exit(f"No PRD rows for {HUB}")
ix = {c: i for i, c in enumerate(cols)}
for r in rows:
    for k in ("QTY", "MAP", "VALUE", "MRP"):
        if r[ix[k]] is not None: r[ix[k]] = float(r[ix[k]])
pur = rows[0][ix["PUR_DATE"]]
label = "ALL HUB" if HUB == "ALL" else HUB

out_dir = os.path.dirname(HERE)
base = os.path.join(out_dir, f"{label.replace(' ', '')}-HUB-PRD-HU-ART-REPORT-{pur:%Y-%m-%d}".replace("ALLHUB-HUB", "ALL-HUB"))
out, v = base + ".xlsx", 2
while True:
    try:
        open(out, "ab").close() if os.path.exists(out) else None
        break
    except PermissionError:
        out = f"{base}-v{v}.xlsx"; v += 1

wb = xlsxwriter.Workbook(out, {"constant_memory": True})
F_TITLE = wb.add_format({"bold": True, "font_size": 13})
F_HDR = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#1F4E78", "text_wrap": True, "valign": "vcenter", "border": 1})
F_TOT = wb.add_format({"bold": True, "num_format": "#,##0"})
F_DATE = wb.add_format({"num_format": "dd-mm-yyyy"})
F_NUM = wb.add_format({"num_format": "#,##0"})
F_VAL = wb.add_format({"num_format": "#,##0.00"})

def sheet(name, header, data, num_cols):
    ws = wb.add_worksheet(name)
    n = len(data)
    ws.write(0, 0, f"{label} PRD REPORT (HU GRC'd at hub, PGI to store pending)  |  as on {pur:%d-%m-%Y}", F_TITLE)
    for j, h in enumerate(header):
        ws.set_column(j, j, max(10, min(30, len(h) + 3)))
        if h in num_cols:
            L = xlsxwriter.utility.xl_col_to_name(j)
            ws.write_formula(2, j, f"=SUBTOTAL(9,{L}5:{L}{n+4})", F_TOT)
        elif j == 0:
            ws.write(2, 0, "TOTAL", F_TOT)
        ws.write(3, j, h.replace("_", " "), F_HDR)
    fmts = [F_DATE if h.endswith("DATE") else F_VAL if h in ("VALUE", "MAP") else F_NUM if h in num_cols else None for h in header]
    for i, d in enumerate(data, 4):
        for j, val in enumerate(d):
            if val is None: continue
            if isinstance(val, dt.date): ws.write_datetime(i, j, dt.datetime(val.year, val.month, val.day), fmts[j])
            elif fmts[j]: ws.write(i, j, val, fmts[j])
            else: ws.write(i, j, val)
    ws.freeze_panes(4, 0)
    ws.autofilter(3, 0, n + 3, len(header) - 1)

def agg(keys):
    g = defaultdict(lambda: [set(), set(), 0.0, 0.0, None])
    for r in rows:
        a = g[tuple(r[ix[c]] for c in keys)]
        a[0].add((r[ix["HUB"]], r[ix["HU"]])); a[1].add(r[ix["ARTICLE"]])
        a[2] += r[ix["QTY"]] or 0; a[3] += r[ix["VALUE"]] or 0
        ag = r[ix["AGING"]]
        if ag is not None and (a[4] is None or ag > a[4]): a[4] = ag
    return sorted(g.items(), key=lambda x: tuple(str(v) for v in x[0]))

if HUB == "ALL":
    keys = ["HUB", "HUB_NAME"]
    sheet("SUMMARY-HUB", keys + ["HU COUNT", "ART COUNT", "QTY", "VALUE", "MAX AGING"],
          [list(k) + [len(a[0]), len(a[1]), a[2], round(a[3], 2), a[4]] for k, a in agg(keys)],
          {"HU COUNT", "QTY", "VALUE"})
hk = ["HUB", "HUB_NAME"] if HUB == "ALL" else []
keys = hk + ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]
sheet("SUMMARY-HIER", keys + ["HU COUNT", "ART COUNT", "QTY", "VALUE"],
      [list(k) + [len(a[0]), len(a[1]), a[2], round(a[3], 2)] for k, a in agg(keys)], {"HU COUNT", "QTY", "VALUE"})
keys = hk + ["STORE_WERKS", "STORE_NAME", "HU_TYPE"]
sheet("SUMMARY-STORE", keys + ["HU COUNT", "ART COUNT", "QTY", "VALUE", "MAX AGING"],
      [list(k) + [len(a[0]), len(a[1]), a[2], round(a[3], 2), a[4]] for k, a in agg(keys)], {"HU COUNT", "QTY", "VALUE"})
keys = hk + ["SWERKS", "SRC_NAME", "STORE_WERKS", "STORE_NAME", "DELIVERY", "HU", "HU_TYPE", "GRC_MBLNR", "GRC_DATE", "AGING", "HUB_DO"]
sheet("HU-WISE", keys + ["ART COUNT", "QTY", "VALUE"],
      [list(k) + [len(a[1]), a[2], round(a[3], 2)] for k, a in agg(keys)], {"ART COUNT", "QTY", "VALUE"})
det = [c for c in cols if c != "PUR_DATE" and (HUB == "ALL" or c not in ("HUB", "HUB_NAME"))]
sheet("HU-ART-WISE", det, [[r[ix[c]] for c in det] for r in rows], {"QTY", "VALUE"})
wb.close()

nohier = sum(1 for r in rows if not r[ix["MAJ_CAT"]])
print(f"{out}\nrows={len(rows)} hubs={len({r[ix['HUB']] for r in rows})} HUs={len({(r[ix['HUB']], r[ix['HU']]) for r in rows})} "
      f"qty={sum(r[ix['QTY']] or 0 for r in rows):,.0f} value={sum(r[ix['VALUE']] or 0 for r in rows):,.2f} no_hierarchy={nohier}")
