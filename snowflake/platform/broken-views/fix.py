"""Fix the broken Pulse Snowflake objects found on 30-Nov-2026 (user: "fix the broken views").

1. PULSE.V_MKT_MEMBERSHIP_CARD_V4_* (4): `select *` views whose frozen column list no longer matches the source table
   (CUSTOM_MKT_RPTS gained 2-6 columns). Recreated without the frozen list, only if every old column still exists in
   the source in the same order (so no dashboard loses or renames a column). Backups: view-fix/backup_<view>.sql.
2. Explorer saved-view tables (12) Pulse reads before anyone has saved a view: created empty exactly like the existing
   ones (EMP_CODE, VIEWS, UPDATED_AT; owner DATA_PLATFORM_ADMIN; SELECT to PULSE_SVC_ROLE). Pulse's own
   CREATE TABLE IF NOT EXISTS then just uses them.
3. Read access for PULSE_SVC_ROLE on 19 objects Pulse already queries but could not read. Undo: view-fix/undo_grants.sql.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sfconn

HERE = os.path.dirname(os.path.abspath(__file__))
MEMBERSHIP = ["V_MKT_MEMBERSHIP_CARD_V4_STOREWISE", "V_MKT_MEMBERSHIP_CARD_V4_CUSTOMERWISE",
              "V_MKT_MEMBERSHIP_CARD_V4_RECEIPTWISE", "V_MKT_MEMBERSHIP_CARD_V4_CARDTYPEWISE"]
VIEWS_TABLES = ["ALC_X_CFG_ALC_COMJ_MSA_VS_CO_SHORT_VIEWS", "ALC_X_CFG_ALC_GAP_CM10_LATEST_VIEWS",
                "PLN_X_CFG_PLN_FEST_SPLIT_VIEWS", "PLN_X_CFG_PLN_GAP_LYSP_1L_VIEWS", "PLN_X_CFG_PLN_LO_STFIXGAP_VIEWS",
                "PLN_X_CFG_PLN_LO_STFLFIXGAP_VIEWS", "PLN_X_CFG_PLN_ROLL_LYSP_VIEWS", "SRM_GRC_TRACKER_EXP_CONFIG_VIEWS",
                "STMJ_GAP_X_CFG_VIEWS", "TNA_GAP_EXP_CONFIG_VIEWS", "TNA_GRC_DSBD_CONFIG_VIEWS", "TNA_GRC_EXP_CONFIG_VIEWS"]
GRANTS = ["GOLD.V_SRM_ROUTING_SUMMARY", "GOLD.DT_V01_PENDING_HU", "GOLD.V_SRM_ASN_READY", "GOLD.V_SRM_PPT_PENDING",
          "GOLD.V_VAR_ARTICLE_MASTER", "GOLD.RPT_KARMA_ST_SOP_CHECKLIST", "CRM_BRONZE.FH_ELEC_VENDOR_BILL",
          "CRM_BRONZE.FH_ELECTRICITY_BILL", "RETAIL_HUB.VV_ACTIONS", "RETAIL_HUB.VVM_ACTIONS",
          "RETAIL_HUB.CCTV_REVIEW_PARAMS", "RETAIL_HUB.CCTV_ISSUES_FEED", "MIS_REPORTS.INTRANSIT_PLANT_MASTER",
          "MIS_REPORTS.WM_PTL_ZONE_MASTER", "PULSE.COST_DAILY_WH", "PULSE.COST_DAILY_USER", "PULSE.CXO_CEO_DAILY",
          "PULSE.IST_BGT_INPUT", "PULSE.INV_LOC_FMT_PR_DAY"]

conn = sfconn.connect(warehouse="WH_SAP_ADMIN", database="V2RETAIL")
cur = conn.cursor()


def role(r):
    cur.execute("use role %s" % r)
    cur.execute("use secondary roles none")
    cur.execute("use warehouse WH_SAP_ADMIN")


# 1) membership views
print("== membership views")
role("DATA_PLATFORM_ADMIN")
for v in MEMBERSHIP:
    ddl = open(os.path.join(HERE, "backup_%s.sql" % v), encoding="utf-8").read()
    m = re.match(r"(?is)\s*create or replace view\s+(\w+)\s*\((.*?)\)\s*(.*)$", ddl)
    declared = [x.strip().split()[0].strip('"').upper() for x in m.group(2).split(",")]
    rest = m.group(3)                                   # [COMMENT='...'] as select * from SRC;
    src = re.search(r"(?is)from\s+([\w.]+)", rest).group(1).upper()
    db_, sch, tbl = src.split(".")
    cur.execute("select column_name from V2RETAIL.INFORMATION_SCHEMA.COLUMNS where table_schema = %s and table_name = %s"
                " order by ordinal_position", (sch, tbl))
    actual = [r[0].upper() for r in cur.fetchall()]
    if actual[:len(declared)] != declared:
        missing = [c for c in declared if c not in actual]
        print("  SKIP %s: old columns changed (missing %s); needs the report owner" % (v, missing[:5]))
        continue
    cur.execute("create or replace view V2RETAIL.PULSE.%s copy grants %s" % (v, rest.rstrip().rstrip(";")))
    cur.execute("select * from V2RETAIL.PULSE.%s limit 0" % v)
    print("  fixed %s: %d -> %d columns (added %s)" % (v, len(declared), len(cur.description), actual[len(declared):]))

# 2) saved-view tables
print("== saved-view tables")
for t in VIEWS_TABLES:
    cur.execute("create table if not exists V2RETAIL.PULSE.%s (EMP_CODE VARCHAR, VIEWS VARIANT, UPDATED_AT TIMESTAMP_NTZ)" % t)
    cur.execute("grant select on table V2RETAIL.PULSE.%s to role PULSE_SVC_ROLE" % t)
print("  created/ensured %d tables" % len(VIEWS_TABLES))

# 3) read grants - only with --grants (widens what PULSE_SVC_ROLE can read: needs the user's explicit approval)
if "--grants" not in sys.argv:
    print("== read grants skipped (run with --grants after approval)")
    conn.close()
    sys.exit(0)
print("== read grants for PULSE_SVC_ROLE")
role("ACCOUNTADMIN")
undo = []
for o in GRANTS:
    sch = o.split(".")[0]
    cur.execute("show grants on schema V2RETAIL.%s" % sch)
    if not any(g[1] == "USAGE" and g[5] == "PULSE_SVC_ROLE" for g in cur.fetchall()):
        cur.execute("grant usage on schema V2RETAIL.%s to role PULSE_SVC_ROLE" % sch)
        undo.append("revoke usage on schema V2RETAIL.%s from role PULSE_SVC_ROLE;" % sch)
        print("  usage on schema", sch)
    cur.execute("show objects like '%s' in schema V2RETAIL.%s" % (o.split(".")[1], sch))
    kind = (cur.fetchone() or [None, None, None, None, "TABLE"])[4]
    kw = "view" if "VIEW" in str(kind).upper() else "table"
    cur.execute("grant select on %s V2RETAIL.%s to role PULSE_SVC_ROLE" % (kw, o))
    undo.append("revoke select on %s V2RETAIL.%s from role PULSE_SVC_ROLE;" % (kw, o))
open(os.path.join(HERE, "undo_grants.sql"), "w").write("use role ACCOUNTADMIN;\n" + "\n".join(undo) + "\n")
print("  granted select on %d objects; undo in view-fix/undo_grants.sql" % len(GRANTS))
conn.close()
