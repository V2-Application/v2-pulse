"""
Deploy the store-HU invoice-pending report as live views in V2RETAIL.GOLD.

  GOLD.SAP_VEKP_LIVE_OVERRIDE            table  - live SAP VEKP changes (from sap_live_vekp_changes.csv)
  GOLD.VW_STORE_HU_INVOICE_PENDING       view   - HU x article detail (= Article Detail sheet)
  GOLD.VW_STORE_HU_INVOICE_PENDING_HU    view   - one row per HU   (= HU Summary sheet)
  GOLD.VW_STORE_HU_INVOICE_PENDING_STORE view   - one row per store (= Store Summary sheet)

The override row is used only when it is newer than the HU's Snowflake load (AEDAT >= VEKP._LOADED_AT date), so
once BRONZE.VEKP is refreshed with changes the override stops applying on its own. Rerun this script after a new
SAP pull to reload the override table (the views do not need to change).
"""
import os

import store_hu_invoice_pending_report as rpt

OVERRIDE = "GOLD.SAP_VEKP_LIVE_OVERRIDE"
V_DETAIL = "GOLD.VW_STORE_HU_INVOICE_PENDING"
V_HU = "GOLD.VW_STORE_HU_INVOICE_PENDING_HU"
V_STORE = "GOLD.VW_STORE_HU_INVOICE_PENDING_STORE"
DEPLOY_ROLE = "PROGRAMMER_DEV_ROLE"     # DATA_PLATFORM_ADMIN has no CREATE TABLE/VIEW on GOLD
READ_ROLES = ["DATA_PLATFORM_ADMIN"]


def view_sql():
    sql = rpt.DETAIL_SQL.replace(
        "create or replace temporary table T_STORE_HU_INV_PENDING as",
        f"create or replace view {V_DETAIL} comment = 'Store-created HUs with no invoice (HU x article). "
        f"Live SAP VEKP changes from {OVERRIDE} override stale BRONZE.VEKP.' as")
    old_join = "left join T_SAP_LIVE_VEKP s on s.venum = v.venum"
    assert old_join in sql
    sql = sql.replace(old_join, f"left join {OVERRIDE} s on s.venum = v.venum "
                                "and try_to_date(s.aedat,'YYYYMMDD') >= v._loaded_at::date")
    sql = sql.replace("iff(s.venum is not null, 'SAP live (changed after 18-08-2026)', 'Snowflake')",
                      "iff(s.venum is not null, 'SAP live override', 'Snowflake')")
    assert "T_SAP_LIVE_VEKP" not in sql
    return sql


def summary_sql(base_sql, view_name):
    sql = base_sql.replace("from T_STORE_HU_INV_PENDING", f"from {V_DETAIL}")
    sql = sql[:sql.rindex("order by")]          # no ORDER BY inside a view
    return f"create or replace view {view_name} as\n{sql}"


def main():
    conn = rpt.connect()
    cur = conn.cursor()
    cur.execute(f"use role {DEPLOY_ROLE}")
    cur.execute(f"create table if not exists {OVERRIDE} (VENUM varchar, VPOBJ varchar, VPOBJKEY varchar, "
                "STATUS varchar, AEDAT varchar, LOADED_AT timestamp_ltz default current_timestamp())")
    cur.execute(f"truncate table {OVERRIDE}")
    cur.execute(f"put 'file://{rpt.LIVE_CSV.replace(os.sep, '/')}' @GOLD.%SAP_VEKP_LIVE_OVERRIDE "
                "auto_compress=true overwrite=true")
    cur.execute(f"copy into {OVERRIDE} (VENUM, VPOBJ, VPOBJKEY, STATUS, AEDAT) from @GOLD.%SAP_VEKP_LIVE_OVERRIDE "
                "file_format = (type = csv skip_header = 1 field_optionally_enclosed_by = '\"') purge = true")
    cur.execute(f"select count(*), max(aedat) from {OVERRIDE}")
    print("override rows / latest AEDAT:", cur.fetchone())

    cur.execute(view_sql())
    cur.execute(summary_sql(rpt.HU_SQL, V_HU))
    cur.execute(summary_sql(rpt.STORE_SQL, V_STORE))
    for obj in (OVERRIDE, V_DETAIL, V_HU, V_STORE):
        for role in READ_ROLES:
            cur.execute(f"grant select on {obj} to role {role}")
    for v in (V_DETAIL, V_HU, V_STORE):
        cur.execute(f"select count(*) from {v}")
        print(v, cur.fetchone()[0])
    conn.close()


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    main()
