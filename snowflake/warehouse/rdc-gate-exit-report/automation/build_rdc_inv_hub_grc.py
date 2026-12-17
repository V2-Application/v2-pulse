"""RDC -> HUB: invoice / HU-wise dispatch vs hub receiving (V2Pulse, LOGISTIC > RDC-DISPATCH).

For every RDC gate exit to a hub (GOLD.RDC_GATE_EXIT_DETAIL, RECEIVER_TYPE 'HUB') list the HUs on the invoice and match
them to the hub scan / GRC (GOLD.HUB_GRC_HU_ART = ZWM_VIA_HUB, refreshed 2-hourly at :15 by build_hub_grc.py).

HU list per invoice (live SAP, each invoice pulled once into the cache GOLD.RDC_GE_INV_HU, a posted invoice does not
change): VBRP (VBELN = invoice) -> deliveries VGBEL + STO AUBEL; final store = EKKO.SUBMI of the STO (Snowflake);
HUs = VBFA (VBELV = delivery, VBTYP_N 'X', VBELN = VENUM) -> VEKP by VENUM. Not VEKP.VPOBJKEY: once the hub GRCs an
HU, VEKP points to the hub->store delivery and the RDC delivery no longer finds it. VBRP is pulled per invoice (about 5K lines, one RFC page; multi-invoice
pulls go past 50K rows where RFC paging is unstable).

Writes V2RETAIL.GOLD.RDC_INV_HUB_GRC_HU (one row per gate exit x invoice x HU). PULSE views: rdc_inv_hub_grc_views.sql.
Run after build_rdc_gate_exit.py (it calls main() at its end). Usage: python build_rdc_inv_hub_grc.py [--views]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = "V2RETAIL.GOLD.RDC_GE_INV_HU"
TARGET = "V2RETAIL.GOLD.RDC_INV_HUB_GRC_HU"
LOG = os.path.join(HERE, "rdc_inv_hub_grc_log.txt")
COLS = ["INVOICE", "DELIVERY", "STORE", "EXIDV", "VENUM", "BRGEW", "VHILM"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def invoice_hus(vbeln, sf):
    lines = h.pull("VBRP", ["VGBEL", "AUBEL", "VGPOS"], f"VBELN = '{vbeln}'")
    stos = sorted({l["AUBEL"] for l in lines if l["AUBEL"]})
    submi = {}
    for i in range(0, len(stos), 1000):
        keys = ", ".join(f"'{x}'" for x in stos[i:i + 1000])
        submi.update({k: s for k, s in sf.q(f"SELECT EBELN, MAX(NULLIF(TRIM(SUBMI), '')) FROM V2RETAIL.BRONZE.EKKO "
                                              f"WHERE EBELN IN ({keys}) GROUP BY 1") if s})
    dlv_store = {}
    for l in lines:
        if l["VGBEL"]:
            st = submi.get(l["AUBEL"], "") if int(l["VGPOS"] or 0) < 90000 else ""
            if st or l["VGBEL"] not in dlv_store:
                dlv_store[l["VGBEL"]] = st or dlv_store.get(l["VGBEL"], "")
    if not dlv_store:
        return [[vbeln, "", "", "", "", "", ""]]   # marker: invoice seen, no deliveries
    # VBFA keeps delivery -> HU (VENUM) for good; VEKP.VPOBJKEY moves to the hub->store delivery once the hub GRCs it
    fa = h.pull_list("VBFA", ["VBELV", "VBELN"], "VBELV", sorted(dlv_store), ("VBTYP_N = 'X'", "AND"))
    venum_dlv = {r["VBELN"]: r["VBELV"] for r in fa}
    hus = h.pull_list("VEKP", ["EXIDV", "VENUM", "BRGEW", "VHILM"], "VENUM", sorted(venum_dlv)) if venum_dlv else []
    out = [[vbeln, venum_dlv[r["VENUM"]], dlv_store.get(venum_dlv[r["VENUM"]], ""), r["EXIDV"].lstrip("0"), r["VENUM"],
            r["BRGEW"], r["VHILM"].lstrip("0")] for r in hus]
    return out or [[vbeln, "", "", "", "", "", ""]]


def main(views=False):
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {CACHE} (INVOICE VARCHAR, DELIVERY VARCHAR, STORE VARCHAR, "
                   "EXIDV VARCHAR, VENUM VARCHAR, BRGEW NUMBER(18,3), VHILM VARCHAR, LOADED_AT TIMESTAMP_NTZ)")
    invs = [r[0] for r in sf.q("SELECT DISTINCT INVOICE_NO FROM V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL "
                               f"WHERE RECEIVER_TYPE = 'HUB' AND INVOICE_NO NOT IN (SELECT INVOICE FROM {CACHE}) "
                               "ORDER BY 1")]
    log(f"HU cache: {len(invs)} hub invoices to pull")
    batch = []
    for i, v in enumerate(invs, 1):
        batch += invoice_hus(v, sf)
        if len(batch) >= 5000 or i == len(invs):
            sf.load("T_INVHU", COLS, [dict(zip(COLS, r)) for r in batch])
            sf.cur.execute(f"INSERT INTO {CACHE} SELECT INVOICE, DELIVERY, STORE, EXIDV, VENUM, "
                           "TRY_TO_DECIMAL(BRGEW, 18, 3), VHILM, "
                           "CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ FROM T_INVHU")
            batch = []
            log(f"  cached {i}/{len(invs)} invoices")
    sf.cur.execute(f"GRANT SELECT ON TABLE {CACHE} TO ROLE DATA_PLATFORM_ADMIN")

    sql = open(os.path.join(HERE, "rdc_inv_hub_grc.sql"), encoding="utf-8").read()
    sf.cur.execute(sql.replace("{TARGET}", TARGET).replace("{CACHE}", CACHE))
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    st = sf.q(f"SELECT HU_STATUS, COUNT(*) FROM {TARGET} GROUP BY 1 ORDER BY 1")
    log(f"DONE {TARGET}: " + ", ".join(f"{a} {b}" for a, b in st))
    # Pulse polls last_change_commit_time of the base table, a CTAS changes it, so no touch needed
    if views or "--views" in sys.argv:
        for stmt in open(os.path.join(HERE, "rdc_inv_hub_grc_views.sql"), encoding="utf-8").read().split(";\n"):
            if stmt.strip():
                sf.cur.execute(stmt)
        log("PULSE views (re)created")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
