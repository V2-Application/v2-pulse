"""Generates deploy/add_hr_att_gaps.sql (10-Dec-2026, V64150): the V2Pulse masters for two Retail HR gap reports built from HRMS,
filed in Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > Gap · Detailed:

  hr-geo-attendance      GEO FACING ATTENDANCE REPORT REVIEW   view PULSE.V_HR_GEO_ATTENDANCE      (03_v_hr_geo_attendance.sql)
  hr-punch-location-gap  BASED LOCATION VS PUNCH LOCATION GAP  view PULSE.V_HR_PUNCH_LOCATION_GAP  (04_v_hr_punch_location_gap.sql)

The views are hand-written SQL (definitions in their headers); this file only lists their columns for the masters grid.
Run:  python snowflake/hr-seat-gap/build_att.py     Edit this file and re-run it, never the generated .sql."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from masters_sql import check_sql, master_block  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
N, T, D, TS = "number", "text", "date", "datetime"

STORE = [("S_N", "S.N.", N), ("ST_CD", "ST-CD", T), ("ST_NM", "ST-NAME", T), ("STATE", "STATE", T),
         ("STORE_AREA", "STORE AREA", T),   # text in the grid: no thousands commas, not summed
         ("LOC_TYPE", "LOC TYPE", T), ("TERRITORY", "TERRITORY", T), ("ZONE", "ZONE", T), ("ZM_NM", "ZM NM", T),
         ("CLUSTER", "CLUSTER", T), ("CM_NAME", "CM_NAME", T), ("REGION", "REGION", T), ("RM", "RM", T),
         ("NEW_ST_OP_MONTH", "NEW ST.OP.MONTH", T), ("NEW_ST_OP_DATE", "NEW ST.OP.DATE", D), ("ST_STATUS", "ST-STATUS", T),
         ("OLD_NEW", "OLD/NEW", T)]
STORE_SEARCH = ("ST_CD", "ST_NM", "TERRITORY", "ZONE", "ZM_NM", "CLUSTER", "CM_NAME", "RM")

GEO = STORE + [("ATT_MANPOWER_BGT", "TTL PRESENT ATT. MANPOWER BGT", N), ("ATT_MANPOWER_ACT", "TTL PRESENT ATT. MANPOWER ACT", N),
               ("ATT_MANPOWER_COMP_PCT", "TTL PRESENT ATT. MANPOWER COMP%", N),
               ("ATT_MANPOWER_SHT_EXC", "TTL PRESENT ATT. MANPOWER SHT/EXC", N)]
for k, l in [("PRESENT", "PRESENT"), ("ABSENT", "ABSENT"), ("MIS", "MIS"), ("QTR_DAY_ABSENT", "QUARTER DAY ABSENT"),
             ("HALF_DAY_ABSENT", "HALF DAY ABSENT"), ("GF", "GF"), ("OTHER_LOC_PUNCH", "OTHER LOCATION PUNCHING")]:
    GEO += [(k + "_TD", l + " TD", N), (k + "_MTD", l + " MTD", N)]
# geo-fence attendance approvals (14-Dec-2026, V64150), BRONZE.HRMS_GEO_ATTENDANCE_APPROVAL
for k, l in [("GEO_REQ", "GEO ATT. REQUESTS"), ("GEO_APPROVED", "GEO ATT. APPROVED"), ("GEO_REJECTED", "GEO ATT. REJECTED"),
             ("GEO_PENDING", "GEO ATT. PENDING")]:
    GEO += [(k + "_TD", l + " TD", N), (k + "_MTD", l + " MTD", N)]
GEO += [("GEO_PENDING_GT_2D", "GEO ATT. PENDING >2 DAYS", N)]
GEO += [("ATTENDANCE_TD", "ATTENDANCE TD DATE", D), ("LAST_REFRESHED", "LAST REFRESHED", TS)]

PUNCH = [("S_N", "S.NO.", N), ("EMP_ID", "EMP ID", T), ("EMP_NAME", "EMPLOYEE NAME", T), ("DEPARTMENT", "DEPARTMENT", T),
         ("DESIGNATION", "DESIGNATION", T), ("DOJ", "DOJ", D), ("AGING", "AGING", N), ("REPORTING_EMP_ID", "REPORTING EMP. ID", T),
         ("REPORTING_MANAGER", "REPORTING MANAGER", T), ("LOC_TYPE", "LOC TYPE", T), ("JOINED_LOCATION", "JOINED LOCATION", T),
         ("JOINED_LOCATION_NAME", "JOINED LOCATION NAME", T), ("TERRITORY", "TERRITORY", T), ("ZONE", "ZONE", T),
         ("CLUSTER", "CLUSTER", T), ("ST_OP_MONTH", "ST. OP. MONTH", T), ("ST_OP_DATE", "ST. OP. DATE", D),
         ("STORE_STATUS", "STORE STATUS", T), ("LAST_PUNCH_DATE", "LAST PUNCH DATE", D),
         ("LAST_PUNCH_LOCATION_CODE", "LAST PUNCH LOCATION CODE", T), ("LAST_PUNCH_LOCATION_NAME", "LAST PUNCH LOCATION NAME", T),
         ("LOCATION_GAP", "LOCATION GAP", T), ("LOCATION_GAP_STATUS", "LOCATION GAP STATUS", T),
         ("ACTION_REQUIRED", "ACTION REQUIRED", T), ("REMARK", "REMARK", T), ("LAST_REFRESHED", "LAST REFRESHED", TS)]

REPORTS = [
    dict(code="hr-geo-attendance", title="GEO FACING ATTENDANCE GAP REPORT", view="V2RETAIL.PULSE.V_HR_GEO_ATTENDANCE", cols=GEO,
         sort="S_N", searchable=STORE_SEARCH, key=("ST_CD",), tags=["hr", "gap", "attendance", "geo facing"],
         description="Store-wise attendance from V2 Parivar HRMS (the Retail HR Excel GEO FACING ATTENDANCE REPORT REVIEW): staff "
                     "(NAPS included) vs present on TD, then PRESENT / ABSENT / MIS / QUARTER DAY / HALF DAY ABSENT / GF and "
                     "OTHER LOCATION PUNCHING, TD (day before yesterday) and MTD, then GEO ATT. REQUESTS / APPROVED / REJECTED / "
                     "PENDING (geo-fence attendance approvals, TD / MTD, pending >2 days), with territory, zone, cluster and region."),
    dict(code="hr-punch-location-gap", title="BASED LOCATION VS PUNCH LOCATION GAP REPORT", view="V2RETAIL.PULSE.V_HR_PUNCH_LOCATION_GAP",
         cols=PUNCH, sort="S_N", key=("EMP_ID",),
         searchable=("EMP_ID", "EMP_NAME", "DESIGNATION", "REPORTING_EMP_ID", "REPORTING_MANAGER", "JOINED_LOCATION",
                     "JOINED_LOCATION_NAME", "LAST_PUNCH_LOCATION_CODE", "LAST_PUNCH_LOCATION_NAME"),
         tags=["hr", "gap", "attendance", "punch location"],
         description="Every active store employee from V2 Parivar HRMS (the Retail HR Excel BASED LOCATION VS PUNCH LOCATION): joined "
                     "store vs the store of the last punch, with LOCATION GAP, STATUS and ACTION REQUIRED (joined location / other "
                     "location / last punch date missing / store code not available). No contact numbers."),
]


def deploy_sql():
    head = """set client_encoding = 'UTF8';
-- GENERATED by snowflake/hr-seat-gap/build_att.py - edit the generator, not this file.
-- Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > Gap · Detailed (10-Dec-2026, V64150): masters
-- %s over the Snowflake views of snowflake/hr-seat-gap/03_*.sql and 04_*.sql (create them first).
-- A test draft (admins only) is switched to live. Idempotent.
""" % ", ".join(r["code"] for r in REPORTS)
    blocks = [master_block(r["code"], r["title"], r["view"], r["cols"], r["description"], r["tags"], r["sort"],
                           r.get("searchable", ()), r.get("key", ())) for r in REPORTS]
    return head + "\n".join(blocks) + check_sql([r["code"] for r in REPORTS])


if __name__ == "__main__":
    path = os.path.join(ROOT, "deploy", "add_hr_att_gaps.sql")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(deploy_sql())
    print("wrote", path)
