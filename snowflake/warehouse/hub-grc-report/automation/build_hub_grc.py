"""HUB GRC REPORT (V2Pulse): rebuild of SAP report ZGRC_REPORT_HUB_ART_WISE (RFC ZWM_GRC_HUB) - HUs scanned / GRC'd
at the hub (ZWM_VIA_HUB) at HU x article grain, with GRC doc, user, time, store, hub DO, RDC->hub invoice, gate exit
(LR, transporter, driver, journey) and external HU. Window: scan date (ZWM_VIA_HUB.CREATION_DATE) in the last DAYS days.

Live SAP (v2-universal-mcp sap_read_table, prod): ZWM_VIA_HUB (Snowflake copy stopped 2026-07-10), VBRK for the
invoices (Snowflake VBRK lacks recent 0090xxxxxx STO invoices), ZWM_EXREF (Snowflake has 4 rows), VEKP/VEPO and ZGEHD
top-ups for what Snowflake does not have yet. Everything else from Snowflake BRONZE. SQL: hub_grc.sql.
Writes V2RETAIL.GOLD.HUB_GRC_HU_ART (owner PROGRAMMER_DEV_ROLE). PULSE views: hub_grc_pulse_views.sql (--views).
Usage: python build_hub_grc.py [--views]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / pull_list / SF loader, same pattern as HUB INTRANSIT)

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS = 30
TARGET = "V2RETAIL.GOLD.HUB_GRC_HU_ART"
VH_F = ["EBELN", "DELIVERY", "EXIDV", "INVOICE", "SWERKS", "RWERKS", "GRC_MBLNR", "GRC_BUDAT", "STORE_WERKS",
        "STORE_VBELN", "CREATION_DATE", "CREATION_TIME"]
LOG = os.path.join(HERE, "hub_grc_log.txt")


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def windows(start, end, step):
    d = start
    while d <= end:
        e = min(d + dt.timedelta(days=step - 1), end)
        yield d, e
        d = e + dt.timedelta(days=1)


def main():
    today = dt.date.today()
    start = today - dt.timedelta(days=DAYS - 1)
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")

    vh = []
    for a, b in windows(start, today, 1):   # 1 day < one 50K page: RFC paging is unstable
        vh += h.pull("ZWM_VIA_HUB", VH_F, f"CREATION_DATE >= '{a:%Y%m%d}' AND CREATION_DATE <= '{b:%Y%m%d}'")
    vh = list({r["EXIDV"]: r for r in vh}.values())
    log(f"ZWM_VIA_HUB {len(vh)} HUs scanned {start} .. {today}")
    sf.load("T_VH", VH_F, vh)

    invs = sorted({r["INVOICE"] for r in vh if r["INVOICE"]})
    vbrk = h.pull_list("VBRK", ["VBELN", "FKDAT"], "VBELN", invs)
    sf.load("T_VBRK", ["VBELN", "FKDAT"], vbrk)
    log(f"VBRK {len(vbrk)} of {len(invs)} invoices")

    # external HU map: ZWM_EXREF rows are created at the RDC before the hub scan, so look back further
    ex = []
    for a, b in windows(start - dt.timedelta(days=45), today, 1):
        ex += h.pull("ZWM_EXREF", ["SAP_HU", "EXIDV"], f"DATUM >= '{a:%Y%m%d}' AND DATUM <= '{b:%Y%m%d}'")
    hus = {r["EXIDV"] for r in vh}
    ex = [r for r in ex if r["SAP_HU"] in hus]
    sf.load("T_EXREF", ["SAP_HU", "EXIDV"], ex)
    log(f"ZWM_EXREF {len(ex)} external HUs")

    # VEKP / VEPO: Snowflake first, live SAP for HUs it does not have yet
    miss = [r[0] for r in sf.q("""SELECT DISTINCT t.EXIDV FROM T_VH t
        WHERE NOT EXISTS (SELECT 1 FROM V2RETAIL.BRONZE.VEKP k JOIN V2RETAIL.BRONZE.VEPO p ON p.VENUM = k.VENUM
                          WHERE k.EXIDV = t.EXIDV)""")]
    vekp = h.pull_list("VEKP", ["EXIDV", "VENUM"], "EXIDV", miss) if miss else []
    sf.load("T_VEKP", ["EXIDV", "VENUM"], vekp)
    vepo = h.pull_list("VEPO", ["VENUM", "VEPOS", "MATNR", "VEMNG"], "VENUM", [r["VENUM"] for r in vekp]) if vekp else []
    sf.load("T_VEPO", ["VENUM", "VEPOS", "MATNR", "VEMNG"], vepo)
    log(f"VEKP/VEPO live top-up: {len(miss)} HUs missing in Snowflake, {len(vekp)} found, {len(vepo)} items")

    # gate exit for invoices Snowflake ZGEHD does not have yet (last 3 days)
    zg = h.pull("ZGEHD", ["CHNO", "LRNO", "TNAME", "DRNAM", "ZJOUR", "EXDATE"],
                f"EXDATE >= '{today - dt.timedelta(days=3):%Y%m%d}'")
    sf.load("T_ZGEHD", ["CHNO", "LRNO", "TNAME", "DRNAM", "ZJOUR", "EXDATE"], zg)
    log(f"ZGEHD live last 3 days {len(zg)}")

    sql = open(os.path.join(HERE, "hub_grc.sql"), encoding="utf-8").read()
    sf.cur.execute(sql.replace("{TARGET}", TARGET)
                   .replace("{FROM_DATE}", f"{start - dt.timedelta(days=60):%Y%m%d}"))
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    n, hu, hubs, val = sf.q(f"SELECT COUNT(*), COUNT(DISTINCT HU), COUNT(DISTINCT HUB_CODE), SUM(VALUE) FROM {TARGET}")[0]
    log(f"DONE {TARGET}: {n} HU-article rows, {hu} HUs ({len(hus)} scanned), {hubs} hubs, value {val or 0:,.0f}")
    if "--views" in sys.argv:
        for stmt in open(os.path.join(HERE, "hub_grc_pulse_views.sql"), encoding="utf-8").read().split(";\n"):
            if stmt.strip():
                sf.cur.execute(stmt)
        log("PULSE views (re)created")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
