"""Build the HU swap report (SAP ZWM_HU_SWAP) from Snowflake BRONZE.ZWM_HU_SWAP + LIKP/EKBE status.

Sheets: SUMMARY, DATE-WISE, ROUTE-WISE, USER-WISE, HU-SWAP-DETAIL.
Usage: python build_hu_swap_report.py [--refresh]   (--refresh = reload BRONZE.ZWM_HU_SWAP from live SAP first)
Every run also refreshes GOLD.HU_SWAP_SAP_HU / HU_SWAP_SAP_DO (live-SAP checks) for the GOLD views.
"""
import datetime as dt
import os
import subprocess
import sys

import pandas as pd

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402  (shared key-pair Snowflake login)
from build_bulk_bin_report import sap_call as _sap_call  # noqa: E402  (live SAP via v2-universal-mcp HTTP)
import time  # noqa: E402
import urllib.error  # noqa: E402


def sap_call(tool, args, tries=6):
    """Retry wrapper: the office link to the MCP worker drops TLS handshakes now and then."""
    for n in range(tries):
        try:
            return _sap_call(tool, args)
        except urllib.error.URLError as e:
            if n == tries - 1 or isinstance(e, urllib.error.HTTPError):
                raise
            print(f"  SAP call retry {n + 1}: {e.reason}", flush=True)
            time.sleep(5 * (n + 1))

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.dirname(HERE)
RDC_NAME = {"DH24": "FRK", "DW01": "KOL"}
GOLD_ROLE = "PROGRAMMER_DEV_ROLE"   # only this role may create in GOLD
# live-SAP results kept for the GOLD views (create_gold_views.py); refreshed on every run
GOLD_HU = "V2RETAIL.GOLD.HU_SWAP_SAP_HU"
GOLD_DO = "V2RETAIL.GOLD.HU_SWAP_SAP_DO"
SAP_HU_ROWS, SAP_DO_ROWS = [], []
VEKP, HU_CHECK, DO_FIX = {}, {}, {}   # live SAP results per new HU, filled by the two live checks


def fetch():
    cur = connect().cursor()
    cur.execute(open(os.path.join(HERE, "hu_swap.sql")).read())
    df = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
    for c in ("OLD_HU_QTY", "NEW_HU_QTY"):
        df[c] = df[c].astype(float)
    df = live_hu_check(df)
    live_do_check(df)
    df.insert(4, "RDC_NAME", df["RDC"].map(RDC_NAME).fillna(df["RDC"]))
    df["IS_RECEIVED"] = (df["NEW_DO_STATUS"] == "RECEIVED").astype(int)
    df["IS_IN_TRANSIT"] = (df["NEW_DO_STATUS"] == "PGI DONE - IN TRANSIT").astype(int)
    df["IS_PGI_PENDING"] = (df["NEW_DO_STATUS"] == "PGI PENDING").astype(int)
    df["IS_DO_DELETED"] = (df["NEW_DO_STATUS"] == "NEW DO DELETED IN SAP").astype(int)
    df["IS_SWAP_INCOMPLETE"] = (df["SWAP_STATUS"] != "SWAP COMPLETE").astype(int)
    return df


HU_STATUS = {"0001": "PLANNED", "0010": "IMPLEMENTED (NO GR)", "0015": "VISUALLY CHECKED",
             "0020": "STOCK AT NON-HU SLOC", "0030": "STOCK AT HU SLOC", "0031": "PHYSICAL INVENTORY",
             "0040": "IN TRANSIT", "0050": "POSTED FOR GI", "0060": "DELETED"}


def live_hu_check(df):
    """Drop swaps whose NEW HU is deleted in SAP (VEKP missing, VEKP.STATUS 0060, or no VEPO items).
    Live SAP is used because the Snowflake VEKP/VEPO copies are stale."""
    hus = sorted(df["NEW_HU"].dropna().unique())
    vekp = {}
    for i in range(0, len(hus), 150):
        w = "EXIDV IN (" + ",".join(f"'{x.zfill(20)}'" for x in hus[i:i + 150]) + ")"
        res = sap_call("sap_read_table", {"table": "VEKP", "env": "prod", "fields": ["VENUM", "EXIDV", "STATUS", "VPOBJ", "VPOBJKEY"],
                                           "where": w, "limit": 5000})
        vekp.update({r["EXIDV"].lstrip("0"): r for r in res["rows"]})
    venums = sorted({r["VENUM"] for r in vekp.values() if r["STATUS"] != "0060"})
    has_items = set()
    for i in range(0, len(venums), 150):
        w = "VENUM IN (" + ",".join(f"'{x}'" for x in venums[i:i + 150]) + ")"
        res = sap_call("sap_read_table", {"table": "VEPO", "env": "prod", "fields": ["VENUM"],
                                           "where": w, "limit": 50000})
        has_items.update(r["VENUM"] for r in res["rows"])

    def status(hu):
        r = vekp.get(hu)
        if r is None:
            return None, "NOT IN VEKP"
        if r["STATUS"] == "0060":
            return None, "VEKP STATUS DELETED"
        if r["VENUM"] not in has_items:
            return None, "NO VEPO ITEMS"
        return HU_STATUS.get(r["STATUS"], r["STATUS"] or "BLANK"), None

    st = df["NEW_HU"].map(status)
    VEKP.clear()
    VEKP.update(vekp)
    HU_CHECK.clear()
    HU_CHECK.update({hu: status(hu) for hu in hus})
    df.insert(df.columns.get_loc("NEW_HU_QTY") + 1, "NEW_HU_SAP_STATUS", st.str[0])
    drop = st.str[1]
    print("new HUs checked in live SAP:", len(hus), "| removed:", drop.value_counts().to_dict(), flush=True)
    return df[drop.isna()].reset_index(drop=True)


def live_do_check(df):
    """New DO status from live SAP. ZWM_HU_SWAP.NEW_DO is not always the delivery the HU leaves on: at loading
    the HU can be re-packed into another delivery (VEKP.VPOBJKEY / ZWM_HU_PGI.ZNEWDEL), which gets the PGI while
    NEW_DO stays open. For every swap not yet received on NEW_DO, candidates = NEW_DO + VEKP delivery +
    ZWM_HU_PGI deliveries, shipped from the swap RDC; the PGI'd one (latest) wins, else the VEKP one, else NEW_DO.
    Snowflake LIKP also keeps deliveries deleted in SAP, so a NEW_DO missing in live LIKP = deleted."""
    t = df[df["NEW_DO"].notna() & (df["NEW_DO_STATUS"] != "RECEIVED")]
    hus = sorted(t["NEW_HU"].unique())
    pgi = {}
    for i in range(0, len(hus), 150):
        w = "EXIDV IN (" + ",".join(f"'{x.zfill(20)}'" for x in hus[i:i + 150]) + ")"
        res = sap_call("sap_read_table", {"table": "ZWM_HU_PGI", "env": "prod", "fields": ["EXIDV", "VBELN", "ZNEWDEL"],
                                           "where": w, "limit": 20000})
        for r in res["rows"]:
            pgi.setdefault(r["EXIDV"].lstrip("0"), set()).update(x for x in (r["VBELN"], r["ZNEWDEL"]) if x.strip("0"))
    cands = {}
    for hu, do in zip(t["NEW_HU"], t["NEW_DO"]):
        v = VEKP.get(hu) or {}
        vk = v.get("VPOBJKEY", "") if v.get("VPOBJ") == "01" and v.get("VPOBJKEY", "").strip("0") else None
        cands[hu] = (do, vk, {do} | pgi.get(hu, set()) | ({vk} if vk else set()))
    dos = sorted(set().union(*(c[2] for c in cands.values())) if cands else set())
    live = {}
    for i in range(0, len(dos), 150):
        w = "VBELN IN (" + ",".join(f"'{x}'" for x in dos[i:i + 150]) + ")"
        res = sap_call("sap_read_table", {"table": "LIKP", "env": "prod",
                                           "fields": ["VBELN", "WBSTK", "WADAT_IST", "VSTEL", "WERKS"],
                                           "where": w, "limit": 5000})
        live.update({r["VBELN"]: r for r in res["rows"]})
    rdc = dict(zip(t["NEW_HU"], t["RDC"]))
    chosen = {}
    for hu, (do, vk, cs) in cands.items():
        ok = [live[x] for x in cs if x in live and live[x]["VSTEL"] == rdc[hu]]
        done = sorted((r for r in ok if r["WBSTK"] == "C"), key=lambda r: (r["WADAT_IST"], r["VBELN"]))
        if done:
            chosen[hu] = done[-1]["VBELN"]
        elif vk and vk in live and live[vk]["VSTEL"] == rdc[hu]:
            chosen[hu] = vk
        else:
            chosen[hu] = do
    # GRN on a delivery other than NEW_DO (NEW_DO GRN is already in the SQL)
    other = sorted({d for hu, d in chosen.items() if d != cands[hu][0]})
    grn = {}
    if other:
        cur = connect().cursor()
        for i in range(0, len(other), 1000):
            cur.execute("SELECT LTRIM(VBELN_ST, '0'), MIN(LEFT(REPLACE(BUDAT, '-', ''), 8)) FROM V2RETAIL.BRONZE.EKBE "
                        "WHERE BEWTP = 'E' AND LTRIM(VBELN_ST, '0') IN (" + ",".join(f"'{d.lstrip('0')}'" for d in other[i:i + 1000]) + ") GROUP BY 1")
            grn.update(dict(cur.fetchall()))

    def d8(x):
        return dt.datetime.strptime(x, "%Y%m%d").date() if x and x.strip("0") else None
    DO_FIX.clear()
    SAP_DO_ROWS[:] = []
    for hu, d in chosen.items():
        r = live.get(d)
        if r is None:
            st, pg, gr, rv = "NEW DO DELETED IN SAP", None, None, None
        elif grn.get(d.lstrip("0")):
            st, pg, gr, rv = "RECEIVED", d8(r["WADAT_IST"]), d8(grn[d.lstrip("0")]), r["WERKS"]
        elif r["WBSTK"] == "C":
            st, pg, gr, rv = "PGI DONE - IN TRANSIT", d8(r["WADAT_IST"]), None, r["WERKS"]
        else:
            st, pg, gr, rv = "PGI PENDING", None, None, r["WERKS"]
        DO_FIX[hu] = (d, st, pg, gr, rv)
        SAP_DO_ROWS.append((d, st, pg.strftime("%Y%m%d") if pg else None))
    fixed = moved = 0
    df.insert(df.columns.get_loc("NEW_DO") + 1, "LOADED_DO", df["NEW_DO"])
    for idx in df.index[df["NEW_HU"].isin(DO_FIX)]:
        d, st, pg, gr, rv = DO_FIX[df.at[idx, "NEW_HU"]]
        fixed += st != df.at[idx, "NEW_DO_STATUS"]
        moved += d != df.at[idx, "NEW_DO"]
        df.at[idx, "LOADED_DO"] = d
        df.at[idx, "NEW_DO_STATUS"] = st
        df.at[idx, "NEW_DO_PGI_DATE"] = pg
        df.at[idx, "NEW_DO_GRN_DATE"] = gr
        df.at[idx, "NEW_DO_RECV_PLANT"] = rv
    hu_all = sorted(HU_CHECK)
    SAP_HU_ROWS[:] = [(hu, (VEKP.get(hu) or {}).get("STATUS"), *HU_CHECK[hu],
                       *((lambda f: (f[0], f[1], f[2] and f[2].strftime("%Y%m%d"), f[3] and f[3].strftime("%Y%m%d"), f[4]))(DO_FIX[hu])
                         if hu in DO_FIX else (None,) * 5)) for hu in hu_all]
    print(f"live SAP DO check: {len(hus)} HUs not received on NEW_DO, {len(dos)} candidate DOs, "
          f"{moved} HUs moved on another DO, {fixed} statuses corrected", flush=True)


def save_gold():
    """Full reload of the two live-SAP lookup tables read by GOLD.V_HU_SWAP_DETAIL."""
    conn = connect()
    cur = conn.cursor()
    cur.execute(f"USE ROLE {GOLD_ROLE}")
    for name, ddl, rows in (
            (GOLD_HU, "NEW_HU VARCHAR, VEKP_STATUS VARCHAR, NEW_HU_SAP_STATUS VARCHAR, DROP_REASON VARCHAR, "
                      "LOADED_DO VARCHAR, LIVE_DO_STATUS VARCHAR, PGI_DATE VARCHAR, GRN_DATE VARCHAR, RECV_PLANT VARCHAR", SAP_HU_ROWS),
            (GOLD_DO, "NEW_DO VARCHAR, LIVE_DO_STATUS VARCHAR, PGI_DATE VARCHAR", SAP_DO_ROWS)):
        if not rows:
            raise RuntimeError(f"no live SAP rows for {name}; GOLD copy left unchanged")
        stage = name + "_STAGE"
        cur.execute(f"CREATE OR REPLACE TABLE {stage} ({ddl}, CHECKED_AT TIMESTAMP_LTZ)")
        n = ddl.count(",") + 1
        for i in range(0, len(rows), 5000):
            cur.executemany(f"INSERT INTO {stage} VALUES ({', '.join(['%s'] * n)}, CURRENT_TIMESTAMP())", rows[i:i + 5000])
        cur.execute(f"CREATE TABLE IF NOT EXISTS {name} LIKE {stage}")
        cur.execute(f"ALTER TABLE {name} SWAP WITH {stage}")
        cur.execute(f"DROP TABLE {stage}")
        cur.execute(f"GRANT SELECT ON {name} TO ROLE DATA_PLATFORM_ADMIN")
        print(f"{name}: {len(rows)} rows", flush=True)


def agg(df, keys):
    g = df.groupby(keys, dropna=False).agg(
        HU_SWAPPED=("NEW_HU", "count"), QTY=("NEW_HU_QTY", "sum"),
        SWAP_INCOMPLETE=("IS_SWAP_INCOMPLETE", "sum"), NEW_DO_DELETED=("IS_DO_DELETED", "sum"), NEW_DO_PGI_PENDING=("IS_PGI_PENDING", "sum"),
        NEW_DO_IN_TRANSIT=("IS_IN_TRANSIT", "sum"), NEW_DO_RECEIVED=("IS_RECEIVED", "sum"),
    ).reset_index()
    g["RECEIVED_%"] = g["NEW_DO_RECEIVED"] / g["HU_SWAPPED"]
    return g


def write_sheet(wb, ws_name, df, fmts, title, widths=None):
    ws = wb.add_worksheet(ws_name)
    ws.write(0, 0, title, fmts["title"])
    ws.write(1, 0, f"Source: SAP ZWM_HU_SWAP via Snowflake BRONZE (data up to {fmts['asof']}); "
                   f"new DO status from LIKP (PGI) / EKBE (GRN at receiving plant).", fmts["note"])
    hdr, first = 3, 4
    for j, c in enumerate(df.columns):
        ws.write(hdr, j, c, fmts["hdr"])
    for i, row in enumerate(df.itertuples(index=False), start=first):
        for j, v in enumerate(row):
            c = df.columns[j]
            if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT:
                continue
            if isinstance(v, (dt.date, pd.Timestamp)) and not isinstance(v, dt.time):
                ws.write_datetime(i, j, pd.Timestamp(v).to_pydatetime(), fmts["date"])
            elif isinstance(v, dt.time):
                ws.write_datetime(i, j, dt.datetime.combine(dt.date(1899, 12, 31), v), fmts["time"])
            elif c.endswith("%"):
                ws.write_number(i, j, v, fmts["pct"])
            elif isinstance(v, (int, float)):
                ws.write_number(i, j, v, fmts["num"])
            else:
                ws.write_string(i, j, str(v))
    last = first + len(df) - 1
    # SUBTOTAL row above the header follows filters
    ws.write(2, 0, "TOTAL (filtered)", fmts["tot"])
    for j, c in enumerate(df.columns):
        if j and pd.api.types.is_numeric_dtype(df[c]) and not c.endswith("%") and not c.startswith("DAYS"):
            col = xl_col(j)
            ws.write_formula(2, j, f"=SUBTOTAL(9,{col}{first + 1}:{col}{last + 1})", fmts["tot"])
    ws.autofilter(hdr, 0, max(last, hdr), len(df.columns) - 1)
    ws.freeze_panes(first, 0)
    for j, c in enumerate(df.columns):
        ws.set_column(j, j, (widths or {}).get(c, max(10, min(28, len(c) + 2))))
    return ws


def xl_col(j):
    s = ""
    j += 1
    while j:
        j, r = divmod(j - 1, 26)
        s = chr(65 + r) + s
    return s


def main():
    if "--refresh" in sys.argv:
        subprocess.run([sys.executable, os.path.join(REPORT_DIR, "load_zwm_hu_swap.py")], check=True)
    df = fetch()
    save_gold()
    asof = df["SWAP_DATE"].max()
    out = os.path.join(REPORT_DIR, f"HU-SWAP-REPORT-{dt.date.today():%Y-%m-%d}.xlsx")
    try:   # today's file open in Excel -> write a time-stamped copy instead of failing
        if os.path.exists(out):
            open(out, "ab").close()
    except PermissionError:
        out = out.replace(".xlsx", f"-{dt.datetime.now():%H%M}.xlsx")
    wb_df = {
        "SUMMARY": agg(df, ["RDC", "RDC_NAME", "SWAP_STATUS", "NEW_DO_STATUS"]),
        "DATE-WISE": agg(df, ["SWAP_DATE", "RDC", "RDC_NAME"]).sort_values(["SWAP_DATE", "RDC"], ascending=[False, True]),
        "ROUTE-WISE": agg(df, ["RDC", "RDC_NAME", "OLD_DEST", "OLD_DEST_NAME", "NEW_DEST", "NEW_DEST_NAME",
                               "VIA_HUB", "VIA_HUB_NAME", "DEST_CHANGE"]).sort_values("HU_SWAPPED", ascending=False),
        "USER-WISE": agg(df, ["SWAP_BY", "RDC", "RDC_NAME"]).sort_values("HU_SWAPPED", ascending=False),
    }
    detail = df.drop(columns=["IS_RECEIVED", "IS_IN_TRANSIT", "IS_PGI_PENDING", "IS_DO_DELETED", "IS_SWAP_INCOMPLETE"])

    import xlsxwriter
    wb = xlsxwriter.Workbook(out, {"constant_memory": False})
    f = {
        "title": wb.add_format({"bold": True, "font_size": 14}),
        "note": wb.add_format({"italic": True, "font_color": "#555555"}),
        "hdr": wb.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "white", "border": 1, "text_wrap": True}),
        "tot": wb.add_format({"bold": True, "bg_color": "#FFF2CC", "num_format": "#,##0"}),
        "num": wb.add_format({"num_format": "#,##0"}),
        "pct": wb.add_format({"num_format": "0.0%"}),
        "date": wb.add_format({"num_format": "dd-mm-yyyy"}),
        "time": wb.add_format({"num_format": "hh:mm:ss"}),
        "asof": f"{asof:%d-%m-%Y}",
    }
    titles = {
        "SUMMARY": "HU SWAP - SUMMARY BY RDC / SWAP STATUS / NEW DO STATUS",
        "DATE-WISE": "HU SWAP - DATE WISE",
        "ROUTE-WISE": "HU SWAP - ROUTE WISE (OLD DEST -> NEW DEST, VIA HUB)",
        "USER-WISE": "HU SWAP - USER WISE",
    }
    for name, d in wb_df.items():
        write_sheet(wb, name, d, f, titles[name], {"OLD_DEST_NAME": 26, "NEW_DEST_NAME": 26, "VIA_HUB_NAME": 22})
    write_sheet(wb, "HU-SWAP-DETAIL", detail, f, "HU SWAP - HU WISE DETAIL",
                {"OLD_HU": 13, "NEW_HU": 13, "EXT_HU_LABEL": 13, "OLD_DEST_NAME": 26, "NEW_DEST_NAME": 26,
                 "VIA_HUB_NAME": 22, "SWAP_STATUS": 22, "NEW_DO_STATUS": 22})
    wb.close()
    print(f"{out}: {len(df)} HUs, qty {df['NEW_HU_QTY'].sum():,.0f}")
    print(wb_df["SUMMARY"].to_string(index=False))


if __name__ == "__main__":
    main()
