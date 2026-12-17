"""In-transit report on VIRTUAL locations (stage x plant route), built from Snowflake + live-SAP VEKP/VEPO/LIKP pulls.
Replaces SAP ZMM_LOC_MASTER: plant types come from Snowflake STORE_PLANT_MASTER_DV2, SAP hub tables and SAP T001W, and
every SOURCE > [VIA >] DEST combination gets its own virtual location (VLOC). SAP_SLOC keeps the ZMM_SLOC_REP1 S00x bucket.

Usage:
  1. Pull live SAP VEKP (sap_read_table prod, fields = LIVE_COLS), date chunks:
       ERDAT in the last 60 days AND VPOBJ = '01' AND SEALN5 = ''       (~9-14K HUs per recent day)
       ERDAT older                AND VPOBJ = '01' AND STATUS = '0020'  (still packed at source)
     merge: python merge_sap_pulls.py sap_vekp_live_ALL.csv <json...>
  2. python build_sloc_intransit.py [ALL|<DEST PLANT>]
     It writes sap_likp_where_ALL_<n>.txt (deliveries not yet in BRONZE.LIKP) and sap_vepo_where_ALL_<n>.txt (HUs not yet
     in BRONZE.VEPO). Pull those (LIKP fields VBELN,VSTEL,KUNNR,LFART,WADAT_IST; VEPO all fields), merge into
     sap_likp_live_ALL.csv / sap_vepo_live_ALL.csv and run step 2 again.
"""
import os, sys, csv, datetime as dt
from decimal import Decimal
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
import xlsxwriter

DEST = (sys.argv[1] if len(sys.argv) > 1 else "ALL").upper()
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.dirname(HERE)
TAG = DEST if DEST != "ALL" and os.path.exists(os.path.join(HERE, f"sap_vekp_live_{DEST}.csv")) else "ALL"   # single-plant pull if present
LIVE_COLS = ["VENUM", "EXIDV", "HANDLE", "VPOBJ", "VPOBJKEY", "STATUS", "VSTEL", "ERLKZ", "SEALN4", "SEALN5",
             "ERDAT", "EXIDA", "PSTYV", "VEGR5"]
VEPO_COLS = ["VENUM", "VEPOS", "MATNR", "VEMNG", "WERKS"]
LIKP_COLS = ["VBELN", "VSTEL", "KUNNR", "LFART", "WADAT_IST"]
conn = connect()
cur = conn.cursor()
cur.execute("USE SCHEMA V2RETAIL.PUBLIC")   # temp tables need a current schema


def padded_where(toks):
    """The RFC wrapper cuts WHERE into 72-char lines; pad so no literal straddles a cut."""
    lines, line = [], ""
    for t in toks:
        if line and len(line) + 1 + len(t) > 72:
            lines.append(line.ljust(72)); line = t
        else:
            line = f"{line} {t}".strip()
    lines.append(line)
    return "".join(lines)


def write_where(prefix, field, keys, per=300):
    for f in os.listdir(HERE):
        if f.startswith(prefix):
            os.remove(os.path.join(HERE, f))
    for n, i in enumerate(range(0, len(keys), per), 1):
        toks = [("OR " if j else "") + f"{field} = '{v}'" for j, v in enumerate(keys[i:i + per])]
        open(os.path.join(HERE, f"{prefix}{n}.txt"), "w").write(padded_where(toks))


def load(table, cols, path):
    cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {table} ({', '.join(c + ' VARCHAR' for c in cols)})")
    if not os.path.exists(path):
        return 0
    tmp = os.path.join(HERE, f"_{table}.csv")
    with open(path, newline="") as fi, open(tmp, "w", newline="") as fo:
        w = csv.writer(fo); w.writerow(cols)
        for r in csv.DictReader(fi):
            w.writerow([r.get(c, "") for c in cols])
    cur.execute(f"PUT 'file://{tmp.replace(os.sep, '/')}' @%{table} AUTO_COMPRESS=TRUE OVERWRITE=TRUE")
    cur.execute(f"COPY INTO {table} FROM @%{table} FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '\"' "
                "EMPTY_FIELD_AS_NULL = FALSE)")
    os.remove(tmp)
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    return cur.fetchone()[0]


live_path = os.path.join(HERE, f"sap_vekp_live_{TAG}.csv")
if not os.path.exists(live_path):
    sys.exit(f"missing {live_path}")
pulled = dt.datetime.fromtimestamp(os.path.getmtime(live_path))
print("live VEKP rows:", load("T_LIVE_VEKP", LIVE_COLS, live_path))
print("live VEPO rows:", load("T_LIVE_VEPO", VEPO_COLS, os.path.join(HERE, f"sap_vepo_live_{TAG}.csv")))
print("live LIKP rows:", load("T_LIVE_LIKP", LIKP_COLS, os.path.join(HERE, f"sap_likp_live_{TAG}.csv")))
print("live VBFA rows:", load("T_LIVE_VBFA", ["VBELV", "VBELN", "VBTYP_N", "ERDAT", "ERZET", "BWART"], os.path.join(HERE, f"sap_vbfa_live_{TAG}.csv")))
print("live ZGEHD rows:", load("T_LIVE_ZGEHD", ["CHNO", "CHNO1", "CHNO2", "CHNO3", "CHNO4", "CHNO5", "LRNO", "VLRNO", "TNAME", "DRNAM", "EXDATE"], os.path.join(HERE, f"sap_zgehd_live_{TAG}.csv")))

cur.execute("""SELECT DISTINCT VPOBJKEY FROM T_LIVE_VEKP WHERE VPOBJ IN ('01','12')
               AND VPOBJKEY NOT IN (SELECT VBELN FROM V2RETAIL.BRONZE.LIKP WHERE VBELN IN (SELECT VPOBJKEY FROM T_LIVE_VEKP))
               AND VPOBJKEY NOT IN (SELECT VBELN FROM T_LIVE_LIKP) ORDER BY 1""")
need_dlv = [r[0] for r in cur.fetchall()]
write_where(f"sap_likp_where_{TAG}_", "VBELN", need_dlv)
if need_dlv:
    print(f"WARNING: {len(need_dlv)} deliveries not in BRONZE.LIKP -> pull SAP LIKP with sap_likp_where_{TAG}_*.txt into sap_likp_live_{TAG}.csv")

for stmt in open(os.path.join(HERE, "sloc_intransit.sql")).read().replace("@@DEST@@", DEST).split(";\n"):
    if stmt.strip() and not all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
        cur.execute(stmt)

cur.execute("SELECT DISTINCT VENUM FROM T_SLOC_DETAIL WHERE ITEM_SRC = 'NO ITEMS' AND VENUM IS NOT NULL ORDER BY 1")
need = [r[0] for r in cur.fetchall()]
write_where(f"sap_vepo_where_{TAG}_", "VENUM", need)
if need:
    print(f"WARNING: {len(need)} HUs have no VEPO lines yet -> pull SAP VEPO with sap_vepo_where_{TAG}_*.txt into sap_vepo_live_{TAG}.csv")


def q(sql):
    cur.execute(sql)
    return [d[0] for d in cur.description], [[float(v) if isinstance(v, Decimal) else v for v in r] for r in cur.fetchall()]


today = dt.date.today()
label = "ALL" if DEST == "ALL" else DEST
base = os.path.join(OUT_DIR, f"{label}-INTRANSIT-HIERARCHY-REPORT-{today:%Y-%m-%d}")
out, n = base + ".xlsx", 2
while True:
    try:
        if os.path.exists(out):
            os.rename(out, out)
        break
    except PermissionError:
        out = f"{base}-v{n}.xlsx"; n += 1

wb = xlsxwriter.Workbook(out, {"constant_memory": True})
F_TITLE = wb.add_format({"bold": True, "font_size": 13})
F_SUB = wb.add_format({"italic": True, "font_color": "#595959"})
F_HDR = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#1F4E78", "text_wrap": True, "valign": "vcenter", "border": 1})
F_TOT = wb.add_format({"bold": True, "num_format": "#,##0", "top": 1})
F_TOTV = wb.add_format({"bold": True, "num_format": "#,##0.00", "top": 1})
F_DATE = wb.add_format({"num_format": "dd-mm-yyyy"})
F_NUM = wb.add_format({"num_format": "#,##0"})
F_VAL = wb.add_format({"num_format": "#,##0.00"})
TITLE = f"{label} - IN-TRANSIT BY SLOC HIERARCHY (G.FATHER > FATHER-INT > CHILD-INT)  |  as on {today:%d-%m-%Y}"
SUB = (f"Source: Snowflake BRONZE (VEVW/LIKP/LIPS/EKKO/VEPO/VBFA/ZGEHD/MBEW/ZGRT_ORDCONF_OPEN/T001W/STORE_PLANT_MASTER_DV2/ZWMHUB01) "
       f"+ live SAP VEKP pulled {pulled:%d-%m-%Y %H:%M}.  VLOC = stage-source-[via]-destination plant types.")
SUMS = {"QTY", "VALUE", "HU_COUNT", "VEHICLE_COUNT", "DLV_COUNT", "TOTAL_QTY", "TOTAL_VALUE", "TOTAL_HU"}


def sheet(name, cols, data):
    ws = wb.add_worksheet(name)
    ws.write(0, 0, TITLE, F_TITLE); ws.write(1, 0, SUB, F_SUB)
    last = len(data) + 4
    fm = []
    for j, h in enumerate(cols):
        ws.set_column(j, j, max(9, min(34, len(h) + 3)))
        isv = h in ("VALUE", "MAP", "TOTAL_VALUE") or h.endswith("_VALUE")
        tot = h in SUMS or h.endswith("_QTY") or h.endswith("_HU") or h.endswith("_VALUE")
        isn = tot or h in ("ART_COUNT", "DEST_COUNT", "AGING_DAYS", "MAX_AGING_DAYS", "MRP")
        if tot:
            L = xlsxwriter.utility.xl_col_to_name(j)
            ws.write_formula(2, j, f"=SUBTOTAL(9,{L}5:{L}{last})", F_TOTV if isv else F_TOT)
        elif j == 0:
            ws.write(2, 0, "TOTAL", F_TOT)
        ws.write(3, j, h.replace("_", " "), F_HDR)
        fm.append(F_DATE if "DATE" in h else F_VAL if isv else F_NUM if isn else None)
    for i, d in enumerate(data, 4):
        for j, v in enumerate(d):
            if v is None or v == "":
                continue
            if isinstance(v, dt.date):
                ws.write_datetime(i, j, dt.datetime(v.year, v.month, v.day), fm[j])
            elif fm[j] is not None and isinstance(v, (int, float)):
                ws.write_number(i, j, v, fm[j])
            else:
                ws.write(i, j, v)
    ws.freeze_panes(4, 0)
    ws.autofilter(3, 0, max(4, last - 1), len(cols) - 1)
    print(f"  {name}: {len(data):,} rows")


AGG = "SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE, COUNT(DISTINCT HU) HU_COUNT"
VEH = "COUNT(DISTINCT IFF(STAGE = 'IN TRANSIT', VEHICLE_NO, NULL)) VEHICLE_COUNT"

sheet("HIERARCHY-SUMMARY", *q(f"""SELECT G_FATHER, FATHER_INT, CHILD_INT, CHILD_IN_MASTER, LEG_FROM, LEG_TO,
    {AGG}, {VEH}, COUNT(DISTINCT DELIVERY) DLV_COUNT, MAX(AGING_DAYS) MAX_AGING_DAYS
    FROM T_SLOC_DETAIL GROUP BY 1,2,3,4,5,6 ORDER BY MIN(HIER_SEQ), 2, 3"""))

sheet("SLOC-HIER-MASTER", *q(f"""SELECT m.SEQ, m.G_FATHER, m.FATHER_INT, m.CHILD_INT, m.FROM_ROLE, m.TO_ROLE,
    COUNT(DISTINCT d.HU) HU_COUNT, SUM(d.QTY) QTY, ROUND(SUM(d.VALUE),2) VALUE
    FROM V2RETAIL.GOLD.SLOC_INTRANSIT_MASTER m
    LEFT JOIN T_SLOC_DETAIL d ON d.FATHER_INT = m.FATHER_INT AND (m.CHILD_INT IS NULL OR d.CHILD_INT = m.CHILD_INT)
    GROUP BY 1,2,3,4,5,6 ORDER BY 1"""))

sheet("VLOC-SUMMARY", *q(f"""SELECT VLOC, VLOC_DESC, STAGE, LISTAGG(DISTINCT SAP_SLOC, ',') SAP_SLOC,
    COUNT(DISTINCT DEST) DEST_COUNT, {AGG}, {VEH}
    FROM T_SLOC_DETAIL GROUP BY 1,2,3 ORDER BY MIN(STAGE), 1"""))

sheet("SAP-SLOC-RECON", *q(f"""SELECT COALESCE(SAP_SLOC,'(not in ZMM_SLOC_REP1)') SAP_SLOC, VLOC, VLOC_DESC, COUNT(DISTINCT DEST) DEST_COUNT, {AGG}
    FROM T_SLOC_DETAIL GROUP BY 1,2,3 ORDER BY 1,2"""))

stages = [("PACKING", "PACKING"), ("PACKED", "PACKED"), ("IN TRANSIT", "IN_TRANSIT"), ("GRT NO STO", "GRT_NO_STO"), ("GRT OPEN HU", "GRT_OPEN_HU")]
pv = ", ".join(f"""SUM(IFF(STAGE='{s}',QTY,0)) {c}_QTY, ROUND(SUM(IFF(STAGE='{s}',VALUE,0)),2) {c}_VALUE,
                   COUNT(DISTINCT IFF(STAGE='{s}',HU,NULL)) {c}_HU""" for s, c in stages)
sheet("DEST-WISE", *q(f"""SELECT DEST, DEST_NAME, DEST_TYPE, DEST_HUB, {pv}, SUM(QTY) TOTAL_QTY, ROUND(SUM(VALUE),2) TOTAL_VALUE,
    COUNT(DISTINCT HU) TOTAL_HU FROM T_SLOC_DETAIL GROUP BY 1,2,3,4 ORDER BY 3,1"""))

sheet("VLOC-WISE", *q(f"""SELECT G_FATHER, FATHER_INT, CHILD_INT, DEST, DEST_NAME, DEST_TYPE, SOURCE, SOURCE_NAME, SOURCE_TYPE, VIA, VIA_TYPE, VLOC, VLOC_DESC,
    LISTAGG(DISTINCT SAP_SLOC, ',') SAP_SLOC, {AGG}, {VEH}
    FROM T_SLOC_DETAIL GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13 ORDER BY MIN(HIER_SEQ),2,3,4,12"""))

sheet("HU-WISE", *q("""SELECT G_FATHER, FATHER_INT, CHILD_INT, CHILD_IN_MASTER, DEST, DEST_NAME, DEST_TYPE, SOURCE, SOURCE_TYPE, VIA, VLOC, VLOC_DESC, SAP_SLOC, HU_STAGE, HU, DELIVERY,
    DLV_TYPE, STO, HU_DATE, PGI_DATE, INV_NO, INV_DATE, VEHICLE_NO, LR_NO, TRANSPORTER, GATE_EXIT_DATE, AGING_DAYS, ITEM_SRC,
    COUNT(DISTINCT ARTICLE) ART_COUNT, SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE
    FROM T_SLOC_DETAIL GROUP BY ALL ORDER BY MIN(HIER_SEQ), FATHER_INT, CHILD_INT, DEST, HU"""))

sheet("VEHICLE-INV-WISE", *q("""SELECT G_FATHER, FATHER_INT, CHILD_INT, DEST, DEST_NAME, DEST_TYPE, SOURCE, SOURCE_NAME, VIA, VLOC, VLOC_DESC, INV_NO, INV_DATE,
    VEHICLE_NO, LR_NO, TRANSPORTER, GATE_EXIT_DATE, MAX(AGING_DAYS) MAX_AGING_DAYS, COUNT(DISTINCT DELIVERY) DLV_COUNT,
    COUNT(DISTINCT HU) HU_COUNT, SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE
    FROM T_SLOC_DETAIL WHERE STAGE = 'IN TRANSIT' GROUP BY ALL ORDER BY MIN(HIER_SEQ), FATHER_INT, CHILD_INT, INV_DATE, INV_NO"""))

HIER = "SEG, DIV, SUB_DIV, MAJ_CAT, MC_CODE, MC_DESC, GEN_ART, ARTICLE, ARTICLE_DESC, COLOR, SIZE, MRP"
acols, arows = q(f"""SELECT G_FATHER, FATHER_INT, CHILD_INT, DEST, DEST_NAME, DEST_TYPE, SOURCE, VIA, VLOC, VLOC_DESC, {HIER},
    COUNT(DISTINCT HU) HU_COUNT, SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE
    FROM T_SLOC_DETAIL WHERE ARTICLE IS NOT NULL GROUP BY ALL ORDER BY MIN(HIER_SEQ), FATHER_INT, CHILD_INT, DEST, ARTICLE""")


def to_csv(path, cols, data):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in data:
            w.writerow(["" if v is None else v.strftime("%d-%m-%Y") if isinstance(v, dt.date) else v for v in r])


if len(arows) < 1_000_000:
    sheet("ARTICLE-WISE", acols, arows)
else:
    to_csv(f"{base}-ARTICLE-WISE.csv", acols, arows)
    print(f"  ARTICLE-WISE: {len(arows):,} rows -> CSV")
del arows

dcols, drows = q("""SELECT * EXCLUDE (VENUM, HIER_SEQ) FROM T_SLOC_DETAIL ORDER BY HIER_SEQ, FATHER_INT, CHILD_INT, DEST, HU, ARTICLE""")
if DEST != "ALL" and len(drows) < 1_000_000:
    sheet("HU-ART-WISE", dcols, drows)
else:
    to_csv(f"{base}-HU-ART-DETAIL.csv", dcols, drows)
    print(f"  HU-ART detail: {len(drows):,} rows -> CSV")
del drows

sheet("VLOC-MASTER", *q(f"""SELECT m.VLOC, m.VLOC_DESC, m.STAGE, m.STAGE_DESC, m.SOURCE_TYPE, m.VIA_TYPE, m.DEST_TYPE,
    IFF(COUNT(d.HU) > 0, 'Y', 'N') AS IN_USE, COUNT(DISTINCT d.DEST) DEST_COUNT,
    SUM(d.QTY) QTY, ROUND(SUM(d.VALUE),2) VALUE, COUNT(DISTINCT d.HU) HU_COUNT
    FROM T_VLOC_MASTER m LEFT JOIN T_SLOC_DETAIL d ON d.VLOC = m.VLOC
    GROUP BY 1,2,3,4,5,6,7, m.ORD ORDER BY 8 DESC, m.ORD, 1"""))

sheet("PLANT-TYPE-MASTER", *q("""SELECT PLANT, PNAME AS PLANT_NAME, PTYPE AS PLANT_TYPE, SAP_HUB FROM T_PLANT_TYPE
    WHERE PTYPE <> 'OTHER' OR PLANT IN (SELECT SOURCE FROM T_SLOC_DETAIL UNION SELECT DEST FROM T_SLOC_DETAIL UNION SELECT VIA FROM T_SLOC_DETAIL)
    ORDER BY 3, 1"""))

notes = [
    ("SLOC hierarchy", "Master V2RETAIL.GOLD.SLOC_INTRANSIT_MASTER (user sheet 15-10-2026): G.FATHER INTRANSIT-UP / INTRANSIT-DN > FATHER-INT route > CHILD-INT plant lane. Sheets HIERARCHY-SUMMARY and SLOC-HIER-MASTER."),
    ("Leg / route", "Each in-transit HU sits on one leg: SOURCE (delivery shipping point) > next plant (via plant, else final destination). Plant role: DC = RDC, hub = HUB, store = STORE; an RDC that forwards the HU to a further plant (e.g. DH24 > DK04 > Bangalore store) acts as HUB, so that leg is RDC > HUB, while an RDC that is the final destination gives RDC > RDC."),
    ("CHILD-INT", "Lane SOURCE-NEXT PLANT. CHILD IN MASTER: Y = lane listed in the master, N = route has listed lanes but not this one, ALL LANES = master lists no lanes for that route (HUB > STORE, RDC > STORE, all DN routes)."),
    ("Outside master", "G.FATHER NOT DISPATCHED = packing / packed / GRT stages (not in transit, kept for completeness); UNMAPPED = route not in the master (e.g. HUB > HUB)."),
    ("Single plant run", "build_sloc_intransit.py <PLANT> = in-transit by RECEIVING plant: HUs whose next receiving plant (via plant, else final destination) is <PLANT>. For a hub that is RDC > HUB and STORE > HUB legs; HUs still on the RDC > HUB leg for a store show under the hub, not the store."),
    ("What changed", "SAP ZMM_LOC_MASTER (24 fixed source x SLOC rows) is no longer used. Every in-transit flow gets a virtual location (VLOC) generated from the plant types of its source, via and destination plant, for every stage."),
    ("VLOC code", "<stage>-<source type>-[<via type>-]<dest type>. Stage: PO packing, PK packed, IT in transit, GR GRT no STO, GO GRT open HU. Types: DC, HB hub, ST store, PL plant, OF office, OT other. e.g. IT-DC-HB-ST = in transit DC > hub > store; IT-ST-HB = store return to hub; IT-HB-DC = hub to DC."),
    ("VLOC-MASTER", "All combinations (stage x source type x via type x destination type); IN USE = Y where HUs exist today."),
    ("Plant type", "Snowflake BRONZE.STORE_PLANT_MASTER_DV2.ST_TYP, else SAP hub lists (ZMM_HUB / ZWMHUB01) = HUB, else SAP T001W.VLFKZ (A = STORE, B = DC). See PLANT-TYPE-MASTER."),
    ("Destination / via", "Final plant = VEKP.SEALN4, else STO EKKO.SUBMI (only when it is a real plant), else delivery ship-to. If the ship-to differs it is the VIA plant."),
    ("PACKING / PACKED", "HU on a delivery that is not PGI'd yet, still at the source (live VEKP status 0020). PACKED = HU closed (ERLKZ X), PACKING = HU still open."),
    ("IN TRANSIT", "Latest HU event (VEVW) = goods issue, not received (VEKP.SEALN5 = GR document at hub/store is blank), HU created in the last 60 days. HU STAGE 'PGI TODAY' = live status 0040 but VEVW (1-day lag) has no goods issue yet."),
    ("GRT", "BRONZE.ZGRT_ORDCONF_OPEN: GRT NO STO = no PO yet; GRT OPEN HU = HU_CLOSE N and no SAP HU."),
    ("SAP SLOC", "Equivalent ZMM_SLOC_REP1 bucket (S002-S006) for reconciliation; blank = that report does not show the row (non-store destinations, hubs/sources missing from ZMM_LOC_MASTER etc.). Filter SAP SLOC to compare with the T-code."),
    ("Invoice / vehicle", "Latest non-goods-movement VBFA follow-on of the delivery (U/M/5; cancelled N = blank). Vehicle from BRONZE.ZGEHD gate exit (CHNO..CHNO5 = invoice): LRNO vehicle, VLRNO LR no."),
    ("Value", "Qty x MBEW moving price (VERPR) at the source plant, fallback VEPO plant."),
    ("Why live SAP", "BRONZE.VEKP has no HANDLE/STATUS/VSTEL/SEALN4/SEALN5 and keeps each HU's first delivery, so HU status comes from a live VEKP read; LIKP/VEPO are topped up live for documents newer than the Snowflake load (DLV SRC / ITEM SRC = SAP-LIVE)."),
]
ws = wb.add_worksheet("NOTES")
ws.set_column(0, 0, 22); ws.set_column(1, 1, 160)
ws.write(0, 0, TITLE, F_TITLE); ws.write(1, 0, SUB, F_SUB)
for i, (a, b) in enumerate(notes, 3):
    ws.write(i, 0, a, F_HDR); ws.write(i, 1, b)
wb.close()

for r in q("""SELECT VLOC, COUNT(DISTINCT DEST), COUNT(DISTINCT HU), SUM(QTY), ROUND(SUM(VALUE)) FROM T_SLOC_DETAIL
              GROUP BY 1 ORDER BY 5 DESC NULLS LAST""")[1]:
    print(f"{r[0]:<14} dest={r[1]:<4} HU={r[2]:>7,} qty={r[3] or 0:>12,.0f} value={r[4] or 0:>14,.0f}")
print("->", out)
