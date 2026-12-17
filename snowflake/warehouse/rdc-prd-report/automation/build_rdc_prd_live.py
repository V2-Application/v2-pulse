"""RDC PRD - live SAP refresh (V2Pulse "RDC PRD Report", dashboard 31231ff6), user 27-11-2026: "update this report
11 am and 3 pm daily live".

The nightly source BRONZE.ZWM_PRD_DATE1 is written by SAP job ZWM_PRD_BCG_<DC>WITHCOMP at 23:55
(ZWM_PRD_LIPS_REPORT_BCG -> SUBMIT ZWM_PRD_LIPS_REPORT_FTP with P_COMP = 'X', S_WERKS = DC) and lands in Snowflake
at ~05:31 IST. This script runs the same ZWM_PRD_LIPS_REPORT_FTP logic (FETCH_DATA_DC + PREPARE_FINAL_DATA) on live
SAP, READ-ONLY, and writes V2RETAIL.GOLD.RDC_PRD_LIVE with the ZWM_PRD_DATE1 columns (RUN_DATE = today).
GOLD.V_RDC_PRD_HU_ART takes, per RDC, whichever is newer: live run (RUN_DATE today) or the nightly snapshot
(ties -> nightly, since 23:55 is later than the last live run).

Logic ported (ABAP sources saved in ..\\sap\\ZWM_PRD_LIPS_REPORT_FTP*.abap):
  VEKP  EXIDA='E', VSTEL=DC, VEGR5<>'HSTR', PSTYV='HUPM', STATUS='0020' and (ERLKZ='X'  [DC]  or ERLKZ<>'X' and
        DDATE='00000000' [DCLA])
  VEPO  of those HUs; MARA (BISMT, ATTYP); BOM of ATTYP 11 = MAST (WERKS '') x STPO (STLTY 'M'); P_COMP: prepack
        lines exploded into components (qty x component MENGE), prepack line dropped
  LIPS  PSTYV NLC/NLN/HIDN; LIKP VSTEL=DC, LFART ZSTO/ZGST/ZUB1; deliveries with VBFA 'R' (PGI) and no 'h' dropped
  SITE  = LIKP.WERKS, or FRET.ABNNR (RDC = LIKP.WERKS) when the STO is a FRET follow-on; VEKP.SEALN4 or
        EKKO.SUBMI (H...) overrides SITE and moves the old SITE to RDC; RDC = SITE -> blank
  KBETR = VEMNG x MBEW.VERPR (BWKEY in S_WERKS = the DC, so effectively DC MAP)
  EX_HU = ZWM_EXREF.EXIDV by SAP_HU; COLLECT = sum of numbers over identical keys
Also loads today's/yesterday's ZCLA_HU (DCLA scans) to GOLD.RDC_PRD_LIVE_CLA so DCLA status is live too.
Usage: python build_rdc_prd_live.py
"""
import datetime as dt
import os
import sys
from collections import defaultdict
from decimal import Decimal

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / pull_list / padded_where / SF loader)

HERE = os.path.dirname(os.path.abspath(__file__))
DCS = ["DH24", "DW01", "DK04"]   # DK04 added 08-12-2026 (Inventory Summary RDC PRD-ACT/UPC)
PRD_DAY = "V2RETAIL.GOLD.RDC_PRD_DAY"   # DK04 PRD per day x destination x article -> SP_REFRESH_INV_LOC_FMT (KPI DK04_PRD)
TARGET = "V2RETAIL.GOLD.RDC_PRD_LIVE"
CLA_T = "V2RETAIL.GOLD.RDC_PRD_LIVE_CLA"
LOG = os.path.join(HERE, "rdc_prd_live_log.txt")
COLS = ["EXIDV", "RUN_DATE", "REP_DATE", "VSTEL", "LGNUM", "MATNR", "LGORT", "SITE", "BISMT", "RDC", "VBELN",
        "DEL_ERDAT", "EX_HU", "ERDAT", "VEMNG", "EA_VEMNG", "KBETR", "PPK_QTY", "ATTYP", "PPK_NETQTY"]
NUMS = ["VEMNG", "EA_VEMNG", "KBETR", "PPK_QTY", "PPK_NETQTY"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def D(v):
    try:
        return Decimal(str(v).strip() or "0")
    except Exception:
        return Decimal(0)


def fmt(v):
    return f"{v:.3f}"


def alpha_out(v):
    return v.lstrip("0") if v.isdigit() else v


def build_dc(dc, today):
    wh = h.padded_where(["EXIDA = 'E'", f"AND VSTEL = '{dc}'", "AND VEGR5 <> 'HSTR'", "AND PSTYV = 'HUPM'",
                         "AND STATUS = '0020'", "AND ( ERLKZ = 'X'", "OR DDATE = '00000000' )"])
    vekp = {r["VENUM"]: r for r in h.pull("VEKP", ["VENUM", "EXIDV", "VSTEL", "ERDAT", "ERLKZ", "SEALN4"], wh)}
    if not vekp:
        return [], {}
    vepo = h.pull_list("VEPO", ["VENUM", "VEPOS", "VEMNG", "VBELN", "POSNR", "MATNR"], "VENUM", list(vekp))
    vepo.sort(key=lambda r: (r["VENUM"], r["VEPOS"]))

    # MARA + BOM (FETCH_MARA_DATA / FETCH_BOM_DATA / FETCH_COMPONENT_DATA with P_COMP = 'X')
    mara = {r["MATNR"]: r for r in h.pull_list("MARA", ["MATNR", "BISMT", "ATTYP"], "MATNR", {r["MATNR"] for r in vepo})}
    pp = [m for m, r in mara.items() if r["ATTYP"] == "11"]
    mast = h.pull_list("MAST", ["MATNR", "STLNR", "WERKS"], "MATNR", pp) if pp else []
    mast = [r for r in mast if r["WERKS"] == ""]
    stpo = h.pull_list("STPO", ["STLNR", "STLKN", "IDNRK", "MENGE", "STLTY"], "STLNR", {r["STLNR"] for r in mast}) if mast else []
    by_stlnr = defaultdict(list)
    for r in stpo:
        if r["STLTY"] == "M":
            by_stlnr[r["STLNR"]].append(r)
    bom = defaultdict(list)                       # header matnr -> [(component, menge)]
    for m in mast:
        for s in by_stlnr.get(m["STLNR"], []):
            bom[m["MATNR"]].append((s["IDNRK"], D(s["MENGE"])))
    bom_h = {m: sum(q for _, q in c) for m, c in bom.items()}
    comps = {c for cs in bom.values() for c, _ in cs} - set(mara)
    if comps:
        mara.update({r["MATNR"]: r for r in h.pull_list("MARA", ["MATNR", "BISMT", "ATTYP"], "MATNR", comps)})
    ex = []
    for v in vepo:
        if mara.get(v["MATNR"], {}).get("ATTYP") == "11" and v["MATNR"] in bom:
            for c, q in bom[v["MATNR"]]:
                ex.append(dict(v, MATNR=c, VEMNG=str(D(v["VEMNG"]) * q)))
            v["MATNR"] = ""
    vepo = [v for v in vepo if v["MATNR"]] + ex

    # LIPS / LIKP / FRET / EKKO / VBFA / MBEW / ZWM_EXREF
    dels = {v["VBELN"] for v in vepo if v["VBELN"]}
    lips = {(r["VBELN"], r["POSNR"]): r for r in
            h.pull_list("LIPS", ["VBELN", "POSNR", "VGBEL", "VGPOS", "LGORT", "PSTYV"], "VBELN", dels)
            if r["PSTYV"] in ("NLC", "NLN", "HIDN")}
    likp = {r["VBELN"]: r for r in h.pull_list("LIKP", ["VBELN", "ERDAT", "LGNUM", "WERKS", "VSTEL", "LFART"], "VBELN", dels)
            if r["VSTEL"] == dc and r["LFART"] in ("ZSTO", "ZGST", "ZUB1")}
    vg = {(r["VGBEL"], r["VGPOS"]) for r in lips.values()}
    fret = {}
    for r in h.pull_list("FRET", ["BLNRB", "BPOSB", "BTYPB", "BTYPA", "ABNNR"], "BLNRB", {a for a, _ in vg}):
        if r["BTYPB"] == "1" and r["BTYPA"] == "1" and (r["BLNRB"], r["BPOSB"]) in vg:
            fret.setdefault(r["BLNRB"], r)
    ekko = {r["EBELN"]: r["SUBMI"] for r in h.pull_list("EKKO", ["EBELN", "SUBMI"], "EBELN", {a for a, _ in vg})
            if r["SUBMI"][:1] == "H"}
    flow = defaultdict(set)
    for r in h.pull_list("VBFA", ["VBELV", "VBTYP_N"], "VBELV", dels, prefix_toks=["( VBTYP_N = 'R' OR VBTYP_N = 'h' ) AND"]):
        flow[r["VBELV"]].add(r["VBTYP_N"])
    pgi_done = {d for d, t in flow.items() if "h" not in t}
    vepo = [v for v in vepo if v["VBELN"] not in pgi_done]
    mbew = {}
    for r in h.pull_list("MBEW", ["MATNR", "BWKEY", "VERPR"], "MATNR", {v["MATNR"] for v in vepo},
                         prefix_toks=[f"BWKEY = '{dc}' AND"]):
        mbew[(r["MATNR"], r["BWKEY"])] = D(r["VERPR"])
    mbew_any = {}
    for (m, _), p in sorted(mbew.items()):
        mbew_any.setdefault(m, p)
    exref = {r["SAP_HU"]: r["EXIDV"] for r in
             h.pull_list("ZWM_EXREF", ["SAP_HU", "EXIDV"], "SAP_HU", {r["EXIDV"] for r in vekp.values()})}

    out = {}
    rd = today.strftime("%Y%m%d")
    for v in vepo:
        k = vekp.get(v["VENUM"])
        li = lips.get((v["VBELN"], v["POSNR"]))
        lk = likp.get(li["VBELN"]) if li else None
        if not (k and li and lk):
            continue
        f = fret.get(li["VGBEL"])
        site, rdc = (lk["WERKS"], "") if not f else (f["ABNNR"], lk["WERKS"])
        if k["SEALN4"]:
            rdc, site = site, k["SEALN4"]
        elif ekko.get(li["VGBEL"]):
            rdc, site = site, ekko[li["VGBEL"]]
        if rdc == site:
            rdc = ""
        vem = D(v["VEMNG"])
        p = mbew.get((v["MATNR"], site), mbew_any.get(v["MATNR"]))
        kbetr = vem * p if p is not None else Decimal(0)
        ma = mara.get(v["MATNR"], {})
        bismt, attyp = ma.get("BISMT", ""), ma.get("ATTYP", "")
        if v["MATNR"] in bom_h:
            ppk_qty, ppk_net, ea, vem_out = bom_h[v["MATNR"]], vem * bom_h[v["MATNR"]], Decimal(0), vem
        else:
            bismt = alpha_out(ma.get("MATNR", ""))[:10]          # WRITE ls_mara-matnr TO bismt (blank if not in MARA)
            ppk_qty, ppk_net, ea, vem_out = Decimal(0), vem, vem, Decimal(0)
        key = (k["EXIDV"], dc, lk["LGNUM"], v["MATNR"], li["LGORT"], site, bismt, rdc, v["VBELN"], lk["ERDAT"],
               exref.get(k["EXIDV"], ""), k["ERDAT"], attyp)
        a = out.setdefault(key, [Decimal(0)] * 5)
        for i, x in enumerate((vem_out, ea, kbetr, ppk_qty, ppk_net)):
            a[i] += x
    rows = []
    for (exidv, vstel, lgnum, matnr, lgort, site, bismt, rdc, vbeln, derdat, exhu, erdat, attyp), a in out.items():
        rows.append(dict(EXIDV=exidv, RUN_DATE=rd, REP_DATE=rd, VSTEL=vstel, LGNUM=lgnum, MATNR=matnr, LGORT=lgort,
                         SITE=site, BISMT=bismt, RDC=rdc, VBELN=vbeln, DEL_ERDAT=derdat, EX_HU=exhu, ERDAT=erdat,
                         VEMNG=fmt(a[0]), EA_VEMNG=fmt(a[1]), KBETR=fmt(a[2]), PPK_QTY=fmt(a[3]) if a[3] else "",
                         ATTYP=attyp, PPK_NETQTY=fmt(a[4])))
    stats = dict(vekp=len(vekp), vepo=len(vepo), dels=len(dels), pgi_dropped=len(pgi_done & dels), rows=len(rows),
                 hus=len({r["EXIDV"] for r in rows}))
    return rows, stats


def main():
    t0 = dt.datetime.now()
    today = dt.date.today()
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")
    rows = []
    for dc in DCS:
        r, st = build_dc(dc, today)
        if not r and dc != "DK04":
            raise RuntimeError(f"{dc}: live PRD came back empty - not replacing {TARGET}")
        rows += r
        log(f"{dc}: {st}")
    sf.load("T_PRD", COLS, rows)

    # DCLA scans of the last 2 days (BRONZE.ZCLA_HU is a daily append)
    cla = []
    for dc in DCS:
        cla += h.pull("ZCLA_HU", ["SAP_HU", "SWERKS", "PALETTE", "STORAGE_BIN", "ERDAT", "ERZET"],
                      h.padded_where([f"SWERKS = '{dc}'", f"AND ERDAT >= '{today - dt.timedelta(days=1):%Y%m%d}'"]))
    sf.load("T_CLA", ["SAP_HU", "SWERKS", "PALETTE", "STORAGE_BIN", "ERDAT", "ERZET"], cla)

    sf.cur.execute(f"""CREATE TABLE IF NOT EXISTS {TARGET} ({', '.join(c + ' VARCHAR' for c in COLS)},
                       REFRESHED_AT TIMESTAMP_NTZ)""")
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {CLA_T} (SAP_HU VARCHAR, SWERKS VARCHAR, PALETTE VARCHAR, "
                   "STORAGE_BIN VARCHAR, ERDAT VARCHAR, ERZET VARCHAR, REFRESHED_AT TIMESTAMP_NTZ)")
    ts = "CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ"
    sf.cur.execute("BEGIN")
    sf.cur.execute(f"DELETE FROM {TARGET}")
    sf.cur.execute(f"INSERT INTO {TARGET} SELECT {', '.join(COLS)}, {ts} FROM T_PRD")
    sf.cur.execute(f"DELETE FROM {CLA_T}")
    sf.cur.execute(f"INSERT INTO {CLA_T} SELECT *, {ts} FROM T_CLA")
    # 08-12-2026: DK04 has no nightly PRD snapshot (DH24/DW01 PRD reach BRONZE.DAY_WISE_ST_VAR_STOCK); keep one
    # DK04 PRD state per day for the Inventory Summary. Run before 09:00 IST = previous day's closing.
    now = dt.datetime.now()
    pdt = PRD_DT or (today - dt.timedelta(days=1) if now.hour < 9 else today)
    sf.cur.execute(f"""CREATE TABLE IF NOT EXISTS {PRD_DAY} (DT DATE, ST_CD VARCHAR, ARTICLE_NUMBER NUMBER, SEG VARCHAR,
                       MAJ_CAT VARCHAR, KPI VARCHAR, STOCK_Q NUMBER(18,3), STOCK_V NUMBER(18,2), LOADED_AT TIMESTAMP_NTZ)""")
    sf.cur.execute(f"DELETE FROM {PRD_DAY} WHERE DT = '{pdt:%Y-%m-%d}' AND KPI = 'DK04_PRD'")
    sf.cur.execute(f"""INSERT INTO {PRD_DAY} (DT, ST_CD, ARTICLE_NUMBER, SEG, MAJ_CAT, KPI, STOCK_Q, STOCK_V, LOADED_AT, HU, HU_DATE)
                       SELECT '{pdt:%Y-%m-%d}', SITE, TRY_TO_NUMBER(LTRIM(MATNR, '0')), NULL, NULL,
                       'DK04_PRD', SUM(TRY_TO_DECIMAL(EA_VEMNG, 18, 3)), SUM(TRY_TO_DECIMAL(KBETR, 18, 2)), {ts},
                       LTRIM(EXIDV, '0'), TRY_TO_DATE(NULLIF(ERDAT, ''), 'YYYYMMDD')
                       FROM T_PRD WHERE VSTEL = 'DK04' GROUP BY SITE, MATNR, EXIDV, ERDAT""")   # 08-12: HU grain for HU count / aging / pop-up
    sf.cur.execute("COMMIT")
    log(f"{PRD_DAY} DK04_PRD DT {pdt}")
    log(f"DONE {len(rows)} rows, {len({r['EXIDV'] for r in rows})} HUs, ZCLA_HU {len(cla)} rows, "
        f"{(dt.datetime.now() - t0).seconds}s")


PRD_DT = None
if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--prd-dt":   # one-off: store the DK04 PRD under this date
        PRD_DT = dt.date.fromisoformat(sys.argv[2])
    try:
        main()
    except Exception as e:
        log(f"FAILED {type(e).__name__}: {e}")
        raise
