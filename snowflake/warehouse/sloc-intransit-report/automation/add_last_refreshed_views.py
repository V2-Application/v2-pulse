"""Add LAST_REFRESHED (IST text 'DD-MM-YYYY HH24:MI') to every V2Pulse warehouse PULSE view, from the load timestamp
of each report's own refresh. Re-runnable: views that already carry LAST_REFRESHED are skipped. COPY GRANTS keeps
PULSE_SVC_ROLE access."""
import re, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect

IST = "'DD-MM-YYYY HH24:MI'"
SRC = {
    "HUB_INTRANSIT": f"SELECT TO_VARCHAR(MAX(REFRESHED_AT), {IST}) FROM V2RETAIL.GOLD.HUB_INTRANSIT_HU_ART",
    "VEH": f"SELECT TO_VARCHAR(MAX(REFRESHED_AT), {IST}) FROM V2RETAIL.GOLD.VEHICLE_LOADING_TRIP",
    "SWAP": f"SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(CHECKED_AT)), {IST}) FROM V2RETAIL.GOLD.HU_SWAP_SAP_HU",
    "GRC": f"SELECT TO_VARCHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', MAX(LOADED_AT)), {IST}) "
           "FROM V2RETAIL.GOLD.PUTWAY_SAP_PENDING",
    "HUB_PRD": "SELECT TO_VARCHAR(MAX(PUR_DATE), 'DD-MM-YYYY') || ' (daily SAP snapshot)' FROM V2RETAIL.BRONZE.ZWM_PRD_HUB",
    "RDC_PRD": "SELECT TO_VARCHAR(TRY_TO_DATE(MAX(RUN_DATE)::varchar, 'YYYYMMDD'), 'DD-MM-YYYY') || ' (daily SAP snapshot)' "
               "FROM V2RETAIL.BRONZE.ZWM_PRD_DATE1",
}
VIEWS = {
    "V_WM_HUB_INTRANSIT_HU_ART": "HUB_INTRANSIT", "V_WM_HUB_INTRANSIT_HU": "HUB_INTRANSIT",
    "V_WM_HUB_INTRANSIT_VEH_INV": "HUB_INTRANSIT", "V_WM_HUB_INTRANSIT_SUMMARY": "HUB_INTRANSIT",
    "V_WM_RDC_VEH_LOADING_TRIP": "VEH", "V_WM_RDC_VEH_LOADING_DEST": "VEH", "V_WM_RDC_VEH_LOADING_HU": "VEH",
    "V_WM_RDC_VEH_LOADING_SUMMARY": "VEH",
    "V_WM_HU_SWAP_DETAIL": "SWAP", "V_WM_HU_SWAP_SUMMARY": "SWAP",
    "V_WM_GRC_VS_PUTAWAY_LINES": "GRC", "V_WM_GRC_VS_PUTAWAY_DATE": "GRC", "V_WM_GRC_VS_PUTAWAY_PO": "GRC",
    "V_WM_PUTAWAY_PENDING_CRATES": "GRC",
    "V_WM_HUB_PRD_HU_ART": "HUB_PRD", "V_WM_RDC_PRD_HU_ART": "RDC_PRD",
}
c = connect().cursor()
c.execute("USE ROLE PROGRAMMER_DEV_ROLE")
for k, s in SRC.items():
    c.execute(s); print(f"{k:14} {c.fetchone()[0]}")
for v, k in VIEWS.items():
    fq = f"V2RETAIL.PULSE.{v}"
    c.execute(f"SHOW COLUMNS IN VIEW {fq}")
    if "LAST_REFRESHED" in [r[2] for r in c.fetchall()]:
        print("skip (has LAST_REFRESHED)", v); continue
    c.execute(f"SELECT GET_DDL('VIEW', '{fq}')")
    ddl = c.fetchone()[0].strip().rstrip(";")
    m = re.search(r"\)\s*(COMMENT\s*=\s*'((?:[^']|'')*)'\s*)?\bas\b", ddl, re.I | re.S)
    if m and ddl.lower().lstrip().startswith("create or replace view " + v.lower() + "("):
        body, comment = ddl[m.end():], m.group(2)
    else:   # no column list
        m = re.search(r"\bas\b", ddl, re.I); body, comment = ddl[m.end():], None
    cm = f" COMMENT = '{comment}'" if comment else ""
    c.execute(f"""CREATE OR REPLACE VIEW {fq} COPY GRANTS{cm} AS
SELECT b.*, r.LAST_REFRESHED FROM (
{body.strip()}
) b CROSS JOIN ({SRC[k]} AS r_dummy) r(LAST_REFRESHED)""" if False else f"""CREATE OR REPLACE VIEW {fq} COPY GRANTS{cm} AS
SELECT b.*, r.LAST_REFRESHED FROM (
{body.strip()}
) b CROSS JOIN ({SRC[k].replace('SELECT ', 'SELECT ', 1)}) r (LAST_REFRESHED)""")
    c.execute(f"SELECT LAST_REFRESHED, COUNT(*) FROM {fq} GROUP BY 1"); print(f"OK {v:32}", c.fetchall())
