"""TVKOL store GRT SLOC config list (user 10-12-2026: "give me the store list for config in excel").
Store GRT deliveries must take SLOC 0005: TVKOL row VSTEL = store, WERKS = store, RAUBE 01 -> LGORT 0005 (+ 36 -> 0001, 40 -> 0002).
Reads live SAP TVKOL (all rows), Snowflake store master + GRT activity since 01-04-2026 + GOLD.STORE_DLV_0001_GAP,
writes Desktop\\STORE PRD REPORT\\TVKOL_STORE_GRT_SLOC_CONFIG_<date>.xlsx."""
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402
from build_bulk_bin_report import sap_call  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

OUT = os.path.join(r"C:\Users\anupam.singh\Desktop\STORE PRD REPORT",
                   f"TVKOL_STORE_GRT_SLOC_CONFIG_{dt.date.today():%d-%m-%Y}.xlsx")
TARGET = {"01": "0005", "36": "0001", "40": "0002"}

# ---- live SAP TVKOL
res = sap_call("sap_read_table", {"env": "prod", "table": "TVKOL", "fields": ["VSTEL", "WERKS", "RAUBE", "LGORT"], "limit": 20000})
rows = res.get("rows") or res.get("data", {}).get("rows")
tv = {(r["VSTEL"], r["WERKS"], r["RAUBE"]): r["LGORT"] for r in rows}
print("TVKOL rows", len(tv))

# ---- Snowflake
cur = connect().cursor()
cur.execute("USE ROLE PROGRAMMER_DEV_ROLE"); cur.execute("USE SECONDARY ROLES ALL")
stores = {r[0]: r[1:] for r in cur.execute("""
    SELECT ST_CD, MAX(ST_NM), MAX(ZONE), MAX(REG), MAX(STATE), MAX(COALESCE(ST_STAT, '')), MAX(ST_TYP)
    FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 WHERE ST_CD IS NOT NULL GROUP BY 1""").fetchall()}
grt = {r[0]: r[1:] for r in cur.execute("""
    SELECT k.VSTEL, COUNT(DISTINCT k.VBELN), MAX(k.ERDAT)
    FROM V2RETAIL.BRONZE.LIKP k
    WHERE k.ERDAT >= '20260401' AND k.LFART IN ('ZUB1', 'ZGST')
      AND k.VSTEL IN (SELECT ST_CD FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 WHERE ST_TYP = 'STORE')
    GROUP BY 1""").fetchall()}
gap = defaultdict(lambda: {"0001": [0, 0.0], "BLANK": [0, 0.0], "pend": 0})
for st, sloc, n, q, pend in cur.execute("""
    SELECT STORE_CODE, SLOC, COUNT(DISTINCT DELIVERY), SUM(QTY), COUNT(DISTINCT IFF(DISPATCH_STAGE = 'PGI PENDING', DELIVERY, NULL))
    FROM V2RETAIL.GOLD.STORE_DLV_0001_GAP GROUP BY 1, 2""").fetchall():
    gap[st][sloc] = [n, float(q)]
    gap[st]["pend"] += pend
open_dlv = cur.execute("""
    SELECT DELIVERY, DLV_DATE_TXT, STORE_CODE, STORE_NAME, DLV_TYPE, TO_PLANT, TO_PLANT_NAME, SLOC, CREATED_BY,
           COUNT(*) LINES, SUM(QTY) QTY
    FROM V2RETAIL.GOLD.STORE_DLV_0001_GAP WHERE DISPATCH_STAGE = 'PGI PENDING'
    GROUP BY ALL ORDER BY STORE_CODE, DLV_DATE_TXT""").fetchall()

# ---- classify every STORE plant
entries, summary = [], []
for st, (nm, zone, reg, state, stat, typ) in sorted(stores.items()):
    if typ != "STORE":
        continue
    own = {ra: tv.get((st, st, ra)) for ra in TARGET}
    g = gap.get(st)
    n_grt, last = grt.get(st, (0, None))
    gq = (g["0001"][1] + g["BLANK"][1]) if g else 0
    if own["01"] == "0005":
        action = "OK"
    elif own["01"] is None:
        action = "ADD ROWS"
    else:
        action = "CHANGE 01 -> 0005"
    if action == "OK":
        prio = ""
    elif g:
        prio = "1 - HIGH (GRT already made from 0001 / blank)"
    elif stat != "IN-ACT":
        prio = "2 - BEFORE GO-LIVE (active / upcoming store, no GRT yet)"
    else:
        prio = "3 - OPTIONAL (inactive store)"
    other = sorted({f"{v}/{ra}->{l}" for (v, w, ra), l in tv.items() if w == st and v != st and ra == "01"})
    summary.append([st, nm, zone, reg, state, stat, action, prio, own["01"] or "(no row)", own["36"] or "(no row)",
                    own["40"] or "(no row)", n_grt, last and f"{last[6:8]}-{last[4:6]}-{last[:4]}",
                    g["0001"][0] if g else 0, g["BLANK"][0] if g else 0, gq, g["pend"] if g else 0, ", ".join(other)])
    if action == "OK":
        continue
    for ra, want in TARGET.items():
        cur_l = own[ra]
        if cur_l == want:
            continue
        entries.append([prio, "CHANGE" if cur_l else "NEW ENTRY", st, st, ra, cur_l or "(no row)", want, nm, zone, reg, stat,
                        g["0001"][0] + g["BLANK"][0] if g else 0, gq])
entries.sort(key=lambda e: (e[0], e[2], e[4]))
summary.sort(key=lambda s: (s[6] == "OK", s[7], s[0]))

# ---- Excel
H = PatternFill("solid", fgColor="1F4E78"); HF = Font(bold=True, color="FFFFFF")
RED = PatternFill("solid", fgColor="F8CBAD"); AMB = PatternFill("solid", fgColor="FFE699"); GRN = PatternFill("solid", fgColor="C6E0B4")


def sheet(wb, title, head, data, widths=None, fill_col=None):
    ws = wb.create_sheet(title)
    ws.append(head)
    for c in ws[1]:
        c.fill, c.font, c.alignment = H, HF, Alignment(wrap_text=True, vertical="center")
    for r in data:
        ws.append(r)
    for i, h in enumerate(head, 1):
        w = (widths or {}).get(h) or min(max(len(str(h)), *(len(str(r[i - 1] or "")) for r in data)) + 2 if data else len(h) + 2, 45)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    if fill_col is not None:
        for row in ws.iter_rows(min_row=2):
            v = str(row[fill_col].value or "")
            f = RED if v.startswith("1") else AMB if v.startswith("2") else GRN if v in ("OK",) else None
            if f:
                row[fill_col].fill = f
    return ws


wb = Workbook()
ws = wb.active; ws.title = "Instructions"
n_hi = len({e[2] for e in entries if e[0].startswith("1")})
lines = [
    ("TVKOL - store GRT picking location (SLOC 0005) config list", True),
    (f"Generated {dt.datetime.now():%d-%m-%Y %H:%M} from live SAP PRD TVKOL + Snowflake (GRT deliveries since 01-04-2026).", False),
    ("", False),
    ("WHY", True),
    ("Store GRT / return deliveries (ZUB1 / ZGST) take the issuing SLOC from TVKOL: shipping point + plant + storage condition (RAUBE).", False),
    ("Merchandise has RAUBE 01. If RAUBE 01 -> 0001 (or no row), the delivery is made from 0001 (or blank) instead of 0005:", False),
    ("0001 goes negative while the GRT stock stays in 0005 (e.g. HR25 delivery 8002994061, 05-09-2026, 5,772 pcs).", False),
    ("", False),
    ("TARGET SETUP per store (reference HR26):  RAUBE 01 -> 0005,  RAUBE 36 -> 0001,  RAUBE 40 -> 0002.  Shipping point = plant = store code.", True),
    ("", False),
    ("HOW", True),
    ("1. DEV client: transaction OVL2 (or SM30 view V_TVKOL).  IMG: SPRO > Logistics Execution > Shipping > Picking > Determine Picking Location > Assign Picking Locations.", False),
    ("2. Sheet 'Config entries': CHANGE = overwrite the SLOC on the existing row; NEW ENTRY = 'New Entries' with shipping point / plant / storage condition / SLOC. Other fields blank.", False),
    ("3. Save into a customizing request, release (SE09), import to QA.", False),
    ("4. QA test: ZUB1 return STO from a changed store -> delivery -> article lines SLOC must be 0005 (crate HUPM lines stay 0001 = normal) -> PGI, MB51 641 from 0005.", False),
    ("5. Import to PRD. Do priority 1 first; 2 and 3 can go in the same request.", False),
    ("6. After PRD: open deliveries keep their old SLOC - fix sheet 'Open dlv (VL02N)' before PGI. Clear leftover 0001 negatives with 311 0005 -> 0001.", False),
    ("", False),
    ("DO NOT CHANGE: DC / hub plants (D***, RDC) - 0001 is correct there. Rows where shipping point <> store (column 'Other shipping-point rows') are not used for store GRT.", True),
    ("", False),
    (f"COUNTS: {len({e[2] for e in entries})} stores to configure ({n_hi} priority 1), {len(entries)} TVKOL entries; "
     f"{sum(1 for s in summary if s[6] == 'OK')} stores already OK; {len(open_dlv)} open PGI-pending deliveries to correct.", True),
]
for t, b in lines:
    ws.append([t]); ws.cell(ws.max_row, 1).font = Font(bold=b, size=13 if ws.max_row == 1 else 11)
ws.column_dimensions["A"].width = 160

sheet(wb, "Config entries",
      ["Priority", "Action", "Shipping point (VSTEL)", "Plant (WERKS)", "Storage condition (RAUBE)", "Current SLOC", "New SLOC (LGORT)",
       "Store name", "Zone", "Region", "Store status", "Gap deliveries since 01-04", "Gap qty"], entries, fill_col=0)
sheet(wb, "Store summary",
      ["Store", "Store name", "Zone", "Region", "State", "Status", "Action", "Priority", "Now RAUBE 01", "Now RAUBE 36", "Now RAUBE 40",
       "GRT deliveries since 01-04", "Last GRT delivery", "Gap dlv from 0001", "Gap dlv blank SLOC", "Gap qty", "Gap dlv PGI pending",
       "Other shipping-point rows (RAUBE 01, not used for store GRT)"], summary, fill_col=7)
sheet(wb, "Open dlv (VL02N)",
      ["Delivery", "Delivery date", "Store", "Store name", "Type", "To plant", "To plant name", "Current SLOC", "Created by", "Article lines", "Qty"],
      [list(r) for r in open_dlv])
sheet(wb, "Reference HR26", ["Shipping point", "Plant", "Storage condition", "SLOC", "Meaning"],
      [["HR26", "HR26", "01", "0005", "Merchandise GRT -> returns sloc"], ["HR26", "HR26", "36", "0001", ""], ["HR26", "HR26", "40", "0002", ""]])
wb.save(OUT)
print(OUT)
print("stores to configure", len({e[2] for e in entries}), "entries", len(entries), "priority1 stores", n_hi,
      "ok stores", sum(1 for s in summary if s[6] == "OK"), "open dlv", len(open_dlv))
for e in entries:
    if e[0].startswith(("1", "2")):
        print(e[:7], e[11])
