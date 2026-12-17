"""Hourly live DO vs Scanning / DO Pending (user 26-11-2026): create the live tables + V_MSA_X_* views (live_setup.sql) and patch
SP_REFRESH_MSA_DO_SCAN, SP_MSAX_DH24_REFRESH, SP_REFRESH_DO_PEND to read them. Backups: bak_*_20261126.sql (GET_DDL before patch).
Run as DATA_PLATFORM_ADMIN (owner). Usage: python patch_sps.py [--dry]"""
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DRY = "--dry" in sys.argv
P = "V2RETAIL.PULSE.MSA_W_P"


def rep(s, old, new, count=None):
    n = s.count(old)
    assert n and (count is None or n == count), f"expected {count} x {old[:70]!r}, found {n}"
    return s.replace(old, new)


def scan_sp(s):
    # closing CD = latest of SAP pending snapshot (PD) and the latest live scan day; PD keeps the snapshot-based parts
    s = rep(s, "select CD, iff(day(CD) >= 26,",
            "select CD, PD, iff(day(CD) >= 26,", 1)
    s = rep(s, "from (select max(PUR_DATE) CD from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PLANT in (''DH24'', ''DW01'') and PUR_DATE <= current_date())",
            "from (select greatest(PD, coalesce((select try_to_date(max(ERDAT), ''YYYYMMDD'') from V2RETAIL.PULSE.V_MSA_X_HU_BIN "
            "where ERDAT >= to_char(dateadd(day, -10, current_date()), ''YYYYMMDD'') and ERDAT <= to_char(current_date(), ''YYYYMMDD'')), PD)) CD, PD "
            "from (select max(PUR_DATE) PD from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PLANT in (''DH24'', ''DW01'') and PUR_DATE <= current_date()))", 1)
    s = rep(s, f"PUR_DATE = (select CD from {P})", f"PUR_DATE = (select PD from {P})", 2)          # pending snapshot + crate snapshot
    s = rep(s, "cr.PUR_DATE = dl.LAST_D", f"cr.PUR_DATE = least(dl.LAST_D, (select PD from {P}))", 1)  # live days: last crate snapshot
    s = rep(s, "V2RETAIL.BRONZE.ZWM_HU_BIN where", "V2RETAIL.PULSE.V_MSA_X_HU_BIN where", 1)
    s = rep(s, "V2RETAIL.BRONZE.LTAP", "V2RETAIL.PULSE.V_MSA_X_LTAP", 2)
    s = rep(s, "V2RETAIL.BRONZE.LIPS", "V2RETAIL.PULSE.V_MSA_X_LIPS", 3)
    s = rep(s, "V2RETAIL.BRONZE.LIKP", "V2RETAIL.PULSE.V_MSA_X_LIKP", 2)
    # PENDING: + DOs created since the snapshot (live TO lines), picking not started: whole TO qty pending, 0 scanned
    s = rep(s, "with d as (select DC, VBELN from V2RETAIL.PULSE.MSA_W_PEND where VBELN not in (select VBELN from V2RETAIL.PULSE.MSA_W_DL) group by 1, 2 having sum(PEN) > 0),",
            "with d as (select DC, VBELN from V2RETAIL.PULSE.MSA_W_PEND where VBELN not in (select VBELN from V2RETAIL.PULSE.MSA_W_DL) group by 1, 2 having sum(PEN) > 0"
            "\n            union all select DC, VBELN from V2RETAIL.PULSE.V_MSA_X_NEW_DO where VBELN not in (select VBELN from V2RETAIL.PULSE.MSA_W_DL)"
            " and VBELN not in (select VBELN from V2RETAIL.PULSE.MSA_W_PEND)),   -- live 26-11-2026: DOs created after the SAP snapshot"
            "\nnd as (select VBELN from V2RETAIL.PULSE.V_MSA_X_NEW_DO),", 1)
    s = rep(s, "coalesce(sp.SCAN, lt.QTY) SCAN, greatest(coalesce(sp.PEN, 0), 0) PEN, ''PICKING PEND'' REMARK",
            "coalesce(sp.SCAN, iff(nd.VBELN is null, lt.QTY, 0)) SCAN, greatest(coalesce(sp.PEN, iff(nd.VBELN is null, 0, lt.QTY)), 0) PEN, ''PICKING PEND'' REMARK", 1)
    s = rep(s, "from sp full join lt on lt.VBELN = sp.VBELN and lt.ART = sp.ART and lt.BIN = sp.BIN),",
            "from sp full join lt on lt.VBELN = sp.VBELN and lt.ART = sp.ART and lt.BIN = sp.BIN left join nd on nd.VBELN = coalesce(sp.VBELN, lt.VBELN)),", 1)
    return s


def msax_sp(s):
    s = rep(s, "V2RETAIL.BRONZE.LTAP", "V2RETAIL.PULSE.V_MSA_X_LTAP", 1)
    s = rep(s, "and PUR_DATE = (select max(CLOSING_DATE) from V2RETAIL.PULSE.MSA_DO_SCAN_DONE))",
            "and PUR_DATE = (select max(PUR_DATE) from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PLANT in (''DH24'', ''DW01'') and PUR_DATE <= current_date())"
            "\n      union select VBELN from V2RETAIL.PULSE.V_MSA_X_NEW_DO)   -- live 26-11-2026: DOs created after the snapshot are open", 1)
    return s


def pend_sp(s):
    s = rep(s, "'' IST | SAP closing '' || to_char((select CD from cd), ''DD-MM-YYYY'')",
            "'' IST | SAP live till '' || coalesce((select to_char(max(PULL_TO), ''DD-MM-YYYY HH24:MI'') from V2RETAIL.PULSE.LIVE_MSA_META "
            "where PULL_TO >= dateadd(day, -1, current_date())), ''closing '' || to_char((select CD from cd), ''DD-MM-YYYY''))", 1)
    return s


SPS = [("SP_REFRESH_MSA_DO_SCAN", "bak_sp_refresh_msa_do_scan_20261126.sql", scan_sp),
       ("SP_MSAX_DH24_REFRESH", "bak_sp_msax_dh24_refresh_20261126.sql", msax_sp),
       ("SP_REFRESH_DO_PEND", "bak_sp_refresh_do_pend_20261126.sql", pend_sp)]

cur = connect().cursor()
cur.execute("USE ROLE DATA_PLATFORM_ADMIN")
cur.execute("USE WAREHOUSE COMPUTE_WH")
if not DRY:
    for stmt in open(os.path.join(HERE, "live_setup.sql")).read().split(";\n"):
        if stmt.strip() and not all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
            cur.execute(stmt)
    for t in ("LIVE_MSA_META", "V_MSA_X_HU_BIN", "V_MSA_X_LTAP", "V_MSA_X_LIKP", "V_MSA_X_LIPS", "V_MSA_X_NEW_DO"):
        pass
    print("setup done")
for name, bak, fn in SPS:
    cur.execute(f"select get_ddl('procedure', 'V2RETAIL.PULSE.{name}()')")
    live = cur.fetchone()[0]
    assert live == open(os.path.join(HERE, bak), encoding="utf-8").read(), f"{name} changed since backup - re-check"
    new = rep(fn(live), f'CREATE OR REPLACE PROCEDURE "{name}"', f'CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE."{name}"', 1)
    open(os.path.join(HERE, f"new_{name.lower()}.sql"), "w", encoding="utf-8").write(new)
    if not DRY:
        cur.execute(new)
    print(name, "patched" if not DRY else "dry ok", len(live), "->", len(new))
