"""In-transit report by RECEIVING plant on the in-transit SLOC master (V2RETAIL.GOLD.SLOC_INTRANSIT_MASTER:
G.FATHER > FATHER-INT > CHILD-INT). One workbook for all plants given: SUMMARY, HU-WISE, VEHICLE-INV-WISE, HU-ART-WISE,
INTRANSIT-MASTER, NOTES.

Usage: python build_intransit_hier.py HB05 DB03 DW01
  Receiving plant = next plant that will GR the HU (via plant, else final destination).
  Live SAP inputs (sap_read_table prod, merge with merge_sap_pulls.py):
    sap_vekp_live_ALL.csv   VEKP, see build_sloc_intransit.py step 1 (SEALN5 = '' date chunks, last 60 days)
    sap_likp_live_ALL.csv   LIKP for deliveries missing / not yet PGI'd in BRONZE.LIKP (VBELN ranges work)
    sap_vbfa_live_ALL.csv   VBFA (VBELV,VBELN,VBTYP_N,ERDAT,ERZET,BWART) for deliveries with no invoice in Snowflake:
                            "POSNV = '000010' AND ( VBTYP_N = 'U' OR 'M' OR '5' OR 'N' ) AND ( <sap_inv_where_n.txt> )"
    sap_zgehd_live_ALL.csv  ZGEHD gate exits (CHNO..CHNO5,LRNO,VLRNO,TNAME,DRNAM,EXDATE) with EXDATE >= 2-3 days back
    sap_vepo_live_ALL.csv   VEPO for HUs without items (sap_vepo_where_ALL_n.txt)
  The run writes the *_where_* files for whatever is still missing.
"""
import os, sys, csv, datetime as dt
from decimal import Decimal
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
import xlsxwriter

PLANTS = [p.upper() for p in sys.argv[1:]] or ["HB05"]
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.dirname(HERE)
LIVE = {"T_LIVE_VEKP": (["VENUM", "EXIDV", "HANDLE", "VPOBJ", "VPOBJKEY", "STATUS", "VSTEL", "ERLKZ", "SEALN4", "SEALN5",
                         "ERDAT", "EXIDA", "PSTYV", "VEGR5"], "sap_vekp_live_ALL.csv"),
        "T_LIVE_VEPO": (["VENUM", "VEPOS", "MATNR", "VEMNG", "WERKS"], "sap_vepo_live_ALL.csv"),
        "T_LIVE_LIKP": (["VBELN", "VSTEL", "KUNNR", "LFART", "WADAT_IST"], "sap_likp_live_ALL.csv"),
        "T_LIVE_VBFA": (["VBELV", "VBELN", "VBTYP_N", "ERDAT", "ERZET", "BWART"], "sap_vbfa_live_ALL.csv"),
        "T_LIVE_ZGEHD": (["CHNO", "CHNO1", "CHNO2", "CHNO3", "CHNO4", "CHNO5", "LRNO", "VLRNO", "TNAME", "DRNAM", "EXDATE"],
                         "sap_zgehd_live_ALL.csv")}
conn = connect()
cur = conn.cursor()
cur.execute("USE SCHEMA V2RETAIL.PUBLIC")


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


for t, (cols, f) in LIVE.items():
    print(t, load(t, cols, os.path.join(HERE, f)))
pulled = dt.datetime.fromtimestamp(os.path.getmtime(os.path.join(HERE, LIVE["T_LIVE_VEKP"][1])))


def q(sql):
    cur.execute(sql)
    return [d[0] for d in cur.description], [[float(v) if isinstance(v, Decimal) else v for v in r] for r in cur.fetchall()]


# ---- run the in-transit SQL per receiving plant, collect into T_ALL ----
sql_text = open(os.path.join(HERE, "sloc_intransit.sql")).read()
cur.execute("""SELECT DISTINCT VPOBJKEY FROM T_LIVE_VEKP WHERE VPOBJ IN ('01','12')
               AND VPOBJKEY NOT IN (SELECT VBELN FROM V2RETAIL.BRONZE.LIKP WHERE VBELN IN (SELECT VPOBJKEY FROM T_LIVE_VEKP))
               AND VPOBJKEY NOT IN (SELECT VBELN FROM T_LIVE_LIKP)""")
no_dlv = {r[0] for r in cur.fetchall()}
for i, plant in enumerate(PLANTS):
    for stmt in sql_text.replace("@@DEST@@", plant).split(";\n"):
        if stmt.strip() and not all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
            cur.execute(stmt)
    cur.execute("CREATE OR REPLACE TEMPORARY TABLE T_ALL AS SELECT * FROM T_SLOC_DETAIL" if i == 0
                else "INSERT INTO T_ALL SELECT * FROM T_SLOC_DETAIL")
no_inv = {r[0] for r in q("""SELECT DISTINCT DELIVERY FROM T_ALL WHERE INV_NO IS NULL AND DELIVERY IS NOT NULL
    AND DELIVERY NOT IN (SELECT VBELV FROM T_LIVE_VBFA)""")[1]}
no_items = {r[0] for r in q("SELECT DISTINCT VENUM FROM T_ALL WHERE ITEM_SRC = 'NO ITEMS' AND VENUM IS NOT NULL")[1]}

RP = "LEG_TO AS RECEIVING_PLANT, IFF(VIA IS NULL, DEST_NAME, VIA_NAME) AS RECEIVING_PLANT_NAME"
HIER = "G_FATHER, FATHER_INT, CHILD_INT, CHILD_IN_MASTER"
LEG = """TO_ROLE AS RECEIVING_ROLE, LEG_FROM AS SENDING_PLANT, SOURCE_NAME AS SENDING_PLANT_NAME, FROM_ROLE AS SENDING_ROLE,
    DEST AS FINAL_DEST, DEST_NAME AS FINAL_DEST_NAME"""
GATE = "VEHICLE_NO, LR_NO, TRANSPORTER, DRIVER, GATE_EXIT_DATE"
ORD = "LEG_TO, MIN(HIER_SEQ), FATHER_INT, CHILD_INT"

summary = q(f"""SELECT {RP}, {HIER}, COUNT(DISTINCT HU) HU_COUNT, COUNT(DISTINCT DELIVERY) DLV_COUNT,
    COUNT(DISTINCT INV_NO) INV_COUNT, COUNT(DISTINCT VEHICLE_NO) VEHICLE_COUNT,
    COUNT(DISTINCT IFF(INV_NO IS NULL, HU, NULL)) HU_NO_INVOICE, COUNT(DISTINCT IFF(VEHICLE_NO IS NULL, HU, NULL)) HU_NO_VEHICLE,
    SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE, MAX(AGING_DAYS) MAX_AGING_DAYS
    FROM T_ALL GROUP BY 1,2,3,4,5,6 ORDER BY {ORD}""")
plant_tot = q(f"""SELECT {RP}, COUNT(DISTINCT HU) HU_COUNT, COUNT(DISTINCT DELIVERY) DLV_COUNT, COUNT(DISTINCT INV_NO) INV_COUNT,
    COUNT(DISTINCT VEHICLE_NO) VEHICLE_COUNT, SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE
    FROM T_ALL GROUP BY 1,2 ORDER BY 1""")
hu = q(f"""SELECT {RP}, {HIER}, {LEG}, HU, HU_STAGE, DELIVERY, DLV_TYPE, STO, HU_DATE, PGI_DATE, INV_NO, INV_DATE, {GATE},
    AGING_DAYS, COUNT(DISTINCT ARTICLE) ART_COUNT, SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE
    FROM T_ALL GROUP BY ALL ORDER BY {ORD}, INV_NO, HU""")
veh = q(f"""SELECT {RP}, {HIER}, LEG_FROM AS SENDING_PLANT, SOURCE_NAME AS SENDING_PLANT_NAME, {GATE}, INV_NO, INV_DATE,
    MIN(PGI_DATE) PGI_DATE, MAX(AGING_DAYS) MAX_AGING_DAYS, COUNT(DISTINCT DELIVERY) DLV_COUNT, COUNT(DISTINCT HU) HU_COUNT,
    SUM(QTY) QTY, ROUND(SUM(VALUE),2) VALUE
    FROM T_ALL GROUP BY ALL ORDER BY {ORD}, GATE_EXIT_DATE, VEHICLE_NO, INV_NO""")
art = q(f"""SELECT {RP}, {HIER}, {LEG}, HU, HU_STAGE, DELIVERY, DLV_TYPE, STO, HU_DATE, PGI_DATE, INV_NO, INV_DATE, {GATE},
    AGING_DAYS, SEG, DIV, SUB_DIV, MAJ_CAT, MC_CODE, MC_DESC, GEN_ART, ARTICLE, ARTICLE_DESC, COLOR, SIZE, MRP, QTY, MAP, VALUE
    FROM T_ALL ORDER BY LEG_TO, HIER_SEQ, FATHER_INT, CHILD_INT, INV_NO, HU, ARTICLE""")
pv = ", ".join(f"COUNT(DISTINCT IFF(d.LEG_TO = '{p}', d.HU, NULL)) {p}_HU, ROUND(SUM(IFF(d.LEG_TO = '{p}', d.VALUE, 0)),2) {p}_VALUE"
               for p in PLANTS)
master = q(f"""SELECT m.SEQ, m.G_FATHER, m.FATHER_INT, m.CHILD_INT, m.FROM_ROLE, m.TO_ROLE, {pv},
    COUNT(DISTINCT d.HU) TOTAL_HU, ROUND(SUM(d.VALUE),2) TOTAL_VALUE
    FROM V2RETAIL.GOLD.SLOC_INTRANSIT_MASTER m
    LEFT JOIN T_ALL d ON d.FATHER_INT = m.FATHER_INT AND (m.CHILD_INT IS NULL OR d.CHILD_INT = m.CHILD_INT)
    GROUP BY 1,2,3,4,5,6 ORDER BY 1""")

# ---- workbook ----
today = dt.date.today()
base = os.path.join(OUT_DIR, f"{'-'.join(PLANTS)}-INTRANSIT-REPORT-{today:%Y-%m-%d}")
out, n = base + ".xlsx", 2
while os.path.exists(out):
    try:
        os.rename(out, out); break
    except PermissionError:   # open in Excel
        out = f"{base}-v{n}.xlsx"; n += 1
wb = xlsxwriter.Workbook(out)
F_T = wb.add_format({"bold": True, "font_size": 13})
F_S = wb.add_format({"italic": True, "font_color": "#595959"})
F_H = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#1F4E78", "text_wrap": True, "valign": "vcenter", "border": 1})
F_D = wb.add_format({"num_format": "dd-mm-yyyy"})
F_N = wb.add_format({"num_format": "#,##0"})
F_V = wb.add_format({"num_format": "#,##0.00"})
F_TN = wb.add_format({"bold": True, "num_format": "#,##0", "top": 1})
F_TV = wb.add_format({"bold": True, "num_format": "#,##0.00", "top": 1})
F_W = wb.add_format({"text_wrap": True, "valign": "top"})
title = f"{', '.join(PLANTS)} - IN-TRANSIT BY RECEIVING PLANT  |  as on {today:%d-%m-%Y}"
sub = f"Live SAP VEKP pulled {pulled:%d-%m-%Y %H:%M} + Snowflake BRONZE + live SAP top-ups. Hierarchy = V2RETAIL.GOLD.SLOC_INTRANSIT_MASTER."
NUMS = ("QTY", "MRP", "AGING_DAYS", "MAX_AGING_DAYS", "ART_COUNT")


def is_sum(h):
    return h in ("QTY", "VALUE") or h.endswith("_COUNT") and h != "ART_COUNT" or h.endswith("_HU") or h.endswith("_VALUE") \
        or h.startswith("HU_NO_")


def sheet(name, cols, data, top=3):
    ws = wb.add_worksheet(name)
    ws.write(0, 0, title, F_T); ws.write(1, 0, sub, F_S)
    hdr = top
    last = hdr + 1 + len(data)
    fm = []
    for j, h in enumerate(cols):
        ws.set_column(j, j, max(9, min(30, len(h) + 3)))
        isv = h in ("VALUE", "MAP") or h.endswith("_VALUE")
        if is_sum(h):
            L = xlsxwriter.utility.xl_col_to_name(j)
            ws.write_formula(hdr - 1, j, f"=SUBTOTAL(9,{L}{hdr + 2}:{L}{last})", F_TV if isv else F_TN)
        elif j == 0:
            ws.write(hdr - 1, 0, "TOTAL", F_TN)
        ws.write(hdr, j, h.replace("_", " "), F_H)
        fm.append(F_D if "DATE" in h else F_V if isv else F_N if h in NUMS or is_sum(h) else None)
    for i, d in enumerate(data, hdr + 1):
        for j, v in enumerate(d):
            if v is None or v == "":
                continue
            if isinstance(v, dt.date):
                ws.write_datetime(i, j, dt.datetime(v.year, v.month, v.day), fm[j])
            elif fm[j] is not None and isinstance(v, (int, float)):
                ws.write_number(i, j, v, fm[j])
            else:
                ws.write_string(i, j, str(v))
    ws.freeze_panes(hdr + 1, 0)
    ws.autofilter(hdr, 0, max(hdr + 1, last - 1), len(cols) - 1)
    return ws


# SUMMARY: plant totals block, then plant x hierarchy block below it
ws = sheet("SUMMARY", *plant_tot)
r0 = 3 + 1 + len(plant_tot[1]) + 3
scols, srows = summary
ws.write(r0 - 1, 0, "RECEIVING PLANT x G.FATHER > FATHER-INT > CHILD-INT", F_T)
for j, h in enumerate(scols):
    ws.write(r0, j, h.replace("_", " "), F_H)
for i, d in enumerate(srows, r0 + 1):
    for j, v in enumerate(d):
        if v is None:
            continue
        h = scols[j]
        if isinstance(v, (int, float)):
            ws.write_number(i, j, v, F_V if h == "VALUE" else F_N)
        else:
            ws.write_string(i, j, str(v))
for j in range(len(scols)):
    ws.set_column(j, j, 16 if j < 2 else 24 if j < 4 else 12)
ws.set_column(1, 1, 26); ws.set_column(3, 3, 28)

sheet("HU-WISE", *hu)
sheet("VEHICLE-INV-WISE", *veh)
sheet("HU-ART-WISE", *art)
sheet("INTRANSIT-MASTER", *master)
notes = [
    ("Receiving plant", "The plant that receives (GRs) the HU next: the via plant (hub, or RDC acting as hub), else the final "
                        "destination. HUs still on an earlier leg (e.g. RDC > hub for a store) show under that hub, not the store; "
                        "FINAL DEST shows where the HU finally goes."),
    ("In transit", "Latest HU event (VEVW) = goods issue, not received (live SAP VEKP.SEALN5 blank), HU created in the last 60 days. "
                   "HU STAGE PGI TODAY = PGI'd today, VEVW not loaded yet."),
    ("Hierarchy", "G.FATHER INTRANSIT-UP / INTRANSIT-DN > FATHER-INT (route by plant role) > CHILD-INT (lane sending-receiving "
                  "plant). Role: DC = RDC, hub = HUB, store = STORE; an RDC receiving from an RDC and forwarding the HU on acts as "
                  "HUB (e.g. DH24 > DK04 for a Bangalore store = RDC > HUB)."),
    ("CHILD IN MASTER", "Y = lane listed in the master; N = route lists lanes but not this one, or route not in the master "
                        "(G.FATHER UNMAPPED); ALL LANES = master lists no lanes for the route."),
    ("Invoice / vehicle", "Invoice = latest billing follow-on of the delivery (VBFA, cancelled = blank), topped up from live SAP for "
                          "same-day invoices. Vehicle / LR / transporter / driver / gate exit from ZGEHD by invoice no (BRONZE + live "
                          "SAP recent exits). Blank vehicle = no gate exit recorded for the invoice yet."),
    ("Value", "Qty x moving average price (MBEW) at the sending plant."),
]
ws = wb.add_worksheet("NOTES")
ws.set_column(0, 0, 20); ws.set_column(1, 1, 140, F_W)
ws.write(0, 0, title, F_T)
for i, (a, b) in enumerate(notes, 2):
    ws.write(i, 0, a, F_H); ws.write(i, 1, b, F_W)
wb.close()

for r in plant_tot[1]:
    print(f"{r[0]}: HU {r[2]:,}  dlv {r[3]:,}  inv {r[4]:,}  vehicles {r[5]:,}  qty {r[6] or 0:,.0f}  value {r[7] or 0:,.0f}")
c = hu[0]
print(f"HU without invoice {sum(1 for r in hu[1] if not r[c.index('INV_NO')]):,}, without vehicle "
      f"{sum(1 for r in hu[1] if not r[c.index('VEHICLE_NO')]):,}; HU-art rows {len(art[1]):,}")
print("->", out)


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


def write_where(prefix, field, keys, what):
    for f in os.listdir(HERE):
        if f.startswith(prefix):
            os.remove(os.path.join(HERE, f))
    keys = sorted(keys)
    for n, i in enumerate(range(0, len(keys), 250), 1):
        toks = [("OR " if j else "") + f"{field} = '{v}'" for j, v in enumerate(keys[i:i + 250])]
        open(os.path.join(HERE, f"{prefix}{n}.txt"), "w").write(padded_where(toks))
    if keys:
        print(f"WARNING: {len(keys)} {what} -> {prefix}*.txt")


write_where("sap_inv_where_", "VBELV", no_inv, "in-transit deliveries without invoice (live VBFA + LIKP)")
write_where("sap_likp_where_ALL_", "VBELN", no_dlv, "deliveries missing in BRONZE.LIKP (live LIKP)")
write_where("sap_vepo_where_ALL_", "VENUM", no_items, "HUs without VEPO items (live VEPO)")
