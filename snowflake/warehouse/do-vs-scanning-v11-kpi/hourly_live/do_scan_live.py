"""Hourly live SAP refresh for DO vs Scanning (d2e1c63e) + DO Pending (e02cf15b / DH24 / DW01), user 26-11-2026.
Read-only SAP PRD pulls (RFC_READ_TABLE via v2-universal-mcp) of rows newer than what is already in Snowflake:
  ZWM_HU_BIN  picker scans      by ERDAT/UZEIT  (all plants; the SP keeps the DH24 / DW01 DOs)
  LTAP        TO lines LGNUM V2R by TANUM range (kept: DH24 / DW01 DO pick lines + V04 -> V11 moves)
  LIKP / LIPS DH24 / DW01 DOs   by ERDAT/ERZET, lines by DO number
into PULSE.LIVE_MSA_* (V_MSA_X_* views = BRONZE + these), then calls PULSE.SP_REFRESH_MSA_DO_SCAN and SP_REFRESH_DO_PEND.
Task Scheduler 'DO-Scan-Hourly-Live-Refresh' 07:10-22:10 hourly. Log: do_scan_live_log.txt. Flags: --no-sp (pull only)."""
import datetime as dt
import os
import sys
import time

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / pull_list / padded_where / SF loader)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "do_scan_live_log.txt")
HB_F = ["VBELN", "MATNR", "LGPLA", "HHT_USER", "MENGE", "ERDAT", "UZEIT", "STDATE", "STTIME", "WERKS", "EXIDV", "POSNR"]
LT_F = ["LGNUM", "TANUM", "TAPOS", "WERKS", "MATNR", "VLTYP", "VLPLA", "NLTYP", "NLPLA", "VSOLM", "VBELN", "QDATU", "QZEIT"]
LK_F = ["VBELN", "VSTEL", "KUNNR", "LFART", "ERDAT", "ERZET", "WBSTK"]
LP_F = ["VBELN", "POSNR", "MATNR", "MATKL", "VGBEL", "WERKS", "LGORT", "LFIMG"]
OVERLAP_MIN = 20      # re-read the last 20 min of scans / DOs (late commits)
TO_OVERLAP = 500      # re-read the last 500 TO numbers
DCS = ("DH24", "DW01")


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def back(stamp, minutes):
    """'YYYYMMDDHHMMSS' minus minutes -> (date, time)."""
    t = dt.datetime.strptime(stamp, "%Y%m%d%H%M%S") - dt.timedelta(minutes=minutes)
    return t.strftime("%Y%m%d"), t.strftime("%H%M%S")


def since(dfield, tfield, d, t, extra=()):
    return h.padded_where(list(extra) + ["(", f"( {dfield} = '{d}' AND", f"{tfield} >= '{t}' )", f"OR {dfield} > '{d}'", ")"])


def stage(sf, name, cols, rows):
    sf.load(name, cols, rows)          # temporary all-varchar table
    return len(rows)


def main():
    t0 = time.time()
    sf = h.SF()
    sf.q("USE ROLE DATA_PLATFORM_ADMIN")
    sf.q("USE WAREHOUSE COMPUTE_WH")
    now = dt.datetime.now()

    # ---- watermarks: newest row already in Snowflake (BRONZE or live) ----
    hb_wm = sf.q("""select greatest(coalesce((select max(ERDAT || UZEIT) from V2RETAIL.BRONZE.ZWM_HU_BIN where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD')), '0'),
                                    coalesce((select max(ERDAT || UZEIT) from V2RETAIL.PULSE.LIVE_MSA_HU_BIN), '0'))""")[0][0]
    lt_wm = sf.q("""select greatest((select max(try_to_number(TANUM)) from V2RETAIL.BRONZE.LTAP where LGNUM = 'V2R'),
                                    coalesce((select max(try_to_number(TANUM)) from V2RETAIL.PULSE.LIVE_MSA_LTAP), 0))""")[0][0]
    lk_wm = sf.q("""select greatest(coalesce((select max(ERDAT || ERZET) from V2RETAIL.BRONZE.LIKP where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD')), '0'),
                                    coalesce((select max(ERDAT || ERZET) from V2RETAIL.PULSE.LIVE_MSA_LIKP), '0'))""")[0][0]
    hb_d, hb_t = back(hb_wm, OVERLAP_MIN)
    lk_d, lk_t = back(lk_wm, OVERLAP_MIN)
    lt_from = f"{max(int(lt_wm) - TO_OVERLAP, 0):010d}"
    log(f"start: scans from {hb_d} {hb_t}, TOs > {lt_from}, DOs from {lk_d} {lk_t}")

    # ---- SAP pulls (read-only) ----
    s0 = time.time()
    hb = h.pull("ZWM_HU_BIN", HB_F, since("ERDAT", "UZEIT", hb_d, hb_t))
    lt = h.pull("LTAP", LT_F, h.padded_where(["LGNUM = 'V2R' AND", f"TANUM > '{lt_from}'"]))
    lt = [r for r in lt if r["WERKS"] in DCS and (r["VBELN"] or r["VLTYP"] == "V04")]
    lk = h.pull("LIKP", LK_F, since("ERDAT", "ERZET", lk_d, lk_t, extra=["( VSTEL = 'DH24'", "OR VSTEL = 'DW01' ) AND"]))
    lp = h.pull_list("LIPS", LP_F, "VBELN", {r["VBELN"] for r in lk}, per=150) if lk else []
    sap_s = time.time() - s0
    log(f"SAP pulled in {sap_s:.0f}s: scans {len(hb):,}, TO lines {len(lt):,}, DOs {len(lk):,}, DO lines {len(lp):,}")

    # ---- write live tables: replace the re-read window, then drop rows the nightly BRONZE copy now has ----
    s1 = time.time()
    pulled_to = now.strftime("%Y-%m-%d %H:%M:%S")
    stage(sf, "T_HB", HB_F, hb)
    stage(sf, "T_LT", LT_F, lt)
    stage(sf, "T_LK", LK_F, lk)
    stage(sf, "T_LP", LP_F, lp)
    cur = sf.cur
    cur.execute("begin")
    cur.execute(f"delete from V2RETAIL.PULSE.LIVE_MSA_HU_BIN where ERDAT || UZEIT >= '{hb_d}{hb_t}'")
    cur.execute(f"insert into V2RETAIL.PULSE.LIVE_MSA_HU_BIN select {', '.join(HB_F)}, '{pulled_to}' from T_HB")
    cur.execute(f"delete from V2RETAIL.PULSE.LIVE_MSA_LTAP where try_to_number(TANUM) > {int(lt_from)}")
    cur.execute(f"insert into V2RETAIL.PULSE.LIVE_MSA_LTAP select {', '.join(LT_F)}, '{pulled_to}' from T_LT")
    cur.execute("delete from V2RETAIL.PULSE.LIVE_MSA_LIPS where VBELN in (select VBELN from T_LK)")
    cur.execute("delete from V2RETAIL.PULSE.LIVE_MSA_LIKP where VBELN in (select VBELN from T_LK)")
    cur.execute(f"insert into V2RETAIL.PULSE.LIVE_MSA_LIKP select {', '.join(LK_F)}, '{pulled_to}' from T_LK")
    cur.execute(f"insert into V2RETAIL.PULSE.LIVE_MSA_LIPS select {', '.join(LP_F)}, '{pulled_to}' from T_LP")
    # housekeeping: rows already covered by BRONZE (the views ignore them anyway)
    cur.execute("""delete from V2RETAIL.PULSE.LIVE_MSA_HU_BIN where ERDAT || UZEIT <= (select max(ERDAT || UZEIT) from V2RETAIL.BRONZE.ZWM_HU_BIN
                   where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD'))""")
    cur.execute("delete from V2RETAIL.PULSE.LIVE_MSA_LTAP where try_to_number(TANUM) <= (select max(try_to_number(TANUM)) from V2RETAIL.BRONZE.LTAP where LGNUM = 'V2R')")
    cur.execute("""delete from V2RETAIL.PULSE.LIVE_MSA_LIPS where VBELN in (select VBELN from V2RETAIL.PULSE.LIVE_MSA_LIKP where ERDAT || ERZET <=
                   (select max(ERDAT || ERZET) from V2RETAIL.BRONZE.LIKP where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD')))""")
    cur.execute("""delete from V2RETAIL.PULSE.LIVE_MSA_LIKP where ERDAT || ERZET <=
                   (select max(ERDAT || ERZET) from V2RETAIL.BRONZE.LIKP where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD'))""")
    cur.execute("commit")
    live = sf.q("""select (select count(*) from V2RETAIL.PULSE.LIVE_MSA_HU_BIN), (select count(*) from V2RETAIL.PULSE.LIVE_MSA_LTAP),
                          (select count(*) from V2RETAIL.PULSE.LIVE_MSA_LIKP), (select count(*) from V2RETAIL.PULSE.LIVE_MSA_LIPS)""")[0]
    log(f"live tables now: scans {live[0]:,}, TO lines {live[1]:,}, DOs {live[2]:,}, DO lines {live[3]:,}")

    note = ""
    if "--no-sp" not in sys.argv:
        for sp in ("SP_REFRESH_MSA_DO_SCAN", "SP_REFRESH_DO_PEND"):
            a = time.time()
            r = sf.q(f"call V2RETAIL.PULSE.{sp}()")[0][0]
            note += f"{sp}: {r} ({time.time() - a:.0f}s); "
            log(f"{sp}: {r} ({time.time() - a:.0f}s)")
    sf_s = time.time() - s1
    cur.execute(f"""insert into V2RETAIL.PULSE.LIVE_MSA_META values ('{pulled_to}', '{pulled_to}', {len(hb)}, {len(lt)}, {len(lk)}, {len(lp)},
                    {sap_s:.1f}, {sf_s:.1f}, '{note.replace("'", "")[:900]}')""")
    log(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED: {e!r}")
        raise
