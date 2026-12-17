"""RDC GATE EXIT DETAILS (V2Pulse, LOGISTIC > RDC-DISPATCH): rebuild of SAP T-code YWM_GENR
(YWM_GATE_ENTRY_EXIT_DETAILS) Gate Exit, "details" option (R2 + NRB3, FORM PREPARE_DETIALS_DATA), RDC sending sites only.

Grain: gate exit x invoice (CHNO..CHNO5) x store. When the receiving site is a hub (ZWMHUB01, HUB LIKE 'D%') the invoice
is split per final store (EKKO.SUBMI of the billing line's STO, VBRP.VGPOS < 90000), packs = HUs (VBFA VBTYP_N 'X' of
the deliveries); otherwise one row per invoice with the invoice totals (all VBRP lines). Gate entry at the receiver from
ZGENHD (SDOCNO = exit no, EPLANT = receiver, SSITE = sender), GST OD no from VBRK.XBLNR, e-way bill from J_1IG_EWAYBILL.

Live SAP: ZGEHD (exit header, 30 days), ZGEID, ZGENHD, VBRK, J_1IG_EWAYBILL, and VBRP / VBFA for invoices not yet in the
invoice cache GOLD.RDC_GE_INV_STORE (a posted invoice does not change, so each one is pulled once). Snowflake:
ZWMHUB01, EKKO, LFA1, T001W, store master. Writes V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL (owner PROGRAMMER_DEV_ROLE).
Usage: python build_rdc_gate_exit.py [--views]
"""
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / pull_list / SF loader)

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS = 30
TARGET = "V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL"
CACHE = "V2RETAIL.GOLD.RDC_GE_INV_STORE"
LOG = os.path.join(HERE, "rdc_gate_exit_log.txt")
GEHD_F = ["DOCNO1", "DOCNO2", "VENDOR", "SCODE", "PCODE", "DRNAM", "SNO", "CDATE", "EXDATE", "CITY", "INDATE", "LRNO",
          "TNAME", "KMBEGIN", "KMEND", "VLRNO", "DRNAM1", "AUTHBY", "CHNO", "CHNO1", "CHNO2", "CHNO3", "CHNO4", "CHNO5",
          "CTIME", "EXTIME", "ZJOUR"]
GENHD_F = ["EDOCNO", "SDOCNO", "EPLANT", "SSITE", "EDATE", "ETIME", "KMEND", "ZBOLNR_IN", "ZBOLNR_OUT"]
EWAY_F = ["DOCNO", "EBILLNO", "EGEN_DAT", "EGEN_TIME", "VDFMDATE", "VDFMTIME", "VDTODATE", "VDTOTIME", "STATUS"]
CACHE_COLS = ["VBELN", "STORE", "QTY", "NET_VALUE", "TAX_VALUE", "HU_COUNT"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def num(x):
    x = (x or "").strip()
    if x.endswith("-"):
        x = "-" + x[:-1]
    try:
        return float(x)
    except ValueError:
        return 0.0


def invoice_rows(vbeln, sf):
    """Invoice totals (STORE '') plus per-final-store split for one invoice, from live VBRP / VBFA and Snowflake EKKO."""
    lines = h.pull("VBRP", ["VBELN", "FKIMG", "WAVWR", "MWSBP", "AUBEL", "VGBEL", "VGPOS"], f"VBELN = '{vbeln}'")
    stos = sorted({l["AUBEL"] for l in lines if l["AUBEL"]})
    submi = {}
    for i in range(0, len(stos), 1000):
        keys = ", ".join(f"'{x}'" for x in stos[i:i + 1000])
        submi.update({k: s for k, s in sf.q(f"SELECT EBELN, MAX(NULLIF(TRIM(SUBMI), '')) FROM V2RETAIL.BRONZE.EKKO "
                                              f"WHERE EBELN IN ({keys}) GROUP BY 1") if s})
    tot = [0.0, 0.0, 0.0]
    per = defaultdict(lambda: [0.0, 0.0, 0.0])
    dlv_store = {}
    for l in lines:
        q, n, t = num(l["FKIMG"]), num(l["WAVWR"]), num(l["MWSBP"])
        tot[0] += q; tot[1] += n; tot[2] += t
        st = submi.get(l["AUBEL"], "")
        if st and int(l["VGPOS"] or 0) < 90000:
            p = per[st]; p[0] += q; p[1] += n; p[2] += t
            dlv_store[l["VGBEL"]] = st
    hus = defaultdict(set)
    dlvs = sorted({l["VGBEL"] for l in lines if l["VGBEL"]})
    for r in (h.pull_list("VBFA", ["VBELV", "VBELN"], "VBELV", dlvs, ("VBTYP_N = 'X'", "AND")) if dlvs else []):
        hus[dlv_store.get(r["VBELV"], "")].add(r["VBELN"])
    all_hus = set().union(*hus.values()) if hus else set()
    out = [[vbeln, "", *tot, len(all_hus)]]
    out += [[vbeln, st, *v, len(hus.get(st, ()))] for st, v in per.items()]
    return out


def main():
    today = dt.date.today()
    start = today - dt.timedelta(days=DAYS - 1)
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")
    rdcs = [r[0] for r in sf.q("SELECT DISTINCT TRIM(ST_CD) FROM V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER "
                               "WHERE TRIM(ST_TYP) = 'DC'")]

    # 1. gate exits from RDCs, 1-day windows (RFC paging is unstable past one page)
    ex = []
    d = start
    while d <= today:
        ex += h.pull_list("ZGEHD", GEHD_F, "PCODE", rdcs, (f"EXDATE = '{d:%Y%m%d}'", "AND"))
        d += dt.timedelta(days=1)
    ex = list({r["DOCNO1"]: r for r in ex}.values())
    log(f"ZGEHD {len(ex)} RDC gate exits {start} .. {today} from {sorted({r['PCODE'] for r in ex})}")
    sf.load("T_GEHD", GEHD_F, ex)
    invs = sorted({r[k] for r in ex for k in ("CHNO", "CHNO1", "CHNO2", "CHNO3", "CHNO4", "CHNO5") if r[k]})
    docs1 = sorted({r["DOCNO1"] for r in ex})
    docs2 = sorted({r["DOCNO2"] for r in ex if r["DOCNO2"]})

    sf.load("T_GEID", ["DOCNO1", "ITEMNO", "DETAIL", "PACK", "QUANT"],
            h.pull_list("ZGEID", ["DOCNO1", "ITEMNO", "DETAIL", "PACK", "QUANT"], "DOCNO1", docs1))
    sf.load("T_GENHD", GENHD_F, h.pull_list("ZGENHD", GENHD_F, "SDOCNO", docs2) if docs2 else [])
    sf.load("T_VBRK", ["VBELN", "XBLNR", "FKDAT"], h.pull_list("VBRK", ["VBELN", "XBLNR", "FKDAT"], "VBELN", invs))
    sf.load("T_EWAY", EWAY_F, h.pull_list("J_1IG_EWAYBILL", EWAY_F, "DOCNO", invs))
    log(f"ZGEID / ZGENHD / VBRK / e-way bill pulled for {len(ex)} exits, {len(invs)} invoices")

    # 2. invoice x store cache: only invoices not seen before
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {CACHE} (VBELN VARCHAR, STORE VARCHAR, QTY NUMBER(18,3), "
                   "NET_VALUE NUMBER(18,2), TAX_VALUE NUMBER(18,2), HU_COUNT NUMBER, LOADED_AT TIMESTAMP_NTZ)")
    have = {r[0] for r in sf.q(f"SELECT DISTINCT VBELN FROM {CACHE}")}
    new = [v for v in invs if v not in have]
    log(f"invoice cache: {len(have)} cached, {len(new)} new to pull")
    batch = []
    for i, v in enumerate(new, 1):
        batch += invoice_rows(v, sf)
        if len(batch) >= 2000 or i == len(new):
            sf.load("T_CACHE", CACHE_COLS, [dict(zip(CACHE_COLS, r)) for r in batch])
            sf.cur.execute(f"INSERT INTO {CACHE} SELECT VBELN, STORE, QTY::NUMBER(18,3), NET_VALUE::NUMBER(18,2), "
                           "TAX_VALUE::NUMBER(18,2), HU_COUNT::NUMBER, "
                           "CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ FROM T_CACHE")
            batch = []
            log(f"  cached {i}/{len(new)} invoices")
    sf.cur.execute(f"GRANT SELECT ON TABLE {CACHE} TO ROLE DATA_PLATFORM_ADMIN")

    # 3. final table
    sql = open(os.path.join(HERE, "rdc_gate_exit.sql"), encoding="utf-8").read()
    sf.cur.execute(sql.replace("{TARGET}", TARGET).replace("{CACHE}", CACHE))
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    n, gx, ni, gv = sf.q(f"SELECT COUNT(*), COUNT(DISTINCT GATE_EXIT_NO), COUNT(DISTINCT INVOICE_NO), "
                         f"SUM(GROSS_VALUE) FROM {TARGET}")[0]
    log(f"DONE {TARGET}: {n} rows, {gx} gate exits, {ni} invoices, gross value {gv or 0:,.0f}")
    if "--views" in sys.argv:
        for stmt in open(os.path.join(HERE, "rdc_gate_exit_pulse_views.sql"), encoding="utf-8").read().split(";\n"):
            if stmt.strip():
                sf.cur.execute(stmt)
        log("PULSE views (re)created")
    # RDC -> hub invoice / HU wise dispatch vs hub GRC (needs the fresh RDC_GATE_EXIT_DETAIL; hub GRC refreshes at :15)
    import build_rdc_inv_hub_grc
    build_rdc_inv_hub_grc.main()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
