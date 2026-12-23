r"""PTL-REP : PICKER-PICKLIST-ZONE-ART WISE BGT PICKING VS ACT PICKING (user 23-11-2026, format = Desktop\PTL-REP.xlsb).

Source = SAP ZWM_WAVE_ZONE, ETYPE 'PTL' (DH24 PTL 4.0 HHT picking), one row per unit.
  * live SAP PRD holds only OPEN waves (finished waves are purged), so every run MERGEs the live rows into
    V2RETAIL.GOLD.PTL_PICK_LINES (latest state wins, history kept). Waves already gone from SAP are seeded once from
    BRONZE.ZWM_WAVE_ZONE (mid-shift snapshot -> picking for Jul/Aug waves is under-reported there).
  * HHT save FM ZWM_PTL_V06_V09: TO V06(wave) -> V09(empty crate) and sets PICKED='X', PICKED_TO, PICKED_USER, CRATE.
    Short-close (SCLOSE) sets PICKED='X' WITHOUT a TO -> counted as SHORT, not ACT. PICKED='S' = short too.
  * BIN / MSA crate ACT: the HHT validates the scanned bin (ZWM_PTL_BIN_VALIDATE_V3) and MSA crate
    (ZWM_PTL_MSA_CRATE_VALIDATE_V4) against the plan and the save matches on LGPLA, so SAP stores no separate
    scanned value -> ACT = planned bin / MSA crate of the units actually picked (blank when nothing picked).
  * HHT ID = numeric HHT login (PICKED_USER); PICKER CD = DC emp-code login or assigned ZPICKER; names from
    HRMS (Ecode) / manpower card master. Numeric HHT IDs have no name master.
Usage: python build_ptl_rep.py [YYYYMMDD picklist date | ALL] [--no-xlsx] [--no-sap]
"""
import datetime as dt
import os
import sys
import time

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bulk_bin_report import sap_call  # noqa: E402
from build_bin_art_report import connect  # noqa: E402
import xlsxwriter  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROLE = "PROGRAMMER_DEV_ROLE"
T = "V2RETAIL.GOLD.PTL_PICK_LINES"
VIEW = "V2RETAIL.PULSE.V_WM_PTL_REP"
PAGE = 20000
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
F = ["WAVE", "TANUM", "ITEMNO", "EBELN", "EBELP", "ZONE_SEC", "ZONE_STATION", "SWERKS", "DWERKS", "HUB", "MATNR",
     "LGTYP", "LGPLA", "CRATE", "CRATE1", "PNATURE", "PICKED", "PICKED_TO", "PICKED_USER", "PICKED_DATE",
     "PICKED_TIME", "ZPICKER", "ERDAT", "ERZET", "LVORM", "ISCANCELLED"]
COLS = ["WAVE", "TANUM", "ITEMNO", "EBELN", "EBELP", "ZONE_SEC", "ZONE_STATION", "DC", "STORE_CD", "HUB_CD", "ART_NO",
        "LGTYP", "BIN_NO", "EMPTY_CRATE", "MSA_CRATE", "PNATURE", "PICKED", "PICKED_TO", "PICKED_USER", "PICKED_DT",
        "PICKED_TM", "ZPICKER", "PICKLIST_DT", "PICKLIST_TM", "LVORM", "ISCANCELLED", "SRC"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "run_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def nz(v, pad=False):
    v = (v or "").strip()
    if pad and v.isdigit():
        v = v.lstrip("0")
    return v


def d8(v):
    v = (v or "").strip()
    return f"{v[:4]}-{v[4:6]}-{v[6:]}" if len(v) == 8 and v not in ("00000000", "99991231") else ""


def pull_live():
    rows, off = [], 0
    while True:
        r = sap_call("sap_read_table", {"table": "ZWM_WAVE_ZONE", "env": "prod", "fields": F,
                                        "where": "ETYPE = 'PTL'", "limit": PAGE, "offset": off})["rows"]
        rows += r
        if len(r) < PAGE:
            break
        off += PAGE
    out = []
    for x in rows:
        out.append([nz(x["WAVE"], True), nz(x["TANUM"], True), nz(x["ITEMNO"], True), nz(x["EBELN"], True),
                    nz(x["EBELP"], True), nz(x["ZONE_SEC"]), nz(x["ZONE_STATION"]), nz(x["SWERKS"]), nz(x["DWERKS"]),
                    nz(x["HUB"]), nz(x["MATNR"], True), nz(x["LGTYP"]), nz(x["LGPLA"]), nz(x["CRATE"]),
                    nz(x["CRATE1"]), nz(x["PNATURE"]), nz(x["PICKED"]), nz(x["PICKED_TO"], True),
                    nz(x["PICKED_USER"], True), d8(x["PICKED_DATE"]), nz(x["PICKED_TIME"]).replace("000000", ""),
                    nz(x["ZPICKER"], True), d8(x["ERDAT"]), nz(x["ERZET"]), nz(x["LVORM"]), nz(x["ISCANCELLED"]),
                    "SAP LIVE"])
    return out


DDL = f"""CREATE TABLE IF NOT EXISTS {T} (
 WAVE VARCHAR, TANUM VARCHAR, ITEMNO VARCHAR, EBELN VARCHAR, EBELP VARCHAR, ZONE_SEC VARCHAR, ZONE_STATION VARCHAR,
 DC VARCHAR, STORE_CD VARCHAR, HUB_CD VARCHAR, ART_NO VARCHAR, LGTYP VARCHAR, BIN_NO VARCHAR, EMPTY_CRATE VARCHAR,
 MSA_CRATE VARCHAR, PNATURE VARCHAR, PICKED VARCHAR, PICKED_TO VARCHAR, PICKED_USER VARCHAR, PICKED_DT DATE,
 PICKED_TM VARCHAR, ZPICKER VARCHAR, PICKLIST_DT DATE, PICKLIST_TM VARCHAR, LVORM VARCHAR, ISCANCELLED VARCHAR,
 SRC VARCHAR, LOADED_AT TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP())
COMMENT = 'PTL (ETYPE PTL) wave lines, 1 row per unit: live SAP ZWM_WAVE_ZONE merged each run (build_ptl_rep.py), older waves from BRONZE.ZWM_WAVE_ZONE'"""

SEED = f"""INSERT INTO {T} ({",".join(COLS)})
WITH b AS (SELECT * FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE WHERE ETYPE = 'PTL'
           QUALIFY ROW_NUMBER() OVER (PARTITION BY WAVE, TANUM, ITEMNO, EBELN, EBELP ORDER BY EXTRACT_DATE DESC) = 1)
SELECT LTRIM(WAVE,'0'), LTRIM(TANUM,'0'), LTRIM(ITEMNO,'0'), LTRIM(EBELN,'0'), LTRIM(EBELP,'0'),
  NVL(TRIM(ZONE_SEC),''), NVL(TRIM(ZONE_STATION),''), SWERKS, DWERKS, NVL(TRIM(HUB),''), LTRIM(MATNR,'0'),
  NVL(TRIM(LGTYP),''), NVL(TRIM(LGPLA),''), NVL(TRIM(CRATE),''), NVL(TRIM(CRATE1),''), NVL(TRIM(PNATURE),''),
  NVL(TRIM(PICKED),''), LTRIM(NVL(PICKED_TO,''),'0'),
  IFF(TRIM(PICKED_USER) RLIKE '^[0-9]+$', LTRIM(TRIM(PICKED_USER),'0'), NVL(TRIM(PICKED_USER),'')),
  TRY_TO_DATE(NULLIF(NULLIF(PICKED_DATE,'00000000'),'99991231'),'YYYYMMDD'), NULLIF(PICKED_TIME,'000000'),
  LTRIM(NVL(TRIM(ZPICKER),''),'0'), TRY_TO_DATE(ERDAT,'YYYYMMDD'), ERZET, NVL(TRIM(LVORM),''),
  NVL(TRIM(ISCANCELLED),''), 'SNOWFLAKE BRONZE'
FROM b WHERE NOT EXISTS (SELECT 1 FROM {T} t WHERE t.WAVE = LTRIM(b.WAVE,'0') AND t.TANUM = LTRIM(b.TANUM,'0')
  AND t.ITEMNO = LTRIM(b.ITEMNO,'0') AND t.EBELN = LTRIM(b.EBELN,'0') AND t.EBELP = LTRIM(b.EBELP,'0'))"""

VIEW_SQL = f"""CREATE OR REPLACE VIEW {VIEW} COPY GRANTS
COMMENT = 'PTL-REP: picker x picklist x zone x hub x crate x bin x article, BGT vs ACT picking (GOLD.PTL_PICK_LINES)'
AS WITH l AS (
  SELECT t.*,
    IFF(PICKED = 'X' AND PICKED_TO <> '', 1, 0) AS ACT,
    IFF(PICKED = 'S' OR (PICKED = 'X' AND PICKED_TO = ''), 1, 0) AS SHT,
    IFF(PICKED = '', 1, 0) AS PEND,
    IFF(PICKED_USER RLIKE '^[0-9]+$', PICKED_USER, NULL) AS HHT_ID,
    COALESCE(IFF(PICKED_USER RLIKE '^[0-9]+$', NULL, NULLIF(PICKED_USER,'')), NULLIF(ZPICKER,'')) AS PICKER_CD
  FROM {T} t WHERE NVL(LVORM,'') = '' AND NVL(ISCANCELLED,'') = ''),
nm AS (SELECT "Ecode" AS CD, MAX("FULL NAME") AS NM FROM V2RETAIL.BRONZE.HRMS_EMP_MASTER GROUP BY 1
       UNION ALL SELECT CARD_NO, MAX(NAME) FROM V2RETAIL.GOLD.WM_MANPOWER_CARD
       WHERE CARD_NO NOT IN (SELECT "Ecode" FROM V2RETAIL.BRONZE.HRMS_EMP_MASTER WHERE "Ecode" IS NOT NULL) GROUP BY 1),
hub AS (SELECT HUB, MAX(HUB_NAME) AS HUB_NAME FROM V2RETAIL.BRONZE.ZWMHUB01 GROUP BY 1),
st AS (SELECT PLANT, MAX(STORE_NAME) AS STORE_NAME FROM V2RETAIL.BRONZE.ZWMHUB01 GROUP BY 1)
SELECT l.HHT_ID, l.PICKER_CD, NVL(nm.NM,'') AS PICKER_NAME, l.PICKLIST_DT, l.WAVE AS PICKLIST_NO,
  l.ZONE_SEC AS ZONE, NVL(z.ZONE_NM,'') AS ZONE_NM, l.HUB_CD, COALESCE(hub.HUB_NAME, st.STORE_NAME, '') AS HUB_NM,
  NULLIF(IFF(SUM(l.ACT) > 0, l.EMPTY_CRATE, ''),'') AS EMPTY_CRT_NO_V09,
  l.BIN_NO AS BIN_NO_BGT, IFF(SUM(l.ACT) > 0, l.BIN_NO, NULL) AS BIN_NO_ACT,
  l.MSA_CRATE AS MSA_CRT_NO_BGT, IFF(SUM(l.ACT) > 0, l.MSA_CRATE, NULL) AS MSA_CRT_NO_ACT,
  l.ART_NO, COUNT(*) AS QTY_BGT, SUM(l.ACT) AS QTY_ACT, SUM(l.SHT) AS QTY_SHORT, SUM(l.PEND) AS QTY_PENDING,
  COUNT(*) - SUM(l.ACT) AS QTY_DIFF,
  CASE WHEN SUM(l.ACT) = COUNT(*) THEN 'PICKED' WHEN SUM(l.ACT) > 0 THEN 'PARTIAL'
       WHEN SUM(l.SHT) > 0 THEN 'SHORT' ELSE 'PENDING' END AS PICK_STATUS,
  MIN(l.PICKED_DT) AS PICKED_DT, l.DC, MAX(l.SRC) AS SRC,
  TO_VARCHAR(TO_DATE(l.PICKLIST_DT), 'YYYY-MM (MON)') AS PICKLIST_MONTH,
  TO_VARCHAR(l.PICKLIST_DT, 'YYYY-MM-DD') AS PICKLIST_DAY,
  COALESCE(l.PICKER_CD, 'HHT-' || l.HHT_ID) AS PICKER_KEY,
  COALESCE(l.PICKER_CD || NVL(' - ' || nm.NM, ''), 'HHT ' || l.HHT_ID, 'NOT PICKED') AS PICKER,
  (SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(LOADED_AT)), 'DD-MM-YYYY HH24:MI') FROM {T}) AS LAST_REFRESHED
FROM l
LEFT JOIN nm ON nm.CD = l.PICKER_CD
LEFT JOIN V2RETAIL.MIS_REPORTS.WM_PTL_ZONE_MASTER z ON z.ZONE_CD = l.ZONE_SEC
LEFT JOIN hub ON hub.HUB = l.HUB_CD
LEFT JOIN st ON st.PLANT = l.HUB_CD
GROUP BY l.HHT_ID, l.PICKER_CD, nm.NM, l.PICKLIST_DT, l.WAVE, l.ZONE_SEC, z.ZONE_NM, l.HUB_CD, hub.HUB_NAME,
  st.STORE_NAME, l.EMPTY_CRATE, l.BIN_NO, l.MSA_CRATE, l.ART_NO, l.DC"""


def load(cur, live):
    cur.execute(f"USE ROLE {ROLE}")
    cur.execute(DDL)
    cur.execute("USE SCHEMA V2RETAIL.GOLD")
    cur.execute(f"CREATE TEMPORARY TABLE PTL_STAGE LIKE {T}")
    ins = f"INSERT INTO PTL_STAGE ({','.join(COLS)}) VALUES ({','.join(['%s'] * len(COLS))})"
    for i in range(0, len(live), 5000):
        cur.executemany(ins, [[v if v != "" else None if c in ("PICKED_DT", "PICKLIST_DT") else v
                               for c, v in zip(COLS, r)] for r in live[i:i + 5000]])
    key = " AND ".join(f"t.{k} = s.{k}" for k in ("WAVE", "TANUM", "ITEMNO", "EBELN", "EBELP"))
    upd = ", ".join(f"t.{c} = s.{c}" for c in COLS) + ", t.LOADED_AT = CURRENT_TIMESTAMP()"
    cur.execute(f"MERGE INTO {T} t USING PTL_STAGE s ON {key} WHEN MATCHED THEN UPDATE SET {upd} "
                f"WHEN NOT MATCHED THEN INSERT ({','.join(COLS)}) VALUES ({','.join('s.' + c for c in COLS)})")
    cur.execute(SEED)
    log(f"seeded from bronze: {cur.rowcount}")
    cur.execute(VIEW_SQL)
    cur.execute(f"GRANT SELECT ON VIEW {VIEW} TO ROLE PULSE_SVC_ROLE")


HDR = ["HHT\nID", "PICKER CD", "PICKER NAME", "PICKLIST DT", "PICKLIST\n NO", "ZONE", "HUB CD", "HUB NM",
       "EMPTY CRT NO(V09)", "BIN NO", None, "MSA CRT NO", None, "ART NO", "QTY", None]


def write_xlsx(cur, day):
    where = "" if day == "ALL" else f"WHERE PICKLIST_DT = '{day}'"
    cur.execute(f"""SELECT HHT_ID, PICKER_CD, PICKER_NAME, PICKLIST_DT, PICKLIST_NO, ZONE, HUB_CD, HUB_NM,
      EMPTY_CRT_NO_V09, BIN_NO_BGT, BIN_NO_ACT, MSA_CRT_NO_BGT, MSA_CRT_NO_ACT, ART_NO, QTY_BGT, QTY_ACT,
      QTY_SHORT, QTY_PENDING, PICK_STATUS FROM {VIEW} {where}
      ORDER BY PICKLIST_DT, PICKER_CD NULLS LAST, HHT_ID NULLS LAST, PICKLIST_NO::NUMBER, ZONE, BIN_NO_BGT, ART_NO""")
    rows = cur.fetchall()
    tag = "ALL" if day == "ALL" else dt.date.fromisoformat(day).strftime("%d-%m-%Y")
    path = os.path.join(HERE, f"PTL-REP-{tag}.xlsx")
    wb = xlsxwriter.Workbook(path)
    ws = wb.add_worksheet("RPT-1")
    title = wb.add_format({"bold": True, "font_size": 12, "bg_color": "#FFFF00", "border": 1})
    hd = wb.add_format({"bold": True, "text_wrap": True, "align": "center", "valign": "vcenter", "border": 1,
                        "bg_color": "#DDEBF7"})
    bg = wb.add_format({"bold": True, "align": "center", "border": 1, "bg_color": "#FCE4D6"})
    ac = wb.add_format({"bold": True, "align": "center", "border": 1, "bg_color": "#E2EFDA"})
    cf = wb.add_format({"border": 1})
    dfm = wb.add_format({"border": 1, "num_format": "dd-mm-yyyy"})
    red = wb.add_format({"border": 1, "font_color": "#C00000", "bold": True})
    tot = wb.add_format({"bold": True, "border": 1, "bg_color": "#FFF2CC"})
    ws.merge_range(0, 0, 0, 17, f"PICKER-PICKLIST-ZONE-ART WISE BGT PICKING VS ACT PICKING REPORT-{tag}", title)
    for c in range(3, 8):
        ws.write(1, c, "BGT", bg)
    for c, h in enumerate(HDR):
        if h is not None:
            if c in (0, 1, 2, 3, 4, 5, 6, 7, 8, 13):
                ws.merge_range(2, c, 3, c, h, hd)
    ws.merge_range(2, 9, 2, 10, "BIN NO", hd)
    ws.merge_range(2, 11, 2, 12, "MSA CRT NO", hd)
    ws.merge_range(2, 14, 2, 15, "QTY", hd)
    ws.merge_range(2, 16, 3, 16, "SHORT\nQTY", hd)
    ws.merge_range(2, 17, 3, 17, "PENDING\nQTY", hd)
    for c in (9, 11, 14):
        ws.write(3, c, "BGT", bg)
        ws.write(3, c + 1, "ACT", ac)
    r0 = 4
    ws.write(r0, 0, "TOTAL", tot)
    for c in range(1, 18):
        ws.write_blank(r0, c, None, tot)
    for i, row in enumerate(rows, start=r0 + 1):
        for c, v in enumerate(row[:18]):
            if c == 3 and v:
                ws.write_datetime(i, c, dt.datetime.combine(v, dt.time()), dfm)
            elif c in (13,) and v and str(v).isdigit():
                ws.write_number(i, c, int(v), cf)
            elif c == 15 and row[14] != row[15]:
                ws.write(i, c, v, red)
            else:
                ws.write(i, c, v if v is not None else "", cf)
    last = r0 + len(rows)
    for c in (14, 15, 16, 17):
        col = xlsxwriter.utility.xl_col_to_name(c)
        ws.write_formula(r0, c, f"=SUBTOTAL(9,{col}{r0 + 2}:{col}{last + 1})", tot,
                         sum(int(r[c] or 0) for r in rows))
    ws.autofilter(3, 0, last, 17)
    ws.freeze_panes(r0 + 1, 3)
    for c, w in enumerate([8, 11, 18, 11, 10, 6, 7, 20, 13, 12, 12, 12, 12, 11, 6, 6, 7, 8]):
        ws.set_column(c, c, w)
    wb.close()
    return path, len(rows), sum(int(r[14] or 0) for r in rows), sum(int(r[15] or 0) for r in rows)


def main():
    t0 = time.time()
    conn = connect()
    cur = conn.cursor()
    cur.execute(f"USE ROLE {ROLE}")
    try:
        cur.execute("USE WAREHOUSE V2_WH")   # COMPUTE_WH queues for minutes
    except Exception as e:  # noqa: BLE001
        log(f"V2_WH not usable: {e}")
    if "--no-sap" not in sys.argv:
        live = pull_live()
        log(f"SAP ZWM_WAVE_ZONE PTL live rows: {len(live)}")
        load(cur, live)
    cur.execute(f"USE ROLE {ROLE}")
    if "--no-xlsx" not in sys.argv:
        day = ARGS[0] if ARGS else None
        if day and day != "ALL":
            day = f"{day[:4]}-{day[4:6]}-{day[6:]}"
        if not day:
            cur.execute(f"SELECT MAX(PICKLIST_DT)::VARCHAR FROM {VIEW} WHERE QTY_ACT + QTY_SHORT > 0")
            day = cur.fetchone()[0]
        path, n, b, a = write_xlsx(cur, day)
        log(f"xlsx {path}: {n} rows, BGT {b}, ACT {a}")
    log(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

