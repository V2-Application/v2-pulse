"""Daily 06:00 dump of hub PRD report (HU x article + hierarchy) to the central share.
Reads Snowflake GOLD.HUB_PRD_HU_ART_DAILY (filled 05:45 IST by task GOLD.TASK_HUB_PRD_HU_ART_DAILY)
and writes ALL-HUB-PRD-HU-ART-REPORT-<PUR_DATE>.xlsx. Standalone: needs config.json + key file next to it.
Usage: python hub_prd_dump.py [output_dir]"""
import os, sys, json, datetime as dt, logging
from collections import defaultdict
from decimal import Decimal
import snowflake.connector
import xlsxwriter

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json")))
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else CFG["output_dir"]
logging.basicConfig(filename=os.path.join(HERE, "hub_prd_dump.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger()


def connect():
    return snowflake.connector.connect(
        account=CFG["account"], user=CFG["user"], role=CFG.get("role") or None, warehouse=CFG["warehouse"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(HERE, CFG["private_key_file"]),
        database="V2RETAIL")


def main():
    cur = connect().cursor()
    cur.execute("""SELECT * EXCLUDE (SNAP_TS) FROM V2RETAIL.GOLD.HUB_PRD_HU_ART_DAILY
                   WHERE PUR_DATE = (SELECT MAX(PUR_DATE) FROM V2RETAIL.GOLD.HUB_PRD_HU_ART_DAILY)
                   ORDER BY HUB, STORE_WERKS, HU, ARTICLE""")
    cols = [d[0] for d in cur.description]
    rows = [[float(v) if isinstance(v, Decimal) else v for v in r] for r in cur.fetchall()]
    if not rows:
        raise SystemExit("snapshot table empty")
    ix = {c: i for i, c in enumerate(cols)}
    pur = rows[0][ix["PUR_DATE"]]

    os.makedirs(OUT_DIR, exist_ok=True)
    final = os.path.join(OUT_DIR, f"ALL-HUB-PRD-HU-ART-REPORT-{pur:%Y-%m-%d}.xlsx")
    tmp = os.path.join(OUT_DIR, f"~tmp-hubprd-{os.getpid()}.xlsx")

    wb = xlsxwriter.Workbook(tmp, {"constant_memory": True})
    F_TITLE = wb.add_format({"bold": True, "font_size": 13})
    F_HDR = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#1F4E78", "text_wrap": True, "valign": "vcenter", "border": 1})
    F_TOT = wb.add_format({"bold": True, "num_format": "#,##0"})
    F_DATE = wb.add_format({"num_format": "dd-mm-yyyy"})
    F_NUM = wb.add_format({"num_format": "#,##0"})
    F_VAL = wb.add_format({"num_format": "#,##0.00"})

    def sheet(name, header, data, num_cols):
        ws = wb.add_worksheet(name)
        n = len(data)
        ws.write(0, 0, f"ALL HUB PRD REPORT (HU GRC'd at hub, PGI to store pending)  |  as on {pur:%d-%m-%Y}", F_TITLE)
        for j, h in enumerate(header):
            ws.set_column(j, j, max(10, min(30, len(h) + 3)))
            if h in num_cols:
                L = xlsxwriter.utility.xl_col_to_name(j)
                ws.write_formula(2, j, f"=SUBTOTAL(9,{L}5:{L}{n+4})", F_TOT)
            elif j == 0:
                ws.write(2, 0, "TOTAL", F_TOT)
            ws.write(3, j, h.replace("_", " "), F_HDR)
        fmts = [F_DATE if h.endswith("DATE") else F_VAL if h in ("VALUE", "MAP") else F_NUM if h in num_cols else None for h in header]
        for i, d in enumerate(data, 4):
            for j, val in enumerate(d):
                if val is None: continue
                if isinstance(val, dt.date): ws.write_datetime(i, j, dt.datetime(val.year, val.month, val.day), fmts[j])
                elif fmts[j]: ws.write(i, j, val, fmts[j])
                else: ws.write(i, j, val)
        ws.freeze_panes(4, 0)
        ws.autofilter(3, 0, n + 3, len(header) - 1)

    def agg(keys):
        g = defaultdict(lambda: [set(), set(), 0.0, 0.0, None])
        for r in rows:
            a = g[tuple(r[ix[c]] for c in keys)]
            a[0].add((r[ix["HUB"]], r[ix["HU"]])); a[1].add(r[ix["ARTICLE"]])
            a[2] += r[ix["QTY"]] or 0; a[3] += r[ix["VALUE"]] or 0
            ag = r[ix["AGING"]]
            if ag is not None and (a[4] is None or ag > a[4]): a[4] = ag
        return sorted(g.items(), key=lambda x: tuple(str(v) for v in x[0]))

    hk = ["HUB", "HUB_NAME"]
    sheet("SUMMARY-HUB", hk + ["HU COUNT", "ART COUNT", "QTY", "VALUE", "MAX AGING"],
          [list(k) + [len(a[0]), len(a[1]), a[2], round(a[3], 2), a[4]] for k, a in agg(hk)], {"HU COUNT", "QTY", "VALUE"})
    keys = hk + ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]
    sheet("SUMMARY-HIER", keys + ["HU COUNT", "ART COUNT", "QTY", "VALUE"],
          [list(k) + [len(a[0]), len(a[1]), a[2], round(a[3], 2)] for k, a in agg(keys)], {"HU COUNT", "QTY", "VALUE"})
    keys = hk + ["STORE_WERKS", "STORE_NAME", "HU_TYPE"]
    sheet("SUMMARY-STORE", keys + ["HU COUNT", "ART COUNT", "QTY", "VALUE", "MAX AGING"],
          [list(k) + [len(a[0]), len(a[1]), a[2], round(a[3], 2), a[4]] for k, a in agg(keys)], {"HU COUNT", "QTY", "VALUE"})
    keys = hk + ["SWERKS", "SRC_NAME", "STORE_WERKS", "STORE_NAME", "DELIVERY", "HU", "HU_TYPE", "GRC_MBLNR", "GRC_DATE", "AGING", "HUB_DO"]
    sheet("HU-WISE", keys + ["ART COUNT", "QTY", "VALUE"],
          [list(k) + [len(a[1]), a[2], round(a[3], 2)] for k, a in agg(keys)], {"ART COUNT", "QTY", "VALUE"})
    det = [c for c in cols if c != "PUR_DATE"]
    sheet("HU-ART-WISE", det, [[r[ix[c]] for c in det] for r in rows], {"QTY", "VALUE"})
    wb.close()

    # write to a temp file then rename, so nobody opens a half-written report; -vN if today's file is open
    out, v = final, 2
    while True:
        try:
            if os.path.exists(out):
                os.remove(out)
            os.replace(tmp, out)
            break
        except PermissionError:
            out = final.replace(".xlsx", f"-v{v}.xlsx"); v += 1
    log.info("wrote %s rows=%d qty=%.0f value=%.2f", out, len(rows),
             sum(r[ix["QTY"]] or 0 for r in rows), sum(r[ix["VALUE"]] or 0 for r in rows))
    print(out)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log.exception("hub PRD dump failed")
        raise
